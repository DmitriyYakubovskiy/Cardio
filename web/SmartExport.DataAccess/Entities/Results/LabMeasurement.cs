namespace SmartExport.DataAccess.Entities.Results;

/// <summary>Одно измерение анализа (Креатинин 90.7 мкмоль/л, взятие 23.01.2023 12:14).</summary>
public class LabMeasurement : ExtractedValue
{
    public string Panel { get; set; } = "";
    public string SectionTitle { get; set; } = "";
    public string? SourceSection { get; set; }
    public DateTime? SampleTime { get; set; }
    public string Name { get; set; } = "";
    public string? Code { get; set; }
    public string Value { get; set; } = "";
    public decimal? Number { get; set; }
    public string? Unit { get; set; }
    public string? Norm { get; set; }
    public string? Flag { get; set; }
}
