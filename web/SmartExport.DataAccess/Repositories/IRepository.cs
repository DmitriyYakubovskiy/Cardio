using SmartExport.DataAccess.Entities;

namespace SmartExport.DataAccess.Repositories;

public interface IRepository<T, TKey> where T : BaseEntity<TKey>
{
    Task<T?> GetByIdAsync(TKey id, CancellationToken ct = default);
    Task<List<T>> GetAllAsync(CancellationToken ct = default);
    Task AddAsync(T entity, CancellationToken ct = default);
    void Remove(T entity);
    Task SaveChangesAsync(CancellationToken ct = default);
}

public interface IRepository<T> : IRepository<T, int> where T : BaseEntity<int>
{
}
