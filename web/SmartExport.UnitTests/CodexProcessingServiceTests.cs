using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Ingest;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Ingest;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Services.Ingest;
using SmartExport.Services.Processing;
using SmartExport.Settings;

namespace SmartExport.UnitTests;

public sealed class CodexProcessingServiceTests
{
    [Fact]
    public async Task PROC_05_FailedReprocessingKeepsCurrentVersionAvailable()
    {
        const string workerId = "codex-worker";
        const string error = "Сбой повторного разбора тестового файла";
        const int maxAttempts = 3;
        var processedAt = new DateTime(2024, 3, 1, 8, 0, 0, DateTimeKind.Utc);
        var card = new Card { Id = 105, PatientRef = "CODEX-PATIENT" };
        var file = new CdaFile
        {
            Id = 111, CardId = card.Id, Card = card, StoragePath = "test/version.xml",
            Status = ProcessingStatus.Done, IsCurrent = true, ProcessedAt = processedAt,
        };
        card.Files.Add(file);
        var job = new IngestJob
        {
            Id = 142, CdaFileId = file.Id, CdaFile = file, State = JobState.Running,
            Attempts = maxAttempts, LockedBy = workerId,
        };
        byte[] content = [1, 2, 3];
        var jobs = new Mock<IIngestJobRepository>(MockBehavior.Strict);
        var results = new Mock<IResultRepository>(MockBehavior.Strict);
        var storage = new Mock<ICdaFileStorage>(MockBehavior.Strict);
        var runner = new Mock<IExtractionRunner>(MockBehavior.Strict);
        jobs.Setup(repo => repo.TakeNextAsync(workerId, It.IsAny<DateTime>(), CancellationToken.None))
            .ReturnsAsync(job.Id);
        jobs.Setup(repo => repo.GetWithFileAsync(job.Id, CancellationToken.None)).ReturnsAsync(job);
        jobs.Setup(repo => repo.SaveChangesAsync(CancellationToken.None)).Returns(Task.CompletedTask);
        storage.Setup(store => store.ReadAsync(file.StoragePath, CancellationToken.None)).ReturnsAsync(content);
        runner.Setup(process => process.RunAsync(content, CancellationToken.None))
            .Callback(() =>
            {
                Assert.Equal(ProcessingStatus.Done, file.Status);
                Assert.True(file.IsCurrent);
            })
            .ThrowsAsync(new ExtractionException(error));
        var service = new ProcessingService(jobs.Object, results.Object, storage.Object, runner.Object,
            Options.Create(new ProcessingSettings { MaxAttempts = maxAttempts }),
            NullLogger<ProcessingService>.Instance);

        Assert.True(await service.ProcessNextAsync(workerId));

        Assert.Equal(JobState.Dead, job.State);
        Assert.Equal(error, job.LastError);
        Assert.Null(job.LockedBy);
        Assert.Equal(ProcessingStatus.Done, file.Status);
        Assert.True(file.IsCurrent);
        Assert.Equal(processedAt, file.ProcessedAt);
        Assert.Null(file.Error);
        Assert.Equal("CODEX-PATIENT", card.PatientRef);
        runner.Verify(process => process.RunAsync(content, CancellationToken.None), Times.Once);
        jobs.Verify(repo => repo.SaveChangesAsync(CancellationToken.None), Times.Once);
        results.VerifyNoOtherCalls();
    }
}
