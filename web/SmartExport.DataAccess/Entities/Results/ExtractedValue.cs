using SmartExport.DataAccess.Entities.Cards;

namespace SmartExport.DataAccess.Entities.Results;

/// <summary>Результат принадлежит либо версии CDA, либо конкретному приёму из неё.</summary>
public abstract class ExtractedValue : BaseEntity<long>
{
    public int? CdaFileId { get; set; }
    public CdaFile? CdaFile { get; set; }
    public int? EncounterId { get; set; }
    public CdaEncounter? Encounter { get; set; }
    public int CardId { get; set; }
}
