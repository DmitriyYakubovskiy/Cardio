using System.Net;
using System.Text;
using Amazon.S3;
using Microsoft.EntityFrameworkCore;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Results;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Services.Ingest;
using static SmartExport.IntegrationTests.IntegrationApp;

namespace SmartExport.IntegrationTests;

public sealed class WebScenarios(IntegrationApp app) : IClassFixture<IntegrationApp>
{
    private const string MyUploads = "/documents?tab=mine";

    [Fact]
    public async Task QueueOpensResultsOnlyForTheSelectedCompletedFile()
    {
        var (cardId, fileIds) = await app.WithDatabaseAsync(async db =>
        {
            var adminId = await db.Users.Where(user => user.Email == AdminEmail).Select(user => user.Id).SingleAsync();
            var card = new Card { Source = CdaSource.Upload, UploadedById = adminId };
            var originals = new[] { "previous-results.xml", "current-results.xml", "queued-results.xml" };
            for (var i = 0; i < originals.Length; i++)
            {
                card.Files.Add(new CdaFile
                {
                    OriginalName = originals[i], StoragePath = originals[i], Sha256 = (i + 100).ToString("x64"),
                    Status = i == 2 ? ProcessingStatus.Queued : ProcessingStatus.Done, IsCurrent = i == 1,
                });
            }
            db.Cards.Add(card);
            await db.SaveChangesAsync();

            var results = new ResultRepository(db);
            foreach (var file in card.Files.Take(2))
            {
                var marker = file.IsCurrent ? "current-only" : "previous-only";
                await results.SaveResultsAsync(file.Id,
                [
                    new AnamnesisValue
                    {
                        CdaFileId = file.Id, CardId = card.Id, FeatureCode = "ИМТ", Value = "25.2", Method = "test",
                        Quote = marker + "-quote",
                    },
                ],
                [
                    new LabMeasurement
                    {
                        CdaFileId = file.Id, CardId = card.Id, Panel = "oak", Name = marker + "-measurement",
                        Value = "140", Unit = "г/л",
                    },
                ]);
            }
            return (card.Id, card.Files.Select(file => file.Id).ToArray());
        });

        try
        {
            using var admin = app.CreateClient();
            using var login = await Browser.LoginAsync(admin, AdminEmail, Password);
            var queue = await admin.GetStringAsync("/admin");
            var previousUrl = $"/documents/{fileIds[0]}";
            var queuedUrl = $"/documents/{fileIds[2]}";
            Assert.Contains(previousUrl, queue);
            Assert.DoesNotContain(queuedUrl, queue);
            var myUploads = await admin.GetStringAsync("/documents?tab=mine");
            Assert.Contains(previousUrl, myUploads);
            Assert.Contains($"/documents/{fileIds[1]}", myUploads);
            Assert.Contains(queuedUrl, myUploads);

            var page = await admin.GetStringAsync(previousUrl);
            Assert.Contains("previous-results.xml", page);
            Assert.Contains("previous-only-quote", page);
            Assert.Contains("previous-only-measurement", page);
            Assert.DoesNotContain("current-only", page);
            var unfinished = WebUtility.HtmlDecode(await admin.GetStringAsync(queuedUrl));
            Assert.Contains("Результаты появятся после обработки документа.", unfinished);
            Assert.DoesNotContain("previous-only", unfinished);
            Assert.DoesNotContain("current-only", unfinished);

            using var legacy = await admin.GetAsync($"/admin/files/{fileIds[0]}/results");
            Assert.Equal(previousUrl, Browser.RedirectPath(legacy));

            using var researcher = app.CreateClient();
            using var researcherLogin = await Browser.LoginAsync(researcher, ResearcherEmail, Password);
            using var restricted = await researcher.GetAsync(previousUrl);
            Assert.Equal("/account/access-denied", Browser.RedirectPath(restricted));
            var researcherDocuments = WebUtility.HtmlDecode(await researcher.GetStringAsync("/documents?tab=all"));
            Assert.Contains("Мои загрузки", researcherDocuments);
            Assert.DoesNotContain("Все документы", researcherDocuments);
            Assert.DoesNotContain("previous-results.xml", researcherDocuments);
        }
        finally
        {
            await app.WithDatabaseAsync(db =>
                db.Cards.Where(card => card.Id == cardId).ExecuteDeleteAsync());
        }
    }

    [Fact]
    public async Task AdminFiltersAllDocumentsBeforePaginating()
    {
        var cardId = await app.WithDatabaseAsync(async db =>
        {
            var card = new Card { Source = CdaSource.Mis, MisCardId = "TEST-DOCUMENT-PAGES" };
            for (var i = 1; i <= 28; i++)
            {
                card.Files.Add(new CdaFile
                {
                    OriginalName = $"paginate-only-{i:00}.xml", StoragePath = $"pagination-{i}",
                    Sha256 = (i + 200).ToString("x64"),
                    Status = i <= 27 ? ProcessingStatus.Done : ProcessingStatus.Queued,
                });
            }
            db.Cards.Add(card);
            await db.SaveChangesAsync();
            return card.Id;
        });

        try
        {
            using var admin = app.CreateClient();
            using var login = await Browser.LoginAsync(admin, AdminEmail, Password);
            const string filter = "/documents?tab=all&search=PAGINATE-ONLY&status=Done&source=Mis";

            var first = WebUtility.HtmlDecode(await admin.GetStringAsync(filter));
            Assert.Contains("Найдено документов — 27", first);
            Assert.Contains("paginate-only-27.xml", first);
            Assert.Contains("paginate-only-03.xml", first);
            Assert.DoesNotContain("paginate-only-02.xml", first);
            Assert.DoesNotContain("paginate-only-28.xml", first);
            Assert.Contains("page=2", first);

            var last = WebUtility.HtmlDecode(await admin.GetStringAsync(filter + "&page=3"));
            Assert.Contains("paginate-only-01.xml", last);
            Assert.Contains("paginate-only-02.xml", last);
            Assert.DoesNotContain("paginate-only-03.xml", last);
            Assert.DoesNotContain("paginate-only-28.xml", last);
            Assert.Contains("2 из 2", last);
        }
        finally
        {
            await app.WithDatabaseAsync(db =>
                db.Cards.Where(card => card.Id == cardId).ExecuteDeleteAsync());
        }
    }

    [Fact]
    public Task ResultTablesPreserveMeasurementsAndReplaceObsoleteRows() => app.WithDatabaseAsync(async db =>
    {
        var sampleTime = new DateTime(2025, 1, 2, 8, 15, 0);
        var file = new CdaFile
        {
            OriginalName = "result-tables.xml", StoragePath = "result-tables.xml",
            Sha256 = new string('a', 64), Status = ProcessingStatus.Done, IsCurrent = true,
        };
        var card = new Card { Source = CdaSource.Mis, MisCardId = "RESULT-TABLES-TEST", Files = [file] };
        db.Cards.Add(card);
        await db.SaveChangesAsync();

        LabMeasurement Measurement(string panel, string name, string value, DateTime? time, decimal? number = null) =>
            new()
            {
                CdaFileId = file.Id, CardId = card.Id, Panel = panel, Name = name, SampleTime = time,
                Value = value, Number = number, Unit = "г/л",
            };

        try
        {
            var results = new ResultRepository(db);
            await results.SaveResultsAsync(file.Id,
            [
                new()
                {
                    CdaFileId = file.Id, CardId = card.Id, FeatureCode = "ИМТ", Value = "25.2",
                    Method = "test", Quote = "ИМТ 25,2",
                },
            ],
            [
                Measurement("oak", "Гемоглобин", "140,5", sampleTime, 140.5m),
                Measurement("oak", "Гемоглобин", "143", sampleTime, 143m),
                Measurement("oak", "Другой показатель", "<0.5", sampleTime),
                Measurement("lab-from-older-version", "Пометка", "нет", null),
            ]);

            Assert.Equal("25.2", await db.Database.SqlQuery<string>($"""
                SELECT "ИМТ" AS "Value" FROM anamnesis WHERE cda_file_id = {file.Id}
                """).SingleAsync());
            Assert.Equal("140.5", await db.Database.SqlQuery<string>($"""
                SELECT "Гемоглобин" AS "Value" FROM lab_oak WHERE cda_file_id = {file.Id}
                """).SingleAsync());
            Assert.Equal(2, await db.LabMeasurements.CountAsync(x => x.CdaFileId == file.Id && x.Name == "Гемоглобин"));
            Assert.Equal("ИМТ 25,2", await db.AnamnesisValues.Where(x => x.CdaFileId == file.Id).Select(x => x.Quote).SingleAsync());
            var oak = Assert.Single(await results.ListLabSamplesAsync("oak", sampleTime, sampleTime.AddSeconds(1)));
            Assert.Equal("<0.5", oak.Values["Другой показатель"]);
            var legacy = Assert.Single(await results.ListLabSamplesAsync("lab-from-older-version", null, null));
            Assert.Null(legacy.SampleTime);
            Assert.Equal("нет", legacy.Values["Пометка"]);

            await results.SaveResultsAsync(file.Id, [], [Measurement("biochemistry", "Креатинин", "80", sampleTime, 80m)]);

            Assert.Empty(await results.ListAnamnesisAsync([file.Id]));
            Assert.Empty(await results.ListLabSamplesAsync("oak", sampleTime, sampleTime.AddSeconds(1)));
            Assert.Empty(await results.ListLabSamplesAsync("lab-from-older-version", null, null));
            Assert.Equal("80", Assert.Single(await results.ListLabSamplesAsync("biochemistry", sampleTime, sampleTime.AddSeconds(1)))
                .Values["Креатинин"]);
            return true;
        }
        finally
        {
            db.Cards.Remove(card);
            await db.SaveChangesAsync();
        }
    });

    [Fact(DisplayName = "IT-01. Список доступных выборок")]
    public async Task SelectionMenuListsAnamnesisAndLabPanels()
    {
        using var client = await SignInAsync();
        var html = await client.GetStringAsync("/selections");
        var menu = Assert.Single(Browser.HtmlMatches(html, """<select\b[^>]*id="Kind"[^>]*>(.*?)</select>"""));
        Assert.Equal(["anamnesis", "anamnesis-encounters", "lab:biochemistry", "lab:oak"],
            Browser.HtmlMatches(menu, "<option\\b[^>]*value=\"([^\"]+)\""));
    }

    [Theory(DisplayName = "IT-02. Заголовки и строки HTML-таблицы")]
    [InlineData("anamnesis")]
    [InlineData("lab:oak")]
    [InlineData("lab:biochemistry")]
    public async Task SelectionPageShowsExpectedTable(string kind)
    {
        using var client = await SignInAsync();
        var html = await client.GetStringAsync($"/selections?Kind={kind}");
        Assert.Equal(ExpectedHeaders(kind), Browser.HtmlMatches(html, "<th(?:\\s[^>]*)?>(.*?)</th>"));
        var body = Assert.Single(Browser.HtmlMatches(html, "<tbody>(.*?)</tbody>"));
        var rows = Browser.HtmlMatches(body, "<tr>(.*?)</tr>");
        Assert.Equal(4, rows.Length);
        Assert.Equal(ExpectedRow(kind, 4), Browser.HtmlMatches(rows[0], "<td>(.*?)</td>"));
    }

    [Theory(DisplayName = "IT-03. Заголовки и строки CSV")]
    [InlineData("anamnesis")]
    [InlineData("lab:oak")]
    [InlineData("lab:biochemistry")]
    public async Task ExportReturnsExpectedCsv(string kind)
    {
        using var client = await SignInAsync();
        var rows = await ExportCsvAsync(client, $"Kind={kind}");
        Assert.Equal(5, rows.Count);
        Assert.Equal(ExpectedHeaders(kind), rows[0]);
        for (var i = 1; i <= 4; i++)
        {
            Assert.Equal(ExpectedRow(kind, 5 - i), rows[i]);
        }
    }

    [Fact]
    public async Task AnamnesisPreviewLimitsRowsAndExportIncludesAllMatchingCards()
    {
        var date = new DateOnly(2024, 9, 1);
        const string prefix = "PREVIEW-LIMIT-";
        await app.WithDatabaseAsync(async db =>
        {
            for (var index = 1; index <= 102; index++)
            {
                var name = $"{prefix}{index:D3}";
                db.Cards.Add(new Card
                {
                    Source = CdaSource.Mis,
                    MisCardId = name,
                    PatientRef = name,
                    AdmissionDate = date,
                    Files = [new CdaFile
                    {
                        OriginalName = name + ".xml", StoragePath = name + ".xml",
                        Sha256 = index.ToString("x64"), Status = ProcessingStatus.Done, IsCurrent = true,
                    }],
                });
            }
            return await db.SaveChangesAsync();
        });

        try
        {
            using var client = await SignInAsync();
            const string filter = "Kind=anamnesis&From=2024-09-01&To=2024-09-01";
            var html = WebUtility.HtmlDecode(await client.GetStringAsync($"/selections?{filter}"));
            var body = Assert.Single(Browser.HtmlMatches(html, "<tbody>(.*?)</tbody>"));
            var displayRows = Browser.HtmlMatches(body, "<tr>(.*?)</tr>");
            Assert.Equal(100, displayRows.Length);
            Assert.Contains("в файле все 102", html);

            var csvRows = await ExportCsvAsync(client, filter);
            Assert.Equal(103, csvRows.Count);
            Assert.Equal(csvRows[1], Browser.HtmlMatches(displayRows[0], "<td>(.*?)</td>"));
            Assert.Equal(csvRows[100], Browser.HtmlMatches(displayRows[^1], "<td>(.*?)</td>"));
            Assert.Equal(prefix + "102", csvRows[^1][0]);
        }
        finally
        {
            await app.WithDatabaseAsync(db =>
                db.Cards.Where(card => card.MisCardId!.StartsWith(prefix)).ExecuteDeleteAsync());
        }
    }

    [Theory(DisplayName = "IT-04. Пустая выборка за будущий период")]
    [InlineData("anamnesis")]
    [InlineData("lab:oak")]
    public async Task FuturePeriodHasNoRows(string kind)
    {
        using var client = await SignInAsync();
        var html = WebUtility.HtmlDecode(await client.GetStringAsync(
            $"/selections?Kind={kind}&From=2100-01-01&To=2100-01-02"));
        Assert.Contains("0 строк", html);
        Assert.Contains("За выбранный период ничего нет.", html);
        Assert.Empty(Browser.HtmlMatches(html, "<tbody>(.*?)</tbody>"));
    }

    [Theory(DisplayName = "IT-05. CSV с обеими границами периода")]
    [InlineData("anamnesis")]
    [InlineData("lab:oak")]
    [InlineData("lab:biochemistry")]
    public async Task ExportIncludesOnlyDatesInRange(string kind)
    {
        using var client = await SignInAsync();
        var rows = await ExportCsvAsync(client, $"Kind={kind}&From=2023-03-02&To=2023-03-03");
        Assert.Equal(3, rows.Count);
        Assert.Equal(ExpectedHeaders(kind), rows[0]);
        Assert.Equal(ExpectedRow(kind, 3), rows[1]);
        Assert.Equal(ExpectedRow(kind, 2), rows[2]);
    }

    [Theory(DisplayName = "IT-06. Неверный пароль")]
    [InlineData(AdminEmail)]
    [InlineData(ResearcherEmail)]
    public Task WrongPasswordDoesNotAuthenticate(string email) => AssertRejectedLoginAsync(email, "wrong-password");

    [Theory(DisplayName = "IT-07. Корректный вход под каждой ролью")]
    [InlineData(AdminEmail, "/admin")]
    [InlineData(ResearcherEmail, "/selections")]
    public async Task CorrectPasswordAuthenticatesAndRoutesByRole(string email, string home)
    {
        using var client = await SignInAsync(email);
        using var response = await client.GetAsync("/");
        Assert.Equal(HttpStatusCode.Redirect, response.StatusCode);
        Assert.Equal(home, Browser.RedirectPath(response));
        using var page = await client.GetAsync(home);
        Assert.Equal(HttpStatusCode.OK, page.StatusCode);
    }

    [Fact(DisplayName = "IT-08. Несуществующая учётная запись")]
    public Task UnknownAccountDoesNotAuthenticate() => AssertRejectedLoginAsync("missing@integration.test", Password);

    [Theory(DisplayName = "IT-09. Исследователь не может открыть админку")]
    [InlineData("/admin")]
    [InlineData("/admin/features")]
    public async Task ResearcherCannotOpenAdminPage(string route)
    {
        using var client = await SignInAsync();
        using var response = await client.GetAsync(route);
        Assert.Equal(HttpStatusCode.Redirect, response.StatusCode);
        Assert.Equal("/account/access-denied", Browser.RedirectPath(response));
    }

    [Theory(DisplayName = "IT-10. Администратор может открыть админку")]
    [InlineData("/admin", "Очередь")]
    [InlineData("/admin/features", "Словарь признаков")]
    public async Task AdminCanOpenAdminPage(string route, string label)
    {
        using var client = await SignInAsync(AdminEmail);
        var html = WebUtility.HtmlDecode(await client.GetStringAsync(route));
        Assert.Contains(label, html);
    }

    [Theory(DisplayName = "IT-11. Без входа закрытые страницы ведут на форму входа")]
    [InlineData("/admin")]
    [InlineData("/admin/features")]
    [InlineData("/selections")]
    [InlineData("/uploads")]
    public async Task AnonymousUserIsRedirectedToLogin(string route)
    {
        using var client = app.CreateClient();
        using var response = await client.GetAsync(route);
        Assert.Equal(HttpStatusCode.Redirect, response.StatusCode);
        Assert.Equal("/account/login", Browser.RedirectPath(response));
    }

    [Theory(DisplayName = "IT-12. Пустой файл отклоняется")]
    [InlineData(AdminEmail)]
    [InlineData(ResearcherEmail)]
    public Task EmptyFileDoesNotEnterQueue(string email) =>
        AssertRejectedUploadAsync(email, "empty.xml", [], "Выберите файл CDA");

    [Theory(DisplayName = "IT-13. Валидный CDA сохраняется и попадает в очередь")]
    [InlineData(AdminEmail)]
    [InlineData(ResearcherEmail)]
    public async Task ValidCdaEntersQueue(string email)
    {
        using var client = await SignInAsync(email);
        var name = $"synthetic-{Guid.NewGuid():N}.xml";
        var content = SyntheticCda(name);
        var before = await CountUploadsAsync();
        using var response = await Browser.UploadAsync(client, name, content);
        Assert.Equal(HttpStatusCode.Redirect, response.StatusCode);
        Assert.Equal("/documents", Browser.RedirectPath(response));
        var upload = await app.WithDatabaseAsync(db => db.CdaFiles
            .Where(file => file.OriginalName == name)
            .Select(file => new { file.Id, file.StoragePath, file.Status, OwnerEmail = file.Card!.UploadedBy!.Email })
            .SingleAsync());
        Assert.Equal(email, upload.OwnerEmail);
        Assert.Equal(ProcessingStatus.Queued, upload.Status);
        var job = await app.WithDatabaseAsync(db => db.IngestJobs.SingleAsync(job => job.CdaFileId == upload.Id));
        Assert.Equal(JobState.Ready, job.State);
        Assert.Equal(CdaSource.Upload, job.Source);
        Assert.StartsWith("s3://cda/", upload.StoragePath);
        Assert.Equal(content, await app.ReadOriginalAsync(upload.StoragePath));
        Assert.Equal((before.Files + 1, before.Jobs + 1), await CountUploadsAsync());
    }

    [Theory(DisplayName = "IT-14. Файл другого формата отклоняется")]
    [InlineData(AdminEmail)]
    [InlineData(ResearcherEmail)]
    public Task NonCdaFileDoesNotEnterQueue(string email) =>
        AssertRejectedUploadAsync(email, "document.json", """{"synthetic":true}"""u8.ToArray(), "Некорректный XML");

    [Theory(DisplayName = "IT-15. Расширение XML не заменяет проверку формата CDA")]
    [InlineData(AdminEmail)]
    [InlineData(ResearcherEmail)]
    public Task XmlWithWrongDocumentTypeDoesNotEnterQueue(string email) =>
        AssertRejectedUploadAsync(email, "wrong.xml", """<Bundle xmlns="http://hl7.org/fhir"/>"""u8.ToArray(), "Это не CDA");

    [Theory]
    [InlineData(ResearcherEmail, ProcessingStatus.Queued)]
    [InlineData(AdminEmail, ProcessingStatus.Done)]
    public async Task OwnerCanDeleteUploadAndSubmitItAgain(string email, ProcessingStatus status)
    {
        using var client = await SignInAsync(email);
        var name = $"delete-{status}.xml";
        var content = SyntheticCda(name);
        var file = await UploadAsync(client, name, content);
        if (status == ProcessingStatus.Done)
        {
            await app.WithDatabaseAsync(async db =>
            {
                var job = await db.IngestJobs.Include(x => x.CdaFile).SingleAsync(x => x.CdaFileId == file.Id);
                job.State = JobState.Done;
                job.CdaFile!.Status = ProcessingStatus.Done;
                job.CdaFile.IsCurrent = true;
                db.AnamnesisValues.Add(new AnamnesisValue
                {
                    CardId = file.CardId, CdaFileId = file.Id, FeatureCode = "ИМТ", Value = "25", Method = "test",
                });
                return await db.SaveChangesAsync();
            });
        }

        var page = $"{MyUploads}&search={name}&status={status}";
        var html = await client.GetStringAsync(page);
        var form = Assert.Single(Browser.HtmlMatches(html,
            $@"(<form\b[^>]*action=""/documents/{file.Id}/delete\b[^>]*>.*?</form>)"));
        Assert.Contains("Удалить загрузку", Browser.HtmlMatches(form, @"<button\b[^>]*>(.*?)</button>"));
        Assert.Contains("method=\"post\"", form);
        Assert.Contains("name=\"__RequestVerificationToken\"", form);
        var action = Assert.Single(Browser.HtmlMatches(form, "action=\"([^\"]+)\""));
        using var noToken = await client.PostAsync(action, null);
        Assert.Equal(HttpStatusCode.BadRequest, noToken.StatusCode);

        using var response = await Browser.PostFormAsync(client, page, action, []);
        Assert.Equal(HttpStatusCode.Redirect, response.StatusCode);
        Assert.Equal("/documents", Browser.RedirectPath(response));
        var location = response.Headers.Location!.OriginalString;
        Assert.Contains("tab=mine", location);
        Assert.Contains($"search={name}", location);
        Assert.Contains($"status={status}", location);
        var after = await client.GetStringAsync(location);
        Assert.Contains("alert-success", after);
        Assert.DoesNotContain($"/documents/{file.Id}/delete", after);
        Assert.False(await app.WithDatabaseAsync(db => db.Cards.AnyAsync(x => x.Id == file.CardId)));
        Assert.False(await app.WithDatabaseAsync(db => db.CdaFiles.AnyAsync(x => x.Id == file.Id)));
        Assert.False(await app.WithDatabaseAsync(db => db.IngestJobs.AnyAsync(x => x.CdaFileId == file.Id)));
        Assert.False(await app.WithDatabaseAsync(db => db.AnamnesisValues.AnyAsync(x => x.CdaFileId == file.Id)));
        var missing = await Assert.ThrowsAsync<CdaStorageException>(() => app.ReadOriginalAsync(file.StoragePath));
        Assert.Equal(HttpStatusCode.NotFound, Assert.IsAssignableFrom<AmazonS3Exception>(missing.InnerException).StatusCode);

        var replacement = await UploadAsync(client, name, content);
        Assert.NotEqual(file.Id, replacement.Id);
        Assert.Equal(ProcessingStatus.Queued, replacement.Status);
        Assert.True(await app.WithDatabaseAsync(db =>
            db.IngestJobs.AnyAsync(x => x.CdaFileId == replacement.Id && x.State == JobState.Ready)));
    }

    [Fact]
    public async Task DeletingOneUploadPreservesAnotherOwnersCopyAndSharedOriginal()
    {
        using var researcher = await SignInAsync();
        using var admin = await SignInAsync(AdminEmail);
        var content = SyntheticCda("shared");
        var first = await UploadAsync(researcher, "shared-first.xml", content);
        var second = await UploadAsync(admin, "shared-second.xml", content);
        Assert.Equal(first.StoragePath, second.StoragePath);

        var all = WebUtility.HtmlDecode(await admin.GetStringAsync("/documents?tab=all&search=shared-"));
        Assert.Contains(first.OriginalName, all);
        Assert.Contains(second.OriginalName, all);
        Assert.DoesNotContain("Удалить загрузку", all);
        using var forbidden = await Browser.PostFormAsync(admin, MyUploads, $"/documents/{first.Id}/delete", []);
        Assert.Equal(HttpStatusCode.NotFound, forbidden.StatusCode);

        using var deleted = await Browser.PostFormAsync(researcher, MyUploads, $"/documents/{first.Id}/delete", []);
        Assert.Equal(HttpStatusCode.Redirect, deleted.StatusCode);
        Assert.False(await app.WithDatabaseAsync(db => db.CdaFiles.AnyAsync(x => x.Id == first.Id)));
        Assert.True(await app.WithDatabaseAsync(db => db.IngestJobs.AnyAsync(x => x.CdaFileId == second.Id)));
        Assert.Contains(second.OriginalName, await admin.GetStringAsync(MyUploads));
        Assert.Equal(content, await app.ReadOriginalAsync(second.StoragePath));
    }

    [Fact]
    public async Task AdminCannotDeleteMisDocumentThroughUploads()
    {
        using var admin = await SignInAsync(AdminEmail);
        var fileId = await app.WithDatabaseAsync(db => db.CdaFiles.Where(x => x.Card!.Source == CdaSource.Mis)
            .Select(x => x.Id).FirstAsync());
        using var response = await Browser.PostFormAsync(admin, MyUploads, $"/documents/{fileId}/delete", []);
        Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
        Assert.True(await app.WithDatabaseAsync(db => db.CdaFiles.AnyAsync(x => x.Id == fileId)));
    }

    [Fact]
    public async Task OwnerCannotDeleteUploadOnceWorkerHasClaimedJob()
    {
        using var client = await SignInAsync();
        var file = await UploadAsync(client, "running.xml", SyntheticCda("running"));
        // Воркер уже забрал задание, но ещё не сменил статус самого файла с Queued на Processing.
        await app.WithDatabaseAsync(db => db.IngestJobs.Where(x => x.CdaFileId == file.Id)
            .ExecuteUpdateAsync(update => update.SetProperty(x => x.State, JobState.Running)));

        using var response = await Browser.PostFormAsync(client, MyUploads, $"/documents/{file.Id}/delete", []);
        Assert.Equal(HttpStatusCode.Redirect, response.StatusCode);
        Assert.Equal("/documents", Browser.RedirectPath(response));
        Assert.Contains("tab=mine", response.Headers.Location!.OriginalString);
        var page = await client.GetStringAsync(response.Headers.Location);
        Assert.Contains("alert-danger", page);
        Assert.Contains(file.OriginalName, page);
        Assert.True(await app.WithDatabaseAsync(db =>
            db.IngestJobs.AnyAsync(x => x.CdaFileId == file.Id && x.State == JobState.Running)));
    }

    private static byte[] SyntheticCda(string title) =>
        Encoding.UTF8.GetBytes($"""<ClinicalDocument xmlns="urn:hl7-org:v3"><title>{title}</title></ClinicalDocument>""");

    private async Task<CdaFile> UploadAsync(HttpClient client, string name, byte[] content)
    {
        using var response = await Browser.UploadAsync(client, name, content);
        Assert.Equal(HttpStatusCode.Redirect, response.StatusCode);
        return await app.WithDatabaseAsync(db => db.CdaFiles.SingleAsync(x => x.OriginalName == name));
    }

    private async Task<HttpClient> SignInAsync(string email = ResearcherEmail)
    {
        var client = app.CreateClient();
        using var response = await Browser.LoginAsync(client, email, Password);
        Assert.Equal(HttpStatusCode.Redirect, response.StatusCode);
        Assert.Equal("/", Browser.RedirectPath(response));
        return client;
    }

    private async Task AssertRejectedLoginAsync(string email, string password)
    {
        using var client = app.CreateClient();
        using var login = await Browser.LoginAsync(client, email, password);
        Assert.Equal(HttpStatusCode.OK, login.StatusCode);
        Assert.Contains("Неверный email или пароль", WebUtility.HtmlDecode(await login.Content.ReadAsStringAsync()));
        using var page = await client.GetAsync("/selections");
        Assert.Equal(HttpStatusCode.Redirect, page.StatusCode);
        Assert.Equal("/account/login", Browser.RedirectPath(page));
    }

    private async Task AssertRejectedUploadAsync(string email, string name, byte[] content, string message)
    {
        using var client = await SignInAsync(email);
        var before = await CountUploadsAsync();
        using var response = await Browser.UploadAsync(client, name, content);
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Contains(message, WebUtility.HtmlDecode(await response.Content.ReadAsStringAsync()));
        Assert.Equal(before, await CountUploadsAsync());
    }

    private Task<(int Files, int Jobs)> CountUploadsAsync() => app.WithDatabaseAsync(async db =>
        (await db.CdaFiles.CountAsync(file => file.Card!.Source == CdaSource.Upload), await db.IngestJobs.CountAsync()));

    private static async Task<List<string[]>> ExportCsvAsync(HttpClient client, string query)
    {
        using var response = await client.GetAsync("/selections/export?format=csv&" + query);
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal("text/csv", response.Content.Headers.ContentType?.MediaType);
        return Browser.ReadCsv(await response.Content.ReadAsByteArrayAsync());
    }

    private static string[] ExpectedHeaders(string kind) => kind switch
    {
        "anamnesis" => ["Пациент", "Карта", "Поступление", "Выписка", "ИМТ"],
        "lab:oak" => ["Пациент", "Карта", "Взятие", "Гемоглобин"],
        "lab:biochemistry" => ["Пациент", "Карта", "Взятие", "Креатинин"],
        _ => throw new ArgumentOutOfRangeException(nameof(kind)),
    };

    private static string[] ExpectedRow(string kind, int day) => kind switch
    {
        "anamnesis" => [$"TEST-PATIENT-{day}", $"TEST-CARD-{day}", $"0{day}.03.2023", $"0{day + 1}.03.2023", (20 + day).ToString()],
        "lab:oak" => [$"TEST-PATIENT-{day}", $"TEST-CARD-{day}", $"0{day}.03.2023 23:00", (140 + day).ToString()],
        "lab:biochemistry" => [$"TEST-PATIENT-{day}", $"TEST-CARD-{day}", $"0{day}.03.2023 23:00", (80 + day).ToString()],
        _ => throw new ArgumentOutOfRangeException(nameof(kind)),
    };
}
