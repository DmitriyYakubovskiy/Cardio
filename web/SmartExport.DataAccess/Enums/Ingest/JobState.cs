using System.ComponentModel;

namespace SmartExport.DataAccess.Enums;

/// <summary>Состояние задания в очереди (ADR-001: очередь в PostgreSQL).</summary>
public enum JobState
{
    [Description("Ожидает")] Ready = 0,
    [Description("Выполняется")] Running = 1,
    [Description("Выполнено")] Done = 2,
    [Description("Отказ после повторов")] Dead = 3,
}
