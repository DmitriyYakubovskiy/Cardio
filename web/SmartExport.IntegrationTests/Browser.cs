using System.Net;
using System.Text;
using System.Text.RegularExpressions;
using Microsoft.VisualBasic.FileIO;

namespace SmartExport.IntegrationTests;

internal static class Browser
{
    public static Task<HttpResponseMessage> LoginAsync(HttpClient client, string email, string password) =>
        PostFormAsync(client, "/account/login", "/account/login", new Dictionary<string, string>
        {
            ["Email"] = email,
            ["Password"] = password,
        });

    private static async Task<HttpResponseMessage> PostFormAsync(HttpClient client, string page, string endpoint,
        Dictionary<string, string> fields)
    {
        fields["__RequestVerificationToken"] = await ReadFormTokenAsync(client, page);
        using var form = new FormUrlEncodedContent(fields);
        return await client.PostAsync(endpoint, form);
    }

    public static async Task<HttpResponseMessage> UploadAsync(HttpClient client, string filename, byte[] content)
    {
        using var form = new MultipartFormDataContent();
        form.Add(new StringContent(await ReadFormTokenAsync(client, "/documents?tab=mine")), "__RequestVerificationToken");
        form.Add(new ByteArrayContent(content), "file", filename);
        return await client.PostAsync("/documents/create", form);
    }

    private static async Task<string> ReadFormTokenAsync(HttpClient client, string page)
    {
        var html = await client.GetStringAsync(page);
        var match = Regex.Match(html, "name=\"__RequestVerificationToken\" type=\"hidden\" value=\"([^\"]+)\"");
        Assert.True(match.Success, $"Отсутствует antiforgery-токен на странице {page}");
        return WebUtility.HtmlDecode(match.Groups[1].Value);
    }

    public static string RedirectPath(HttpResponseMessage response)
    {
        var location = Assert.IsAssignableFrom<Uri>(response.Headers.Location);
        return new Uri(new Uri("http://localhost"), location).AbsolutePath;
    }

    public static string[] HtmlMatches(string html, string pattern) =>
        Regex.Matches(html, pattern, RegexOptions.Singleline)
            .Select(match => WebUtility.HtmlDecode(match.Groups[1].Value).Trim())
            .ToArray();

    public static List<string[]> ReadCsv(byte[] content)
    {
        using var input = new MemoryStream(content);
        using var parser = new TextFieldParser(input, Encoding.UTF8);
        parser.SetDelimiters(";");
        var rows = new List<string[]>();
        while (!parser.EndOfData)
        {
            rows.Add(parser.ReadFields()!);
        }
        return rows;
    }
}
