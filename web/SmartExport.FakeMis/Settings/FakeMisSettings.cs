using System.ComponentModel.DataAnnotations;

namespace SmartExport.FakeMis.Settings;

/// <summary>
/// Фейковая МИС: по таймеру «выписывает» карты и отправляет их CDA в «Умную выгрузку»,
/// как это будет делать модуль внутри настоящей МИС (ADR-005).
/// </summary>
public class FakeMisSettings
{
    public const string Section = "FakeMis";

    /// <summary>Адрес приёма CDA, например http://app:8080/api/ingest/cda.</summary>
    [Required, Url]
    public string ApiUrl { get; set; } = "";

    /// <summary>Сервисный токен — тот же, что Ingest:ServiceToken в приложении.</summary>
    [Required, MinLength(16)]
    public string ServiceToken { get; set; } = "";

    /// <summary>Папка с CDA-файлами, из которых МИС берёт «карты».</summary>
    [Required]
    public string SourceFolder { get; set; } = "";

    /// <summary>Интенсивность: сколько CDA в минуту отправлять. 0 — МИС молчит.</summary>
    [Range(0, 6000)]
    public double DocumentsPerMinute { get; set; } = 6;

    /// <summary>Доля отправок, которые обновляют уже отправленную карту (врач дописал карту — новая версия CDA).</summary>
    [Range(0, 1)]
    public double UpdateShare { get; set; } = 0.2;

    /// <summary>Доля повторов того же самого файла (МИС переотправила событие) — приложение должно ответить «уже принят».</summary>
    [Range(0, 1)]
    public double DuplicateShare { get; set; } = 0.05;

    /// <summary>Сколько всего отправить; 0 — без ограничения.</summary>
    [Range(0, int.MaxValue)]
    public int MaxDocuments { get; set; }

    /// <summary>Пауза перед первой отправкой: дать приложению подняться.</summary>
    [Range(0, 600)]
    public int StartDelaySeconds { get; set; } = 10;

    /// <summary>Префикс номера карты в МИС: карта «MIS-17» — из файла 17.xml.</summary>
    public string CardIdPrefix { get; set; } = "MIS-";
}
