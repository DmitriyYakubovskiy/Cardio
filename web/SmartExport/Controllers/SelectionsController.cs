using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using SmartExport.Common;
using SmartExport.Services.Selections;
using SmartExport.ViewModels.Selections;

namespace SmartExport.Controllers;

/// <summary>Выборки из результатов разбора с фильтром по датам и выгрузкой CSV/XLSX.</summary>
[Route("selections")]
[Authorize(Roles = Roles.AnyUser)]
[ResponseCache(NoStore = true, Location = ResponseCacheLocation.None)]
public class SelectionsController : Controller
{
    private const string CsvFormat = "csv";
    private const string XlsxFormat = "xlsx";

    private readonly ISelectionService selections;
    private readonly ISelectionExporter exporter;
    private readonly ILogger<SelectionsController> logger;

    public SelectionsController(ISelectionService selections, ISelectionExporter exporter, ILogger<SelectionsController> logger)
    {
        this.selections = selections;
        this.exporter = exporter;
        this.logger = logger;
    }

    /// <summary>Показать доступные выборки и данные за выбранный период.</summary>
    [HttpGet("")]
    public async Task<IActionResult> Index([FromQuery] SelectionInput input, CancellationToken ct)
    {
        var page = new SelectionsPageModel { Input = input, Kinds = await selections.ListKindsAsync(ct) };
        if (input.Kind is null || !ModelState.IsValid)
        {
            return View(page);   // первый заход или ошибка в фильтре — только форма
        }

        var result = await selections.BuildPreviewAsync(input, ct);
        if (!result.Success)
        {
            result.Error!.AddTo(ModelState);
            return View(page);
        }
        page.Table = result.Value;
        return View(page);
    }

    /// <summary>Выгрузка — с теми же фильтрами. Персональные данные: в кэш браузера и прокси не попадает.</summary>
    [HttpGet("export")]
    public async Task<IActionResult> Export([FromQuery] SelectionInput input, string format, CancellationToken ct)
    {
        if (!ModelState.IsValid || (format != CsvFormat && format != XlsxFormat))
        {
            return BadRequest();
        }
        var result = await selections.BuildAsync(input, ct);
        if (!result.Success)
        {
            return result.Error!.ToApiResult(this);
        }

        var table = result.Value!;
        logger.LogInformation("Выгрузка {Kind} пользователем {UserId}: {Rows} строк, {Format}",
            input.Kind, User.ToCurrentUser().Id, table.Rows.Count, format);   // журнал выгрузок (ПДн)

        var fileName = $"vyborka_{DateTime.Now:yyyyMMdd_HHmm}.{format}";
        if (format == CsvFormat)
        {
            return File(exporter.ToCsv(table), "text/csv; charset=utf-8", fileName);
        }
        return File(exporter.ToXlsx(table), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", fileName);
    }
}
