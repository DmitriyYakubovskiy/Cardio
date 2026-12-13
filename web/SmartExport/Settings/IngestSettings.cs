using System.ComponentModel.DataAnnotations;

namespace SmartExport.Settings;

/// <summary>Приём CDA из МИС и загрузка пользователем.</summary>
public class IngestSettings
{
    public const string Section = "Ingest";
    public const int MaximumFileMegabytes = 200;

    /// <summary>Сервисный токен МИС-коннектора (заголовок X-Service-Token).</summary>
    [Required, MinLength(16)]
    public string ServiceToken { get; set; } = "";

    [Range(1, MaximumFileMegabytes)]
    public int MaxFileMegabytes { get; set; } = 30;
}
