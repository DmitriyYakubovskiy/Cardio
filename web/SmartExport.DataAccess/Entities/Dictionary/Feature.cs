namespace SmartExport.DataAccess.Entities.Dictionary;

/// <summary>Признак словаря исследования — колонка выборки (ИМТ, АГ_анамнез, Креатинин…).</summary>
public class Feature : BaseEntity
{
    public string Code { get; set; } = "";
    public string Name { get; set; } = "";

    /// <summary>Группа: «anamnesis» — «Таблица анамнез», «lab» — анализы.</summary>
    public string Group { get; set; } = "";

    /// <summary>Порядок колонки в выборке (как в словаре кардиоцентра).</summary>
    public int SortOrder { get; set; }
}
