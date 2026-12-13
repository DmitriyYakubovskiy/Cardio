using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Identity.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore;
using SmartExport.DataAccess.Entities;
using SmartExport.DataAccess.Entities.Cards;
using SmartExport.DataAccess.Entities.Dictionary;
using SmartExport.DataAccess.Entities.Identity;
using SmartExport.DataAccess.Entities.Ingest;
using SmartExport.DataAccess.Entities.Results;

namespace SmartExport.DataAccess.Contexts;

public class AppDbContext : IdentityDbContext<User, IdentityRole<int>, int>
{
    public AppDbContext(DbContextOptions<AppDbContext> options) : base(options)
    {
    }

    public DbSet<Feature> Features => Set<Feature>();
    public DbSet<Card> Cards => Set<Card>();
    public DbSet<CdaFile> CdaFiles => Set<CdaFile>();
    public DbSet<CdaEncounter> CdaEncounters => Set<CdaEncounter>();
    public DbSet<IngestJob> IngestJobs => Set<IngestJob>();
    public DbSet<AnamnesisValue> AnamnesisValues => Set<AnamnesisValue>();
    public DbSet<LabMeasurement> LabMeasurements => Set<LabMeasurement>();

    protected override void OnModelCreating(ModelBuilder modelBuilder)
    {
        base.OnModelCreating(modelBuilder);
        modelBuilder.ApplyConfigurationsFromAssembly(typeof(AppDbContext).Assembly);
    }

    public override Task<int> SaveChangesAsync(CancellationToken cancellationToken = default)
    {
        SetTimestamps();
        return base.SaveChangesAsync(cancellationToken);
    }

    public override int SaveChanges()
    {
        SetTimestamps();
        return base.SaveChanges();
    }

    private void SetTimestamps()
    {
        var now = DateTime.UtcNow;
        foreach (var entry in ChangeTracker.Entries())
        {
            if (entry.Entity is not (BaseEntity<int> or BaseEntity<long>))
            {
                continue;
            }
            if (entry.State == EntityState.Added)
            {
                entry.Property(nameof(BaseEntity.CreatedAt)).CurrentValue = now;
            }
            if (entry.State is EntityState.Added or EntityState.Modified)
            {
                entry.Property(nameof(BaseEntity.UpdatedAt)).CurrentValue = now;
            }
        }
    }
}
