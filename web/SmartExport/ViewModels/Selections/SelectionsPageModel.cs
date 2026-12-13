using SmartExport.Models.Selections;

namespace SmartExport.ViewModels.Selections;

public class SelectionsPageModel
{
    public const int PreviewRows = 100;

    public SelectionInput Input { get; set; } = new();
    public List<SelectionKindOption> Kinds { get; set; } = new();
    public SelectionTable? Table { get; set; }
}
