using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using SmartExport.Common;
using SmartExport.Services.Uploads;

namespace SmartExport.Controllers.Admin;

/// <summary>Сводка для администратора: очередь, статусы разбора, последние файлы (в том числе от МИС).</summary>
[Route("admin")]
[Authorize(Roles = Roles.Admin)]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
public class DashboardController : Controller
{
    private readonly IUploadService uploads;

    public DashboardController(IUploadService uploads)
    {
        this.uploads = uploads;
    }

    /// <summary>Показать состояние очереди и последние файлы. Только для администратора.</summary>
    [HttpGet("")]
    public async Task<IActionResult> Index(CancellationToken ct)
    {
        var result = await uploads.GetQueueSummaryAsync(User.ToCurrentUser(), ct);
        if (!result.Success)
        {
            return result.Error!.ToPageError(this) ?? Forbid();
        }
        return View("~/Views/Admin/Dashboard/Index.cshtml", result.Value);
    }

    [HttpGet("files/{fileId:int}/results")]
    public IActionResult FileResults([FromRoute] int fileId) =>
        RedirectToRoute("DocumentDetails", new { fileId });

    /// <summary>Вернуть все задания с отказом в очередь. Только для администратора.</summary>
    [HttpPost("retry")]
    public Task<IActionResult> RetryAll(CancellationToken ct) => RetryAsync(null, ct);

    /// <summary>Повторить разбор указанной версии CDA. Только для администратора.</summary>
    [HttpPost("files/{fileId:int}/retry")]
    public Task<IActionResult> Retry([FromRoute] int fileId, CancellationToken ct) => RetryAsync(fileId, ct);

    private async Task<IActionResult> RetryAsync(int? fileId, CancellationToken ct)
    {
        var result = await uploads.RetryDeadAsync(User.ToCurrentUser(), fileId, ct);
        if (!result.Success)
        {
            TempData["Error"] = result.Error!.FirstError();
        }
        else if (result.Value == 0)
        {
            TempData["Message"] = "Заданий с отказом нет";
        }
        else
        {
            TempData["Message"] = $"Возвращено в очередь: {result.Value}";
        }
        return RedirectToAction(nameof(Index));
    }
}
