namespace SmartExport.Common;

public enum ErrorKind
{
    Validation,
    NotFound,
    Forbidden,
    Conflict,
    Unavailable,
}

/// <summary>Результат операции сервиса. Ожидаемые ситуации (не найдено, нет доступа, нельзя менять)
/// возвращаются результатом, а не исключением.</summary>
public sealed class Result
{
    public const string MainErrorKey = "mainError";

    public bool Success { get; }
    public ErrorKind? Kind { get; }
    public Dictionary<string, List<string>> Errors { get; } = new();

    private Result(bool success, ErrorKind? kind = null)
    {
        Success = success;
        Kind = kind;
    }

    public static Result Ok()
    {
        return new Result(true);
    }

    public static Result NotFound(string message = "Не найдено")
    {
        return Fail(ErrorKind.NotFound, message);
    }

    public static Result Forbidden(string message = "Нет доступа")
    {
        return Fail(ErrorKind.Forbidden, message);
    }

    public static Result Conflict(string message)
    {
        return Fail(ErrorKind.Conflict, message);
    }

    public static Result Invalid(string message, string field = MainErrorKey)
    {
        return Fail(ErrorKind.Validation, message, field);
    }

    public static Result Fail(ErrorKind kind, string message, string field = MainErrorKey)
    {
        var result = new Result(false, kind);
        result.Errors[field] = [message];
        return result;
    }

    /// <summary>Первое сообщение об ошибке — для показа пользователю.</summary>
    public string FirstError()
    {
        foreach (var messages in Errors.Values)
        {
            if (messages.Count > 0)
            {
                return messages[0];
            }
        }
        return "";
    }
}

public sealed class Result<T>
{
    public T? Value { get; private init; }
    public Result? Error { get; private init; }
    public bool Success => Error is null;

    public static Result<T> Ok(T value)
    {
        return new Result<T> { Value = value };
    }

    public static implicit operator Result<T>(Result failure)
    {
        return new Result<T> { Error = failure };
    }
}
