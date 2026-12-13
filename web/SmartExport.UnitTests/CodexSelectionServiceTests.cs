using Moq;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Enums;
using SmartExport.DataAccess.Repositories.Dictionary;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Models.Selections;
using SmartExport.Services.Selections;
using SmartExport.ViewModels.Selections;

namespace SmartExport.UnitTests;

public sealed class CodexSelectionServiceTests
{
    [Fact]
    public async Task SEL_06_LabTableKeepsTwoSamplesFromSameFileSeparate()
    {
        const int fileId = 211;
        var morning = new DateTime(2024, 3, 2, 8, 15, 0);
        var afternoon = new DateTime(2024, 3, 2, 14, 30, 0);
        var card = new Card { Source = CdaSource.Mis, MisCardId = "CODEX-CARD", PatientRef = "CODEX-211" };
        var results = new Mock<IResultRepository>(MockBehavior.Strict);
        var features = new Mock<IFeatureRepository>(MockBehavior.Strict);
        results.Setup(repo => repo.ListLabSamplesAsync("oak", null, null, CancellationToken.None))
            .ReturnsAsync([
                new(fileId, afternoon, new Dictionary<string, string> { ["TEST-A"] = "20" },
                    new Dictionary<string, long> { ["TEST-A"] = 2 }),
                new(fileId, morning, new Dictionary<string, string> { ["TEST-A"] = "10", ["TEST-B"] = "Утренняя проба" },
                    new Dictionary<string, long> { ["TEST-A"] = 1, ["TEST-B"] = 3 }),
            ]);
        results.Setup(repo => repo.GetCardsByFileIdsAsync(
                It.Is<IReadOnlyCollection<int>>(ids => ids.Count == 1 && ids.Contains(fileId)),
                CancellationToken.None))
            .ReturnsAsync(new Dictionary<int, Card> { [fileId] = card });
        features.Setup(repo => repo.ListByGroupAsync("lab", CancellationToken.None)).ReturnsAsync([
            new() { Code = "TEST-A", Name = "Контрольный показатель" },
            new() { Code = "TEST-B", Name = "Комментарий" },
        ]);
        var service = new SelectionService(results.Object, features.Object);

        var result = await service.BuildAsync(new SelectionInput { Kind = "lab:oak" });

        Assert.True(result.Success);
        var table = Assert.IsType<SelectionTable>(result.Value);
        Assert.Equal(["Пациент", "Карта", "Взятие", "TEST-A", "TEST-B"], table.Columns);
        Assert.Collection(table.Rows,
            row => Assert.Equal(["CODEX-211", "CODEX-CARD", "02.03.2024 14:30", "20", ""], row),
            row => Assert.Equal(["CODEX-211", "CODEX-CARD", "02.03.2024 08:15", "10", "Утренняя проба"], row));
        results.VerifyAll();
    }
}
