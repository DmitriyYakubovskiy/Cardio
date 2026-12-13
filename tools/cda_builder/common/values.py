"""Преобразование значений из Word в формат CDA: даты, числа, коды."""
import re

NUMBER = re.compile(r'-?\d+(\.\d+)?')
NOT_WORD = re.compile(r'\W+')
SLUG_MAX_LENGTH = 40


def hl7_timestamp(date, time=None):
    """'23.01.2023' -> '20230123'; с временем '11:48:22' -> '20230123114822'."""
    day, month, year = date.split('.')
    result = year + month + day
    if time:
        parts = time.split(':')
        hours = parts[0].zfill(2)
        minutes = parts[1]
        if len(parts) > 2:
            seconds = parts[2]
        else:
            seconds = '00'
        result += hours + minutes + seconds
    return result


def parse_number(value):
    """'90,7' -> '90.7'; не число -> None. Возвращаем строку, чтобы не менять запись числа."""
    value = value.strip().replace(',', '.')
    if NUMBER.fullmatch(value):
        return value
    return None


def slug(name):
    """Локальный код показателя из названия: 'Общий анализ крови' -> 'общий_анализ_крови'."""
    return NOT_WORD.sub('_', name.lower()).strip('_')[:SLUG_MAX_LENGTH]
