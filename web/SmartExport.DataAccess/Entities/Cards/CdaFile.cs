using SmartExport.DataAccess.Enums;

namespace SmartExport.DataAccess.Entities.Cards;

/// <summary>Версия CDA карты: оригинал на диске, хеш для идемпотентности, статус разбора.</summary>
public class CdaFile : BaseEntity
{
    public int CardId { get; set; }
    public Card? Card { get; set; }

    public string Sha256 { get; set; } = "";
    public string StoragePath { get; set; } = "";
    public string OriginalName { get; set; } = "";
    public long SizeBytes { get; set; }

    public ProcessingStatus Status { get; set; } = ProcessingStatus.Queued;

    /// <summary>Текст ошибки разбора — только для администратора и логов.</summary>
    public string? Error { get; set; }

    public DateTime? ProcessedAt { get; set; }

    /// <summary>Результаты выборок берутся только из текущей версии карты.</summary>
    public bool IsCurrent { get; set; } = true;

}
