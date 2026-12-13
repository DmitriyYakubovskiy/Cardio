using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ModelBinding;

namespace SmartExport.Common;

public static class ResultExtensions
{
    /// <summary>Ошибки результата — в ModelState, чтобы форма показала их у полей и сверху.</summary>
    public static void AddTo(this Result result, ModelStateDictionary modelState)
    {
        foreach (var (field, messages) in result.Errors)
        {
            var key = field == Result.MainErrorKey ? string.Empty : field;
            foreach (var message in messages)
            {
                modelState.AddModelError(key, message);
            }
        }
    }

    /// <summary>Для API: результат -> HTTP-ответ без внутренних подробностей.</summary>
    public static IActionResult ToApiResult(this Result result, ControllerBase controller)
    {
        if (result.Success)
        {
            return controller.Ok();
        }
        var body = new { errors = result.Errors };
        return result.Kind switch
        {
            ErrorKind.NotFound => controller.NotFound(body),
            ErrorKind.Forbidden => controller.StatusCode(StatusCodes.Status403Forbidden, body),
            ErrorKind.Conflict => controller.Conflict(body),
            ErrorKind.Unavailable => controller.StatusCode(StatusCodes.Status503ServiceUnavailable, body),
            _ => controller.BadRequest(body),
        };
    }

    /// <summary>Для страниц: «не найдено» и «нет доступа» — стандартные ответы, остальное показывает форма.</summary>
    public static IActionResult? ToPageError(this Result result, Controller controller)
    {
        return result.Kind switch
        {
            ErrorKind.NotFound => controller.NotFound(),
            ErrorKind.Forbidden => controller.Forbid(),
            _ => null,
        };
    }
}
