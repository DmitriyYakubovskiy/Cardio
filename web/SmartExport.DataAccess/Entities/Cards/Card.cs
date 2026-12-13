using SmartExport.DataAccess.Entities.Identity;
using SmartExport.DataAccess.Enums;

namespace SmartExport.DataAccess.Entities.Cards;

/// <summary>Карта пациента. Из МИС приходит повторно при каждом изменении — версии лежат в Files.</summary>
public class Card : BaseEntity
{
    public CdaSource Source { get; set; }

    /// <summary>ID карты в МИС; у загруженных пользователем — null.</summary>
    public string? MisCardId { get; set; }

    /// <summary>Псевдоним пациента из CDA (PT-…). Пациентов отдельно не храним (ADR-002).</summary>
    public string? PatientRef { get; set; }

    public DateOnly? AdmissionDate { get; set; }
    public DateOnly? DischargeDate { get; set; }

    /// <summary>Кто загрузил (только для Source = Upload).</summary>
    public int? UploadedById { get; set; }
    public User? UploadedBy { get; set; }

    public List<CdaFile> Files { get; set; } = new();
}
