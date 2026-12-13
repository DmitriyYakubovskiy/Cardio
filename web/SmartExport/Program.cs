using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.DataProtection;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using Serilog;
using SmartExport.DataAccess.Contexts;
using SmartExport.Extensions;
using SmartExport.Services.Ingest;
using SmartExport.Services.Seed;
using SmartExport.Settings;

var migrateCda = args is ["--migrate-cda-to-s3"];
var builder = WebApplication.CreateBuilder(migrateCda ? [] : args);

builder.Host.UseSerilog((context, services, logger) => logger
    .ReadFrom.Configuration(context.Configuration)
    .Enrich.FromLogContext()
    .WriteTo.Console());

builder.Services
    .AddAppSettings(builder.Configuration)
    .AddDataAccess(builder.Configuration)
    .AddAppIdentity()
    .AddIngestModule()
    .AddProcessingModule()
    .AddFeaturesModule()
    .AddSelectionsModule();

var keysFolder = builder.Configuration["Storage:KeysFolder"];
if (!string.IsNullOrWhiteSpace(keysFolder))
{
    builder.Services.AddDataProtection()
        .SetApplicationName("SmartExport")
        .PersistKeysToFileSystem(new DirectoryInfo(keysFolder));
}

builder.Services.AddAuthorization(options =>
{
    // забытый [Authorize] не откроет страницу: по умолчанию нужен вход
    options.FallbackPolicy = new AuthorizationPolicyBuilder().RequireAuthenticatedUser().Build();
});
builder.Services.AddControllersWithViews(options =>
{
    options.Filters.Add(new AutoValidateAntiforgeryTokenAttribute());
});
builder.Services.AddAppSwagger();

// размер загрузки CDA ограничивает и Kestrel, и форма
var maxUploadBytes = (builder.Configuration.GetValue<int?>("Ingest:MaxFileMegabytes") ?? 30) * 1024L * 1024L;
builder.WebHost.ConfigureKestrel(options => options.Limits.MaxRequestBodySize = maxUploadBytes + 1024 * 1024);
builder.Services.Configure<Microsoft.AspNetCore.Http.Features.FormOptions>(options =>
    options.MultipartBodyLengthLimit = maxUploadBytes + 1024 * 1024);

var app = builder.Build();

if (migrateCda)
{
    await using var scope = app.Services.CreateAsyncScope();
    try
    {
        var folder = app.Configuration["Storage:LegacyCdaFolder"]
            ?? throw new InvalidOperationException("Укажите Storage:LegacyCdaFolder.");
        await CdaStorageMigration.MigrateAsync(scope.ServiceProvider.GetRequiredService<AppDbContext>(),
            scope.ServiceProvider.GetRequiredService<ICdaFileStorage>(), folder, CancellationToken.None);
    }
    catch (Exception exception)
    {
        Console.Error.WriteLine($"Перенос CDA не завершён: {exception.Message}");
        Environment.ExitCode = 1;
    }
    return;
}

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler("/home/error");
}

app.UseSerilogRequestLogging();
app.UseStaticFiles();
app.UseRouting();
app.UseAuthentication();

if (app.Environment.IsDevelopment())
{
    app.UseAppSwagger();
}

app.UseAuthorization();
app.MapControllers();

await PrepareDatabaseAsync(app);
app.Run();

static async Task PrepareDatabaseAsync(WebApplication app)
{
    using var scope = app.Services.CreateScope();
    var database = scope.ServiceProvider.GetRequiredService<IOptions<DatabaseSettings>>().Value;
    if (database.MigrateOnStartup)
    {
        // только для локальной разработки и docker-compose; на сервере миграции применяет администратор
        await scope.ServiceProvider.GetRequiredService<AppDbContext>().Database.MigrateAsync();
    }
    await scope.ServiceProvider.GetRequiredService<SeedService>().SeedAsync();
}
