using SmartExport.DataAccess.Enums;
using SmartExport.Models.Uploads;
using SmartExport.Services.Uploads;
using System.Globalization;

namespace SmartExport.ViewModels.Documents;

public sealed class DocumentFilters
{
    public string? Tab { get; set; }
    public string? Search { get; set; }
    public ProcessingStatus? Status { get; set; }
    public CdaSource? Source { get; set; }
    public int Page { get; set; } = 1;
    public bool Mine => Tab == "mine";

    public Dictionary<string, string> RouteValues(int? page = null) => new()
    {
        ["tab"] = Tab ?? "all",
        ["search"] = Search ?? "",
        ["status"] = Status?.ToString() ?? "",
        ["source"] = Source?.ToString() ?? "",
        ["page"] = (page ?? Page).ToString(CultureInfo.InvariantCulture),
    };

    public Dictionary<string, string> DocumentRouteValues(int fileId, string? encounterKey = null)
    {
        var values = RouteValues();
        values["fileId"] = fileId.ToString(CultureInfo.InvariantCulture);
        if (encounterKey is not null)
        {
            values["encounterKey"] = encounterKey;
        }
        return values;
    }
}

public sealed record DocumentsPageModel(DocumentFilters Filters, List<UploadListItem> Documents,
    int Pages, int Total, int MaxFileMegabytes);

public sealed record DocumentDetailsPage(DocumentFilters Filters, DocumentDetails Document);
