"""Разобрать один CDA и напечатать результат в JSON (stdout).

  python tools/process_cda.py <файл CDA>
  python tools/process_cda.py <файл CDA> --encounters

Режим --encounters возвращает результаты с привязкой к приёмам: верхний anamnesis берётся из эпикриза,
каждый приём получает собственный anamnesis, а лабораторные строки получают ссылку на приём,
если исходная секция вложена в него.

Выход:
  {
    "patient": "PT-…", "admission": "2023-01-23", "discharge": "2023-01-30",
    "anamnesis": [{"feature", "value", "method", "quote", "conflict"}],
    "labs":      [{"panel", "section", "sample_time", "name", "code", "value", "number", "unit", "norm", "flag"}],
  }
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extraction.anamnesis.encounters import epicrisis_history, extract_history, group_sections, section_key
from extraction.anamnesis.pipeline import extract_card
from extraction.common.cda import read_cda
from extraction.labs.pipeline import extract_lab_results, extract_section_results


def iso_date(value):
    """'20230123' -> '2023-01-23'; None -> None."""
    if not value:
        return None
    return f'{value[:4]}-{value[4:6]}-{value[6:8]}'


def anamnesis_items(card):
    items = []
    for feature, found in card.values.items():
        if found.value is None:
            continue
        items.append({
            'feature': feature,
            'value': str(found.value),
            'method': found.method,
            'quote': found.quote,
            'conflict': found.conflict,
        })
    return items


def lab_items(path):
    return [lab_item(result) for result in extract_lab_results(path, os.path.basename(path))]


def lab_item(result):
    measurement = result.measurement
    return {
        'panel': result.panel.code,
        'section': result.section_title,
        'sample_time': result.sample_time,
        'name': measurement.name,
        'code': result.code,
        'value': measurement.value,
        'number': measurement.number,
        'unit': measurement.unit,
        'norm': measurement.norm,
        'flag': measurement.flag,
    }


def scoped_labs(document, file_name, sections, encounter_key=None):
    return [
        lab_item(result) | {'source_section': section_key(section), 'encounter_key': encounter_key}
        for section in sections
        for result in extract_section_results(section, file_name, document.patient)
    ]


def extract_by_encounter(path):
    return extract_document(read_cda(path), os.path.basename(path))


def extract_document(document, file_name=''):
    encounters, outside_encounters = group_sections(document)
    overall_history = epicrisis_history(document, outside_encounters)
    result = {
        'patient': document.patient,
        'admission': iso_date(document.admission),
        'discharge': iso_date(document.discharge),
        'anamnesis': anamnesis_items(overall_history) if overall_history else [],
        'labs': scoped_labs(document, file_name, outside_encounters),
        'encounters': [],
    }
    for sections in encounters:
        root = sections[0]
        key = section_key(root)
        history = extract_history(document, sections, root.date or document.admission)
        result['encounters'].append({
            'key': key,
            'title': root.title,
            'date': iso_date(root.date),
            'effective_time': root.effective_time,
            'anamnesis': anamnesis_items(history) if history else [],
        })
        result['labs'].extend(scoped_labs(document, file_name, sections, key))
    return result


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    path = sys.argv[1]
    if sys.argv[2:] == ['--encounters']:
        json.dump(extract_by_encounter(path), sys.stdout, ensure_ascii=False)
        return
    card = extract_card(path)
    result = {
        'patient': card.patient,
        'admission': iso_date(card.admission),
        'discharge': iso_date(card.discharge),
        'anamnesis': anamnesis_items(card),
        'labs': lab_items(path),
    }
    json.dump(result, sys.stdout, ensure_ascii=False)


if __name__ == '__main__':
    main()
