using Microsoft.Extensions.Options;
using SmartExport.FakeMis.Services;
using SmartExport.FakeMis.Settings;

namespace SmartExport.FakeMis.Workers;

/// <summary>Отправляет CDA с заданной интенсивностью (FakeMis:DocumentsPerMinute).</summary>
public class FakeMisWorker : BackgroundService
{
    private static readonly TimeSpan UnavailableRetryDelay = TimeSpan.FromSeconds(5);

    private readonly CardSource source;
    private readonly CdaSender sender;
    private readonly FakeMisSettings settings;
    private readonly ILogger<FakeMisWorker> logger;

    public FakeMisWorker(CardSource source, CdaSender sender, IOptions<FakeMisSettings> settings,
                         ILogger<FakeMisWorker> logger)
    {
        this.source = source;
        this.sender = sender;
        this.settings = settings.Value;
        this.logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        if (settings.DocumentsPerMinute <= 0)
        {
            logger.LogInformation("Интенсивность 0 — фейковая МИС ничего не отправляет");
            return;
        }
        if (source.FileCount == 0)
        {
            logger.LogError("Нет CDA-файлов (*.xml) в {Folder} — отправлять нечего", settings.SourceFolder);
            return;
        }

        var interval = TimeSpan.FromMinutes(1 / settings.DocumentsPerMinute);
        logger.LogInformation("Фейковая МИС: {Count} файлов в {Folder}, {Rate} CDA/мин (раз в {Interval}) → {Url}",
            source.FileCount, settings.SourceFolder, settings.DocumentsPerMinute, interval, settings.ApiUrl);

        await Task.Delay(TimeSpan.FromSeconds(settings.StartDelaySeconds), stoppingToken);

        var sent = 0;
        var document = source.Next();
        while (!stoppingToken.IsCancellationRequested)
        {
            var outcome = await sender.SendAsync(document, stoppingToken);
            if (outcome == SendOutcome.Unavailable)
            {
                // приложение ещё не поднялось или перезапускается — тот же документ чуть позже
                await Task.Delay(UnavailableRetryDelay, stoppingToken);
                continue;
            }

            sent++;
            logger.LogInformation("#{Number} {MisCardId} ({Kind}, {Size} КБ): {Outcome}",
                sent, document.MisCardId, document.Kind, document.Content.Length / 1024, outcome);

            if (settings.MaxDocuments > 0 && sent >= settings.MaxDocuments)
            {
                logger.LogInformation("Отправлено {Count} — достигнут FakeMis:MaxDocuments, останавливаюсь", sent);
                return;
            }

            await Task.Delay(interval, stoppingToken);
            document = source.Next();
        }
    }
}
