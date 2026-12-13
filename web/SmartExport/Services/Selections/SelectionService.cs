using System.Globalization;
using SmartExport.Common;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Dictionary;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Models.Selections;
using SmartExport.ViewModels.Selections;

namespace SmartExport.Services.Selections;

public interface ISelectionService
{
    Task<List<SelectionKindOption>> ListKindsAsync(CancellationToken ct = default);

    /// <summary>Таблица выборки по фильтру: период.</summary>
    Task<Result<SelectionTable>> BuildAsync(SelectionInput input, CancellationToken ct = default);
    Task<Result<SelectionTable>> BuildPreviewAsync(SelectionInput input, CancellationToken ct = default);
}

/// <summary>
/// Выборки из таблиц разбора:
///   анамнез — строка на карту, колонки = колонки «Таблицы анамнез»;
///   анализ  — строка на пробу (время взятия), колонки = коды словаря или названия из МИС;
/// Берутся только текущие (последние разобранные) версии карт.
/// </summary>
public class SelectionService : ISelectionService
{
    public const string AnamnesisKind = "anamnesis";
    public const string EncounterAnamnesisKind = "anamnesis-encounters";
    public const string LabPrefix = "lab:";

    // Названия видов анализов — как в tools/extraction/labs/panels.py
    private static readonly Dictionary<string, string> PanelTitles = new()
    {
        ["oak"] = "Общий анализ крови",
        ["biochemistry"] = "Биохимическое исследование крови",
        ["coagulation"] = "Коагулограмма",
        ["acid_base"] = "Кислотно-щелочное состояние",
        ["urinalysis"] = "Общий анализ мочи",
        ["nechiporenko"] = "Моча по Нечипоренко",
        ["urine_albumin"] = "Альбумин в моче",
        ["hormones"] = "Гормоны и маркёры",
        ["hba1c"] = "Гликированный гемоглобин",
        ["glucose_profile"] = "Глюкоза крови по часам",
        ["glucose_tolerance"] = "Тест толерантности к глюкозе",
        ["blood_group"] = "Группа крови и резус-фактор",
        ["hepatitis_b"] = "Гепатит B",
        ["hepatitis_c"] = "Гепатит C",
        ["syphilis"] = "Реакция микропреципитации на сифилис",
        ["covid"] = "Covid-19: ПЦР и экспресс-тесты",
        ["platelet_aggregation"] = "Агрегация тромбоцитов",
        ["clotting_time"] = "Свёртываемость крови",
        ["other"] = "Прочие анализы",
    };

    private const string PatientColumn = "Пациент";
    private const string CardColumn = "Карта";
    private const string AdmissionColumn = "Поступление";
    private const string DischargeColumn = "Выписка";
    private const string SampleColumn = "Взятие";

    private readonly IResultRepository results;
    private readonly IFeatureRepository features;

    public SelectionService(IResultRepository results, IFeatureRepository features)
    {
        this.results = results;
        this.features = features;
    }

    public async Task<List<SelectionKindOption>> ListKindsAsync(CancellationToken ct = default)
    {
        var options = new List<SelectionKindOption>
        {
            new(AnamnesisKind, "Анамнез"),
            new(EncounterAnamnesisKind, "Анамнез по приёмам"),
        };

        foreach (var panel in await results.ListPanelsAsync(ct))
        {
            options.Add(new SelectionKindOption(LabPrefix + panel, "Анализ: " + PanelTitle(panel)));
        }

        return options;
    }

    public Task<Result<SelectionTable>> BuildAsync(SelectionInput input, CancellationToken ct = default) =>
        BuildAsync(input, null, ct);

    public Task<Result<SelectionTable>> BuildPreviewAsync(SelectionInput input, CancellationToken ct = default) =>
        BuildAsync(input, SelectionsPageModel.PreviewRows, ct);

    private async Task<Result<SelectionTable>> BuildAsync(SelectionInput input, int? rowLimit, CancellationToken ct)
    {
        if (input.From is { } from && input.To is { } to && from > to)
        {
            return Result.Invalid("Неверный диапазон дат (дата начала должна быть раньше даты конца)", nameof(input.From));
        }
        var kind = input.Kind ?? AnamnesisKind;

        if (kind == AnamnesisKind)
        {
            return Result<SelectionTable>.Ok(await BuildAnamnesisAsync(input.From, input.To, rowLimit, ct));
        }
        if (kind == EncounterAnamnesisKind)
        {
            return Result<SelectionTable>.Ok(await BuildEncounterAnamnesisAsync(input.From, input.To, rowLimit, ct));
        }
        if (kind.StartsWith(LabPrefix, StringComparison.Ordinal))
        {
            var panel = kind[LabPrefix.Length..];
            return Result<SelectionTable>.Ok(await BuildLabAsync(panel, input.From, input.To, ct));
        }
        return Result.Invalid("Неизвестный вид выборки", nameof(input.Kind));
    }

    // ------------------------------------------------------------------ анамнез
    private async Task<SelectionTable> BuildAnamnesisAsync(DateOnly? from, DateOnly? to, int? rowLimit, CancellationToken ct)
    {
        var table = new SelectionTable { Title = "Анамнез" };
        table.Columns.AddRange([PatientColumn, CardColumn, AdmissionColumn, DischargeColumn]);

        var featureList = await features.ListByGroupAsync("anamnesis", ct);
        foreach (var feature in featureList)
        {
            table.Columns.Add(feature.Code);
            table.ColumnHints[feature.Code] = feature.Name;
        }

        var cards = await results.ListCardsAsync(from, to, rowLimit, ct);
        if (cards.Count == rowLimit)
        {
            table.TotalRowCount = Math.Max(cards.Count, await results.CountCardsAsync(from, to, ct));
        }
        var fileIds = cards.Select(card => card.Files[0].Id).ToArray();
        var valuesByFile = await results.ListAnamnesisAsync(fileIds, ct);

        foreach (var card in cards)
        {
            valuesByFile.TryGetValue(card.Files[0].Id, out var values);
            var row = new List<string> { card.PatientRef ?? "", CardName(card), FormatDate(card.AdmissionDate), FormatDate(card.DischargeDate) };
            foreach (var feature in featureList)
            {
                row.Add(values is not null && values.TryGetValue(feature.Code, out var value) ? value : "");
            }
            table.Rows.Add(row);
        }
        return table;
    }

    private async Task<SelectionTable> BuildEncounterAnamnesisAsync(DateOnly? from, DateOnly? to,
                                                                      int? rowLimit, CancellationToken ct)
    {
        var table = new SelectionTable { Title = "Анамнез по приёмам" };
        table.Columns.AddRange([PatientColumn, CardColumn, "Приём", "Дата и время приёма"]);

        var featureList = await features.ListByGroupAsync("anamnesis", ct);
        foreach (var feature in featureList)
        {
            table.Columns.Add(feature.Code);
            table.ColumnHints[feature.Code] = feature.Name;
        }

        var (rows, total) = await results.ListEncounterAnamnesisAsync(from, to, rowLimit, ct);
        var cards = await results.GetCardsByFileIdsAsync(rows.Select(row => row.CdaFileId).Distinct().ToArray(), ct);
        table.TotalRowCount = total;
        foreach (var result in rows)
        {
            cards.TryGetValue(result.CdaFileId, out var card);
            var when = FormatDate(result.Date);
            if (result.EffectiveTime is { Length: >= 12 } stamp && stamp[..12].All(char.IsDigit))
            {
                when += $" {stamp[8..10]}:{stamp[10..12]}";
            }
            var row = new List<string> { card?.PatientRef ?? "", card is null ? "" : CardName(card), result.Title, when };
            foreach (var feature in featureList)
            {
                row.Add(result.Values.TryGetValue(feature.Code, out var value) ? value : "");
            }
            table.Rows.Add(row);
        }
        return table;
    }

    // ------------------------------------------------------------------ анализы
    private async Task<SelectionTable> BuildLabAsync(string panel, DateOnly? from, DateOnly? to, CancellationToken ct)
    {
        var table = new SelectionTable { Title = PanelTitle(panel) };
        var samples = await results.ListLabSamplesAsync(panel, StartOf(from), EndOf(to), ct);
        var fileIds = samples.Select(sample => sample.CdaFileId).Distinct().ToArray();
        var cards = await results.GetCardsByFileIdsAsync(fileIds, ct);

        var columnOrder = new Dictionary<string, long>();
        foreach (var sample in samples)
        {
            foreach (var (column, position) in sample.ColumnOrder)
            {
                if (!columnOrder.TryGetValue(column, out var first) || position < first)
                {
                    columnOrder[column] = position;
                }
            }
        }

        var seenColumns = columnOrder.OrderBy(x => x.Value).Select(x => x.Key).ToList();
        var columns = await OrderLabColumnsAsync(seenColumns, table, ct);
        table.Columns.AddRange([PatientColumn, CardColumn, SampleColumn]);
        table.Columns.AddRange(columns);

        foreach (var sample in samples)
        {
            cards.TryGetValue(sample.CdaFileId, out var card);
            var row = new List<string> { card?.PatientRef ?? "", card is null ? "" : CardName(card), FormatDateTime(sample.SampleTime) };
            foreach (var column in columns)
            {
                row.Add(sample.Values.TryGetValue(column, out var value) ? value : "");
            }
            table.Rows.Add(row);
        }
        return table;
    }

    /// <summary>Коды словаря — в порядке словаря, остальные показатели — в порядке появления.</summary>
    private async Task<List<string>> OrderLabColumnsAsync(List<string> seenColumns, SelectionTable table, CancellationToken ct)
    {
        var ordered = new List<string>();
        foreach (var feature in await features.ListByGroupAsync("lab", ct))
        {
            if (seenColumns.Contains(feature.Code))
            {
                ordered.Add(feature.Code);
                table.ColumnHints[feature.Code] = feature.Name;
            }
        }
        foreach (var column in seenColumns)
        {
            if (!ordered.Contains(column))
            {
                ordered.Add(column);
            }
        }
        return ordered;
    }

    // ------------------------------------------------------------------ вспомогательное
    public static string PanelTitle(string panel)
    {
        return PanelTitles.TryGetValue(panel, out var title) ? title : panel;
    }

    private static string CardName(Card card)
    {
        return card.Source == CdaSource.Mis ? card.MisCardId ?? "" : $"загрузка №{card.Id}";
    }

    private static DateTime? StartOf(DateOnly? date)
    {
        return date?.ToDateTime(TimeOnly.MinValue);
    }

    /// <summary>«По дату» включительно: всё раньше начала следующего дня.</summary>
    private static DateTime? EndOf(DateOnly? date)
    {
        return date?.AddDays(1).ToDateTime(TimeOnly.MinValue);
    }

    private static string FormatDate(DateOnly? date)
    {
        return date?.ToString("dd.MM.yyyy", CultureInfo.InvariantCulture) ?? "";
    }

    private static string FormatDateTime(DateTime? value)
    {
        if (value is not { } time)
        {
            return "";
        }
        return time.TimeOfDay == TimeSpan.Zero
            ? time.ToString("dd.MM.yyyy", CultureInfo.InvariantCulture)
            : time.ToString("dd.MM.yyyy HH:mm", CultureInfo.InvariantCulture);
    }

}
