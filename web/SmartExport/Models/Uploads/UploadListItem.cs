using SmartExport.DataAccess.Enums;

namespace SmartExport.Models.Uploads;

public class UploadListItem
{
    public int FileId { get; set; }
    public string OriginalName { get; set; } = "";
    public string? PatientRef { get; set; }
    public DateOnly? AdmissionDate { get; set; }
    public ProcessingStatus Status { get; set; }
    public DateTime UploadedAt { get; set; }
    public DateTime? ProcessedAt { get; set; }
    public CdaSource Source { get; set; }
    public string? MisCardId { get; set; }

    /// <summary>Текст ошибки, доступный администратору.</summary>
    public string? Error { get; set; }
}
