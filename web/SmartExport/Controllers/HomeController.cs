using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using SmartExport.Common;

namespace SmartExport.Controllers;

[Route("")]
public class HomeController : Controller
{
    /// <summary>Стартовая страница по роли: администратору — сводка, исследователю — выборки.</summary>
    [Authorize(Roles = Roles.AnyUser)]
    [HttpGet("")]
    public IActionResult Index()
    {
        if (User.IsInRole(Roles.Admin))
        {
            return RedirectToAction("Index", "Dashboard");
        }
        return RedirectToAction("Index", "Selections");
    }

    [AllowAnonymous]
    [HttpGet("home/error")]
    [HttpPost("home/error")]
    [IgnoreAntiforgeryToken]
    [ApiExplorerSettings(IgnoreApi = true)]
    [ResponseCache(Duration = 0, Location = ResponseCacheLocation.None, NoStore = true)]
    public IActionResult Error()
    {
        return View();
    }
}
