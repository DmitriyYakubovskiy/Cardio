namespace SmartExport.Models.Selections;

/// <summary>Вариант в списке «Что выбрать».</summary>
public sealed record SelectionKindOption(string Kind, string Title);

/// <summary>Готовая таблица выборки: строка = карта (анамнез) или проба (анализы).</summary>
public class SelectionTable
{
    public string Title { get; set; } = "";
    public List<string> Columns { get; set; } = new();

    /// <summary>Подсказка к колонке (описание признака из словаря); ключ — название колонки.</summary>
    public Dictionary<string, string> ColumnHints { get; set; } = new();

    public List<List<string>> Rows { get; set; } = new();
    public int? TotalRowCount { get; set; }
}
