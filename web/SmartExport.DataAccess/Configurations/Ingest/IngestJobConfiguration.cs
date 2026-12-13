using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using SmartExport.DataAccess.Entities.Ingest;

namespace SmartExport.DataAccess.Configurations.Ingest;

public class IngestJobConfiguration : IEntityTypeConfiguration<IngestJob>
{
    public void Configure(EntityTypeBuilder<IngestJob> b)
    {
        b.ToTable("ingest_jobs");
        b.HasKey(x => x.Id);

        b.Property(x => x.Source).HasConversion<int>();
        b.Property(x => x.State).HasConversion<int>();
        b.Property(x => x.LockedBy).HasMaxLength(128);
        b.Property(x => x.LastError).HasMaxLength(2000);

        b.HasOne(x => x.CdaFile).WithMany().HasForeignKey(x => x.CdaFileId).OnDelete(DeleteBehavior.Cascade);

        // выборка следующего задания: WHERE state = Ready AND available_at <= now ORDER BY priority DESC, id
        b.HasIndex(x => new { x.State, x.Priority, x.AvailableAt });
    }
}
