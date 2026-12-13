using SmartExport.DataAccess.Repositories.Dictionary;
using SmartExport.Models.Features;

namespace SmartExport.Services.Features;

public interface IFeatureService
{
    /// <summary>Подсказки для поля «Признак словаря»: по коду или названию.</summary>
    Task<List<FeatureSuggestion>> SuggestAsync(string? term, int take, CancellationToken ct = default);
}

public class FeatureService : IFeatureService
{
    private readonly IFeatureRepository features;

    public FeatureService(IFeatureRepository features)
    {
        this.features = features;
    }

    public async Task<List<FeatureSuggestion>> SuggestAsync(string? term, int take, CancellationToken ct = default)
    {
        var result = new List<FeatureSuggestion>();
        foreach (var feature in await features.SearchAsync(term ?? "", take, ct))
        {
            result.Add(new FeatureSuggestion(feature.Code, feature.Name, feature.Group));
        }
        return result;
    }
}
