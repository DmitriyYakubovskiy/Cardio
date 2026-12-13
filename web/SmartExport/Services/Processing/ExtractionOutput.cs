namespace SmartExport.Services.Processing;

/// <summary>Результаты разбора CDA для сохранения в PostgreSQL.</summary>
public class ExtractionOutput
{
    public string? Patient { get; set; }
    public string? Admission { get; set; }
    public string? Discharge { get; set; }
    public List<AnamnesisItem> Anamnesis { get; set; } = new();
    public List<LabItem> Labs { get; set; } = new();
    public List<EncounterItem> Encounters { get; set; } = new();
}

public class EncounterItem
{
    public string Key { get; set; } = "";
    public string Title { get; set; } = "";
    public string? Date { get; set; }
    public string? EffectiveTime { get; set; }
    public List<AnamnesisItem> Anamnesis { get; set; } = new();
}

public class AnamnesisItem
{
    public string Feature { get; set; } = "";
    public string Value { get; set; } = "";
    public string Method { get; set; } = "";
    public string? Quote { get; set; }
    public string? Conflict { get; set; }
}

public class LabItem
{
    public string Panel { get; set; } = "";
    public string Section { get; set; } = "";
    public string? SourceSection { get; set; }
    public string? EncounterKey { get; set; }
    public string? SampleTime { get; set; }
    public string Name { get; set; } = "";
    public string? Code { get; set; }
    public string Value { get; set; } = "";
    public double? Number { get; set; }
    public string? Unit { get; set; }
    public string? Norm { get; set; }
    public string? Flag { get; set; }
}
