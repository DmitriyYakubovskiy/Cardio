using System.Text;
using Microsoft.Extensions.Options;
using SmartExport.FakeMis.Settings;

namespace SmartExport.FakeMis.Services;

/// <summary>Одна отправка МИС: какая карта, какой файл, какое содержимое и что это за событие.</summary>
public record MisDocument(string MisCardId, string FileName, byte[] Content, string Kind);

/// <summary>
/// Откуда фейковая МИС берёт карты: CDA-файлы из папки. Каждая отправка — одно из трёх:
/// новая карта, обновление уже отправленной (содержимое изменено — новая версия) или повтор того же файла.
/// </summary>
public class CardSource
{
    public const string KindNew = "новая карта";
    public const string KindUpdate = "обновление карты";
    public const string KindDuplicate = "повтор";

    private readonly FakeMisSettings settings;
    private readonly Random random = new();
    private readonly List<string> files;
    private readonly Dictionary<string, byte[]> lastSent = new();
    private readonly Dictionary<string, int> revisions = new();
    private int nextFileIndex;

    public CardSource(IOptions<FakeMisSettings> settings)
    {
        this.settings = settings.Value;
        files = LoadFileList(this.settings.SourceFolder);
    }

    public int FileCount => files.Count;

    public MisDocument Next()
    {
        var dice = random.NextDouble();
        var allFilesSent = nextFileIndex >= files.Count;
        var anythingSent = lastSent.Count > 0;

        if (anythingSent && dice < settings.DuplicateShare)
        {
            return Duplicate();
        }
        if (anythingSent && (allFilesSent || dice < settings.DuplicateShare + settings.UpdateShare))
        {
            return Update();
        }
        return NewCard();
    }

    private MisDocument NewCard()
    {
        var path = files[nextFileIndex];
        nextFileIndex++;

        var misCardId = settings.CardIdPrefix + Path.GetFileNameWithoutExtension(path);
        var content = File.ReadAllBytes(path);
        lastSent[misCardId] = content;
        return new MisDocument(misCardId, Path.GetFileName(path), content, KindNew);
    }

    private MisDocument Update()
    {
        var misCardId = PickSentCard();
        var revision = revisions.GetValueOrDefault(misCardId) + 1;
        revisions[misCardId] = revision;

        // в настоящей МИС врач дописал бы карту; здесь достаточно, чтобы изменилось содержимое и хеш
        var marker = Encoding.UTF8.GetBytes($"\n<!-- fake-mis: правка {revision}, {DateTime.UtcNow:O} -->\n");
        var content = lastSent[misCardId].Concat(marker).ToArray();
        lastSent[misCardId] = content;
        return new MisDocument(misCardId, $"{misCardId}-rev{revision}.xml", content, KindUpdate);
    }

    private MisDocument Duplicate()
    {
        var misCardId = PickSentCard();
        return new MisDocument(misCardId, $"{misCardId}.xml", lastSent[misCardId], KindDuplicate);
    }

    private string PickSentCard()
    {
        var cards = lastSent.Keys.ToList();
        return cards[random.Next(cards.Count)];
    }

    private static List<string> LoadFileList(string folder)
    {
        if (!Directory.Exists(folder))
        {
            return new List<string>();
        }
        // по номеру файла: 1.xml, 2.xml, … 10.xml, а не 1, 10, 100, 2
        return Directory.GetFiles(folder, "*.xml")
            .OrderBy(path => int.TryParse(Path.GetFileNameWithoutExtension(path), out var number) ? number : int.MaxValue)
            .ThenBy(path => path, StringComparer.Ordinal)
            .ToList();
    }
}
