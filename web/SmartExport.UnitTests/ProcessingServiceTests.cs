using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Ingest;
using SmartExport.DataAccess.Entities.Results;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Ingest;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Services.Ingest;
using SmartExport.Services.Processing;
using SmartExport.Settings;

namespace SmartExport.UnitTests;

public sealed class ProcessingServiceTests
{
    private const string WorkerId = "test-worker";
    private readonly Mock<IIngestJobRepository> jobs = new(MockBehavior.Strict);
    private readonly Mock<IResultRepository> results = new(MockBehavior.Strict);
    private readonly Mock<ICdaFileStorage> storage = new(MockBehavior.Strict);
    private readonly Mock<IExtractionRunner> runner = new(MockBehavior.Strict);

    [Fact]
    public async Task PROC_02_ProcessNextAsyncReturnsFalseWhenNoJobIsAvailable()
    {
        jobs.Setup(repo => repo.TakeNextAsync(WorkerId, It.IsAny<DateTime>(), CancellationToken.None))
            .ReturnsAsync((long?)null);

        Assert.False(await CreateService().ProcessNextAsync(WorkerId));

        jobs.Verify(repo => repo.TakeNextAsync(WorkerId, It.IsAny<DateTime>(), CancellationToken.None), Times.Once);
        jobs.VerifyNoOtherCalls();
        storage.VerifyNoOtherCalls();
        runner.VerifyNoOtherCalls();
        results.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task PROC_01_ProcessNextAsyncPassesClaimedJobsCdaToRunnerAndCompletesJob()
    {
        var card = new Card { Id = 5 };
        var file = new CdaFile
        {
            Id = 11, CardId = card.Id, Card = card, StoragePath = "ab/test.xml",
            Status = ProcessingStatus.Queued, IsCurrent = false,
        };
        card.Files.Add(file);
        var job = new IngestJob { Id = 42, CdaFileId = file.Id, CdaFile = file, State = JobState.Running };
        byte[] content = [1, 2, 3];
        var output = new ExtractionOutput
        {
            Patient = "TEST-1",
            Anamnesis = [new AnamnesisItem { Feature = "TEST", Value = "42", Method = "test" }],
            Encounters =
            [
                new EncounterItem
                {
                    Key = "1", Title = "Осмотр кардиолога", Date = "2026-12-05",
                    Anamnesis = [new AnamnesisItem { Feature = "ИМТ", Value = "26.1", Method = "kv" }],
                },
            ],
            Labs = [new LabItem { Panel = "oak", Name = "Гемоглобин", Value = "138", EncounterKey = "1" }],
        };

        jobs.Setup(repo => repo.TakeNextAsync(WorkerId, It.IsAny<DateTime>(), CancellationToken.None))
            .ReturnsAsync(job.Id);
        jobs.Setup(repo => repo.GetWithFileAsync(job.Id, CancellationToken.None)).ReturnsAsync(job);
        jobs.Setup(repo => repo.SaveChangesAsync(CancellationToken.None)).Returns(Task.CompletedTask);
        storage.Setup(store => store.ReadAsync(file.StoragePath, CancellationToken.None)).ReturnsAsync(content);
        runner.Setup(process => process.RunAsync(content, CancellationToken.None))
            .Callback(() => Assert.Equal(ProcessingStatus.Processing, file.Status))
            .ReturnsAsync(output);
        results.Setup(repo => repo.SaveResultsAsync(file.Id, It.IsAny<IEnumerable<AnamnesisValue>>(),
                It.IsAny<IEnumerable<LabMeasurement>>(), CancellationToken.None, It.IsAny<IReadOnlyCollection<CdaEncounter>>()))
            .Callback<int, IEnumerable<AnamnesisValue>, IEnumerable<LabMeasurement>, CancellationToken, IReadOnlyCollection<CdaEncounter>>(
                (_, anamnesis, labs, _, encounters) =>
            {
                var encounter = Assert.Single(encounters);
                Assert.Equal(file.Id, encounter.CdaFileId);
                var value = Assert.Single(anamnesis, item => item.Encounter is null);
                Assert.Equal((file.Id, card.Id, "TEST", "42"),
                    (value.CdaFileId, value.CardId, value.FeatureCode, value.Value));
                var nestedHistory = Assert.Single(anamnesis, item => item.Encounter is not null);
                Assert.Null(nestedHistory.CdaFileId);
                Assert.Same(encounter, nestedHistory.Encounter);
                var lab = Assert.Single(labs);
                Assert.Null(lab.CdaFileId);
                Assert.Same(encounter, lab.Encounter);
                Assert.Equal(JobState.Done, job.State);
                Assert.Equal(ProcessingStatus.Done, file.Status);
            })
            .Returns(Task.CompletedTask);

        Assert.True(await CreateService().ProcessNextAsync(WorkerId));

        jobs.VerifyAll();
        jobs.Verify(repo => repo.SaveChangesAsync(CancellationToken.None), Times.Once);
        runner.Verify(process => process.RunAsync(content, CancellationToken.None), Times.Once);
        results.VerifyAll();
        Assert.Equal(JobState.Done, job.State);
        Assert.Equal(ProcessingStatus.Done, file.Status);
        Assert.True(file.IsCurrent);
        Assert.Equal("TEST-1", card.PatientRef);
    }

    [Fact]
    public async Task PROC_03_ProcessNextAsyncSchedulesRetryAfterExtractionError()
    {
        const int retryDelaySeconds = 30;
        const string error = "Ошибка разбора тестового файла";
        var job = SetUpFailingJob(attempts: 2, exception: new ExtractionException(error));
        var file = Assert.IsType<CdaFile>(job.CdaFile);
        var service = CreateService(new ProcessingSettings { MaxAttempts = 3, RetryDelaySeconds = retryDelaySeconds });

        var before = DateTime.UtcNow;
        var processed = await service.ProcessNextAsync(WorkerId);
        var after = DateTime.UtcNow;

        Assert.True(processed);
        Assert.Equal(JobState.Ready, job.State);
        Assert.Equal(ProcessingStatus.Queued, file.Status);
        Assert.Equal(error, job.LastError);
        Assert.Null(file.Error);
        Assert.Null(job.LockedBy);
        Assert.InRange(job.AvailableAt, before.AddSeconds(60), after.AddSeconds(60));
        jobs.Verify(repo => repo.SaveChangesAsync(CancellationToken.None), Times.Exactly(2));
        results.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task PROC_04_ProcessNextAsyncStopsRetryingAtAttemptLimit()
    {
        const int maxAttempts = 3;
        const string error = "Тестовый файл недоступен";
        var job = SetUpFailingJob(attempts: maxAttempts, exception: new IOException(error));
        var file = Assert.IsType<CdaFile>(job.CdaFile);
        var originalAvailableAt = job.AvailableAt;
        var service = CreateService(new ProcessingSettings { MaxAttempts = maxAttempts });

        Assert.True(await service.ProcessNextAsync(WorkerId));

        Assert.Equal(JobState.Dead, job.State);
        Assert.Equal(ProcessingStatus.Failed, file.Status);
        Assert.Equal(error, job.LastError);
        Assert.Equal(error, file.Error);
        Assert.Null(job.LockedBy);
        Assert.Equal(originalAvailableAt, job.AvailableAt);
        jobs.Verify(repo => repo.SaveChangesAsync(CancellationToken.None), Times.Exactly(2));
        results.VerifyNoOtherCalls();
    }

    private IngestJob SetUpFailingJob(int attempts, Exception exception)
    {
        var card = new Card { Id = 5 };
        var file = new CdaFile
        {
            Id = 11, CardId = card.Id, Card = card, StoragePath = "ab/test.xml",
            Status = ProcessingStatus.Queued,
        };
        card.Files.Add(file);
        var job = new IngestJob
        {
            Id = 42, CdaFileId = file.Id, CdaFile = file, State = JobState.Running,
            Attempts = attempts, LockedBy = WorkerId, AvailableAt = new(2023, 3, 2, 10, 0, 0, DateTimeKind.Utc),
        };
        byte[] content = [1, 2, 3];

        jobs.Setup(repo => repo.TakeNextAsync(WorkerId, It.IsAny<DateTime>(), CancellationToken.None))
            .ReturnsAsync(job.Id);
        jobs.Setup(repo => repo.GetWithFileAsync(job.Id, CancellationToken.None)).ReturnsAsync(job);
        jobs.Setup(repo => repo.SaveChangesAsync(CancellationToken.None)).Returns(Task.CompletedTask);
        storage.Setup(store => store.ReadAsync(file.StoragePath, CancellationToken.None)).ReturnsAsync(content);
        runner.Setup(process => process.RunAsync(content, CancellationToken.None)).ThrowsAsync(exception);

        return job;
    }

    private ProcessingService CreateService(ProcessingSettings? settings = null) => new(
        jobs.Object, results.Object, storage.Object, runner.Object,
        Options.Create(settings ?? new ProcessingSettings()), NullLogger<ProcessingService>.Instance);
}
