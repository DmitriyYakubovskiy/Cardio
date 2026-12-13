using Microsoft.EntityFrameworkCore;
using SmartExport.DataAccess.Contexts;
using SmartExport.DataAccess.Entities.Dictionary;

namespace SmartExport.DataAccess.Repositories.Dictionary;

public interface IFeatureRepository : IRepository<Feature>
{
    /// <summary>Поиск для подсказок: по коду или названию, без учёта регистра.</summary>
    Task<List<Feature>> SearchAsync(string term, int take, CancellationToken ct = default);

    Task<bool> ExistsAsync(string code, CancellationToken ct = default);

    Task<List<Feature>> ListByGroupAsync(string group, CancellationToken ct = default);

    Task<int> CountAsync(CancellationToken ct = default);
}

public class FeatureRepository : Repository<Feature>, IFeatureRepository
{
    public FeatureRepository(AppDbContext db) : base(db)
    {
    }

    public Task<List<Feature>> SearchAsync(string term, int take, CancellationToken ct = default)
    {
        var query = Set.AsNoTracking();
        if (!string.IsNullOrWhiteSpace(term))
        {
            var lowered = term.Trim().ToLower();
            query = query.Where(x => x.Code.ToLower().Contains(lowered) || x.Name.ToLower().Contains(lowered));
        }
        return query
            .OrderBy(x => x.Group)
            .ThenBy(x => x.SortOrder)
            .Take(Math.Clamp(take, 1, 100))
            .ToListAsync(ct);
    }

    public Task<bool> ExistsAsync(string code, CancellationToken ct = default)
    {
        return Set.AnyAsync(x => x.Code == code, ct);
    }

    public Task<List<Feature>> ListByGroupAsync(string group, CancellationToken ct = default)
    {
        return Set.AsNoTracking().Where(x => x.Group == group).OrderBy(x => x.SortOrder).ToListAsync(ct);
    }

    public Task<int> CountAsync(CancellationToken ct = default)
    {
        return Set.CountAsync(ct);
    }
}
