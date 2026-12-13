using SmartExport.FakeMis.Services;
using SmartExport.FakeMis.Settings;
using SmartExport.FakeMis.Workers;

var builder = Host.CreateApplicationBuilder(args);

builder.Services.AddOptions<FakeMisSettings>()
    .Bind(builder.Configuration.GetSection(FakeMisSettings.Section))
    .ValidateDataAnnotations()
    .ValidateOnStart();

builder.Services.AddSingleton<CardSource>();
builder.Services.AddHttpClient<CdaSender>(client => client.Timeout = TimeSpan.FromMinutes(2));
builder.Services.AddHostedService<FakeMisWorker>();

var host = builder.Build();
host.Run();
