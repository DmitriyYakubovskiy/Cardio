using SmartExport.DataAccess.Enums;

namespace SmartExport.Models.Uploads;

public class QueueSummary
{
    public Dictionary<ProcessingStatus, int> Files { get; set; } = new();
    public Dictionary<JobState, int> Jobs { get; set; } = new();
    public List<UploadListItem> RecentFiles { get; set; } = new();
}
