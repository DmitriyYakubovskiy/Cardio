import tempfile
import unittest
from pathlib import Path

from process_cda import extract_by_encounter


BEFORE = """<ClinicalDocument xmlns="urn:hl7-org:v3"><component><structuredBody>"""
AFTER = "</structuredBody></component></ClinicalDocument>"


def section(title, content, timestamp=None, children=""):
    time = f'<effectiveTime value="{timestamp}"/>' if timestamp else ""
    return f"<component><section><title>{title}</title>{time}<text>{content}</text>{children}</section></component>"


def lab(name, value):
    return ("<table><tr><td>Наименование</td><td>Результат</td><td>Дата</td></tr>"
            f"<tr><td>{name}</td><td>{value}</td><td>05.12.2026 08:20</td></tr></table>")


class CdaEncounterTests(unittest.TestCase):
    def run_document(self, *sections):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "demo.xml"
            path.write_text(BEFORE + "".join(sections) + AFTER, encoding="utf-8")
            return extract_by_encounter(path)

    def test_same_day_encounters_keep_separate_history_and_labs(self):
        result = self.run_document(
            section("Осмотр кардиолога", "<paragraph>ИМТ: 26,1.</paragraph>", "202612050900",
                    section("Общий анализ крови", lab("Гемоглобин", "138"))),
            section("Осмотр кардиолога", "<paragraph>ИМТ: 25,8.</paragraph>", "202612051100",
                    section("Общий анализ крови", lab("Гемоглобин", "143"))),
            section("Общий анализ мокроты", lab("Характер мокроты", "слизистая"), "20261205"),
        )
        self.assertEqual(result["anamnesis"], [])
        self.assertEqual([
            (visit["key"], visit["date"], next(item["value"] for item in visit["anamnesis"] if item["feature"] == "ИМТ"))
            for visit in result["encounters"]
        ], [("1", "2026-12-05", "26.1"), ("2", "2026-12-05", "25.8")])
        self.assertCountEqual(
            [(item["encounter_key"], item["source_section"], item["panel"], item["value"]) for item in result["labs"]],
            [(None, "3", "other", "слизистая"), ("1", "1.1", "oak", "138"), ("2", "2.1", "oak", "143")],
        )

    def test_epicrisis_history_keeps_its_own_value(self):
        result = self.run_document(
            section("Выписной эпикриз", "",
                    children=section("Анамнез", "<paragraph>Артериальную гипертензию отрицает.</paragraph>")),
            section("Осмотр кардиолога", "<paragraph>Анамнез: Артериальная гипертензия с 2019 года.</paragraph>",
                    "202612050900"),
        )
        total_hypertension = next(item["value"] for item in result["anamnesis"] if item["feature"] == "АГ_анамнез")
        visit_hypertension = next(item["value"] for item in result["encounters"][0]["anamnesis"]
                                  if item["feature"] == "АГ_анамнез")
        self.assertEqual((total_hypertension, visit_hypertension), ("0", "1"))

    def test_ulcer_in_remission_is_separate_from_preceding_denial(self):
        result = self.run_document(
            section("Осмотр кардиолога",
                    "<paragraph>Анамнез: Гепатит отрицает, курить перестал. , "
                    "язвенная болезнь желудка, ремиссия.</paragraph>",
                    "202612050900",
                    section("Диагноз", "<paragraph>(K25.7) Язвенная болезнь желудка, ремиссия.</paragraph>")),
            section("Осмотр кардиолога", "<paragraph>Анамнез: Язвенную болезнь желудка отрицает.</paragraph>",
                    "202612051100"),
        )
        first, second = result["encounters"]
        ulcer = next(item for item in first["anamnesis"] if item["feature"] == "язва")
        denied_ulcer = next(item for item in second["anamnesis"] if item["feature"] == "язва")

        self.assertEqual((ulcer["value"], ulcer["method"], ulcer["conflict"]), ("1", "rule", None))
        self.assertEqual(denied_ulcer["value"], "0")
