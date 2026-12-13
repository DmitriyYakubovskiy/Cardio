using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using SmartExport.DataAccess.Entities.Cards;

namespace SmartExport.DataAccess.Configurations.Cards;

public class CardConfiguration : IEntityTypeConfiguration<Card>
{
    public void Configure(EntityTypeBuilder<Card> b)
    {
        b.ToTable("cards");
        b.HasKey(x => x.Id);

        b.Property(x => x.Source).HasConversion<int>();
        b.Property(x => x.MisCardId).HasMaxLength(128);
        b.Property(x => x.PatientRef).HasMaxLength(64);

        b.HasOne(x => x.UploadedBy).WithMany().HasForeignKey(x => x.UploadedById).OnDelete(DeleteBehavior.Restrict);
        b.HasMany(x => x.Files).WithOne(x => x.Card).HasForeignKey(x => x.CardId).OnDelete(DeleteBehavior.Cascade);

        // одна карта МИС — одна строка; у загрузок MisCardId = null, уникальность на них не действует
        b.HasIndex(x => new { x.Source, x.MisCardId }).IsUnique();
        b.HasIndex(x => x.UploadedById);
        b.HasIndex(x => x.AdmissionDate);
    }
}
