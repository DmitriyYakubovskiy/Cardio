using System.ComponentModel.DataAnnotations;

namespace SmartExport.ViewModels.Selections;

/// <summary>Параметры выборки из строки запроса.</summary>
public class SelectionInput
{
    /// <summary>«anamnesis», «lab:oak».</summary>
    [Display(Name = "Что выбрать")]
    public string? Kind { get; set; }

    [Display(Name = "С даты")]
    [DataType(DataType.Date)]
    public DateOnly? From { get; set; }

    [Display(Name = "По дату")]
    [DataType(DataType.Date)]
    public DateOnly? To { get; set; }
}
