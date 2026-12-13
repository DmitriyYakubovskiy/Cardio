using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using SmartExport.Common;
using SmartExport.Services.Features;

namespace SmartExport.Controllers.Admin;

/// <summary>Словарь признаков: просмотр, поиск и подсказки.</summary>
[Route("admin/features")]
[Authorize(Roles = Roles.Admin)]
public class FeaturesController : Controller
{
    private const int PageLimit = 100;
    private const int SuggestLimit = 15;

    private readonly IFeatureService features;

    public FeaturesController(IFeatureService features)
    {
        this.features = features;
    }

    /// <summary>Показать словарь признаков и результаты поиска. Только для администратора.</summary>
    [HttpGet("")]
    public async Task<IActionResult> Index(string? q, CancellationToken ct)
    {
        ViewData["Query"] = q;
        return View("~/Views/Admin/Features/Index.cshtml", await features.SuggestAsync(q, PageLimit, ct));
    }

    /// <summary>JSON для автоподсказки: [{code, name, group}].</summary>
    [HttpGet("suggest")]
    public async Task<IActionResult> Suggest(string? q, CancellationToken ct)
    {
        return Json(await features.SuggestAsync(q, SuggestLimit, ct));
    }
}
