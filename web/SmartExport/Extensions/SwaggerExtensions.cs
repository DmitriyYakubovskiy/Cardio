using Microsoft.AspNetCore.Antiforgery;
using Microsoft.AspNetCore.Mvc.Controllers;
using Microsoft.OpenApi.Models;
using SmartExport.Controllers.Api;
using Swashbuckle.AspNetCore.SwaggerGen;

namespace SmartExport.Extensions;

public static class SwaggerExtensions
{
    private const string AntiforgeryHeader = "X-XSRF-TOKEN";
    private const string AntiforgeryCookie = "XSRF-TOKEN";

    public static IServiceCollection AddAppSwagger(this IServiceCollection services)
    {
        services.AddEndpointsApiExplorer();
        services.AddSwaggerGen(options =>
        {
            options.SwaggerDoc("v1", new OpenApiInfo { Title = "SmartExport", Version = "v1" });
            options.IncludeXmlComments(Path.Combine(AppContext.BaseDirectory, "SmartExport.xml"));
            options.TagActionsBy(action =>
            {
                var descriptor = (ControllerActionDescriptor)action.ActionDescriptor;
                var folder = descriptor.ControllerTypeInfo.Namespace?.Split('.').Last();
                return [folder is "Controllers" ? descriptor.ControllerName : $"{folder} / {descriptor.ControllerName}"];
            });
            options.CustomSchemaIds(type => type.FullName!.Replace('+', '.'));
            options.OperationFilter<CdaIngestOperationFilter>();
        });
        services.AddAntiforgery(options => options.HeaderName = AntiforgeryHeader);
        return services;
    }

    public static void UseAppSwagger(this WebApplication app)
    {
        app.Use(async (context, next) =>
        {
            if (HttpMethods.IsGet(context.Request.Method)
                && context.Request.Path.StartsWithSegments("/swagger")
                && context.Request.Path.Value is "/swagger" or "/swagger/" or "/swagger/index.html")
            {
                var antiforgery = context.RequestServices.GetRequiredService<IAntiforgery>();
                var tokens = antiforgery.GetAndStoreTokens(context);
                context.Response.Cookies.Append(AntiforgeryCookie, tokens.RequestToken!, new CookieOptions
                {
                    Path = context.Request.PathBase.HasValue ? context.Request.PathBase.Value : "/",
                    SameSite = SameSiteMode.Strict,
                    Secure = context.Request.IsHttps,
                });
            }
            await next(context);
        });
        app.UseSwagger();
        app.UseSwaggerUI(options =>
        {
            options.SwaggerEndpoint("./v1/swagger.json", "SmartExport v1");
            options.UseRequestInterceptor("""
                (request) => {
                    const method = (request.method || 'GET').toUpperCase();
                    if (!['GET', 'HEAD', 'OPTIONS', 'TRACE'].includes(method)
                        && new URL(request.url, window.location.href).origin === window.location.origin) {
                        const token = document.cookie.match(/(?:^|;\s*)XSRF-TOKEN=([^;]+)/)?.[1];
                        if (token) request.headers['X-XSRF-TOKEN'] = decodeURIComponent(token);
                    }
                    return request;
                }
                """);
        });
    }

    private sealed class CdaIngestOperationFilter : IOperationFilter
    {
        public void Apply(OpenApiOperation operation, OperationFilterContext context)
        {
            if (context.MethodInfo.DeclaringType != typeof(IngestController))
            {
                return;
            }

            operation.Parameters.Add(Header(IngestController.TokenHeader, "Сервисный токен", required: true));
            operation.Parameters.Add(Header(IngestController.CardHeader, "Идентификатор карты в МИС", required: true));
            operation.Parameters.Add(Header(IngestController.FileNameHeader, "Имя файла CDA", required: false));
            operation.RequestBody = new OpenApiRequestBody
            {
                Required = true,
                Content = { ["application/xml"] = new OpenApiMediaType { Schema = new OpenApiSchema { Type = "string" } } },
            };
        }

        private static OpenApiParameter Header(string name, string description, bool required) => new()
        {
            Name = name,
            In = ParameterLocation.Header,
            Description = description,
            Required = required,
            Schema = new OpenApiSchema { Type = "string" },
        };
    }
}
