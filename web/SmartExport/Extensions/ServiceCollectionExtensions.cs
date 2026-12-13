using Amazon.Runtime;
using Amazon.S3;
using Microsoft.AspNetCore.Identity;
using Microsoft.Extensions.Options;
using Microsoft.EntityFrameworkCore;
using SmartExport.DataAccess.Contexts;
using SmartExport.DataAccess.Entities.Identity;
using SmartExport.DataAccess.Repositories;
using SmartExport.DataAccess.Repositories.Cards;
using SmartExport.DataAccess.Repositories.Dictionary;
using SmartExport.DataAccess.Repositories.Ingest;
using SmartExport.DataAccess.Repositories.Results;
using SmartExport.Services.Features;
using SmartExport.Services.Ingest;
using SmartExport.Services.Processing;
using SmartExport.Services.Seed;
using SmartExport.Services.Selections;
using SmartExport.Services.Uploads;
using SmartExport.Settings;
using SmartExport.Workers;

namespace SmartExport.Extensions;

/// <summary>Регистрация зависимостей по модулям. Каждая регистрация — один раз.</summary>
public static class ServiceCollectionExtensions
{
    public static IServiceCollection AddDataAccess(this IServiceCollection services, IConfiguration configuration)
    {
        var connectionString = configuration.GetConnectionString("Default")
                               ?? throw new InvalidOperationException("ConnectionStrings:Default не задан");
        services.AddDbContext<AppDbContext>(options => options
            .UseNpgsql(connectionString)
            .UseSnakeCaseNamingConvention());

        services.AddScoped(typeof(IRepository<>), typeof(Repository<>));
        services.AddScoped(typeof(IRepository<,>), typeof(Repository<,>));
        return services;
    }

    public static IServiceCollection AddAppSettings(this IServiceCollection services, IConfiguration configuration)
    {
        // относительные пути в конфиге считаются от папки приложения, а не от текущей папки процесса
        services.AddOptions<S3Settings>().Bind(configuration.GetSection(S3Settings.Section))
            .Validate(settings => Uri.TryCreate(settings.Endpoint, UriKind.Absolute, out var address)
                                  && address.Scheme is "http" or "https" && !string.IsNullOrEmpty(address.Host),
                "Storage:S3:Endpoint должен содержать HTTP(S)-адрес S3")
            .ValidateDataAnnotations().ValidateOnStart();
        services.AddOptions<ProcessingSettings>().Bind(configuration.GetSection(ProcessingSettings.Section))
            .Validate(settings => Uri.TryCreate(settings.Address, UriKind.Absolute, out var address)
                                  && address.Scheme is "http" or "https" && !string.IsNullOrEmpty(address.Host),
                "Processing:Address должен содержать HTTP(S)-адрес gRPC-сервиса")
            .ValidateDataAnnotations().ValidateOnStart();
        services.AddOptions<IngestSettings>().Bind(configuration.GetSection(IngestSettings.Section))
            .ValidateDataAnnotations().ValidateOnStart();
        services.AddOptions<DatabaseSettings>().Bind(configuration.GetSection(DatabaseSettings.Section));
        services.AddOptions<SeedSettings>().Bind(configuration.GetSection(SeedSettings.Section));
        return services;
    }

    public static IServiceCollection AddAppIdentity(this IServiceCollection services)
    {
        services.AddIdentity<User, IdentityRole<int>>(options =>
            {
                options.Password.RequiredLength = 10;
                options.Password.RequireDigit = true;
                options.Password.RequireNonAlphanumeric = false;
                options.User.RequireUniqueEmail = true;
                options.Lockout.MaxFailedAccessAttempts = 5;
                options.Lockout.DefaultLockoutTimeSpan = TimeSpan.FromMinutes(5);
            })
            .AddEntityFrameworkStores<AppDbContext>()
            .AddDefaultTokenProviders();

        services.Configure<SecurityStampValidatorOptions>(options => options.ValidationInterval = TimeSpan.FromMinutes(1));
        services.ConfigureApplicationCookie(options =>
        {
            options.Cookie.HttpOnly = true;
            options.Cookie.SameSite = SameSiteMode.Lax;
            // в закрытом контуре приложение может работать по HTTP; за HTTPS-прокси поставьте Always
            options.Cookie.SecurePolicy = CookieSecurePolicy.SameAsRequest;
            options.LoginPath = "/account/login";
            options.AccessDeniedPath = "/account/access-denied";
            options.ExpireTimeSpan = TimeSpan.FromHours(12);
        });
        return services;
    }

    public static IServiceCollection AddIngestModule(this IServiceCollection services)
    {
        services.AddScoped<ICardRepository, CardRepository>();
        services.AddScoped<IIngestJobRepository, IngestJobRepository>();
        services.AddSingleton<IAmazonS3>(provider =>
        {
            var settings = provider.GetRequiredService<IOptions<S3Settings>>().Value;
            return new AmazonS3Client(settings.AccessKey, settings.SecretKey, new AmazonS3Config
            {
                ServiceURL = settings.Endpoint,
                AuthenticationRegion = settings.Region,
                ForcePathStyle = true,
                RequestChecksumCalculation = RequestChecksumCalculation.WHEN_REQUIRED,
                ResponseChecksumValidation = ResponseChecksumValidation.WHEN_REQUIRED,
            });
        });
        services.AddSingleton<ICdaFileStorage, CdaFileStorage>();
        services.AddScoped<IIngestService, IngestService>();
        services.AddScoped<IUploadService, UploadService>();
        return services;
    }

    public static IServiceCollection AddProcessingModule(this IServiceCollection services)
    {
        services.AddScoped<IResultRepository, ResultRepository>();
        services.AddSingleton<IExtractionRunner, GrpcExtractionRunner>();
        services.AddScoped<IProcessingService, ProcessingService>();
        services.AddHostedService<ProcessingWorker>();
        return services;
    }

    public static IServiceCollection AddFeaturesModule(this IServiceCollection services)
    {
        services.AddScoped<IFeatureRepository, FeatureRepository>();
        services.AddScoped<IFeatureService, FeatureService>();
        return services;
    }

    public static IServiceCollection AddSelectionsModule(this IServiceCollection services)
    {
        services.AddScoped<ISelectionService, SelectionService>();
        services.AddSingleton<ISelectionExporter, SelectionExporter>();
        services.AddScoped<SeedService>();
        return services;
    }
}
