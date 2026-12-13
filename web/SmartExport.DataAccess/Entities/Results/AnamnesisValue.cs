namespace SmartExport.DataAccess.Entities.Results;

/// <summary>Колонка «Таблицы анамнез» для карты (ИМТ = 36.3, метод kv, цитата «ИМТ: 36,3»).</summary>
public class AnamnesisValue : ExtractedValue
{
    public string FeatureCode { get; set; } = "";
    public string Value { get; set; } = "";
    public string Method { get; set; } = "";
    public string? Quote { get; set; }
    public string? Conflict { get; set; }
}
