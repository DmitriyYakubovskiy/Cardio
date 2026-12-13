using System.Security.Claims;

namespace SmartExport.Common;

/// <summary>Имена ролей — константы, а не строки по коду.</summary>
public static class Roles
{
    public const string Admin = "Администратор";
    public const string Researcher = "Исследователь";

    /// <summary>Для [Authorize(Roles = …)]: доступно исследователю и администратору.</summary>
    public const string AnyUser = Researcher + "," + Admin;
}

/// <summary>Текущий пользователь для сервисов. Строится из ClaimsPrincipal в одном месте.</summary>
public sealed record CurrentUser(int Id, bool IsAdmin);

public static class ClaimsPrincipalExtensions
{
    public static CurrentUser ToCurrentUser(this ClaimsPrincipal principal)
    {
        var id = int.Parse(principal.FindFirstValue(ClaimTypes.NameIdentifier)!);
        return new CurrentUser(id, principal.IsInRole(Roles.Admin));
    }
}
