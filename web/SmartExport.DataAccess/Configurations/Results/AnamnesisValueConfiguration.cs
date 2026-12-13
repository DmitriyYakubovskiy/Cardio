using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using SmartExport.DataAccess.Entities.Results;

namespace SmartExport.DataAccess.Configurations.Results;

public class AnamnesisValueConfiguration : IEntityTypeConfiguration<AnamnesisValue>
{
    public void Configure(EntityTypeBuilder<AnamnesisValue> b)
    {
        b.ToTable("anamnesis_values", t => t.HasCheckConstraint("ck_anamnesis_values_owner",
            "num_nonnulls(cda_file_id, encounter_id) = 1"));
        b.HasKey(x => x.Id);

        b.Property(x => x.FeatureCode).HasMaxLength(64).IsRequired();
        b.Property(x => x.Value).HasMaxLength(256).IsRequired();
        b.Property(x => x.Method).HasMaxLength(32).IsRequired();
        b.Property(x => x.Quote).HasMaxLength(1000);
        b.Property(x => x.Conflict).HasMaxLength(1000);

        b.HasOne(x => x.CdaFile).WithMany().HasForeignKey(x => x.CdaFileId).OnDelete(DeleteBehavior.Cascade);
        b.HasOne(x => x.Encounter).WithMany().HasForeignKey(x => x.EncounterId).OnDelete(DeleteBehavior.Cascade);
        b.HasIndex(x => new { x.CdaFileId, x.FeatureCode });
    }
}
