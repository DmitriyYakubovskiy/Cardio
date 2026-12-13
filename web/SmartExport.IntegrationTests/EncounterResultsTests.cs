using System.Net;
using Microsoft.EntityFrameworkCore;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Results;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Results;

namespace SmartExport.IntegrationTests;

public sealed class EncounterResultsTests : IClassFixture<IntegrationApp>
{
    private readonly IntegrationApp app;

    public EncounterResultsTests(IntegrationApp app)
    {
        this.app = app;
    }

    [Fact]
    public Task ResultsOfTwoEncountersOnTheSameDateRemainSeparate() => app.WithDatabaseAsync(async db =>
    {
        var date = new DateOnly(2026, 12, 5);
        var sampleTime = date.ToDateTime(new TimeOnly(8, 20));
        var card = new Card
        {
            Source = CdaSource.Mis,
            MisCardId = "TEST-ENCOUNTER-RESULTS",
            Files = [new CdaFile { OriginalName = "encounters.xml", Status = ProcessingStatus.Done }],
        };
        db.Cards.Add(card);
        await db.SaveChangesAsync();
        var file = card.Files.Single();
        var first = new CdaEncounter { CdaFileId = file.Id, SectionKey = "1", Title = "Осмотр кардиолога", Date = date };
        var second = new CdaEncounter { CdaFileId = file.Id, SectionKey = "2", Title = "Осмотр кардиолога", Date = date };
        var third = new CdaEncounter { CdaFileId = file.Id, SectionKey = "4", Title = "Консультация терапевта", Date = date };
        var results = new ResultRepository(db);

        AnamnesisValue Bmi(CdaEncounter encounter, string value) =>
            new() { Encounter = encounter, CardId = card.Id, FeatureCode = "ИМТ", Value = value, Method = "kv" };

        LabMeasurement Hemoglobin(CdaEncounter encounter, string value) => new()
        {
            Encounter = encounter, CardId = card.Id, Panel = "oak", Name = "Гемоглобин", Value = value,
            SampleTime = sampleTime, SourceSection = encounter.SectionKey + ".1",
        };

        try
        {
            await results.SaveResultsAsync(file.Id, [Bmi(first, "26.1"), Bmi(second, "25.8")],
            [
                Hemoglobin(first, "138"),
                Hemoglobin(second, "143"),
                new LabMeasurement
                {
                    CdaFileId = file.Id, CardId = card.Id, Panel = "other", Name = "Характер мокроты",
                    Value = "слизистая", SampleTime = sampleTime, SourceSection = "3",
                },
            ], encounters: [first, second, third]);

            var stored = Assert.IsType<CdaFileResults>(await results.GetCompletedFileResultsAsync(file.Id));
            Assert.Equal(3, stored.Encounters.Count);
            Assert.Equal("26.1", Assert.Single(stored.Anamnesis, row => row.EncounterId == first.Id).Value);
            Assert.Equal("25.8", Assert.Single(stored.Anamnesis, row => row.EncounterId == second.Id).Value);
            Assert.All(stored.Anamnesis, row => Assert.Null(row.CdaFileId));
            Assert.Empty(await results.ListAnamnesisAsync([file.Id]));
            var (historyRows, historyCount) = await results.ListEncounterAnamnesisAsync(date, date, 1);
            Assert.Equal(2, historyCount);
            Assert.Equal("26.1", Assert.Single(historyRows).Values["ИМТ"]);

            var oak = (await results.ListLabSamplesAsync("oak", sampleTime, sampleTime.AddSeconds(1)))
                .Where(row => row.CdaFileId == file.Id);
            Assert.Equal(["138", "143"], oak.Select(row => row.Values["Гемоглобин"]).Order());
            Assert.All(stored.Labs.Where(row => row.Panel == "oak"), row => Assert.Null(row.CdaFileId));
            var standalone = Assert.Single(stored.Labs, row => row.Panel == "other");
            Assert.Null(standalone.EncounterId);
            Assert.Equal(file.Id, standalone.CdaFileId);
            Assert.Equal("3", standalone.SourceSection);

            using var admin = app.CreateClient();
            using var login = await Browser.LoginAsync(admin, IntegrationApp.AdminEmail, IntegrationApp.Password);
            var selectionMenu = await admin.GetStringAsync("/selections");
            Assert.Contains("value=\"lab:other\"", selectionMenu);
            var resultsPath = $"/documents/{file.Id}";
            var page = WebUtility.HtmlDecode(await admin.GetStringAsync(resultsPath));
            Assert.Contains("слизистая", page);
            Assert.Contains(resultsPath + "/encounters/1", page);
            Assert.Contains(resultsPath + "/encounters/2", page);
            Assert.DoesNotContain("Гемоглобин", page);

            var firstPage = WebUtility.HtmlDecode(await admin.GetStringAsync(resultsPath + "/encounters/1"));
            Assert.Contains("Гемоглобин", firstPage);
            Assert.Contains(">138<", firstPage);
            Assert.Contains(">26.1<", firstPage);
            Assert.DoesNotContain(">143<", firstPage);
            Assert.DoesNotContain("слизистая", firstPage);

            var secondPage = WebUtility.HtmlDecode(await admin.GetStringAsync(resultsPath + "/encounters/2"));
            Assert.Contains(">143<", secondPage);
            Assert.DoesNotContain(">138<", secondPage);
            using var unknownEncounter = await admin.GetAsync(resultsPath + "/encounters/9");
            Assert.Equal(HttpStatusCode.NotFound, unknownEncounter.StatusCode);

            await results.SaveResultsAsync(file.Id, [], []);
            var cleared = Assert.IsType<CdaFileResults>(await results.GetCompletedFileResultsAsync(file.Id));
            Assert.Empty(cleared.Encounters);
            Assert.Empty(cleared.Labs);
            Assert.Empty(cleared.Anamnesis);
            selectionMenu = await admin.GetStringAsync("/selections");
            Assert.DoesNotContain("value=\"lab:other\"", selectionMenu);
            var pageWithoutLabs = await admin.GetStringAsync(resultsPath);
            Assert.Single(Browser.HtmlMatches(WebUtility.HtmlDecode(pageWithoutLabs),
                "(При обработке документа данные для просмотра не найдены\\.)"));
        }
        finally
        {
            await db.Cards.Where(x => x.Id == card.Id).ExecuteDeleteAsync();
        }
        return true;
    });
}
