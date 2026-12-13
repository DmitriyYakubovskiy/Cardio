"""Инфаркт миокарда до поступления — группа из трёх колонок:
  ИМ_анамнез (0/1), ИМ_давность (1 — меньше года, 2 — больше года, 3 — дата неизвестна),
  ИМ_колич (число разных лет, когда были инфаркты).
Давность и количество считаются по тем же упоминаниям, что и сам факт инфаркта.
"""
import re
from datetime import datetime

from extraction.common.context import is_negated
from extraction.common.dates import CURRENT_WINDOW_DAYS, EVENT_YEAR, event_date
from extraction.common.matching import any_of
from extraction.common.rules import history_by_mentions
from extraction.common.sources import diagnosis_sentences, icd_codes

FEATURE = 'ИМ_анамнез'
GROUP_COLUMNS = ['ИМ_анамнез', 'ИМ_давность', 'ИМ_колич']    # все колонки, которые заполняет правило

MYOCARDIAL_INFARCTION = any_of(r'инфаркт', r'\bО?ИМ\b', r'ПИКС', r'постинфаркт')
OLD_INFARCTION_ICD = any_of(r'I25\.2', ignore_case=False)    # постинфарктный кардиосклероз
REPEATED_INFARCTION = any_of(r'повторн\w+\s+(инфаркт|ИМ)')    # «Повторный инфаркт» = раньше уже был
DATE_OR_YEAR = re.compile(r'\b\d{1,2}\.\d{1,2}\.\d{2,4}\b|(?<!\d)(19|20)\d\d(?!\d)')
TWICE = any_of(r'дважды', r'2 инфаркт', r'два инфаркт')


def find(card):
    history_by_mentions(card, FEATURE, MYOCARDIAL_INFARCTION, icd=OLD_INFARCTION_ICD)
    infarction_details(card)
    return card.values.get(FEATURE)


def infarction_details(card):
    """«Повторный инфаркт» / код I22 в диагнозе -> ИМ в анамнезе был.
    ИМ_давность: 1 — меньше года назад, 2 — больше года, 3 — дата неизвестна.
    ИМ_колич: число разных лет, когда были инфаркты (минимум 1)."""
    for section, sentence in diagnosis_sentences(card):
        if REPEATED_INFARCTION.search(sentence):
            card.put('ИМ_анамнез', 1, 'dx', section, sentence)
            break
    for code in icd_codes(card):
        if code.code.startswith('I22'):
            card.put('ИМ_анамнез', 1, f'icd {code.code}', code.section, code.context)
            break

    had_infarction = card.value_of('ИМ_анамнез')
    if had_infarction == 0:
        card.put_derived('ИМ_колич', 0, 'ИМ в анамнезе нет')
        return
    if had_infarction != 1:
        return

    years = set()
    mentioned_twice = False
    for mention in card.find_mentions(MYOCARDIAL_INFARCTION):
        if is_negated(mention.sentence, mention.match):
            continue
        for token in DATE_OR_YEAR.finditer(mention.sentence):
            date = event_date(token.group())
            if date is None or card.admission_date is None:
                continue
            if (card.admission_date - date).days > CURRENT_WINDOW_DAYS:
                years.add(date.year)
        if TWICE.search(mention.sentence):
            mentioned_twice = True

    for code in icd_codes(card):
        if code.code != 'I25.2':
            continue
        for year in EVENT_YEAR.findall(code.context):
            if card.admission_date and int(year) < card.admission_date.year:
                years.add(int(year))

    sorted_years = sorted(years)
    if sorted_years:
        last_infarction = datetime(sorted_years[-1], 7, 1)
        days_ago = (card.admission_date - last_infarction).days
        if days_ago < 365:
            recency = 1
        else:
            recency = 2
        card.put_derived('ИМ_давность', recency, f'последний ИМ: {sorted_years[-1]}')
    else:
        card.put_derived('ИМ_давность', 3, 'дата перенесённого ИМ не указана')

    count = len(years)
    if mentioned_twice:
        count += 2
    count = max(count, 1)    # ИМ в анамнезе есть, значит хотя бы один
    reason = f'событий с датой: {len(sorted_years)}'
    if not sorted_years:
        reason += ' (минимум 1)'
    card.put_derived('ИМ_колич', count, reason)
