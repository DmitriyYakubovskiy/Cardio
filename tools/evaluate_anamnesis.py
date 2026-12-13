"""Сравнить извлечение с ручной разметкой.

  python tools/evaluate_anamnesis.py samples/gold/anamnesis_holdout_v0.csv samples/cda/corpus

Проверяются только колонки, которые есть в файле разметки. Пустая ячейка = null («нет сведений»);
совпадением считается и null == null. Разметка v0 сделана не врачом — она для регрессионных проверок
правил, а не клиническая истина.
"""
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extraction.anamnesis.columns import COLUMNS  # noqa: E402
from extraction.anamnesis.pipeline import extract_card  # noqa: E402


def normalize(value):
    """'1', '1.0', 1 -> 1.0; '' и None -> None; прочее — как есть."""
    if value in ('', None):
        return None
    try:
        return round(float(value), 2)
    except ValueError:
        return value


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    gold_path = sys.argv[1]
    cda_folder = sys.argv[2]

    with open(gold_path, encoding='utf-8-sig') as file:
        gold_rows = list(csv.DictReader(file, delimiter=';'))

    columns = []
    for column in COLUMNS:
        if column in gold_rows[0]:
            columns.append(column)

    correct = {}
    total = {}
    errors = []
    for column in columns:
        correct[column] = 0
        total[column] = 0

    for gold in gold_rows:
        card = extract_card(os.path.join(cda_folder, gold['card'] + '.xml'))
        for column in columns:
            found = card.values.get(column)
            predicted = normalize(found.value) if found else None
            expected = normalize(gold[column])
            total[column] += 1
            if predicted == expected:
                correct[column] += 1
            else:
                quote = found.quote if found else ''
                has_conflict = bool(found and found.conflict)
                errors.append((gold['card'], column, expected, predicted, quote, has_conflict))

    all_correct = sum(correct.values())
    all_total = sum(total.values())
    print(f'Совпало {all_correct}/{all_total} = {all_correct / all_total:.1%}\n')
    for column in columns:
        print(f'  {column:12} {correct[column]:3}/{total[column]}')

    print('\nОшибки (карта, признак, эталон, найдено, флаг противоречия, цитата):')
    for card_id, column, expected, predicted, quote, has_conflict in errors:
        flag = '[флаг]' if has_conflict else '      '
        print(f'  {card_id:>4} {column:12} {str(expected):5} -> {str(predicted):5} {flag} «{quote[:90]}»')


if __name__ == '__main__':
    main()
