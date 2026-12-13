using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using SmartExport.DataAccess.Entities.Results;

namespace SmartExport.DataAccess.Configurations.Results;

public class LabMeasurementConfiguration : IEntityTypeConfiguration<LabMeasurement>
{
    public void Configure(EntityTypeBuilder<LabMeasurement> b)
    {
        b.ToTable("lab_measurements", t => t.HasCheckConstraint("ck_lab_measurements_owner",
            "num_nonnulls(cda_file_id, encounter_id) = 1"));
        b.HasKey(x => x.Id);

        b.Property(x => x.Panel).HasMaxLength(64).IsRequired();
        b.Property(x => x.SectionTitle).HasMaxLength(256).IsRequired();
        b.Property(x => x.SampleTime).HasColumnType("timestamp without time zone");
        b.Property(x => x.Name).HasMaxLength(256).IsRequired();
        b.Property(x => x.Code).HasMaxLength(64);
        b.Property(x => x.Value).HasMaxLength(256).IsRequired();
        b.Property(x => x.Number).HasPrecision(18, 6);
        b.Property(x => x.Unit).HasMaxLength(64);
        b.Property(x => x.Norm).HasMaxLength(128);
        b.Property(x => x.Flag).HasMaxLength(32);

        b.HasOne(x => x.CdaFile).WithMany().HasForeignKey(x => x.CdaFileId).OnDelete(DeleteBehavior.Cascade);
        b.HasOne(x => x.Encounter).WithMany().HasForeignKey(x => x.EncounterId).OnDelete(DeleteBehavior.Cascade);
        b.HasIndex(x => new { x.CdaFileId, x.Panel });
        b.HasIndex(x => new { x.Panel, x.SampleTime });
    }
}
