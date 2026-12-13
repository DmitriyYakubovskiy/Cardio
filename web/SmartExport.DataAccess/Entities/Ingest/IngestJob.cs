using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Enums;

namespace SmartExport.DataAccess.Entities.Ingest;

/// <summary>Задание очереди: разобрать версию CDA. Берётся воркером через SELECT … FOR UPDATE SKIP LOCKED.</summary>
public class IngestJob : BaseEntity<long>
{
    public int CdaFileId { get; set; }
    public CdaFile? CdaFile { get; set; }

    public CdaSource Source { get; set; }

    /// <summary>Загрузки пользователей идут раньше потока из МИС.</summary>
    public int Priority { get; set; }

    public JobState State { get; set; } = JobState.Ready;
    public int Attempts { get; set; }
    public DateTime AvailableAt { get; set; }
    public string? LockedBy { get; set; }
    public DateTime? LockedAt { get; set; }
    public string? LastError { get; set; }
}
