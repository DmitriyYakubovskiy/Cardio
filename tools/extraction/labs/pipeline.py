"""CDA -> измерения -> пробы.

Измерение — одна строка таблицы анализа («Креатинин 90,7 мкмоль/л»).
Проба — строка итоговой таблицы вида анализа: все показатели одной панели, взятые в одно время.

Почему пробы, а не документы: биохимия в МИС разбита на десятки документов по 1–2 теста
(«Креатинин» — отдельно, «Глюкоза» — отдельно), но у тестов одного забора крови одинаковое время
в колонке «Дата». Собираем их в одну строку.
"""
import re
from dataclasses import dataclass, field

from extraction.common.cda import read_cda
from extraction.labs import derived
from extraction.labs.dictionary import CODE_ORDER, code_for
from extraction.labs.lab_table import is_lab_table, read_lab_table
from extraction.labs.panels import classify

# Служебные строки таблиц: в длинную выгрузку идут, в таблицу вида анализа — нет
SERVICE_ROW = re.compile(
    r'^(Комментарий|Информация о производителе|Интерференция|№ серии|Тест система|Рекомендации к)',
    re.IGNORECASE,
)


@dataclass
class LabResult:
    """Одно измерение с привязкой к карте, виду анализа и коду словаря."""
    file: str
    patient: str | None
    panel: object            # Panel
    section_title: str
    sample_time: str         # время взятия, а если его нет — дата документа
    measurement: object      # Measurement
    code: str                # код словаря или ''


@dataclass
class Sample:
    """Строка таблицы вида анализа."""
    file: str
    patient: str | None
    panel_code: str
    sample_time: str
    section_titles: list = field(default_factory=list)
    values: dict = field(default_factory=dict)       # колонка -> значение
    conflicts: list = field(default_factory=list)    # 'колонка: было X, ещё Y'


def extract_lab_results(path, file_name):
    """Все измерения из таблиц анализов одного CDA-файла."""
    cda = read_cda(path)
    return [result for section in cda.sections for result in extract_section_results(section, file_name, cda.patient)]


def extract_section_results(section, file_name, patient):
    results = []
    for rows in section.tables:
        if not is_lab_table(rows):
            continue
        measurements = read_lab_table(rows)
        panel = classify(section.title, [measurement.name for measurement in measurements])
        for measurement in measurements:
            results.append(LabResult(
                file=file_name,
                patient=patient,
                panel=panel,
                section_title=section.title,
                sample_time=measurement.measured_at or document_date(section.date),
                measurement=measurement,
                code=code_for(measurement.name, measurement.unit, panel),
            ))
    return results


def document_date(date):
    """'20230123' -> '2023-01-23'; нет даты -> ''."""
    if not date:
        return ''
    return f'{date[:4]}-{date[4:6]}-{date[6:8]}'


def group_samples(results):
    """Измерения -> пробы: один файл, один вид анализа, одно время взятия."""
    samples = {}
    for result in results:
        if SERVICE_ROW.search(result.measurement.name):
            continue
        key = (result.file, result.panel.code, result.sample_time)
        if key not in samples:
            samples[key] = Sample(file=result.file, patient=result.patient,
                                  panel_code=result.panel.code, sample_time=result.sample_time)
        sample = samples[key]

        if result.section_title not in sample.section_titles:
            sample.section_titles.append(result.section_title)

        column = result.code or result.measurement.name
        value = result.measurement.number
        if value is None:
            value = result.measurement.value
        add_value(sample, column, value)

    for sample in samples.values():
        add_derived_values(sample)
    return list(samples.values())


def add_value(sample, column, value):
    """Первое значение остаётся. Повтор с тем же значением (документ вставлен дважды) — не противоречие."""
    if column not in sample.values:
        sample.values[column] = value
        return
    if sample.values[column] != value:
        sample.conflicts.append(f'{column}: {sample.values[column]} и {value}')


def add_derived_values(sample):
    numbers = {}
    for column, value in sample.values.items():
        if isinstance(value, float):
            numbers[column] = value
    for code, value in derived.compute(numbers).items():
        sample.values[code] = value


def panel_columns(samples, uses_dictionary):
    """Порядок колонок таблицы вида анализа: коды словаря в порядке словаря, потом прочие показатели
    в порядке первого появления."""
    seen = []
    for sample in samples:
        for column in sample.values:
            if column not in seen:
                seen.append(column)

    columns = []
    if uses_dictionary:
        for code in CODE_ORDER:
            if code in seen:
                columns.append(code)
    for column in seen:
        if column not in columns:
            columns.append(column)
    return columns
