using Moq;
using SmartExport.Common;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Dictionary;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Dictionary;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Models.Selections;
using SmartExport.Services.Selections;
using SmartExport.ViewModels.Selections;

namespace SmartExport.UnitTests;

public sealed class SelectionServiceTests
{
    private readonly Mock<IResultRepository> results = new(MockBehavior.Strict);
    private readonly Mock<IFeatureRepository> features = new(MockBehavior.Strict);

    [Fact]
    public async Task SEL_03_RejectsReversedDateRangeBeforeQueryingRepositories()
    {
        var service = new SelectionService(results.Object, features.Object);
        var input = new SelectionInput { Kind = "anamnesis", From = new(2023, 3, 2), To = new(2023, 3, 1) };

        var result = await service.BuildAsync(input);

        Assert.False(result.Success);
        Assert.Equal(ErrorKind.Validation, result.Error!.Kind);
        Assert.Equal("Неверный диапазон дат (дата начала должна быть раньше даты конца)",
            Assert.Single(result.Error.Errors[nameof(SelectionInput.From)]));
        results.VerifyNoOtherCalls();
        features.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task SEL_04_RejectsUnknownSelectionKindBeforeQueryingRepositories()
    {
        var service = new SelectionService(results.Object, features.Object);

        var result = await service.BuildAsync(new SelectionInput { Kind = "unknown" });

        Assert.False(result.Success);
        Assert.Equal(ErrorKind.Validation, result.Error!.Kind);
        Assert.Equal("Неизвестный вид выборки", Assert.Single(result.Error.Errors[nameof(SelectionInput.Kind)]));
        results.VerifyNoOtherCalls();
        features.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task SEL_01_LabTableUsesDictionaryOrderAndLeavesMissingCellsEmpty()
    {
        var time = new DateTime(2023, 3, 2, 10, 0, 0);
        results.Setup(repo => repo.ListLabSamplesAsync("oak", null, null, CancellationToken.None))
            .ReturnsAsync([
                new(11, time, new Dictionary<string, string> { ["Лейкоциты"] = "8.1", ["Комментарий"] = "Контрольная проба" },
                    new Dictionary<string, long> { ["Лейкоциты"] = 1, ["Комментарий"] = 3 }),
                new(12, time, new Dictionary<string, string> { ["Гемоглобин"] = "140" },
                    new Dictionary<string, long> { ["Гемоглобин"] = 2 }),
            ]);
        results.Setup(repo => repo.GetCardsByFileIdsAsync(It.IsAny<IReadOnlyCollection<int>>(), CancellationToken.None))
            .ReturnsAsync(new Dictionary<int, Card>
            {
                [11] = new() { Source = CdaSource.Mis, MisCardId = "CARD-1", PatientRef = "TEST-1" },
                [12] = new() { Source = CdaSource.Mis, MisCardId = "CARD-2", PatientRef = "TEST-2" },
            });
        features.Setup(repo => repo.ListByGroupAsync("lab", CancellationToken.None))
            .ReturnsAsync(new List<Feature>
            {
                new() { Code = "Гемоглобин", Name = "Концентрация гемоглобина", SortOrder = 1 },
                new() { Code = "Лейкоциты", Name = "Количество лейкоцитов", SortOrder = 2 },
            });
        var service = new SelectionService(results.Object, features.Object);

        var result = await service.BuildAsync(new SelectionInput { Kind = "lab:oak" });

        Assert.True(result.Success);
        var table = Assert.IsType<SelectionTable>(result.Value);
        Assert.Equal(["Пациент", "Карта", "Взятие", "Гемоглобин", "Лейкоциты", "Комментарий"], table.Columns);
        Assert.Equal("Концентрация гемоглобина", table.ColumnHints["Гемоглобин"]);
        Assert.Collection(table.Rows,
            row => Assert.Equal(["TEST-1", "CARD-1", "02.03.2023 10:00", "", "8.1", "Контрольная проба"], row),
            row => Assert.Equal(["TEST-2", "CARD-2", "02.03.2023 10:00", "140", "", ""], row));
    }

    [Fact]
    public async Task SEL_02_AnamnesisMapsValuesByFileAndUsesDictionaryOrder()
    {
        var first = new Card
        {
            Id = 5, Source = CdaSource.Mis, MisCardId = "CARD-1", PatientRef = "TEST-1",
            AdmissionDate = new(2023, 3, 2), DischargeDate = new(2023, 3, 4),
            Files = [new() { Id = 11, IsCurrent = true, Status = ProcessingStatus.Done }],
        };
        var second = new Card
        {
            Id = 6, Source = CdaSource.Mis, MisCardId = "CARD-2", PatientRef = "TEST-2",
            AdmissionDate = new(2023, 3, 1),
            Files = [new() { Id = 12, IsCurrent = true, Status = ProcessingStatus.Done }],
        };
        var from = new DateOnly(2023, 3, 1);
        var to = new DateOnly(2023, 3, 2);
        features.Setup(repo => repo.ListByGroupAsync("anamnesis", CancellationToken.None)).ReturnsAsync([
            new() { Code = "TEST-B", Name = "Второй показатель", SortOrder = 1 },
            new() { Code = "TEST-A", Name = "Первый показатель", SortOrder = 2 },
            new() { Code = "TEST-C", Name = "Показатель без значений", SortOrder = 3 },
        ]);
        results.Setup(repo => repo.ListCardsAsync(from, to, null, CancellationToken.None)).ReturnsAsync([first, second]);
        results.Setup(repo => repo.ListAnamnesisAsync(
                It.Is<IReadOnlyCollection<int>>(ids => ids.Count == 2 && ids.Contains(11) && ids.Contains(12)),
                CancellationToken.None))
            .ReturnsAsync(new Dictionary<int, Dictionary<string, string>>
            {
                [12] = new() { ["TEST-A"] = "0" },
                [11] = new() { ["TEST-B"] = "42", ["TEST-A"] = "7" },
            });
        var service = new SelectionService(results.Object, features.Object);

        var result = await service.BuildAsync(new SelectionInput { Kind = "anamnesis", From = from, To = to });

        Assert.True(result.Success);
        var table = Assert.IsType<SelectionTable>(result.Value);
        Assert.Equal(["Пациент", "Карта", "Поступление", "Выписка", "TEST-B", "TEST-A", "TEST-C"], table.Columns);
        Assert.Equal("Показатель без значений", table.ColumnHints["TEST-C"]);
        Assert.Collection(table.Rows,
            row => Assert.Equal(["TEST-1", "CARD-1", "02.03.2023", "04.03.2023", "42", "7", ""], row),
            row => Assert.Equal(["TEST-2", "CARD-2", "01.03.2023", "", "", "0", ""], row));
    }

    [Fact]
    public async Task SEL_05_LabTableWithSameDayBoundsIgnoresMeasurementsFromOtherSamples()
    {
        var date = new DateOnly(2023, 3, 2);
        var start = new DateTime(2023, 3, 2);
        var endExclusive = new DateTime(2023, 3, 3);
        var lastSampleTime = endExclusive.AddSeconds(-1);
        var card = new Card { Source = CdaSource.Mis, MisCardId = "CARD-1", PatientRef = "TEST-1" };
        results.Setup(repo => repo.ListLabSamplesAsync("oak", start, endExclusive, CancellationToken.None))
            .ReturnsAsync([
                new(11, lastSampleTime, new Dictionary<string, string> { ["TEST-IN-PERIOD"] = "0" },
                    new Dictionary<string, long> { ["TEST-IN-PERIOD"] = 1 }),
            ]);
        results.Setup(repo => repo.GetCardsByFileIdsAsync(It.IsAny<IReadOnlyCollection<int>>(), CancellationToken.None))
            .ReturnsAsync(new Dictionary<int, Card> { [11] = card });
        features.Setup(repo => repo.ListByGroupAsync("lab", CancellationToken.None)).ReturnsAsync([
            new() { Code = "TEST-OUTSIDE", Name = "Показатель из другой пробы", SortOrder = 1 },
            new() { Code = "TEST-IN-PERIOD", Name = "Показатель из выбранной пробы", SortOrder = 2 },
        ]);
        var service = new SelectionService(results.Object, features.Object);

        var result = await service.BuildAsync(new SelectionInput { Kind = "lab:oak", From = date, To = date });

        Assert.True(result.Success);
        results.Verify(repo => repo.ListLabSamplesAsync("oak", start, endExclusive, CancellationToken.None), Times.Once);
        var table = Assert.IsType<SelectionTable>(result.Value);
        Assert.Equal(["Пациент", "Карта", "Взятие", "TEST-IN-PERIOD"], table.Columns);
        Assert.Equal(["TEST-1", "CARD-1", "02.03.2023 23:59", "0"], Assert.Single(table.Rows));
    }
}
