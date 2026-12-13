using System.Text;
using Microsoft.VisualBasic.FileIO;
using SmartExport.Models.Selections;
using SmartExport.Services.Selections;

namespace SmartExport.UnitTests;

public sealed class SelectionExporterTests
{
    [Fact]
    public void CsvRoundTripsUtf8AndQuotedFields()
    {
        const string multiline = "Первая строка\r\nВторая строка";
        var table = new SelectionTable
        {
            Columns = ["Название", "Примечание", "Описание"],
            Rows = [["Тест; образец", "Текст с \"кавычками\"", multiline]],
        };

        var csv = new SelectionExporter().ToCsv(table);

        Assert.True(csv.AsSpan().StartsWith(new byte[] { 0xEF, 0xBB, 0xBF }));
        using var stream = new MemoryStream(csv);
        using var parser = new TextFieldParser(stream, new UTF8Encoding(false, throwOnInvalidBytes: true));
        parser.SetDelimiters(";");
        parser.TrimWhiteSpace = false;
        Assert.Equal(table.Columns, parser.ReadFields());
        Assert.Equal(table.Rows[0], parser.ReadFields());
        Assert.True(parser.EndOfData);
    }
}
