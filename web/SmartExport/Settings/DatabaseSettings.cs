namespace SmartExport.Settings;

public class DatabaseSettings
{
    public const string Section = "Database";

    /// <summary>Применять миграции при старте. Только для локального запуска и docker-compose разработки.</summary>
    public bool MigrateOnStartup { get; set; }
}
