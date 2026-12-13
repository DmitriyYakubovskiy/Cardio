using System.ComponentModel;
using System.Reflection;

namespace SmartExport.DataAccess.Extensions;

public static class EnumExtensions
{
    /// <summary>Текст из [Description] для показа пользователю. В коде значения сравниваем как enum, не как строки.</summary>
    public static string GetDescription(this Enum value)
    {
        var field = value.GetType().GetField(value.ToString());
        var attribute = field?.GetCustomAttribute<DescriptionAttribute>();
        return attribute?.Description ?? value.ToString();
    }
}
