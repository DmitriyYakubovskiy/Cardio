using System.ComponentModel;

namespace SmartExport.DataAccess.Enums;

/// <summary>Откуда пришла карта.</summary>
public enum CdaSource
{
    [Description("МИС")] Mis = 0,
    [Description("Загрузка пользователем")] Upload = 1,
}
