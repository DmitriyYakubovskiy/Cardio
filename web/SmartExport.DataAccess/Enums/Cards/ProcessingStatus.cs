using System.ComponentModel;

namespace SmartExport.DataAccess.Enums;

/// <summary>Состояние разбора файла CDA.</summary>
public enum ProcessingStatus
{
    [Description("В очереди")] Queued = 0,
    [Description("Обрабатывается")] Processing = 1,
    [Description("Готово")] Done = 2,
    [Description("Ошибка")] Failed = 3,
}
