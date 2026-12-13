"""Проверки шапки, структуры и содержимого вымышленных CDA-документов."""

import tempfile
import unittest
from pathlib import Path

from extraction.common.cda import read_cda


class ReadCdaTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "document.xml"

    def write_cda(self, body: str) -> None:
        self.path.write_text(
            f'<ClinicalDocument xmlns="urn:hl7-org:v3">{body}</ClinicalDocument>',
            encoding="utf-8",
        )

    def test_header_reads_patient_and_truncates_timestamps(self) -> None:
        self.write_cda("""
  <recordTarget><patientRole><id extension="FICTIONAL-42" /></patientRole></recordTarget>
  <componentOf><encompassingEncounter><effectiveTime>
    <low value="20250304081500+0500" />
    <high value="20250307164500+0500" />
  </effectiveTime></encompassingEncounter></componentOf>
""")

        cda = read_cda(self.path)

        self.assertEqual(
            (cda.patient, cda.admission, cda.discharge),
            ("FICTIONAL-42", "20250304", "20250307"),
        )

    def test_header_returns_none_for_absent_elements(self) -> None:
        self.write_cda("")

        cda = read_cda(self.path)

        self.assertEqual((cda.patient, cda.admission, cda.discharge), (None, None, None))

    def test_header_returns_none_for_unknown_admission(self) -> None:
        self.write_cda("""
  <recordTarget><patientRole><id extension="FICTIONAL-43" /></patientRole></recordTarget>
  <componentOf><encompassingEncounter><effectiveTime>
    <low nullFlavor="UNK" />
    <high value="20250309" />
  </effectiveTime></encompassingEncounter></componentOf>
""")

        cda = read_cda(self.path)

        self.assertEqual(
            (cda.patient, cda.admission, cda.discharge),
            ("FICTIONAL-43", None, "20250309"),
        )

    def test_section_paths_and_date_inheritance_across_branches(self) -> None:
        self.write_cda("""
  <component><structuredBody>
    <component><section>
      <title>Осмотр</title>
      <effectiveTime value="20250305110000" />
      <component><section>
        <title>Повторный осмотр</title>
        <effectiveTime value="20250306130000" />
        <component><section><title>Наблюдения</title></section></component>
      </section></component>
      <component><section>
        <title>План</title>
        <component><section><title>Наблюдения</title></section></component>
      </section></component>
    </section></component>
    <component><section>
      <title>Справка</title>
      <component><section>
        <title>Примечания</title>
        <component><section><title>Наблюдения</title></section></component>
      </section></component>
    </section></component>
  </structuredBody></component>
""")

        cda = read_cda(self.path)

        self.assertEqual(
            [(section.title, section.path, section.date) for section in cda.sections],
            [
                ("Осмотр", ["Осмотр"], "20250305"),
                ("Повторный осмотр", ["Осмотр", "Повторный осмотр"], "20250306"),
                ("Наблюдения", ["Осмотр", "Повторный осмотр", "Наблюдения"], "20250306"),
                ("План", ["Осмотр", "План"], "20250305"),
                ("Наблюдения", ["Осмотр", "План", "Наблюдения"], "20250305"),
                ("Справка", ["Справка"], None),
                ("Примечания", ["Справка", "Примечания"], None),
                ("Наблюдения", ["Справка", "Примечания", "Наблюдения"], None),
            ],
        )

    def test_section_text_and_tables_keep_content_in_order(self) -> None:
        self.write_cda("""
  <component><structuredBody><component><section>
    <title>Измерения</title>
    <text>
      <paragraph>Измерения выполнены <content>утром</content>.</paragraph>
      <table><tbody>
        <tr><td>Пульс</td><td /><td>72 уд/мин</td></tr>
        <tr><td>Давление</td><td>120</td><td>80</td></tr>
      </tbody></table>
      <paragraph>Дополнительная запись.</paragraph>
      <table><tbody><tr><td>Температура</td><td>36,6</td></tr></tbody></table>
    </text>
    <component><section>
      <title>Контроль</title>
      <text>
        <paragraph>Контроль выполнен вечером.</paragraph>
        <table><tbody><tr><td>Частота дыхания</td><td>16</td></tr></tbody></table>
      </text>
    </section></component>
  </section></component></structuredBody></component>
""")

        cda = read_cda(self.path)

        self.assertEqual(
            [(section.title, section.text, section.tables) for section in cda.sections],
            [
                (
                    "Измерения",
                    "Измерения выполнены утром.\nПульс\n72 уд/мин\nДавление\n120\n80\n"
                    "Дополнительная запись.\nТемпература\n36,6",
                    [
                        [["Пульс", "", "72 уд/мин"], ["Давление", "120", "80"]],
                        [["Температура", "36,6"]],
                    ],
                ),
                (
                    "Контроль",
                    "Контроль выполнен вечером.\nЧастота дыхания\n16",
                    [[["Частота дыхания", "16"]]],
                ),
            ],
        )
