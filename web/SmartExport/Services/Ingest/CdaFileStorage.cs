using System.Net;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using Amazon.Runtime;
using Amazon.S3;
using Amazon.S3.Model;
using Microsoft.Extensions.Options;
using SmartExport.Settings;

namespace SmartExport.Services.Ingest;

public interface ICdaFileStorage
{
    Task<string> SaveAsync(string sha256, byte[] content, CancellationToken ct = default);
    Task<byte[]> ReadAsync(string storagePath, CancellationToken ct = default);
    Task DeleteAsync(string storagePath, string sha256, CancellationToken ct);
}

public sealed class CdaStorageException(string message, Exception? inner = null) : IOException(message, inner);

public partial class CdaFileStorage(IAmazonS3 s3, IOptions<S3Settings> settings) : ICdaFileStorage
{
    private readonly string bucket = settings.Value.Bucket;
    private readonly string prefix = $"s3://{settings.Value.Bucket}/";
    private readonly SemaphoreSlim[] writes = Enumerable.Range(0, 64).Select(_ => new SemaphoreSlim(1)).ToArray();

    public async Task<string> SaveAsync(string sha256, byte[] content, CancellationToken ct = default)
    {
        var key = KeyFor(sha256);
        var gate = writes[Convert.ToInt32(sha256[..2], 16) % writes.Length];
        await gate.WaitAsync(ct);
        try
        {
            var existingLength = await GetLengthAsync(key, ct);
            if (existingLength != content.LongLength)
            {
                using var input = new MemoryStream(content, writable: false);
                try
                {
                    await s3.PutObjectAsync(new PutObjectRequest
                    {
                        BucketName = bucket,
                        Key = key,
                        ContentType = "application/xml",
                        InputStream = input,
                        UseChunkEncoding = false,
                        IfNoneMatch = existingLength is null ? "*" : null,
                    }, ct);
                }
                catch (AmazonS3Exception exception) when (exception.StatusCode == HttpStatusCode.PreconditionFailed)
                {
                    // Другой запрос уже загрузил объект с тем же SHA-256.
                }
            }
            return prefix + key;
        }
        catch (Exception exception) when (IsServiceFailure(exception, ct))
        {
            throw new CdaStorageException("Не удалось сохранить CDA в S3.", exception);
        }
        finally
        {
            gate.Release();
        }
    }

    public async Task<byte[]> ReadAsync(string storagePath, CancellationToken ct = default)
    {
        var key = GetObjectKey(storagePath);

        try
        {
            using var response = await s3.GetObjectAsync(bucket, key, ct);
            if (response.ContentLength is <= 0 or > IngestSettings.MaximumFileMegabytes * 1024L * 1024L)
            {
                throw new CdaStorageException("Недопустимый размер CDA в S3.");
            }
            var content = new byte[(int)response.ContentLength];
            await response.ResponseStream.ReadExactlyAsync(content.AsMemory(), ct);
            if (!ComputeSha256(content).AsSpan().SequenceEqual(key.AsSpan(3, 64)))
            {
                throw new CdaStorageException("Контрольная сумма CDA в S3 не совпала.");
            }
            return content;
        }
        catch (Exception exception) when (IsServiceFailure(exception, ct))
        {
            throw new CdaStorageException("Не удалось прочитать оригинал CDA из S3.", exception);
        }
    }

    public async Task DeleteAsync(string storagePath, string sha256, CancellationToken ct)
    {
        var key = GetObjectKey(storagePath);
        if (sha256.Length != 64 || key != KeyFor(sha256))
        {
            throw new CdaStorageException("Некорректная ссылка на оригинал CDA в S3.");
        }
        try
        {
            await s3.DeleteObjectAsync(bucket, key, ct);
        }
        catch (Exception exception) when (IsServiceFailure(exception, ct))
        {
            throw new CdaStorageException("Не удалось удалить CDA из S3.", exception);
        }
    }

    private string GetObjectKey(string storagePath)
    {
        var key = storagePath.StartsWith(prefix, StringComparison.Ordinal) ? storagePath[prefix.Length..] : "";
        return ObjectKey().IsMatch(key)
            ? key
            : throw new CdaStorageException("Некорректная ссылка на оригинал CDA в S3.");
    }

    private async Task<long?> GetLengthAsync(string key, CancellationToken ct)
    {
        try
        {
            var response = await s3.GetObjectMetadataAsync(bucket, key, ct);
            return response.ContentLength;
        }
        catch (AmazonS3Exception exception) when (exception.StatusCode == HttpStatusCode.NotFound)
        {
            return null;
        }
    }

    internal static string KeyFor(string sha256) => $"{sha256[..2]}/{sha256}.xml";

    public static string ComputeSha256(byte[] content) => Convert.ToHexStringLower(SHA256.HashData(content));

    private static bool IsServiceFailure(Exception exception, CancellationToken ct) =>
        exception is AmazonServiceException or AmazonClientException or HttpRequestException
        || exception is OperationCanceledException && !ct.IsCancellationRequested;

    [GeneratedRegex(@"\A[a-f0-9]{2}/[a-f0-9]{64}\.xml\z")]
    private static partial Regex ObjectKey();
}
