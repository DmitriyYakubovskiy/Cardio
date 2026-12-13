using System.Security.Cryptography;
using System.Text;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Options;
using SmartExport.Common;
using SmartExport.Models.Ingest;
using SmartExport.Services.Ingest;
using SmartExport.Settings;

namespace SmartExport.Controllers.Api;

/// <summary>
/// Приём CDA от МИС-коннектора (ADR-005). Тело — XML; карта — в заголовке X-Mis-Card-Id;
/// доступ — сервисный токен в X-Service-Token (не cookie, поэтому без antiforgery).
/// Ответ 202: файл принят в очередь, а не разобран.
/// </summary>
[ApiController]
[Route("api/ingest")]
[AllowAnonymous]
[IgnoreAntiforgeryToken]
public class IngestController : ControllerBase
{
    internal const string TokenHeader = "X-Service-Token";
    internal const string CardHeader = "X-Mis-Card-Id";
    internal const string FileNameHeader = "X-File-Name";

    private readonly IIngestService ingest;
    private readonly IngestSettings settings;

    public IngestController(IIngestService ingest, IOptions<IngestSettings> settings)
    {
        this.ingest = ingest;
        this.settings = settings.Value;
    }

    /// <summary>Принять XML CDA от МИС и поставить его в очередь по сервисному токену.</summary>
    [HttpPost("cda")]
    [ProducesResponseType<IngestReceipt>(StatusCodes.Status202Accepted)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> AcceptCda(CancellationToken ct)
    {
        if (!HasValidToken())
        {
            return Unauthorized();
        }
        var misCardId = Request.Headers[CardHeader].ToString();
        var fileName = Uri.UnescapeDataString(Request.Headers[FileNameHeader].ToString());

        byte[] content;
        using (var memory = new MemoryStream())
        {
            await Request.Body.CopyToAsync(memory, ct);
            content = memory.ToArray();
        }

        var result = await ingest.AcceptFromMisAsync(misCardId, fileName, content, ct);
        if (!result.Success)
        {
            return result.Error!.ToApiResult(this);
        }
        var receipt = result.Value!;
        return Accepted(receipt);
    }

    /// <summary>Сравнение за постоянное время — по времени ответа токен не подобрать.</summary>
    private bool HasValidToken()
    {
        var provided = Encoding.UTF8.GetBytes(Request.Headers[TokenHeader].ToString());
        var expected = Encoding.UTF8.GetBytes(settings.ServiceToken);
        return provided.Length > 0 && CryptographicOperations.FixedTimeEquals(provided, expected);
    }
}
