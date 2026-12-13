using Microsoft.EntityFrameworkCore;
using SmartExport.DataAccess.Contexts;
using SmartExport.DataAccess.Entities;

namespace SmartExport.DataAccess.Repositories;

/// <summary>Тонкая обёртка над DbContext: только данные, без бизнес-правил и проверки прав.
/// SaveChangesAsync вызывает сервис один раз в конце операции.</summary>
public class Repository<T, TKey> : IRepository<T, TKey> where T : BaseEntity<TKey>
{
    protected readonly AppDbContext Db;
    protected DbSet<T> Set => Db.Set<T>();

    public Repository(AppDbContext db)
    {
        Db = db;
    }

    public virtual Task<T?> GetByIdAsync(TKey id, CancellationToken ct = default)
    {
        return Set.FirstOrDefaultAsync(x => x.Id!.Equals(id), ct);
    }

    public virtual Task<List<T>> GetAllAsync(CancellationToken ct = default)
    {
        return Set.AsNoTracking().ToListAsync(ct);
    }

    public Task AddAsync(T entity, CancellationToken ct = default)
    {
        return Set.AddAsync(entity, ct).AsTask();
    }

    public void Remove(T entity)
    {
        Set.Remove(entity);
    }

    public Task SaveChangesAsync(CancellationToken ct = default)
    {
        return Db.SaveChangesAsync(ct);
    }
}

public class Repository<T> : Repository<T, int>, IRepository<T> where T : BaseEntity<int>
{
    public Repository(AppDbContext db) : base(db)
    {
    }
}
