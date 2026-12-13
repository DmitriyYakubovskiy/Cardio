using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using SmartExport.DataAccess.Entities.Cards;

namespace SmartExport.DataAccess.Configurations.Cards;

public class CdaEncounterConfiguration : IEntityTypeConfiguration<CdaEncounter>
{
    public void Configure(EntityTypeBuilder<CdaEncounter> b)
    {
        b.ToTable("cda_encounters");
        b.HasKey(x => x.Id);
        b.HasOne(x => x.CdaFile).WithMany().HasForeignKey(x => x.CdaFileId).OnDelete(DeleteBehavior.Cascade);
        b.HasIndex(x => new { x.CdaFileId, x.SectionKey }).IsUnique();
    }
}
