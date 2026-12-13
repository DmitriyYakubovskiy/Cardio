"""Даты в тексте: поиск, сравнение с датой поступления, формат для таблицы."""
import re
from datetime import datetime

# 23.01.2023 или 23.01.23
FULL_DATE = re.compile(r'\b(\d{1,2})\.(\d{1,2})\.(\d{4}|\d{2})\b')
# Любой год 1900–2099 — для «было ли до поступления»
ANY_YEAR = re.compile(r'(?<!\d)(19\d\d|20\d\d)(?!\d)')
# Правдоподобный год события 1950–2049 — для записи даты в таблицу
EVENT_YEAR = re.compile(r'(?<!\d)(19[5-9]\d|20[0-4]\d)(?!\d)')

# Текущий эпизод часто начинается за 1–2 недели до поступления («ухудшение с 18.11», поступил 23.11):
# события ближе этого числа дней к поступлению — текущие, а не анамнез.
CURRENT_WINDOW_DAYS = 30


def to_datetime(day, month, year):
    """Строки из FULL_DATE -> datetime или None, если такой даты нет (31.02)."""
    year = int(year)
    if year < 100:
        year += 2000
    try:
        return datetime(year, int(month), int(day))
    except ValueError:
        return None


def full_dates(text):
    result = []
    for day, month, year in FULL_DATE.findall(text):
        date = to_datetime(day, month, year)
        if date is not None:
            result.append(date)
    return result


def has_date_near_admission(text, admission):
    """Есть дата не раньше чем за CURRENT_WINDOW_DAYS до поступления (или позже) — это текущий эпизод."""
    if admission is None:
        return False
    for date in full_dates(text):
        days_before_admission = (admission - date).days
        if days_before_admission <= CURRENT_WINDOW_DAYS:
            return True
    return False


def has_date_before_admission(text, admission):
    """Есть год раньше года поступления или дата раньше чем за CURRENT_WINDOW_DAYS до поступления."""
    if admission is None:
        return False
    for year in ANY_YEAR.findall(text):
        if int(year) < admission.year:
            return True
    for date in full_dates(text):
        days_before_admission = (admission - date).days
        if days_before_admission > CURRENT_WINDOW_DAYS:
            return True
    return False


def event_date(text):
    """Первая дата события в тексте: полная дата, а если её нет — год (как 1 июля этого года)."""
    match = FULL_DATE.search(text)
    if match:
        day, month, year = match.groups()
        return to_datetime(day, month, year)
    match = EVENT_YEAR.search(text)
    if match:
        return datetime(int(match.group(1)), 7, 1)
    return None


def format_event_date(text):
    """Дата события в формате словаря: «00.00.0000» или «0000»."""
    match = FULL_DATE.search(text)
    if match:
        day, month, year = match.groups()
        year = int(year)
        if year < 100:
            year += 2000
        return f'{int(day):02d}.{int(month):02d}.{year}'
    match = EVENT_YEAR.search(text)
    if match:
        return match.group(1)
    return None
