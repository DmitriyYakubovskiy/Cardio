"""Извлечь колонки «Таблицы анамнез» из CDA.

  python tools/extract_anamnesis.py samples/cda/narrative/epicrisis_1.xml
  python tools/extract_anamnesis.py --csv samples/cda/all58.csv samples/cda/corpus/*.xml

В CSV для каждой колонки три поля: значение, метод (kv / rule / dx / icd … / instr / derived / absent)
и цитата из карты. Последняя колонка — противоречия источников.
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extraction.anamnesis.columns import COLUMNS  # noqa: E402
from extraction.anamnesis.pipeline import extract_card  # noqa: E402


def card_to_row(path, card):
    row = {'file': os.path.basename(path), 'patient': card.patient}
    for column in COLUMNS:
        found = card.values.get(column)
        if found is None:
            row[column] = ''
            row[column + '__метод'] = ''
            row[column + '__цитата'] = ''
            continue
        row[column] = '' if found.value is None else found.value
        row[column + '__метод'] = found.method
        row[column + '__цитата'] = found.quote

    conflicts = []
    for column, found in card.values.items():
        if found.conflict:
            conflicts.append(f'{column}: {found.value} vs {found.conflict}')
    row['conflicts'] = '; '.join(conflicts)
    return row


def print_card(path, card):
    print(f'\n=== {os.path.basename(path)}  пациент {card.patient}')
    for column in COLUMNS:
        found = card.values.get(column)
        if found is None:
            print(f'  {column:20} = null')
            continue
        print(f'  {column:20} = {found.value!s:10} [{found.method}] «{found.quote[:110]}»')
        if found.conflict:
            print(f'  {"":20}   ! противоречие: {found.conflict[:100]}')


def write_csv(path, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]), delimiter=';')
        writer.writeheader()
        writer.writerows(rows)


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    arguments = sys.argv[1:]
    csv_path = None
    if arguments[:1] == ['--csv']:
        csv_path = arguments[1]
        arguments = arguments[2:]

    rows = []
    for path in arguments:
        card = extract_card(path)
        rows.append(card_to_row(path, card))
        if csv_path is None:
            print_card(path, card)

    if csv_path is not None:
        write_csv(csv_path, rows)
        print(f'{len(rows)} карт -> {csv_path}')


if __name__ == '__main__':
    main()
