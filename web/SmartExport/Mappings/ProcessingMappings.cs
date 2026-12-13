using System.Globalization;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Results;
using SmartExport.Services.Processing;

namespace SmartExport.Mappings;

/// <summary>Преобразование JSON обработчика в сущности результатов.</summary>
public static class ProcessingMappings
{
    private const int ValueMaxLength = 256;
    private const int LongTextMaxLength = 1000;

    public static AnamnesisValue ToEntity(this AnamnesisItem item, int cdaFileId, int cardId, CdaEncounter? encounter = null)
    {
        return new AnamnesisValue
        {
            CdaFileId = encounter is null ? cdaFileId : null,
            Encounter = encounter,
            CardId = cardId,
            FeatureCode = item.Feature,
            Value = Cut(item.Value, ValueMaxLength),
            Method = Cut(item.Method, 32),
            Quote = CutOrNull(item.Quote, LongTextMaxLength),
            Conflict = CutOrNull(item.Conflict, LongTextMaxLength),
        };
    }

    public static LabMeasurement ToEntity(this LabItem item, int cdaFileId, int cardId, CdaEncounter? encounter = null)
    {
        return new LabMeasurement
        {
            CdaFileId = encounter is null ? cdaFileId : null,
            Encounter = encounter,
            CardId = cardId,
            Panel = item.Panel,
            SectionTitle = Cut(item.Section, 256),
            SourceSection = item.SourceSection,
            SampleTime = ParseSampleTime(item.SampleTime),
            Name = Cut(item.Name, 256),
            Code = string.IsNullOrEmpty(item.Code) ? null : item.Code,
            Value = Cut(item.Value, ValueMaxLength),
            Number = item.Number is { } number ? (decimal)number : null,
            Unit = CutOrNull(item.Unit, 64),
            Norm = CutOrNull(item.Norm, 128),
            Flag = CutOrNull(item.Flag, 32),
        };
    }

    /// <summary>Дата и время взятия пробы в местном времени МИС.</summary>
    public static DateTime? ParseSampleTime(string? text)
    {
        if (string.IsNullOrWhiteSpace(text))
        {
            return null;
        }
        string[] formats = ["yyyy-MM-dd HH:mm:ss", "yyyy-MM-dd"];
        if (DateTime.TryParseExact(text, formats, CultureInfo.InvariantCulture, DateTimeStyles.None, out var value))
        {
            return DateTime.SpecifyKind(value, DateTimeKind.Unspecified);
        }
        return null;
    }

    public static DateOnly? ParseDate(string? text)
    {
        if (DateOnly.TryParseExact(text, "yyyy-MM-dd", CultureInfo.InvariantCulture, DateTimeStyles.None, out var value))
        {
            return value;
        }
        return null;
    }

    private static string Cut(string? text, int maxLength)
    {
        text ??= "";
        return text.Length > maxLength ? text[..maxLength] : text;
    }

    private static string? CutOrNull(string? text, int maxLength)
    {
        if (string.IsNullOrEmpty(text))
        {
            return null;
        }
        return Cut(text, maxLength);
    }
}
