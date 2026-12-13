using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc;
using SmartExport.DataAccess.Entities.Identity;
using SmartExport.ViewModels.Account;

namespace SmartExport.Controllers;

[Route("account")]
public class AccountController : Controller
{
    private readonly SignInManager<User> signInManager;
    private readonly ILogger<AccountController> logger;

    public AccountController(SignInManager<User> signInManager, ILogger<AccountController> logger)
    {
        this.signInManager = signInManager;
        this.logger = logger;
    }

    /// <summary>Показать форму входа.</summary>
    [AllowAnonymous]
    [HttpGet("login")]
    public IActionResult Login(string? returnUrl = null)
    {
        ViewData["ReturnUrl"] = returnUrl;
        return View(new LoginInput());
    }

    /// <summary>Войти по email и паролю через форму с antiforgery-токеном.</summary>
    [AllowAnonymous]
    [HttpPost("login")]
    public async Task<IActionResult> Login([FromForm] LoginInput input, string? returnUrl = null)
    {
        ViewData["ReturnUrl"] = returnUrl;
        if (!ModelState.IsValid)
        {
            return View(input);
        }

        // блокировка после нескольких неудачных попыток — встроенная в Identity
        var result = await signInManager.PasswordSignInAsync(input.Email, input.Password, input.RememberMe, lockoutOnFailure: true);
        if (result.Succeeded)
        {
            logger.LogInformation("Вход: {Email}", input.Email);
            // переходим только по локальному адресу: защита от открытого редиректа
            if (!string.IsNullOrEmpty(returnUrl) && Url.IsLocalUrl(returnUrl))
            {
                return LocalRedirect(returnUrl);
            }
            return RedirectToAction("Index", "Home");
        }

        var message = result.IsLockedOut
            ? "Слишком много неудачных попыток. Попробуйте через несколько минут."
            : "Неверный email или пароль";
        ModelState.AddModelError(string.Empty, message);
        return View(input);
    }

    /// <summary>Завершить сеанс текущего пользователя.</summary>
    [Authorize]
    [HttpPost("logout")]
    public async Task<IActionResult> Logout()
    {
        await signInManager.SignOutAsync();
        return RedirectToAction(nameof(Login));
    }

    /// <summary>Показать сообщение об отсутствии доступа.</summary>
    [AllowAnonymous]
    [HttpGet("access-denied")]
    public IActionResult AccessDenied()
    {
        return View();
    }
}
