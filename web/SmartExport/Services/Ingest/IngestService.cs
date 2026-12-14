using Microsoft.Extensions.Options;
using SmartExport.Common;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Ingest;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories;
using SmartExport.DataAccess.Repositories.Cards;
using SmartExport.DataAccess.Repositories.Ingest;
using SmartExport.Models.Ingest;
using SmartExport.Settings;

namespace SmartExport.Services.Ingest;

public interface IIngestService
{
    /// <summary>CDA от МИС-коннектора. Идемпотентно: то же содержимое той же карты — та же версия, без нового задания.</summary>
    Task<Result<IngestReceipt>> AcceptFromMisAsync(string misCardId, string fileName, byte[] content, CancellationToken ct = default);

    /// <summary>CDA, загруженный пользователем.</summary>
    Task<Result<IngestReceipt>> AcceptUploadAsync(CurrentUser user, string fileName, byte[] content,
                                                  CancellationToken ct = default);

    Task<Result> DeleteUploadAsync(CurrentUser user, int fileId, CancellationToken ct);
}

public class IngestService : IIngestService
{
    // Загрузки пользователя важнее потока из МИС: человек ждёт результата.
    private const int UploadPriority = 10;
    private const int MisPriority = 0;
    private const int MisCardIdMaxLength = 128;

    private readonly ICardRepository cards;
    private readonly IIngestJobRepository jobs;
    private readonly ICdaFileStorage storage;
    private readonly IngestSettings settings;
    private readonly ILogger<IngestService> logger;

    public IngestService(ICardRepository cards, IIngestJobRepository jobs,
                         ICdaFileStorage storage, IOptions<IngestSettings> settings, ILogger<IngestService> logger)
    {
        this.cards = cards;
        this.jobs = jobs;
        this.storage = storage;
        this.settings = settings.Value;
        this.logger = logger;
    }

    public async Task<Result<IngestReceipt>> AcceptFromMisAsync(string misCardId, string fileName, byte[] content,
                                                                CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(misCardId) || misCardId.Length > MisCardIdMaxLength)
        {
            return Result.Invalid("Не указан или слишком длинный идентификатор карты МИС");
        }
        var problem = CheckContent(content);
        if (problem is not null)
        {
            return Result.Invalid(problem);
        }

        var sha256 = CdaFileStorage.ComputeSha256(content);
        await using var transaction = await cards.BeginContentTransactionAsync(sha256, ct);
        var card = await cards.GetMisCardWithFilesAsync(misCardId, ct);
        if (card is null)
        {
            card = new Card { Source = CdaSource.Mis, MisCardId = misCardId };
            await cards.AddAsync(card, ct);
        }

        var existing = card.Files.FirstOrDefault(x => x.Sha256 == sha256);
        if (existing is not null)
        {
            return Result<IngestReceipt>.Ok(new IngestReceipt(existing.Id, AlreadyReceived: true));
        }

        var stored = await CreateFileAsync(card, fileName, sha256, content, ct);
        if (!stored.Success)
        {
            return stored.Error!;
        }
        var file = stored.Value!;
        await jobs.AddAsync(NewJob(file, CdaSource.Mis, MisPriority), ct);
        await cards.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);

        logger.LogInformation("CDA карты МИС {MisCardId} принят: версия {CdaFileId}", misCardId, file.Id);
        return Result<IngestReceipt>.Ok(new IngestReceipt(file.Id, AlreadyReceived: false));
    }

    public async Task<Result<IngestReceipt>> AcceptUploadAsync(CurrentUser user, string fileName, byte[] content,
                                                               CancellationToken ct = default)
    {
        var problem = CheckContent(content);
        if (problem is not null)
        {
            return Result.Invalid(problem, "file");
        }
        var sha256 = CdaFileStorage.ComputeSha256(content);
        await using var transaction = await cards.BeginContentTransactionAsync(sha256, ct);
        var alreadyUploaded = await cards.FindUserUploadAsync(user.Id, sha256, ct);
        if (alreadyUploaded is not null)
        {
            return Result<IngestReceipt>.Ok(new IngestReceipt(alreadyUploaded.Id, AlreadyReceived: true));
        }

        var card = new Card { Source = CdaSource.Upload, UploadedById = user.Id };
        await cards.AddAsync(card, ct);
        var stored = await CreateFileAsync(card, fileName, sha256, content, ct);
        if (!stored.Success)
        {
            return stored.Error!;
        }
        var file = stored.Value!;
        await jobs.AddAsync(NewJob(file, CdaSource.Upload, UploadPriority), ct);
        await cards.SaveChangesAsync(ct);
        await transaction.CommitAsync(ct);

        logger.LogInformation("Пользователь {UserId} загрузил CDA: версия {CdaFileId}", user.Id, file.Id);
        return Result<IngestReceipt>.Ok(new IngestReceipt(file.Id, AlreadyReceived: false));
    }

    public async Task<Result> DeleteUploadAsync(CurrentUser user, int fileId, CancellationToken ct)
    {
        var file = await cards.GetFileWithCardAsync(fileId, ct);
        if (file?.Card is not { Source: CdaSource.Upload } card || card.UploadedById != user.Id)
        {
            return Result.NotFound("Загрузка не найдена.");
        }

        await using (var transaction = await cards.BeginContentTransactionAsync(file.Sha256, ct))
        {
            if (file.Status == ProcessingStatus.Processing || await jobs.LockAndCheckRunningAsync(file.Id, ct))
            {
                return Result.Conflict("Документ обрабатывается. Дождитесь окончания обработки и повторите удаление.");
            }
            if (!await cards.DeleteSingleUploadAsync(user.Id, file.Id, ct))
            {
                return Result.Conflict("Не удалось удалить загрузку. Обновите список и проверьте версии документа.");
            }
            await transaction.CommitAsync(ct);
        }

        // Сначала фиксируем удаление из БД. Новая загрузка могла занять тот же ключ между транзакциями.
        await using var cleanup = await cards.BeginContentTransactionAsync(file.Sha256, CancellationToken.None);
        if (!await cards.IsOriginalInUseAsync(file.Sha256, file.StoragePath, CancellationToken.None))
        {
            try
            {
                await storage.DeleteAsync(file.StoragePath, file.Sha256, CancellationToken.None);
            }
            catch (CdaStorageException exception)
            {
                logger.LogWarning("Загрузка {FileId} удалена из БД, очистка S3 не удалась ({ErrorType})",
                    fileId, exception.InnerException?.GetType().Name ?? exception.GetType().Name);
                return Result.Fail(ErrorKind.Unavailable, "Загрузка и результаты удалены из базы. Не удалось удалить оригинал из S3.");
            }
        }
        await cleanup.CommitAsync(CancellationToken.None);
        logger.LogInformation("Пользователь {UserId} удалил загрузку {FileId}", user.Id, fileId);
        return Result.Ok();
    }

    private string? CheckContent(byte[] content)
    {
        var maxBytes = settings.MaxFileMegabytes * 1024L * 1024L;
        if (content.LongLength > maxBytes)
        {
            return $"Файл больше {settings.MaxFileMegabytes} МБ";
        }
        return CdaValidator.Validate(content);
    }

    private async Task<Result<CdaFile>> CreateFileAsync(Card card, string fileName, string sha256, byte[] content,
                                                CancellationToken ct)
    {
        string storagePath;
        try
        {
            storagePath = await storage.SaveAsync(sha256, content, ct);
        }
        catch (CdaStorageException exception)
        {
            logger.LogWarning("Не удалось сохранить CDA в S3 ({ErrorType})", exception.InnerException?.GetType().Name);
            return Result.Fail(ErrorKind.Unavailable, "Хранилище CDA недоступно. Повторите загрузку позже.");
        }
        var file = new CdaFile
        {
            Card = card,
            Sha256 = sha256,
            StoragePath = storagePath,
            OriginalName = SafeFileName(fileName),
            SizeBytes = content.LongLength,
            Status = ProcessingStatus.Queued,
            // новая версия станет текущей только после успешного разбора — до этого выборки видят прежнюю
            IsCurrent = false,
        };
        card.Files.Add(file);
        return Result<CdaFile>.Ok(file);
    }

    private static IngestJob NewJob(CdaFile file, CdaSource source, int priority)
    {
        return new IngestJob
        {
            CdaFile = file,
            Source = source,
            Priority = priority,
            State = JobState.Ready,
            AvailableAt = DateTime.UtcNow,
        };
    }

    private static string SafeFileName(string fileName)
    {
        var name = Path.GetFileName(fileName ?? "");
        if (string.IsNullOrWhiteSpace(name))
        {
            name = "document.xml";
        }
        return name.Length > 200 ? name[..200] : name;
    }
}
