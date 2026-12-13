using SmartExport.Grpc;
using SmartExport.Services.Processing;

namespace SmartExport.Mappings;

internal static class ExtractionGrpcMappings
{
    public static ExtractionOutput ToOutput(this ExtractReply reply) => new()
    {
        Patient = reply.HasPatient ? reply.Patient : null,
        Admission = reply.HasAdmission ? reply.Admission : null,
        Discharge = reply.HasDischarge ? reply.Discharge : null,
        Anamnesis = reply.Anamnesis.Select(ToItem).ToList(),
        Labs = reply.Labs.Select(ToItem).ToList(),
        Encounters = reply.Encounters.Select(visit => new EncounterItem
        {
            Key = visit.Key,
            Title = visit.Title,
            Date = visit.HasDate ? visit.Date : null,
            EffectiveTime = visit.HasEffectiveTime ? visit.EffectiveTime : null,
            Anamnesis = visit.Anamnesis.Select(ToItem).ToList(),
        }).ToList(),
    };

    private static AnamnesisItem ToItem(AnamnesisEntry entry) => new()
    {
        Feature = entry.Feature,
        Value = entry.Value,
        Method = entry.Method,
        Quote = entry.HasQuote ? entry.Quote : null,
        Conflict = entry.HasConflict ? entry.Conflict : null,
    };

    private static LabItem ToItem(LabEntry entry) => new()
    {
        Panel = entry.Panel,
        Section = entry.Section,
        SourceSection = entry.HasSourceSection ? entry.SourceSection : null,
        EncounterKey = entry.HasEncounterKey ? entry.EncounterKey : null,
        SampleTime = entry.HasSampleTime ? entry.SampleTime : null,
        Name = entry.Name,
        Code = entry.HasCode ? entry.Code : null,
        Value = entry.Value,
        Number = entry.HasNumber ? entry.Number : null,
        Unit = entry.HasUnit ? entry.Unit : null,
        Norm = entry.HasNorm ? entry.Norm : null,
        Flag = entry.HasFlag ? entry.Flag : null,
    };
}
