using System.Text;
using SmartExport.Services.Ingest;

namespace SmartExport.UnitTests;

public sealed class CdaValidatorTests
{
    [Fact]
    public void AcceptsWellFormedCda()
    {
        var cda = """<ClinicalDocument xmlns="urn:hl7-org:v3"><title>Тест</title></ClinicalDocument>"""u8;
        Assert.Null(CdaValidator.Validate(cda.ToArray()));
    }

    [Theory]
    [InlineData("", "Пустой файл")]
    [InlineData("<ClinicalDocument xmlns='urn:hl7-org:v3'><title>Тест</ClinicalDocument>", "Некорректный XML")]
    [InlineData("<ClinicalDocument xmlns='urn:example:other' />", "Это не CDA")]
    public void RejectsInvalidContent(string xml, string expectedPrefix)
    {
        var error = Assert.IsType<string>(CdaValidator.Validate(Encoding.UTF8.GetBytes(xml)));
        Assert.StartsWith(expectedPrefix, error);
    }
}
