using System.Xml;

namespace SmartExport.Services.Ingest;

/// <summary>
/// Проверка до постановки в очередь: битый файл отклоняем сразу, а не роняем обработчик
/// (в прототипе smart_export_2_0 повреждённые файлы принимались с кодом 202 — см. docs/concept.md).
/// </summary>
public static class CdaValidator
{
    private const string Hl7Namespace = "urn:hl7-org:v3";

    /// <summary>null — файл годится; иначе — понятная причина отказа.</summary>
    public static string? Validate(byte[] content)
    {
        if (content.Length == 0)
        {
            return "Пустой файл";
        }

        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,   // защита от XXE и «бомб» из сущностей
            XmlResolver = null,
            IgnoreComments = true,
        };

        try
        {
            using var stream = new MemoryStream(content);
            using var reader = XmlReader.Create(stream, settings);
            reader.MoveToContent();
            if (reader.LocalName != "ClinicalDocument" || reader.NamespaceURI != Hl7Namespace)
            {
                return "Это не CDA: корневой элемент должен быть ClinicalDocument (urn:hl7-org:v3)";
            }
            while (reader.Read())
            {
                // дочитываем до конца, чтобы найти ошибки разметки в любом месте файла
            }
        }
        catch (XmlException exception)
        {
            return $"Некорректный XML (строка {exception.LineNumber})";
        }
        return null;
    }
}
