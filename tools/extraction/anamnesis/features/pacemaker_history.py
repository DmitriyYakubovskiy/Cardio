"""ЭКС/ИВР до поступления — группа: ИВР_анамнез (0/1), ИВР_анамн_дата, ИВРтип_анамн (1 — временный, 2 — постоянный)."""
import re

from extraction.common.context import UNCERTAIN, is_negated
from extraction.common.dates import format_event_date
from extraction.common.matching import any_of
from extraction.common.sources import icd_codes

FEATURE = 'ИВР_анамнез'
GROUP_COLUMNS = ['ИВР_анамнез', 'ИВР_анамн_дата', 'ИВРтип_анамн']    # все колонки, которые заполняет правило

PACEMAKER = any_of(
    r'\bЭКС\b', r'электрокардиостимулятор', r'кардиостимулятор', r'водител\w+\s+ритма', r'\bИВР\b',
    r'\bИКД\b', r'кардиовертер', r'ресинхронизир',
)
PACEMAKER_DEPARTMENT = re.compile(r'отделени\w+\s+.*ЭКС|ОХЛСНР')    # название отделения, не устройство
TEMPORARY = any_of(r'временн')


def find(card):
    """ИВР_анамнез, дата имплантации, тип (1 — временный, 2 — постоянный)."""
    for mention in card.find_mentions(PACEMAKER):
        sentence = mention.sentence
        if UNCERTAIN.search(sentence) or PACEMAKER_DEPARTMENT.search(sentence):
            continue
        if is_negated(sentence, mention.match):
            card.put('ИВР_анамнез', 0, 'rule', mention.section, sentence)
            continue

        card.put('ИВР_анамнез', 1, 'rule', mention.section, sentence)
        date = format_event_date(sentence)
        if date:
            card.put('ИВР_анамн_дата', date, 'rule', mention.section, sentence)
        if TEMPORARY.search(sentence):
            card.put('ИВРтип_анамн', 1, 'rule', mention.section, sentence)
        else:
            card.put('ИВРтип_анамн', 2, 'rule', mention.section, sentence)

    # Z95.0 в этих данных стоит и у пациентов без ЭКС — засчитываем только с текстом про устройство
    for code in icd_codes(card):
        if code.code == 'Z95.0' and PACEMAKER.search(code.context):
            card.put('ИВР_анамнез', 1, f'icd {code.code}', code.section, code.context)

    if not card.has('ИВР_анамнез') and card.blocks('ANAM', 'PAST'):
        card.put('ИВР_анамнез', 0, 'absent', None, 'ЭКС/ИВР в анамнезе не упоминается')
    return card.values.get(FEATURE)
