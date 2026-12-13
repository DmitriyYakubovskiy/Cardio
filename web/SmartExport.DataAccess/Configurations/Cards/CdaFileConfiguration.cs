using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using SmartExport.DataAccess.Entities.Cards;

namespace SmartExport.DataAccess.Configurations.Cards;

public class CdaFileConfiguration : IEntityTypeConfiguration<CdaFile>
{
    public void Configure(EntityTypeBuilder<CdaFile> b)
    {
        b.ToTable("cda_files");
        b.HasKey(x => x.Id);

        b.Property(x => x.Sha256).HasMaxLength(64).IsRequired();
        b.Property(x => x.StoragePath).HasMaxLength(512).IsRequired();
        b.Property(x => x.OriginalName).HasMaxLength(256).IsRequired();
        b.Property(x => x.Status).HasConversion<int>();
        b.Property(x => x.Error).HasMaxLength(2000);


        b.HasIndex(x => new { x.CardId, x.Sha256 }).IsUnique();
        b.HasIndex(x => new { x.CardId, x.IsCurrent });
    }
}
