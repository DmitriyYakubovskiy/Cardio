namespace SmartExport.Settings;

/// <summary>Учётные записи, создаваемые при первом запуске (регистрации в системе нет).</summary>
public class SeedSettings
{
    public const string Section = "Seed";

    public List<SeedUser> Users { get; set; } = new();
}

public class SeedUser
{
    public string Email { get; set; } = "";
    public string Password { get; set; } = "";
    public string Role { get; set; } = "";
    public string? DisplayName { get; set; }
}
