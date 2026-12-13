namespace SmartExport.DataAccess.Entities.Cards;

public class CdaEncounter : BaseEntity
{
    public int CdaFileId { get; set; }
    public CdaFile? CdaFile { get; set; }
    public string SectionKey { get; set; } = "";
    public string Title { get; set; } = "";
    public DateOnly? Date { get; set; }
    public string? EffectiveTime { get; set; }
}
