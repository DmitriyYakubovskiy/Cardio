"""Проверки чтения CDA и контракта Python-обработчика."""
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree.ElementTree import ParseError

import process_cda
from extraction.common.cda import CdaFile, read_cda


class ExtractionTests(unittest.TestCase):
    def _write_cda(self, xml: str) -> Path:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / 'образец.xml'
        path.write_text(xml, encoding='utf-8')
        return path

    def test_cda_01_read_cda_loads_header_nested_sections_and_table(self) -> None:
        xml = """<ClinicalDocument xmlns="urn:hl7-org:v3">
  <recordTarget><patientRole><id extension="TEST-1" /></patientRole></recordTarget>
  <componentOf><encompassingEncounter><effectiveTime>
    <low value="20230305100000" /><high value="20230307100000" />
  </effectiveTime></encompassingEncounter></componentOf>
  <component><structuredBody><component><section>
    <title>Осмотр</title><effectiveTime value="20230306140000" />
    <text><paragraph>Синтетический документ</paragraph></text>
    <component><section>
      <title>Таблица</title>
      <text><table><tbody>
        <tr><td>Код</td><td>Значение</td></tr>
        <tr><td>TEST</td><td>42</td></tr>
      </tbody></table></text>
    </section></component>
  </section></component></structuredBody></component>
</ClinicalDocument>"""
        cda = read_cda(self._write_cda(xml))

        self.assertEqual((cda.patient, cda.admission, cda.discharge), ('TEST-1', '20230305', '20230307'))
        self.assertEqual(len(cda.sections), 2)
        parent, child = cda.sections
        self.assertEqual(parent.text, 'Синтетический документ')
        self.assertEqual(child.path, ['Осмотр', 'Таблица'])
        self.assertEqual(child.date, parent.date)
        self.assertEqual(child.date, '20230306')
        self.assertEqual(child.tables, [[['Код', 'Значение'], ['TEST', '42']]])

    def test_cda_02_read_cda_rejects_malformed_xml(self) -> None:
        path = self._write_cda('<ClinicalDocument xmlns="urn:hl7-org:v3"><component></ClinicalDocument>')

        with self.assertRaises(ParseError):
            read_cda(path)

    def test_cda_03_read_cda_accepts_document_without_header_fields_or_sections(self) -> None:
        path = self._write_cda('<ClinicalDocument xmlns="urn:hl7-org:v3" />')

        cda = read_cda(path)

        self.assertEqual(cda, CdaFile(patient=None, admission=None, discharge=None, sections=[]))

    def test_cda_04_read_cda_preserves_empty_cells_and_reads_inline_text(self) -> None:
        xml = """<ClinicalDocument xmlns="urn:hl7-org:v3">
  <recordTarget><patientRole><id extension="TEST-2" /></patientRole></recordTarget>
  <componentOf><encompassingEncounter><effectiveTime>
    <low value="20240229" />
  </effectiveTime></encompassingEncounter></componentOf>
  <component><structuredBody><component><section>
    <title> Осмотр </title>
    <component><section>
      <title> Результаты </title>
      <text><table><tbody><tr>
        <td>  TEST <content>02</content>  </td><td/><td> 0 </td>
      </tr></tbody></table></text>
    </section></component>
  </section></component></structuredBody></component>
</ClinicalDocument>"""

        cda = read_cda(self._write_cda(xml))

        self.assertEqual((cda.patient, cda.admission, cda.discharge), ('TEST-2', '20240229', None))
        self.assertEqual(len(cda.sections), 2)
        parent, child = cda.sections
        self.assertEqual(parent.path, ['Осмотр'])
        self.assertEqual(child.path, ['Осмотр', 'Результаты'])
        self.assertIsNone(child.date)
        self.assertEqual(child.tables, [[['TEST 02', '', '0']]])

    def test_anamnesis_items_serializes_existing_values_and_skips_missing(self):
        card = SimpleNamespace(values={
            'TEST-1': SimpleNamespace(value=0, method='test', quote='Исходный текст', conflict='Другое значение'),
            'TEST-2': SimpleNamespace(value=None),
        })

        items = process_cda.anamnesis_items(card)

        self.assertEqual(items, [{
            'feature': 'TEST-1', 'value': '0', 'method': 'test',
            'quote': 'Исходный текст', 'conflict': 'Другое значение',
        }])

    def test_main_passes_file_path_and_prints_one_utf8_json_document(self):
        path = 'временные файлы/образец.xml'
        card = SimpleNamespace(patient='TEST-1', admission='20230305', discharge=None)
        anamnesis = [{'feature': 'TEST', 'value': 'Пример'}]
        labs = [{'name': 'Тестовый показатель', 'number': 42}]

        with io.BytesIO() as output, io.TextIOWrapper(output, encoding='ascii') as stdout:
            with (
                patch.object(process_cda.sys, 'argv', ['process_cda.py', path]),
                patch.object(process_cda.sys, 'stdout', stdout),
                patch.object(process_cda, 'extract_card', return_value=card) as extract_card,
                patch.object(process_cda, 'anamnesis_items', return_value=anamnesis) as anamnesis_items,
                patch.object(process_cda, 'lab_items', return_value=labs) as lab_items,
            ):
                process_cda.main()
            stdout.flush()
            raw = output.getvalue()

        extract_card.assert_called_once_with(path)
        anamnesis_items.assert_called_once_with(card)
        lab_items.assert_called_once_with(path)
        self.assertIn('Пример'.encode('utf-8'), raw)
        self.assertEqual(json.loads(raw), {
            'patient': 'TEST-1', 'admission': '2023-03-05', 'discharge': None,
            'anamnesis': anamnesis, 'labs': labs,
        })
