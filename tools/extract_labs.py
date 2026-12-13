"""Извлечь анализы из CDA: таблица на каждый вид анализа + все измерения одной длинной таблицей.

  python tools/extract_labs.py --out samples/labs samples/cda/corpus/*.xml

В папке --out:
  lab_measurements.csv  — каждое измерение: вид анализа, время взятия, название в МИС, код словаря,
                          значение, единица, норма, флаг;
  lab_<вид>.csv         — строка = проба (один забор), колонки = показатели (коды словаря, где есть).
В консоль — сводка: сколько проб каждого вида, какие показатели крови без кода словаря, единицы по кодам.
"""
import collections
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from extraction.labs.panels import PANEL_BY_CODE  # noqa: E402
from extraction.labs.pipeline import extract_lab_results, group_samples, panel_columns  # noqa: E402

MEASUREMENT_COLUMNS = ['file', 'patient', 'вид_анализа', 'раздел', 'взятие', 'показатель_МИС', 'код',
                       'значение', 'число', 'единица', 'норма', 'флаг']


def write_csv(path, header, rows):
    with open(path, 'w', encoding='utf-8-sig', newline='') as file:
        writer = csv.writer(file, delimiter=';')
        writer.writerow(header)
        writer.writerows(rows)


def measurement_rows(results):
    rows = []
    for result in results:
        measurement = result.measurement
        rows.append([result.file, result.patient, result.panel.code, result.section_title, result.sample_time,
                     measurement.name, result.code, measurement.value,
                     '' if measurement.number is None else measurement.number,
                     measurement.unit, measurement.norm, measurement.flag])
    return rows


def write_panel_tables(out_folder, samples):
    samples_by_panel = collections.defaultdict(list)
    for sample in samples:
        samples_by_panel[sample.panel_code].append(sample)

    for panel_code, panel_samples in samples_by_panel.items():
        panel = PANEL_BY_CODE[panel_code]
        columns = panel_columns(panel_samples, panel.uses_dictionary)
        header = ['file', 'patient', 'взятие', 'разделы'] + columns + ['противоречия']
        rows = []
        for sample in panel_samples:
            row = [sample.file, sample.patient, sample.sample_time, ' / '.join(sample.section_titles)]
            for column in columns:
                row.append(sample.values.get(column, ''))
            row.append('; '.join(sample.conflicts))
            rows.append(row)
        write_csv(os.path.join(out_folder, f'lab_{panel_code}.csv'), header, rows)


def print_summary(results, samples):
    print('\nВиды анализов:')
    tables = collections.Counter()
    sample_count = collections.Counter()
    measurements = collections.Counter()
    for result in results:
        measurements[result.panel.code] += 1
    for sample in samples:
        sample_count[sample.panel_code] += 1
    for code, count in measurements.most_common():
        print(f'  {code:22} проб {sample_count[code]:5}   измерений {count:6}   ({PANEL_BY_CODE[code].title})')

    blood_total = 0
    blood_coded = 0
    unmapped = collections.Counter()
    units_by_code = collections.defaultdict(collections.Counter)
    for result in results:
        if not result.panel.uses_dictionary:
            continue
        blood_total += 1
        if result.code:
            blood_coded += 1
            units_by_code[result.code][result.measurement.unit] += 1
        elif not result.measurement.name.lower().startswith('комментарий'):
            unmapped[result.measurement.name] += 1
    print(f'\nПоказатели панелей словаря с кодом: {blood_coded}/{blood_total} = {blood_coded / blood_total:.1%}')
    print('Без кода словаря (в словаре исследования таких колонок нет):')
    for name, count in unmapped.most_common(15):
        print(f'  {count:5}  {name}')

    print('\nКоды, у которых в МИС встречается больше одной единицы:')
    for code, units in units_by_code.items():
        if len(units) > 1:
            print(f'  {code:16} {dict(units)}')

    conflicts = 0
    for sample in samples:
        conflicts += len(sample.conflicts)
    print(f'\nПротиворечий внутри проб (один показатель, одно время, разные значения): {conflicts}')
    del tables


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    arguments = sys.argv[1:]
    if arguments[:1] != ['--out']:
        print(__doc__)
        return
    out_folder = arguments[1]
    paths = arguments[2:]
    os.makedirs(out_folder, exist_ok=True)

    results = []
    for path in paths:
        results.extend(extract_lab_results(path, os.path.basename(path)))
    samples = group_samples(results)

    write_csv(os.path.join(out_folder, 'lab_measurements.csv'), MEASUREMENT_COLUMNS, measurement_rows(results))
    write_panel_tables(out_folder, samples)
    print(f'{len(paths)} карт, {len(results)} измерений, {len(samples)} проб -> {out_folder}')
    print_summary(results, samples)


if __name__ == '__main__':
    main()
