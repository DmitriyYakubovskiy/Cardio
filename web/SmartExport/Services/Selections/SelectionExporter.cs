using System.Text;
using ClosedXML.Excel;
using SmartExport.Models.Selections;

namespace SmartExport.Services.Selections;

public interface ISelectionExporter
{
    byte[] ToCsv(SelectionTable table);
    byte[] ToXlsx(SelectionTable table);
}

public class SelectionExporter : ISelectionExporter
{
    private const char Separator = ';';

    /// <summary>CSV для Excel: UTF-8 с BOM, разделитель «;». Значения, похожие на формулу, экранируются апострофом.</summary>
    public byte[] ToCsv(SelectionTable table)
    {
        var builder = new StringBuilder();
        AppendCsvLine(builder, table.Columns);
        foreach (var row in table.Rows)
        {
            AppendCsvLine(builder, row);
        }
        var bom = Encoding.UTF8.GetPreamble();
        var body = Encoding.UTF8.GetBytes(builder.ToString());
        return [.. bom, .. body];
    }

    public byte[] ToXlsx(SelectionTable table)
    {
        using var workbook = new XLWorkbook();
        var sheet = workbook.Worksheets.Add("Выборка");

        for (var column = 0; column < table.Columns.Count; column++)
        {
            var header = sheet.Cell(1, column + 1);
            header.Value = table.Columns[column];
            header.Style.Font.Bold = true;
            if (table.ColumnHints.TryGetValue(table.Columns[column], out var hint))
            {
                header.CreateComment().AddText(hint);
            }
        }

        for (var row = 0; row < table.Rows.Count; row++)
        {
            var values = table.Rows[row];
            for (var column = 0; column < values.Count; column++)
            {
                SetCell(sheet.Cell(row + 2, column + 1), values[column]);
            }
        }

        sheet.SheetView.FreezeRows(1);
        sheet.Columns().AdjustToContents(1, Math.Min(table.Rows.Count + 1, 200));

        using var stream = new MemoryStream();
        workbook.SaveAs(stream);
        return stream.ToArray();
    }

    /// <summary>Числа пишем числами (Excel сможет считать), остальное — текстом.</summary>
    private static void SetCell(IXLCell cell, string value)
    {
        if (decimal.TryParse(value, System.Globalization.NumberStyles.Number,
                System.Globalization.CultureInfo.InvariantCulture, out var number))
        {
            cell.Value = number;
        }
        else
        {
            cell.Value = value;   // ClosedXML пишет строку как текст, формулой она не станет
        }
    }

    private static void AppendCsvLine(StringBuilder builder, List<string> values)
    {
        for (var index = 0; index < values.Count; index++)
        {
            if (index > 0)
            {
                builder.Append(Separator);
            }
            builder.Append(EscapeCsv(values[index]));
        }
        builder.Append("\r\n");
    }

    private static string EscapeCsv(string value)
    {
        if (value.Length > 0 && "=+-@".Contains(value[0]) && !decimal.TryParse(value,
                System.Globalization.NumberStyles.Number, System.Globalization.CultureInfo.InvariantCulture, out _))
        {
            value = "'" + value;   // защита от выполнения формул при открытии в Excel
        }
        if (value.Contains(Separator) || value.Contains('"') || value.Contains('\n') || value.Contains('\r'))
        {
            value = "\"" + value.Replace("\"", "\"\"") + "\"";
        }
        return value;
    }
}
