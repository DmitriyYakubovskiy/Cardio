using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Storage;
using SmartExport.DataAccess.Contexts;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Enums;

namespace SmartExport.DataAccess.Repositories.Cards;

public record CdaPage(IReadOnlyList<CdaFile> Files, int Page, int Pages, int Total);

public interface ICardRepository : IRepository<Card>
{
    /// <summary>Карта из МИС по её идентификатору — с версиями (для изменения).</summary>
    Task<Card?> GetMisCardWithFilesAsync(string misCardId, CancellationToken ct = default);

    /// <summary>Уже загруженный этим пользователем файл с таким же содержимым.</summary>
    Task<CdaFile?> FindUserUploadAsync(int userId, string sha256, CancellationToken ct = default);

    /// <summary>Сериализует приём и очистку одного оригинала S3 между экземплярами приложения.</summary>
    Task<IDbContextTransaction> BeginContentTransactionAsync(string sha256, CancellationToken ct);
    Task<bool> IsOriginalInUseAsync(string sha256, string storagePath, CancellationToken ct);
    Task<bool> DeleteSingleUploadAsync(int userId, int fileId, CancellationToken ct);

    Task<CdaPage> ListDocumentsAsync(int? userId, string? search, ProcessingStatus? status,
        CdaSource? source, int page, CancellationToken ct = default);

    /// <summary>Все файлы (для администратора): последние сверху.</summary>
    Task<List<CdaFile>> ListRecentFilesAsync(int take, CancellationToken ct = default);

    Task<CdaFile?> GetFileWithCardAsync(int fileId, CancellationToken ct = default);

    Task<Dictionary<ProcessingStatus, int>> CountFilesByStatusAsync(CancellationToken ct = default);

}

public class CardRepository : Repository<Card>, ICardRepository
{
    public CardRepository(AppDbContext db) : base(db)
    {
    }

    public Task<Card?> GetMisCardWithFilesAsync(string misCardId, CancellationToken ct = default)
    {
        return Set.Include(x => x.Files)
            .FirstOrDefaultAsync(x => x.Source == CdaSource.Mis && x.MisCardId == misCardId, ct);
    }

    public Task<CdaFile?> FindUserUploadAsync(int userId, string sha256, CancellationToken ct = default)
    {
        return Db.CdaFiles.AsNoTracking()
            .FirstOrDefaultAsync(x => x.Card!.UploadedById == userId && x.Sha256 == sha256, ct);
    }

    public async Task<IDbContextTransaction> BeginContentTransactionAsync(string sha256, CancellationToken ct)
    {
        var transaction = await Db.Database.BeginTransactionAsync(ct);
        try
        {
            await Db.Database.ExecuteSqlInterpolatedAsync(
                $"SELECT pg_advisory_xact_lock(hashtextextended({sha256}, 0))", ct);
            return transaction;
        }
        catch
        {
            await transaction.DisposeAsync();
            throw;
        }
    }

    public Task<bool> IsOriginalInUseAsync(string sha256, string storagePath, CancellationToken ct) =>
        Db.CdaFiles.AnyAsync(f => f.Sha256 == sha256 || f.StoragePath == storagePath, ct);

    public async Task<bool> DeleteSingleUploadAsync(int userId, int fileId, CancellationToken ct)
    {
        // Ручная загрузка создаёт отдельную карту. Каскад не должен задеть соседние версии.
        var deleted = await Set.Where(c => c.Source == CdaSource.Upload && c.UploadedById == userId &&
                c.Files.Any(f => f.Id == fileId) && !c.Files.Any(f => f.Id != fileId))
            .ExecuteDeleteAsync(ct);
        return deleted == 1;
    }

    public async Task<CdaPage> ListDocumentsAsync(int? userId, string? search, ProcessingStatus? status,
        CdaSource? source, int page, CancellationToken ct = default)
    {
        const int pageSize = 25;
        var files = Db.CdaFiles.AsNoTracking();
        if (userId is { } owner)
        {
            files = files.Where(x => x.Card!.UploadedById == owner);
        }
        if (status is { } state)
        {
            files = files.Where(x => x.Status == state);
        }
        if (source is { } origin)
        {
            files = files.Where(x => x.Card!.Source == origin);
        }
        if (!string.IsNullOrWhiteSpace(search))
        {
            var escaped = search.Replace("\\", "\\\\").Replace("%", "\\%").Replace("_", "\\_");
            var pattern = $"%{escaped}%";
            var number = int.TryParse(search, out var fileId) ? fileId : 0;
            files = files.Where(x => x.Id == number ||
                EF.Functions.ILike(x.OriginalName, pattern, "\\") ||
                EF.Functions.ILike(x.Card!.PatientRef ?? "", pattern, "\\") ||
                EF.Functions.ILike(x.Card!.MisCardId ?? "", pattern, "\\"));
        }

        var total = await files.CountAsync(ct);
        var pages = Math.Max(1, (int)Math.Ceiling((double)total / pageSize));
        page = Math.Clamp(page, 1, pages);
        var rows = await files.Include(x => x.Card)
            .OrderByDescending(x => x.Id).Skip((page - 1) * pageSize).Take(pageSize).ToListAsync(ct);
        return new CdaPage(rows, page, pages, total);
    }

    public Task<List<CdaFile>> ListRecentFilesAsync(int take, CancellationToken ct = default)
    {
        return Db.CdaFiles.AsNoTracking()
            .Include(x => x.Card)
            .OrderByDescending(x => x.Id)
            .Take(Math.Clamp(take, 1, 500))
            .ToListAsync(ct);
    }

    public Task<CdaFile?> GetFileWithCardAsync(int fileId, CancellationToken ct = default)
    {
        return Db.CdaFiles.Include(x => x.Card).FirstOrDefaultAsync(x => x.Id == fileId, ct);
    }

    public async Task<Dictionary<ProcessingStatus, int>> CountFilesByStatusAsync(CancellationToken ct = default)
    {
        var counts = await Db.CdaFiles
            .GroupBy(x => x.Status)
            .Select(g => new { Status = g.Key, Count = g.Count() })
            .ToListAsync(ct);

        var result = new Dictionary<ProcessingStatus, int>();
        foreach (var item in counts)
        {
            result[item.Status] = item.Count;
        }
        return result;
    }
}
