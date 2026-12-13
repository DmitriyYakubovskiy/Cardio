using System.ComponentModel.DataAnnotations;

namespace SmartExport.Settings;

/// <summary>S3-хранилище оригиналов CDA.</summary>
public class S3Settings
{
    public const string Section = "Storage:S3";

    [Required]
    public string Endpoint { get; set; } = "http://127.0.0.1:19000";

    [Required, RegularExpression("[a-z0-9][a-z0-9-]{1,61}[a-z0-9]")]
    public string Bucket { get; set; } = "cda";

    [Required]
    public string AccessKey { get; set; } = "";

    [Required]
    public string SecretKey { get; set; } = "";

    [Required]
    public string Region { get; set; } = "us-east-1";
}
