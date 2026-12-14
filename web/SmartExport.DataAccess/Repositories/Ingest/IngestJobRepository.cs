using Microsoft.EntityFrameworkCore;
using SmartExport.DataAccess.Contexts;
using SmartExport.DataAccess.Entities.Ingest;
using SmartExport.DataAccess.Enums;

namespace SmartExport.DataAccess.Repositories.Ingest;

public interface IIngestJobRepository : IRepository<IngestJob, long>
{
    /// <summary>
    /// Забрать следующее готовое задание: помечает его Running под этим воркером одним UPDATE.
    /// Несколько воркеров не возьмут одно и то же задание (FOR UPDATE SKIP LOCKED). Нет заданий — null.
    /// </summary>
    Task<long?> TakeNextAsync(string workerId, DateTime nowUtc, CancellationToken ct = default);

    /// <summary>Задание с версией CDA, её картой и всеми версиями карты (нужны, чтобы решить, какая текущая).</summary>
    Task<IngestJob?> GetWithFileAsync(long id, CancellationToken ct = default);

    /// <summary>Задания в состоянии «Отказ после повторов» вместе с версией CDA; cdaFileId — только для этой версии.</summary>
    Task<List<IngestJob>> ListDeadAsync(int? cdaFileId, CancellationToken ct = default);

    /// <summary>Есть ли ещё не взятое задание для этого файла (не ставим второе такое же).</summary>
    Task<bool> HasPendingForFileAsync(int cdaFileId, CancellationToken ct = default);

    /// <summary>Заблокировать задания до конца транзакции удаления и проверить, взял ли их обработчик.</summary>
    Task<bool> LockAndCheckRunningAsync(int cdaFileId, CancellationToken ct);

    Task<Dictionary<JobState, int>> CountByStateAsync(CancellationToken ct = default);

    /// <summary>Вернуть в Ready задания, взятые раньше lockedBeforeUtc и не завершённые. Возвращает их число.</summary>
    Task<int> ReleaseStaleAsync(DateTime lockedBeforeUtc, CancellationToken ct = default);
}

public class IngestJobRepository : Repository<IngestJob, long>, IIngestJobRepository
{
    public IngestJobRepository(AppDbContext db) : base(db)
    {
    }

    public async Task<long?> TakeNextAsync(string workerId, DateTime nowUtc, CancellationToken ct = default)
    {
        // Имена таблиц и колонок — snake_case (UseSnakeCaseNamingConvention).
        // Значения подставляются параметрами (FormattableString), не склейкой строк.
        var ready = (int)JobState.Ready;
        var running = (int)JobState.Running;
        var taken = await Db.Database.SqlQuery<long>($"""
            UPDATE ingest_jobs
               SET state = {running}, locked_by = {workerId}, locked_at = {nowUtc},
                   attempts = attempts + 1, updated_at = {nowUtc}
             WHERE id = (SELECT id FROM ingest_jobs
                          WHERE state = {ready} AND available_at <= {nowUtc}
                          ORDER BY priority DESC, id
                          FOR UPDATE SKIP LOCKED
                          LIMIT 1)
            RETURNING id AS "Value"
            """).ToListAsync(ct);

        if (taken.Count == 0)
        {
            return null;
        }
        return taken[0];
    }

    public Task<IngestJob?> GetWithFileAsync(long id, CancellationToken ct = default)
    {
        return Set.Include(x => x.CdaFile)
            .ThenInclude(x => x!.Card)
            .ThenInclude(x => x!.Files)
            .FirstOrDefaultAsync(x => x.Id == id, ct);
    }

    public Task<List<IngestJob>> ListDeadAsync(int? cdaFileId, CancellationToken ct = default)
    {
        var query = Set.Include(x => x.CdaFile).Where(x => x.State == JobState.Dead);
        if (cdaFileId is { } fileId)
        {
            query = query.Where(x => x.CdaFileId == fileId);
        }
        return query.OrderBy(x => x.Id).ToListAsync(ct);
    }

    public Task<bool> HasPendingForFileAsync(int cdaFileId, CancellationToken ct = default)
    {
        return Set.AnyAsync(x => x.CdaFileId == cdaFileId && (x.State == JobState.Ready || x.State == JobState.Running), ct);
    }

    public async Task<bool> LockAndCheckRunningAsync(int cdaFileId, CancellationToken ct)
    {
        // TakeNextAsync пропустит заблокированные Ready. Статус файла меняется позже захвата задания.
        var states = await Db.Database.SqlQuery<int>(
            $"SELECT state AS \"Value\" FROM ingest_jobs WHERE cda_file_id = {cdaFileId} FOR UPDATE")
            .ToListAsync(ct);
        return states.Contains((int)JobState.Running);
    }

    public Task<int> ReleaseStaleAsync(DateTime lockedBeforeUtc, CancellationToken ct = default)
    {
        return Set.Where(x => x.State == JobState.Running && x.LockedAt < lockedBeforeUtc)
            .ExecuteUpdateAsync(update => update
                .SetProperty(x => x.State, JobState.Ready)
                .SetProperty(x => x.LockedBy, (string?)null), ct);
    }

    public async Task<Dictionary<JobState, int>> CountByStateAsync(CancellationToken ct = default)
    {
        var counts = await Set.GroupBy(x => x.State)
            .Select(g => new { State = g.Key, Count = g.Count() })
            .ToListAsync(ct);

        var result = new Dictionary<JobState, int>();
        foreach (var item in counts)
        {
            result[item.State] = item.Count;
        }
        return result;
    }
}
