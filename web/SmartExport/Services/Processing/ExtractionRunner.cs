using Google.Protobuf;
using Grpc.Core;
using Grpc.Net.Client;
using Microsoft.Extensions.Options;
using SmartExport.Grpc;
using SmartExport.Mappings;
using SmartExport.Settings;

namespace SmartExport.Services.Processing;

public interface IExtractionRunner
{
    /// <summary>Разобрать CDA встроенными правилами. Ошибка разбора — исключение ExtractionException.</summary>
    Task<ExtractionOutput> RunAsync(byte[] content, CancellationToken ct = default);
}

public class ExtractionException : Exception
{
    public ExtractionException(string message) : base(message)
    {
    }

    public ExtractionException(string message, Exception innerException) : base(message, innerException)
    {
    }
}

/// <summary>Передаёт содержимое CDA в Python по gRPC, используя общий канал для всех заданий.</summary>
public sealed class GrpcExtractionRunner : IExtractionRunner, IDisposable
{
    private const int MaxCdaBytes = IngestSettings.MaximumFileMegabytes * 1024 * 1024;
    private const int MaxMessageBytes = MaxCdaBytes + 1024 * 1024;

    private readonly GrpcChannel channel;
    private readonly CdaExtractor.CdaExtractorClient client;
    private readonly int timeoutSeconds;

    public GrpcExtractionRunner(IOptions<ProcessingSettings> settings)
    {
        timeoutSeconds = settings.Value.TimeoutSeconds;
        channel = GrpcChannel.ForAddress(settings.Value.Address, new GrpcChannelOptions
        {
            MaxSendMessageSize = MaxMessageBytes,
            MaxReceiveMessageSize = MaxMessageBytes,
            HttpHandler = new SocketsHttpHandler { UseProxy = false },
            DisposeHttpClient = true,
        });
        client = new CdaExtractor.CdaExtractorClient(channel);
    }

    public async Task<ExtractionOutput> RunAsync(byte[] content, CancellationToken ct = default)
    {
        if (content.Length is 0 or > MaxCdaBytes)
        {
            throw new ExtractionException("Недопустимый размер CDA");
        }
        // Массив из хранилища принадлежит заданию и остаётся неизменным во время вызова.
        var request = new ExtractRequest { Cda = UnsafeByteOperations.UnsafeWrap(content) };

        try
        {
            using var call = client.ExtractAsync(request, deadline: DateTime.UtcNow.AddSeconds(timeoutSeconds),
                cancellationToken: ct);
            return (await call.ResponseAsync).ToOutput();
        }
        catch (RpcException exception)
        {
            ct.ThrowIfCancellationRequested();
            var message = exception.StatusCode switch
            {
                StatusCode.DeadlineExceeded => $"Разбор не уложился в {timeoutSeconds} с",
                StatusCode.Unavailable => "gRPC-сервис разбора CDA недоступен",
                StatusCode.InvalidArgument => "gRPC-сервис отклонил CDA",
                StatusCode.ResourceExhausted => "Превышен лимит gRPC-сервиса разбора CDA",
                _ => $"Сбой gRPC-сервиса разбора CDA ({exception.StatusCode})",
            };
            throw new ExtractionException(message, exception);
        }
    }

    public void Dispose() => channel.Dispose();
}
