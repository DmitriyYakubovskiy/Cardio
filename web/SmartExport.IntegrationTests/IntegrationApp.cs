using DotNet.Testcontainers.Builders;
using DotNet.Testcontainers.Containers;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using SmartExport.Common;
using SmartExport.Controllers;
using SmartExport.DataAccess.Contexts;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Dictionary;
using SmartExport.DataAccess.Entities.Results;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Services.Ingest;
using SmartExport.Settings;
using Testcontainers.PostgreSql;

namespace SmartExport.IntegrationTests;

public sealed class IntegrationApp : IAsyncLifetime
{
    public const string AdminEmail = "admin@integration.test";
    public const string ResearcherEmail = "researcher@integration.test";
    public const string Password = "Integration-A1!";

    private readonly PostgreSqlContainer postgres = new PostgreSqlBuilder("postgres:17").Build();
    private readonly IContainer s3 = new ContainerBuilder("notifuse/selfhost_s3:v1.3")
        .WithEnvironment("S3_BUCKET", "cda")
        .WithEnvironment("S3_ACCESS_KEY", "cardio-test-key")
        .WithEnvironment("S3_SECRET_KEY", "cardio-test-s3-secret")
        .WithPortBinding(9000, true)
        .WithWaitStrategy(Wait.ForUnixContainer().UntilHttpRequestIsSucceeded(r => r.ForPort(9000).ForPath("/health")))
        .Build();
    private readonly DirectoryInfo storage = Directory.CreateTempSubdirectory("cardio-integration-");
    private WebApplicationFactory<SelectionsController>? app;

    public async Task InitializeAsync()
    {
        await Task.WhenAll(postgres.StartAsync(), s3.StartAsync());
        var connectionString = postgres.GetConnectionString();
        app = new WebApplicationFactory<SelectionsController>().WithWebHostBuilder(builder =>
        {
            builder.UseEnvironment("Testing");
            builder.UseSetting("ConnectionStrings:Default", connectionString);
            builder.UseSetting("Database:MigrateOnStartup", "true");
            builder.UseSetting("Processing:Enabled", "false");
            builder.UseSetting("Ingest:ServiceToken", "integration-test-service-token");
            builder.UseSetting("Storage:S3:Endpoint", $"http://{s3.Hostname}:{s3.GetMappedPublicPort(9000)}");
            builder.UseSetting("Storage:S3:AccessKey", "cardio-test-key");
            builder.UseSetting("Storage:S3:SecretKey", "cardio-test-s3-secret");
            builder.UseSetting("Storage:KeysFolder", Path.Combine(storage.FullName, "keys"));
            builder.ConfigureTestServices(services => services.PostConfigure<SeedSettings>(settings =>
            {
                settings.Users =
                [
                    new SeedUser { Email = AdminEmail, Password = Password, Role = Roles.Admin },
                    new SeedUser { Email = ResearcherEmail, Password = Password, Role = Roles.Researcher },
                ];
            }));
        });
        await WithDatabaseAsync(SeedSelectionsAsync);
    }

    public HttpClient CreateClient() => app!.CreateClient(new WebApplicationFactoryClientOptions
    {
        AllowAutoRedirect = false,
        HandleCookies = true,
    });

    public async Task<T> WithDatabaseAsync<T>(Func<AppDbContext, Task<T>> action)
    {
        await using var scope = app!.Services.CreateAsyncScope();
        return await action(scope.ServiceProvider.GetRequiredService<AppDbContext>());
    }

    public Task<byte[]> ReadOriginalAsync(string uri) =>
        app!.Services.GetRequiredService<ICdaFileStorage>().ReadAsync(uri);

    private static async Task<int> SeedSelectionsAsync(AppDbContext db)
    {
        await db.Features.ExecuteDeleteAsync();
        db.Features.AddRange(
            new Feature { Code = "ИМТ", Name = "Индекс массы тела", Group = "anamnesis", SortOrder = 1 },
            new Feature { Code = "Гемоглобин", Name = "Гемоглобин", Group = "lab", SortOrder = 1 },
            new Feature { Code = "Креатинин", Name = "Креатинин", Group = "lab", SortOrder = 2 });

        var results = new ResultRepository(db);
        for (var i = 1; i <= 4; i++)
        {
            var date = new DateOnly(2023, 3, i);
            var card = new Card
            {
                Source = CdaSource.Mis,
                MisCardId = $"TEST-CARD-{i}",
                PatientRef = $"TEST-PATIENT-{i}",
                AdmissionDate = date,
                DischargeDate = date.AddDays(1),
            };
            var file = new CdaFile
            {
                OriginalName = $"selection-{i}.xml",
                StoragePath = $"selection-{i}.xml",
                Sha256 = i.ToString("x64"),
                Status = ProcessingStatus.Done,
                IsCurrent = true,
            };
            card.Files.Add(file);
            db.Cards.Add(card);
            await db.SaveChangesAsync();

            var time = date.ToDateTime(new TimeOnly(23, 0));
            await results.SaveResultsAsync(file.Id,
            [
                new AnamnesisValue
                {
                    CdaFileId = file.Id, CardId = card.Id, FeatureCode = "ИМТ", Value = (20 + i).ToString(), Method = "test",
                },
            ],
            [
                Measurement(card, file, time, "oak", "Гемоглобин", 140 + i),
                Measurement(card, file, time, "biochemistry", "Креатинин", 80 + i),
            ]);
        }
        return await db.SaveChangesAsync();
    }

    private static LabMeasurement Measurement(Card card, CdaFile file, DateTime time, string panel, string name, int number) =>
        new()
        {
            CdaFileId = file.Id, CardId = card.Id, SampleTime = time, Panel = panel,
            Name = name, Code = name, Value = number.ToString(), Number = number,
        };

    public async Task DisposeAsync()
    {
        if (app is not null)
        {
            await app.DisposeAsync();
        }
        await s3.DisposeAsync();
        await postgres.DisposeAsync();
        storage.Delete(recursive: true);
    }
}
