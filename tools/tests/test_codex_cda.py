"""Дополнительная проверка наследования дат разделов CDA."""

import tempfile
import unittest
from pathlib import Path

from extraction.common.cda import read_cda


class CodexCdaTests(unittest.TestCase):
    def test_cda_05_explicit_child_date_does_not_change_sibling_date(self) -> None:
        xml = """<ClinicalDocument xmlns="urn:hl7-org:v3">
  <component><structuredBody><component><section>
    <title>Осмотр</title><effectiveTime value="20240403100000" />
    <component><section>
      <title>Уточнение</title><effectiveTime value="20240404120000" />
      <component><section><title>Подробности</title></section></component>
    </section></component>
    <component><section><title>Итог</title></section></component>
  </section></component></structuredBody></component>
</ClinicalDocument>"""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "codex-cda.xml"
            path.write_text(xml, encoding="utf-8")

            cda = read_cda(path)

        self.assertEqual(
            [(section.path, section.date) for section in cda.sections],
            [
                (["Осмотр"], "20240403"),
                (["Осмотр", "Уточнение"], "20240404"),
                (["Осмотр", "Уточнение", "Подробности"], "20240404"),
                (["Осмотр", "Итог"], "20240403"),
            ],
        )
