using System.ComponentModel.DataAnnotations.Schema;
using System.Data;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Npgsql;
using NpgsqlTypes;
using SmartExport.DataAccess.Contexts;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Results;
using SmartExport.DataAccess.Enums;

namespace SmartExport.DataAccess.Repositories.Results;

public sealed record LabSelectionRow(int CdaFileId, DateTime? SampleTime,
                                     IReadOnlyDictionary<string, string> Values,
                                     IReadOnlyDictionary<string, long> ColumnOrder);

public sealed record EncounterAnamnesisRow(int CdaFileId, string Title, DateOnly? Date, string? EffectiveTime,
                                            IReadOnlyDictionary<string, string> Values);

public sealed record CdaFileResults(int FileId, string FileName, DateTime? ProcessedAt,
                                    IReadOnlyList<AnamnesisValue> Anamnesis,
                                    IReadOnlyList<LabMeasurement> Labs,
                                    IReadOnlyList<CdaEncounter> Encounters);

public interface IResultRepository
{
    /// <summary>Сохранить результаты разбора, состояние задания и версии CDA в одной транзакции.</summary>
    Task SaveResultsAsync(int cdaFileId, IEnumerable<AnamnesisValue> anamnesis, IEnumerable<LabMeasurement> labs,
                          CancellationToken ct = default, IReadOnlyCollection<CdaEncounter>? encounters = null);

    Task<CdaFileResults?> GetCompletedFileResultsAsync(int fileId, CancellationToken ct = default);
    Task<CdaFileResults?> GetDocumentResultsAsync(int fileId, string? encounterKey, CancellationToken ct = default);

    // --- выборки: только текущие версии карт
    Task<List<Card>> ListCardsAsync(DateOnly? from, DateOnly? to, int? limit, CancellationToken ct = default);
    Task<int> CountCardsAsync(DateOnly? from, DateOnly? to, CancellationToken ct = default);
    Task<Dictionary<int, Dictionary<string, string>>> ListAnamnesisAsync(IReadOnlyCollection<int> cdaFileIds,
                                                                        CancellationToken ct = default);
    Task<(List<EncounterAnamnesisRow> Rows, int Total)> ListEncounterAnamnesisAsync(
        DateOnly? from, DateOnly? to, int? limit, CancellationToken ct = default);
    Task<List<string>> ListPanelsAsync(CancellationToken ct = default);
    Task<List<LabSelectionRow>> ListLabSamplesAsync(string panel, DateTime? from, DateTime? toExclusive,
                                                    CancellationToken ct = default);
    Task<Dictionary<int, Card>> GetCardsByFileIdsAsync(IReadOnlyCollection<int> cdaFileIds, CancellationToken ct = default);
}

public class ResultRepository : IResultRepository
{
    private readonly AppDbContext db;

    public ResultRepository(AppDbContext db)
    {
        this.db = db;
    }

    public async Task SaveResultsAsync(int cdaFileId, IEnumerable<AnamnesisValue> anamnesis,
                                       IEnumerable<LabMeasurement> labs, CancellationToken ct = default,
                                       IReadOnlyCollection<CdaEncounter>? encounters = null)
    {
        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        // Блокировка не даёт двум попыткам одновременно заменить результаты одной версии.
        await db.Database.ExecuteSqlInterpolatedAsync($"SELECT id FROM cda_files WHERE id = {cdaFileId} FOR UPDATE", ct);
        var trackedValues = db.ChangeTracker.Entries<ExtractedValue>()
            .Where(x => x.Entity.CdaFileId == cdaFileId || x.Entity.Encounter?.CdaFileId == cdaFileId).ToList();
        foreach (var value in trackedValues)
        {
            value.State = EntityState.Detached;
        }
        var trackedEncounters = db.ChangeTracker.Entries<CdaEncounter>()
            .Where(x => x.Entity.CdaFileId == cdaFileId).ToList();
        foreach (var encounter in trackedEncounters)
        {
            encounter.State = EntityState.Detached;
        }
        await db.CdaEncounters.Where(x => x.CdaFileId == cdaFileId).ExecuteDeleteAsync(ct);
        await db.AnamnesisValues.Where(x => x.CdaFileId == cdaFileId).ExecuteDeleteAsync(ct);
        await db.LabMeasurements.Where(x => x.CdaFileId == cdaFileId).ExecuteDeleteAsync(ct);
        if (encounters is not null)
        {
            db.CdaEncounters.AddRange(encounters);
        }
        db.AnamnesisValues.AddRange(anamnesis);
        db.LabMeasurements.AddRange(labs);
        await db.SaveChangesAsync(ct);
        await db.Database.ExecuteSqlInterpolatedAsync($"SELECT rebuild_result_tables({cdaFileId})", ct);
        await transaction.CommitAsync(ct);
    }

    public Task<CdaFileResults?> GetCompletedFileResultsAsync(int fileId, CancellationToken ct = default) =>
        ReadFileResultsAsync(fileId, null, includeAll: true, ct);

    public Task<CdaFileResults?> GetDocumentResultsAsync(int fileId, string? encounterKey, CancellationToken ct = default) =>
        ReadFileResultsAsync(fileId, encounterKey, includeAll: false, ct);

    private async Task<CdaFileResults?> ReadFileResultsAsync(int fileId, string? encounterKey, bool includeAll, CancellationToken ct)
    {
        // Читаем оба набора из одного снимка, даже если файл разбирают повторно.
        await using var transaction = await db.Database.BeginTransactionAsync(IsolationLevel.RepeatableRead, ct);
        var file = await db.CdaFiles.AsNoTracking()
            .Where(x => x.Id == fileId && x.Status == ProcessingStatus.Done)
            .Select(x => new { x.Id, x.OriginalName, x.ProcessedAt })
            .SingleOrDefaultAsync(ct);
        if (file is null)
        {
            return null;
        }

        var encounters = await db.CdaEncounters.AsNoTracking()
            .Where(x => x.CdaFileId == fileId).OrderBy(x => x.Id).ToListAsync(ct);
        var encounterId = encounters.FirstOrDefault(x => x.SectionKey == encounterKey)?.Id;
        if (encounterKey is not null && encounterId is null)
        {
            return null;
        }
        var anamnesis = await ForScope(db.AnamnesisValues.AsNoTracking(), fileId, encounterId, includeAll)
            .OrderBy(x => x.Id).ToListAsync(ct);
        var labs = await ForScope(db.LabMeasurements.AsNoTracking(), fileId, encounterId, includeAll)
            .OrderBy(x => x.Id).ToListAsync(ct);
        await transaction.CommitAsync(ct);
        return new CdaFileResults(file.Id, file.OriginalName, file.ProcessedAt, anamnesis, labs, encounters);
    }

    private static IQueryable<T> ForScope<T>(IQueryable<T> rows, int fileId, int? encounterId, bool includeAll)
        where T : ExtractedValue
    {
        if (includeAll)
        {
            return rows.Where(x => x.CdaFileId == fileId || x.Encounter!.CdaFileId == fileId);
        }
        if (encounterId is { } selected)
        {
            return rows.Where(x => x.EncounterId == selected);
        }
        return rows.Where(x => x.CdaFileId == fileId);
    }

    public Task<List<Card>> ListCardsAsync(DateOnly? from, DateOnly? to, int? limit, CancellationToken ct = default)
    {
        IQueryable<Card> cards = QueryCards(from, to)
            .OrderByDescending(x => x.AdmissionDate).ThenBy(x => x.Id);
        if (limit is { } count)
        {
            cards = cards.Take(count);
        }
        return cards.Include(x => x.Files.Where(f => f.IsCurrent && f.Status == ProcessingStatus.Done)).ToListAsync(ct);
    }

    public Task<int> CountCardsAsync(DateOnly? from, DateOnly? to, CancellationToken ct = default) =>
        QueryCards(from, to).CountAsync(ct);

    private IQueryable<Card> QueryCards(DateOnly? from, DateOnly? to)
    {
        var cards = db.Cards.AsNoTracking()
            .Where(x => x.Files.Any(f => f.IsCurrent && f.Status == ProcessingStatus.Done));
        if (from is { } start)
        {
            cards = cards.Where(x => x.AdmissionDate >= start);
        }
        if (to is { } end)
        {
            cards = cards.Where(x => x.AdmissionDate <= end);
        }
        return cards;
    }

    public async Task<Dictionary<int, Dictionary<string, string>>> ListAnamnesisAsync(IReadOnlyCollection<int> cdaFileIds,
                                                                                    CancellationToken ct = default)
    {
        var rows = await db.Database.SqlQuery<StoredAnamnesisRow>($"""
            SELECT a.cda_file_id,
                   (jsonb_strip_nulls(to_jsonb(a) - ARRAY['cda_file_id', 'encounter_id', 'extra_values']) || a.extra_values)::text AS values_json
            FROM anamnesis a
            WHERE a.cda_file_id = ANY({cdaFileIds.ToArray()})
            """).ToListAsync(ct);

        return rows.ToDictionary(x => x.CdaFileId, x => ReadValues<string>(x.ValuesJson));
    }

    public async Task<(List<EncounterAnamnesisRow> Rows, int Total)> ListEncounterAnamnesisAsync(
        DateOnly? from, DateOnly? to, int? limit, CancellationToken ct = default)
    {
        var rows = await db.Database.SqlQueryRaw<StoredEncounterAnamnesisRow>("""
            SELECT e.cda_file_id, e.title, e.date, e.effective_time, count(*) OVER()::integer AS total_count,
                   (jsonb_strip_nulls(to_jsonb(a) - ARRAY['cda_file_id', 'encounter_id', 'extra_values']) || a.extra_values)::text AS values_json
            FROM cda_encounters e
            JOIN anamnesis a ON a.encounter_id = e.id
            JOIN cda_files f ON f.id = e.cda_file_id
            WHERE f.is_current AND f.status = @done
              AND (@start IS NULL OR e.date >= @start)
              AND (@finish IS NULL OR e.date <= @finish)
            ORDER BY e.date DESC NULLS LAST, e.effective_time DESC NULLS LAST, e.id
            LIMIT @limit
            """,
            new NpgsqlParameter("done", (int)ProcessingStatus.Done),
            new NpgsqlParameter("start", NpgsqlDbType.Date) { Value = (object?)from ?? DBNull.Value },
            new NpgsqlParameter("finish", NpgsqlDbType.Date) { Value = (object?)to ?? DBNull.Value },
            new NpgsqlParameter("limit", NpgsqlDbType.Integer) { Value = (object?)limit ?? DBNull.Value })
            .ToListAsync(ct);

        return (rows.ConvertAll(row => new EncounterAnamnesisRow(
            row.CdaFileId, row.Title, row.Date, row.EffectiveTime, ReadValues<string>(row.ValuesJson))),
            rows.Count == 0 ? 0 : rows[0].Total);
    }

    public Task<List<string>> ListPanelsAsync(CancellationToken ct = default)
    {
        // Индекс (panel, sample_time) позволяет сразу перейти к следующему виду анализа.
        return db.Database.SqlQuery<string>($"""
            WITH RECURSIVE panels(panel) AS (
                (SELECT panel FROM lab_measurements ORDER BY panel LIMIT 1)
                UNION ALL
                SELECT next_panel.panel
                FROM panels p
                CROSS JOIN LATERAL (
                    SELECT panel FROM lab_measurements WHERE panel > p.panel ORDER BY panel LIMIT 1
                ) next_panel
            )
            SELECT panel AS "Value" FROM panels ORDER BY panel
            """).ToListAsync(ct);
    }

    public async Task<List<LabSelectionRow>> ListLabSamplesAsync(string panel, DateTime? from, DateTime? toExclusive,
                                                                 CancellationToken ct = default)
    {
        var rows = await db.Database.SqlQueryRaw<StoredLabRow>("""
            SELECT l.cda_file_id, l.sample_time, l.values::text AS values_json, l.column_order::text AS order_json
            FROM lab_results l
            JOIN cda_files f ON f.id = l.cda_file_id
            WHERE l.panel = @panel AND f.is_current AND f.status = @done
              AND (@start IS NULL OR l.sample_time >= @start)
              AND (@finish IS NULL OR l.sample_time < @finish)
            ORDER BY l.sample_time DESC, l.cda_file_id
            """,
            new NpgsqlParameter("panel", panel), new NpgsqlParameter("done", (int)ProcessingStatus.Done),
            new NpgsqlParameter("start", NpgsqlDbType.Timestamp) { Value = (object?)from ?? DBNull.Value },
            new NpgsqlParameter("finish", NpgsqlDbType.Timestamp) { Value = (object?)toExclusive ?? DBNull.Value })
            .ToListAsync(ct);

        return rows.ConvertAll(x => new LabSelectionRow(x.CdaFileId, x.SampleTime,
            ReadValues<string>(x.ValuesJson), ReadValues<long>(x.OrderJson)));
    }

    public async Task<Dictionary<int, Card>> GetCardsByFileIdsAsync(IReadOnlyCollection<int> cdaFileIds, CancellationToken ct = default)
    {
        var files = await db.CdaFiles.AsNoTracking()
            .Include(x => x.Card)
            .Where(x => cdaFileIds.Contains(x.Id))
            .ToListAsync(ct);

        var result = new Dictionary<int, Card>();
        foreach (var file in files)
        {
            result[file.Id] = file.Card!;
        }
        return result;
    }

    private static Dictionary<string, T> ReadValues<T>(string json) =>
        JsonSerializer.Deserialize<Dictionary<string, T>>(json) ?? new();

    private sealed class StoredAnamnesisRow
    {
        [Column("cda_file_id")]
        public int CdaFileId { get; set; }
        [Column("values_json")]
        public string ValuesJson { get; set; } = "";
    }

    private sealed class StoredEncounterAnamnesisRow
    {
        [Column("cda_file_id")]
        public int CdaFileId { get; set; }
        [Column("title")]
        public string Title { get; set; } = "";
        [Column("date")]
        public DateOnly? Date { get; set; }
        [Column("effective_time")]
        public string? EffectiveTime { get; set; }
        [Column("total_count")]
        public int Total { get; set; }
        [Column("values_json")]
        public string ValuesJson { get; set; } = "";
    }

    private sealed class StoredLabRow
    {
        [Column("cda_file_id")]
        public int CdaFileId { get; set; }
        [Column("sample_time")]
        public DateTime? SampleTime { get; set; }
        [Column("values_json")]
        public string ValuesJson { get; set; } = "";
        [Column("order_json")]
        public string OrderJson { get; set; } = "";
    }
}
