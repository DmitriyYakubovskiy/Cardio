using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.Extensions.Options;
using SmartExport.FakeMis.Settings;

namespace SmartExport.FakeMis.Services;

public enum SendOutcome
{
    Accepted,
    AlreadyReceived,
    Rejected,
    Unavailable,
}

/// <summary>HTTP-клиент приёма CDA: тело — XML, номер карты и имя файла — в заголовках.</summary>
public class CdaSender
{
    private readonly HttpClient http;
    private readonly FakeMisSettings settings;
    private readonly ILogger<CdaSender> logger;

    public CdaSender(HttpClient http, IOptions<FakeMisSettings> settings, ILogger<CdaSender> logger)
    {
        this.http = http;
        this.settings = settings.Value;
        this.logger = logger;
    }

    public async Task<SendOutcome> SendAsync(MisDocument document, CancellationToken ct)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, settings.ApiUrl);
        request.Headers.Add("X-Service-Token", settings.ServiceToken);
        request.Headers.Add("X-Mis-Card-Id", document.MisCardId);
        request.Headers.Add("X-File-Name", Uri.EscapeDataString(document.FileName));
        request.Content = new ByteArrayContent(document.Content);
        request.Content.Headers.ContentType = new MediaTypeHeaderValue("application/xml");

        HttpResponseMessage response;
        try
        {
            response = await http.SendAsync(request, ct);
        }
        catch (HttpRequestException exception)
        {
            logger.LogWarning("Приложение недоступно: {Message}", exception.Message);
            return SendOutcome.Unavailable;
        }

        using (response)
        {
            var body = await response.Content.ReadAsStringAsync(ct);
            if (response.StatusCode == HttpStatusCode.Accepted)
            {
                return IsAlreadyReceived(body) ? SendOutcome.AlreadyReceived : SendOutcome.Accepted;
            }
            if ((int)response.StatusCode >= 500)
            {
                logger.LogWarning("Приложение ответило {Status}", (int)response.StatusCode);
                return SendOutcome.Unavailable;
            }
            logger.LogWarning("CDA карты {MisCardId} отклонён: {Status} {Body}",
                document.MisCardId, (int)response.StatusCode, body);
            return SendOutcome.Rejected;
        }
    }

    private static bool IsAlreadyReceived(string body)
    {
        using var json = JsonDocument.Parse(body);
        return json.RootElement.TryGetProperty("alreadyReceived", out var flag) && flag.GetBoolean();
    }
}
