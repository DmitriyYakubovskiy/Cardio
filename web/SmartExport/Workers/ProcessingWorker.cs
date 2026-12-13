using Microsoft.Extensions.Options;
using SmartExport.Services.Processing;
using SmartExport.Settings;

namespace SmartExport.Workers;

/// <summary>Забирает задания из очереди в PostgreSQL и обрабатывает их, пока очередь не опустеет; потом ждёт.</summary>
public class ProcessingWorker : BackgroundService
{
    private readonly IServiceScopeFactory scopes;
    private readonly ProcessingSettings settings;
    private readonly ILogger<ProcessingWorker> logger;
    private readonly string workerId = MakeWorkerId();

    public ProcessingWorker(IServiceScopeFactory scopes, IOptions<ProcessingSettings> settings, ILogger<ProcessingWorker> logger)
    {
        this.scopes = scopes;
        this.settings = settings.Value;
        this.logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (!settings.Enabled)
        {
            logger.LogInformation("Обработчик очереди выключен (Processing:Enabled = false)");
            return;
        }
        logger.LogInformation("Обработчик очереди {WorkerId} запущен", workerId);
        await ReleaseStaleJobsAsync(stoppingToken);

        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(settings.PollIntervalSeconds));
        do
        {
            await ProcessUntilEmptyAsync(stoppingToken);
        }
        while (await timer.WaitForNextTickAsync(stoppingToken));
    }

    /// <summary>Задания, зависшие в Running (процесс упал посреди разбора), возвращаем в очередь.</summary>
    private async Task ReleaseStaleJobsAsync(CancellationToken ct)
    {
        try
        {
            using var scope = scopes.CreateScope();
            var jobs = scope.ServiceProvider.GetRequiredService<DataAccess.Repositories.Ingest.IIngestJobRepository>();
            var lockedBefore = DateTime.UtcNow.AddSeconds(-settings.TimeoutSeconds * 2);
            var released = await jobs.ReleaseStaleAsync(lockedBefore, ct);
            if (released > 0)
            {
                logger.LogWarning("Возвращено в очередь зависших заданий: {Count}", released);
            }
        }
        catch (Exception exception)
        {
            logger.LogError(exception, "Не удалось вернуть зависшие задания");
        }
    }

    private static string MakeWorkerId()
    {
        var id = $"{Environment.MachineName}-{Guid.NewGuid():N}";
        return id.Length > 100 ? id[..100] : id;
    }

    private async Task ProcessUntilEmptyAsync(CancellationToken ct)
    {
        while (!ct.IsCancellationRequested)
        {
            try
            {
                using var scope = scopes.CreateScope();   // новый DbContext на каждое задание
                var service = scope.ServiceProvider.GetRequiredService<IProcessingService>();
                var processed = await service.ProcessNextAsync(workerId, ct);
                if (!processed)
                {
                    return;
                }
            }
            catch (OperationCanceledException) when (ct.IsCancellationRequested)
            {
                return;
            }
            catch (Exception exception)
            {
                // ошибка одного задания не останавливает обработчик
                logger.LogError(exception, "Сбой обработки задания");
                return;
            }
        }
    }
}
