"""Таблица анализа -> измерения.

Таблица из лабораторной системы:
  Наименование | Результат | Ед.изм. | Норма   | Флаг  | Дата
  Лейкоциты    | 9.0       | 10е9/л  | 4.0:8.8 | Повыш | 23.01.2023 11:48:22

Колонка нормы бывает названа «Норма» или «Референсные значения».
"""
import re
from dataclasses import dataclass

NAME_COLUMN = 'Наименование'
RESULT_COLUMN = 'Результат'
UNIT_COLUMN = 'Ед.изм.'
NORM_COLUMNS = ['Норма', 'Референсные значения']
FLAG_COLUMN = 'Флаг'
DATE_COLUMN = 'Дата'

NUMBER = re.compile(r'-?\d+(?:[.,]\d+)?')
DATE_TIME = re.compile(r'(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{1,2}):(\d{2})(?::(\d{2}))?)?')


@dataclass
class Measurement:
    name: str              # как в МИС: «Ср. конц. гемогл. в эритр.»
    value: str             # как в МИС: «32», «Отрицательный»
    number: float | None   # число, если результат — число
    unit: str
    norm: str
    flag: str              # «Повыш», «Пониж», «Норм» или ''
    measured_at: str       # 'ГГГГ-ММ-ДД ЧЧ:ММ:СС' из колонки «Дата»; '' — если её нет


def is_lab_table(rows):
    if not rows or not rows[0]:
        return False
    header = rows[0]
    return header[0].startswith(NAME_COLUMN) and RESULT_COLUMN in header


def read_lab_table(rows):
    """[Measurement] по строкам таблицы. Строки без названия пропускаем."""
    header = rows[0]
    measurements = []
    for row in rows[1:]:
        name = cell(header, row, [NAME_COLUMN])
        if not name:
            continue
        value = cell(header, row, [RESULT_COLUMN])
        measurements.append(Measurement(
            name=name,
            value=value,
            number=parse_number(value),
            unit=cell(header, row, [UNIT_COLUMN]),
            norm=cell(header, row, NORM_COLUMNS),
            flag=cell(header, row, [FLAG_COLUMN]),
            measured_at=parse_date_time(cell(header, row, [DATE_COLUMN])),
        ))
    return measurements


def cell(header, row, column_names):
    """Значение ячейки в первой найденной колонке из списка; нет колонки или ячейки — ''."""
    for column_name in column_names:
        if column_name in header:
            index = header.index(column_name)
            if index < len(row):
                return row[index].strip()
            return ''
    return ''


def parse_number(value):
    """'6,32' -> 6.32; '<0.5', 'Отрицательный' -> None (это не точное число)."""
    text = value.strip()
    if NUMBER.fullmatch(text):
        return float(text.replace(',', '.'))
    return None


def parse_date_time(value):
    """'23.01.2023 11:48:22' -> '2023-01-23 11:48:22'; без времени -> '2023-01-23'; нет даты -> ''."""
    match = DATE_TIME.search(value)
    if not match:
        return ''
    day, month, year, hours, minutes, seconds = match.groups()
    result = f'{year}-{int(month):02d}-{int(day):02d}'
    if hours is not None:
        result += f' {int(hours):02d}:{minutes}:{seconds or "00"}'
    return result
