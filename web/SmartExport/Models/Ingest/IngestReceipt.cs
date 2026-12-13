namespace SmartExport.Models.Ingest;

/// <summary>Идентификатор принятой версии CDA и признак повторной отправки.</summary>
public sealed record IngestReceipt(int CdaFileId, bool AlreadyReceived);
