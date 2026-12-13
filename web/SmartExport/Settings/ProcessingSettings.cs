using System.ComponentModel.DataAnnotations;

namespace SmartExport.Settings;

/// <summary>Настройки очереди и gRPC-сервиса разбора CDA.</summary>
public class ProcessingSettings
{
    public const string Section = "Processing";

    public bool Enabled { get; set; } = true;

    [Required]
    public string Address { get; set; } = "http://127.0.0.1:50051";

    [Range(1, 3600)]
    public int PollIntervalSeconds { get; set; } = 5;

    [Range(5, 3600)]
    public int TimeoutSeconds { get; set; } = 120;

    [Range(1, 20)]
    public int MaxAttempts { get; set; } = 3;

    [Range(1, 600)]
    public int RetryDelaySeconds { get; set; } = 30;
}
