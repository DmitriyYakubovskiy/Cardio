using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Options;
using SmartExport.Common;
using SmartExport.Services.Ingest;
using SmartExport.Services.Uploads;
using SmartExport.Settings;
using SmartExport.ViewModels.Documents;

namespace SmartExport.Controllers;

/// <summary>Ручная загрузка CDA пользователем: файл попадает в ту же очередь, что и поток из МИС.</summary>
[Authorize(Roles = Roles.AnyUser)]
[Route("documents")]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
public class DocumentsController : Controller
{
    private readonly IIngestService ingest;
    private readonly IUploadService uploads;
    private readonly IngestSettings settings;

    public DocumentsController(IIngestService ingest, IUploadService uploads,
                             IOptions<IngestSettings> settings)
    {
        this.ingest = ingest;
        this.uploads = uploads;
        this.settings = settings.Value;
    }

    [HttpGet("")]
    public async Task<IActionResult> Index([FromQuery] DocumentFilters filters, CancellationToken ct)
    {
        return View(await BuildPageAsync(filters, ct));
    }

    [HttpGet("/uploads")]
    public IActionResult LegacyUploads() => RedirectToAction(nameof(Index), new { tab = "mine" });

    [Authorize(Roles = Roles.Admin)]
    [HttpGet("{fileId:int}", Name = "DocumentDetails")]
    [HttpGet("{fileId:int}/encounters/{encounterKey}", Name = "DocumentEncounter")]
    public async Task<IActionResult> Details([FromRoute] int fileId, [FromRoute] string? encounterKey,
        [FromQuery] DocumentFilters filters, CancellationToken ct)
    {
        var result = await uploads.GetDocumentAsync(User.ToCurrentUser(), fileId, encounterKey, ct);
        return result.Success
            ? View(new DocumentDetailsPage(Normalize(filters), result.Value!))
            : result.Error!.ToPageError(this) ?? NotFound();
    }

    /// <summary>Поставить CDA из формы текущего пользователя в очередь.</summary>
    [HttpPost("create", Name = "CreateDocument")]
    [HttpPost("/uploads/create")]
    public async Task<IActionResult> Create(IFormFile? file, CancellationToken ct)
    {
        if (file is null || file.Length == 0)
        {
            ModelState.AddModelError("file", "Выберите файл CDA (.xml)");
            return View(nameof(Index), await BuildPageAsync(new DocumentFilters { Tab = "mine" }, ct));
        }

        byte[] content;
        await using (var stream = file.OpenReadStream())
        using (var memory = new MemoryStream())
        {
            await stream.CopyToAsync(memory, ct);
            content = memory.ToArray();
        }

        var result = await ingest.AcceptUploadAsync(User.ToCurrentUser(), file.FileName, content, ct);
        if (!result.Success)
        {
            result.Error!.AddTo(ModelState);
            return View(nameof(Index), await BuildPageAsync(new DocumentFilters { Tab = "mine" }, ct));
        }

        TempData["Message"] = result.Value!.AlreadyReceived
            ? "Этот файл вы уже загружали — повторно в очередь не поставлен."
            : "Файл принят и поставлен в очередь на разбор.";
        return RedirectToAction(nameof(Index), new { tab = "mine" });
    }

    [HttpPost("{fileId:int}/delete")]
    public async Task<IActionResult> Delete([FromRoute] int fileId, [FromQuery] DocumentFilters filters,
        CancellationToken ct)
    {
        var result = await ingest.DeleteUploadAsync(User.ToCurrentUser(), fileId, ct);
        if (result.ToPageError(this) is { } error)
        {
            return error;
        }
        if (result.Success)
        {
            TempData["Message"] = "Загрузка и результаты обработки удалены.";
        }
        else
        {
            TempData["Error"] = result.FirstError();
        }
        filters.Tab = "mine";
        return RedirectToAction(nameof(Index), Normalize(filters).RouteValues());
    }

    private async Task<DocumentsPageModel> BuildPageAsync(DocumentFilters filters, CancellationToken ct)
    {
        Normalize(filters);
        var (rows, page, pages, total) = await uploads.ListDocumentsAsync(User.ToCurrentUser(),
            filters.Mine, filters.Search, filters.Status, filters.Source, filters.Page, ct);
        filters.Page = page;
        return new DocumentsPageModel(filters, rows, pages, total, settings.MaxFileMegabytes);
    }

    private DocumentFilters Normalize(DocumentFilters filters)
    {
        filters.Tab = User.IsInRole(Roles.Admin) && !filters.Mine ? "all" : "mine";
        filters.Search = filters.Search?.Trim();
        if (filters.Search is { Length: > 200 } search)
        {
            filters.Search = search[..200];
        }
        if (filters.Mine)
        {
            filters.Source = null;
        }
        return filters;
    }
}
