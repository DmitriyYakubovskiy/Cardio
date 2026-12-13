using System.Text.Json;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using SmartExport.Common;
using SmartExport.DataAccess.Contexts;
using SmartExport.DataAccess.Entities.Dictionary;
using SmartExport.DataAccess.Entities.Identity;
using SmartExport.Settings;

namespace SmartExport.Services.Seed;

/// <summary>Первичное наполнение: роли, учётные записи из конфига, словарь признаков (Seed/features.json).</summary>
public class SeedService
{
    private readonly AppDbContext db;
    private readonly RoleManager<IdentityRole<int>> roles;
    private readonly UserManager<User> users;
    private readonly SeedSettings settings;
    private readonly IWebHostEnvironment environment;
    private readonly ILogger<SeedService> logger;

    public SeedService(AppDbContext db, RoleManager<IdentityRole<int>> roles, UserManager<User> users,
                       IOptions<SeedSettings> settings, IWebHostEnvironment environment, ILogger<SeedService> logger)
    {
        this.db = db;
        this.roles = roles;
        this.users = users;
        this.settings = settings.Value;
        this.environment = environment;
        this.logger = logger;
    }

    public async Task SeedAsync(CancellationToken ct = default)
    {
        await SeedRolesAsync();
        await SeedUsersAsync();
        await SeedFeaturesAsync(ct);
    }

    private async Task SeedRolesAsync()
    {
        foreach (var role in new[] { Roles.Admin, Roles.Researcher })
        {
            if (!await roles.RoleExistsAsync(role))
            {
                await roles.CreateAsync(new IdentityRole<int>(role));
            }
        }
    }

    private async Task SeedUsersAsync()
    {
        foreach (var seedUser in settings.Users)
        {
            if (string.IsNullOrWhiteSpace(seedUser.Email) || string.IsNullOrWhiteSpace(seedUser.Password))
            {
                continue;
            }
            if (await users.FindByEmailAsync(seedUser.Email) is not null)
            {
                continue;
            }

            var user = new User
            {
                UserName = seedUser.Email,
                Email = seedUser.Email,
                EmailConfirmed = true,
                DisplayName = seedUser.DisplayName,
            };
            var created = await users.CreateAsync(user, seedUser.Password);
            if (!created.Succeeded)
            {
                logger.LogError("Не удалось создать пользователя {Email}: {Errors}", seedUser.Email,
                    string.Join("; ", created.Errors.Select(x => x.Description)));
                continue;
            }
            await users.AddToRoleAsync(user, seedUser.Role);
            logger.LogInformation("Создан пользователь {Email} с ролью {Role}", seedUser.Email, seedUser.Role);
        }
    }

    private async Task SeedFeaturesAsync(CancellationToken ct)
    {
        if (await db.Features.AnyAsync(ct))
        {
            return;
        }
        var path = Path.Combine(environment.ContentRootPath, "Seed", "features.json");
        await using var stream = File.OpenRead(path);
        var items = await JsonSerializer.DeserializeAsync<List<FeatureSeedItem>>(stream, cancellationToken: ct) ?? new();

        foreach (var item in items)
        {
            db.Features.Add(new Feature { Code = item.code, Name = item.name, Group = item.group, SortOrder = item.order });
        }
        await db.SaveChangesAsync(ct);
        logger.LogInformation("Словарь признаков заполнен: {Count}", items.Count);
    }

    // имена полей — как в Seed/features.json
    private sealed record FeatureSeedItem(string code, string name, string group, int order);
}
