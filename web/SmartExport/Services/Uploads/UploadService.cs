using SmartExport.Common;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Cards;
using SmartExport.DataAccess.Repositories.Ingest;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Models.Uploads;

namespace SmartExport.Services.Uploads;

public interface IUploadService
{
    Task<(List<UploadListItem> Documents, int Page, int Pages, int Total)> ListDocumentsAsync(CurrentUser user,
        bool mine, string? search, ProcessingStatus? status, CdaSource? source, int page, CancellationToken ct = default);

    /// <summary>Состояние очереди и последние файлы — только администратору.</summary>
    Task<Result<QueueSummary>> GetQueueSummaryAsync(CurrentUser user, CancellationToken ct = default);

    Task<Result<DocumentDetails>> GetDocumentAsync(CurrentUser user, int fileId, string? encounterKey,
        CancellationToken ct = default);

    /// <summary>
    /// Вернуть в очередь задания с отказом после повторов — только администратору.
    /// cdaFileId — одну версию CDA, null — все отказы. Возвращает число возвращённых заданий.
    /// </summary>
    Task<Result<int>> RetryDeadAsync(CurrentUser user, int? cdaFileId, CancellationToken ct = default);
}

public sealed record DocumentDetails(UploadListItem File, CdaFileResults? Results, CdaEncounter? SelectedEncounter);

public class UploadService : IUploadService
{
    private const int RecentFilesLimit = 50;

    private readonly ICardRepository cards;
    private readonly IIngestJobRepository jobs;
    private readonly IResultRepository results;

    public UploadService(ICardRepository cards, IIngestJobRepository jobs, IResultRepository results)
    {
        this.cards = cards;
        this.jobs = jobs;
        this.results = results;
    }

    public async Task<(List<UploadListItem> Documents, int Page, int Pages, int Total)> ListDocumentsAsync(
        CurrentUser user, bool mine, string? search, ProcessingStatus? status, CdaSource? source, int page,
        CancellationToken ct = default)
    {
        var (files, currentPage, pages, total) = await cards.ListDocumentsAsync(
            mine || !user.IsAdmin ? user.Id : null, search, status, source, page, ct);
        return (files.Select(file => ToItem(file, user.IsAdmin)).ToList(), currentPage, pages, total);
    }

    public async Task<Result<QueueSummary>> GetQueueSummaryAsync(CurrentUser user, CancellationToken ct = default)
    {
        if (!user.IsAdmin)
        {
            return Result.Forbidden();
        }
        var summary = new QueueSummary
        {
            Files = await cards.CountFilesByStatusAsync(ct),
            Jobs = await jobs.CountByStateAsync(ct),
        };
        foreach (var file in await cards.ListRecentFilesAsync(RecentFilesLimit, ct))
        {
            summary.RecentFiles.Add(ToItem(file));
        }
        return Result<QueueSummary>.Ok(summary);
    }

    public async Task<Result<DocumentDetails>> GetDocumentAsync(CurrentUser user, int fileId, string? encounterKey,
        CancellationToken ct = default)
    {
        if (!user.IsAdmin)
        {
            return Result.Forbidden();
        }

        var file = await cards.GetFileWithCardAsync(fileId, ct);
        if (file is null)
        {
            return Result.NotFound("Документ не найден");
        }
        var details = file.Status == ProcessingStatus.Done
            ? await results.GetDocumentResultsAsync(fileId, encounterKey, ct)
            : null;
        if (encounterKey is not null && details is null)
        {
            return Result.NotFound("Приём не найден");
        }
        var encounter = details?.Encounters.FirstOrDefault(x => x.SectionKey == encounterKey);
        return Result<DocumentDetails>.Ok(new DocumentDetails(ToItem(file), details, encounter));
    }

    public async Task<Result<int>> RetryDeadAsync(CurrentUser user, int? cdaFileId, CancellationToken ct = default)
    {
        if (!user.IsAdmin)
        {
            return Result.Forbidden();
        }

        var deadJobs = await jobs.ListDeadAsync(cdaFileId, ct);
        if (deadJobs.Count == 0 && cdaFileId is not null)
        {
            return Result.NotFound("У этой версии CDA нет задания с отказом");
        }

        var now = DateTime.UtcNow;
        foreach (var job in deadJobs)
        {
            // как только что принятое: попытки с нуля; ошибка прошлого прогона остаётся в логах
            job.State = JobState.Ready;
            job.Attempts = 0;
            job.AvailableAt = now;
            job.LockedBy = null;
            job.LockedAt = null;
            job.LastError = null;
            if (job.CdaFile!.Status == ProcessingStatus.Failed)
            {
                job.CdaFile.Status = ProcessingStatus.Queued;
                job.CdaFile.Error = null;
            }
        }
        await jobs.SaveChangesAsync(ct);
        return Result<int>.Ok(deadJobs.Count);
    }

    private static UploadListItem ToItem(CdaFile file, bool includeError = true)
    {
        return new UploadListItem
        {
            FileId = file.Id,
            OriginalName = file.OriginalName,
            PatientRef = file.Card?.PatientRef,
            AdmissionDate = file.Card?.AdmissionDate,
            Status = file.Status,
            UploadedAt = file.CreatedAt,
            ProcessedAt = file.ProcessedAt,
            Source = file.Card?.Source ?? CdaSource.Upload,
            MisCardId = file.Card?.MisCardId,
            Error = includeError ? file.Error : null,
        };
    }
}
