using Microsoft.EntityFrameworkCore;
using SmartExport.DataAccess.Contexts;

namespace SmartExport.Services.Ingest;

internal static class CdaStorageMigration
{
    public static async Task MigrateAsync(AppDbContext db, ICdaFileStorage storage, string folder, CancellationToken ct)
    {
        var files = await ListLegacyObjectsAsync(db, ct);
        if (files.Count == 0)
        {
            Console.WriteLine("Все ссылки на CDA уже переведены в S3.");
            return;
        }

        var root = Path.GetFullPath(folder);
        if (!Directory.Exists(root))
        {
            throw new DirectoryNotFoundException("Папка старых оригиналов CDA недоступна.");
        }

        string? prefix = null;
        var copied = 0;
        Console.WriteLine($"Проверяем и переносим уникальные CDA: {files.Count}");
        foreach (var batch in files.Chunk(64))
        {
            await Parallel.ForEachAsync(batch, new ParallelOptions
            {
                MaxDegreeOfParallelism = 4,
                CancellationToken = ct,
            }, async (file, token) =>
            {
                if (file.Sha256.Length != 64 || file.Sha256.Any(c => !Uri.IsHexDigit(c)) ||
                    CdaFileStorage.KeyFor(file.Sha256) != file.Path)
                {
                    throw new IOException("В базе встретился некорректный ключ старого CDA.");
                }
                var path = Path.Combine(root, file.Path);
                var size = new FileInfo(path).Length;
                if (size != file.Size || size is <= 0 or > Settings.IngestSettings.MaximumFileMegabytes * 1024L * 1024L)
                {
                    throw new IOException($"Размер старого CDA {file.Path} отличается от записанного в базе.");
                }
                var content = await File.ReadAllBytesAsync(path, token);
                if (CdaFileStorage.ComputeSha256(content) != file.Sha256)
                {
                    throw new IOException($"Контрольная сумма старого CDA {file.Path} не совпала.");
                }
                var uri = await storage.SaveAsync(file.Sha256, content, token);
                var saved = await storage.ReadAsync(uri, token);
                if (saved.LongLength != file.Size)
                {
                    throw new IOException($"Размер CDA {file.Path} после чтения из S3 не совпал.");
                }
                Interlocked.CompareExchange(ref prefix, uri[..^file.Path.Length], null);
            });
            copied += batch.Length;
            if (copied % 512 == 0 || copied == files.Count)
            {
                Console.WriteLine($"Проверено CDA в S3: {copied} / {files.Count}");
            }
        }

        await using var transaction = await db.Database.BeginTransactionAsync(ct);
        await db.Database.ExecuteSqlRawAsync("LOCK TABLE cda_files IN SHARE ROW EXCLUSIVE MODE", ct);
        if (!files.SequenceEqual(await ListLegacyObjectsAsync(db, ct)))
        {
            throw new IOException("Список исходных CDA изменился во время переноса. Остановите приём и повторите команду.");
        }
        var updated = await db.CdaFiles.Where(file => !file.StoragePath.StartsWith("s3://"))
            .ExecuteUpdateAsync(setters => setters.SetProperty(file => file.StoragePath, file => prefix! + file.StoragePath), ct);
        await transaction.CommitAsync(ct);
        Console.WriteLine($"Ссылки на S3 записаны. Версий CDA: {updated}, уникальных объектов: {copied}.");
    }

    private static async Task<List<LegacyObject>> ListLegacyObjectsAsync(AppDbContext db, CancellationToken ct)
    {
        var files = await db.CdaFiles.AsNoTracking().Where(file => !file.StoragePath.StartsWith("s3://"))
            .Select(file => new { file.StoragePath, file.Sha256, file.SizeBytes })
            .Distinct().OrderBy(file => file.StoragePath).ThenBy(file => file.Sha256).ThenBy(file => file.SizeBytes)
            .ToListAsync(ct);
        return files.ConvertAll(file => new LegacyObject(file.StoragePath, file.Sha256, file.SizeBytes));
    }

    private sealed record LegacyObject(string Path, string Sha256, long Size);
}
