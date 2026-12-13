using Microsoft.Extensions.Options;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Ingest;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Ingest;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Mappings;
using SmartExport.Services.Ingest;
using SmartExport.Settings;

namespace SmartExport.Services.Processing;

public interface IProcessingService
{
    /// <summary>Взять одно задание из очереди и обработать. false — заданий нет.</summary>
    Task<bool> ProcessNextAsync(string workerId, CancellationToken ct = default);

    /// <summary>Обработать уже взятое задание (Running).</summary>
    Task HandleJobAsync(long jobId, CancellationToken ct = default);
}

public class ProcessingService : IProcessingService
{
    private readonly IIngestJobRepository jobs;
    private readonly IResultRepository results;
    private readonly ICdaFileStorage storage;
    private readonly IExtractionRunner runner;
    private readonly ProcessingSettings settings;
    private readonly ILogger<ProcessingService> logger;

    public ProcessingService(IIngestJobRepository jobs, IResultRepository results,
                             ICdaFileStorage storage, IExtractionRunner runner, IOptions<ProcessingSettings> settings,
                             ILogger<ProcessingService> logger)
    {
        this.jobs = jobs;
        this.results = results;
        this.storage = storage;
        this.runner = runner;
        this.settings = settings.Value;
        this.logger = logger;
    }

    public async Task<bool> ProcessNextAsync(string workerId, CancellationToken ct = default)
    {
        var jobId = await jobs.TakeNextAsync(workerId, DateTime.UtcNow, ct);
        if (jobId is null)
        {
            return false;
        }
        await HandleJobAsync(jobId.Value, ct);
        return true;
    }

    public async Task HandleJobAsync(long jobId, CancellationToken ct = default)
    {
        var job = await jobs.GetWithFileAsync(jobId, ct);
        if (job?.CdaFile?.Card is null)
        {
            logger.LogWarning("Задание {JobId} не найдено или без файла", jobId);
            return;
        }
        var file = job.CdaFile;
        // Повторный разбор уже разобранной версии: пока он идёт и если он не удался,
        // карта остаётся в выборках с прежними результатами.
        var reprocessing = file.Status == ProcessingStatus.Done;
        if (!reprocessing)
        {
            file.Status = ProcessingStatus.Processing;
            await jobs.SaveChangesAsync(ct);
        }

        try
        {
            var content = await storage.ReadAsync(file.StoragePath, ct);
            var output = await runner.RunAsync(content, ct);
            await SaveResultsAsync(job, file, output, ct);
            logger.LogInformation("Задание {JobId}: версия {CdaFileId} разобрана — анамнез {Anamnesis}, анализы {Labs}",
                job.Id, file.Id, output.Anamnesis.Count, output.Labs.Count);
        }
        catch (Exception exception) when (exception is ExtractionException or IOException)
        {
            await RegisterFailureAsync(job, file, exception.Message, reprocessing, ct);
        }
    }

    private async Task SaveResultsAsync(IngestJob job, CdaFile file, ExtractionOutput output, CancellationToken ct)
    {
        var card = file.Card!;
        var encounters = output.Encounters.ToDictionary(item => item.Key, item => new CdaEncounter
        {
            CdaFileId = file.Id,
            SectionKey = item.Key,
            Title = item.Title,
            Date = ProcessingMappings.ParseDate(item.Date),
            EffectiveTime = item.EffectiveTime,
        });

        var anamnesis = new List<DataAccess.Entities.Results.AnamnesisValue>();
        foreach (var item in output.Anamnesis)
        {
            anamnesis.Add(item.ToEntity(file.Id, card.Id));
        }
        foreach (var source in output.Encounters)
        {
            foreach (var item in source.Anamnesis)
            {
                anamnesis.Add(item.ToEntity(file.Id, card.Id, encounters[source.Key]));
            }
        }
        var labs = new List<DataAccess.Entities.Results.LabMeasurement>();
        foreach (var item in output.Labs)
        {
            labs.Add(item.ToEntity(file.Id, card.Id, item.EncounterKey is { } key ? encounters[key] : null));
        }
        // Текущей становится самая новая разобранная версия (выборки берут только текущую).
        // Старая версия, разобранная позже (повтор после отказа), результаты сохраняет, но текущую не подменяет.
        var newerVersionDone = false;
        foreach (var other in card.Files)
        {
            if (other.Id > file.Id && other.Status == ProcessingStatus.Done)
            {
                newerVersionDone = true;
            }
        }
        if (!newerVersionDone)
        {
            foreach (var other in card.Files)
            {
                other.IsCurrent = false;
            }
            file.IsCurrent = true;
            card.PatientRef = output.Patient ?? card.PatientRef;
            card.AdmissionDate = MappingDate(output.Admission) ?? card.AdmissionDate;
            card.DischargeDate = MappingDate(output.Discharge) ?? card.DischargeDate;
        }
        file.Status = ProcessingStatus.Done;
        file.Error = null;
        file.ProcessedAt = DateTime.UtcNow;

        job.State = JobState.Done;
        job.LastError = null;
        await results.SaveResultsAsync(file.Id, anamnesis, labs, ct, encounters.Values);
    }

    private async Task RegisterFailureAsync(IngestJob job, CdaFile file, string message, bool reprocessing,
                                            CancellationToken ct)
    {
        var shortMessage = message.Length > 2000 ? message[..2000] : message;
        job.LastError = shortMessage;
        job.LockedBy = null;

        if (job.Attempts >= settings.MaxAttempts)
        {
            job.State = JobState.Dead;
            if (!reprocessing)
            {
                file.Status = ProcessingStatus.Failed;
                file.Error = shortMessage;
            }
            logger.LogError("Задание {JobId}: отказ после {Attempts} попыток: {Error}", job.Id, job.Attempts, shortMessage);
        }
        else
        {
            job.State = JobState.Ready;
            job.AvailableAt = DateTime.UtcNow.AddSeconds(settings.RetryDelaySeconds * job.Attempts);
            if (!reprocessing)
            {
                file.Status = ProcessingStatus.Queued;
            }
            logger.LogWarning("Задание {JobId}: попытка {Attempts} не удалась, повтор позже: {Error}", job.Id, job.Attempts, shortMessage);
        }
        await jobs.SaveChangesAsync(ct);
    }

    private static DateOnly? MappingDate(string? text)
    {
        return ProcessingMappings.ParseDate(text);
    }
}
