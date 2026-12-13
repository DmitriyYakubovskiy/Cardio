using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using SmartExport.DataAccess.Entities.Dictionary;

namespace SmartExport.DataAccess.Configurations.Dictionary;

public class FeatureConfiguration : IEntityTypeConfiguration<Feature>
{
    public void Configure(EntityTypeBuilder<Feature> b)
    {
        b.ToTable("features");
        b.HasKey(x => x.Id);

        b.Property(x => x.Code).HasMaxLength(64).IsRequired();
        b.Property(x => x.Name).HasMaxLength(512).IsRequired();
        b.Property(x => x.Group).HasMaxLength(32).IsRequired();

        b.HasIndex(x => x.Code).IsUnique();
        b.HasIndex(x => new { x.Group, x.SortOrder });
    }
}
