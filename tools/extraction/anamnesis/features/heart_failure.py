"""ХСН: 1–4 — стадия, 5 — нет. Из диагноза госпитализации."""
import re

from extraction.common.matching import any_of
from extraction.common.sources import diagnosis_sentences, has_diagnosis

FEATURE = 'ХСН'

HEART_FAILURE = any_of(r'ХСН\w*', r'хроническ\w+ сердечн\w+ недостаточн\w+')
# Новая классификация: «ХСНунФВ (ФВ 43%) 1 стадия»
STAGE_ARABIC_BEFORE = re.compile(r'\b([1-4])\s*стади')
STAGE_ARABIC_AFTER = re.compile(r'стади\w*\s*([1-4])\b')
# Старая классификация сразу после «ХСН»: «ХСН I. ФК II», «ХСН IIА», «ХСНсФВ (55%) IIБ»
STAGE_ROMAN = re.compile(r'[\s(,.:]*(?:с\w*ФВ\s*(?:\(\d+\s*%\))?\s*)?(IIБ|IIB|IIА|IIA|III|II|I|0)\b')
ROMAN_STAGE_TO_COLUMN = {'I': 1, 'IIА': 2, 'IIA': 2, 'II': 2, 'IIБ': 3, 'IIB': 3, 'III': 4, '0': 5}


def find(card):
    """ХСН: 1–4 — стадия, 5 — нет. I/IIА/IIБ/III -> 1/2/3/4; «N стадия» -> N."""
    for section, sentence in diagnosis_sentences(card):
        match = HEART_FAILURE.search(sentence)
        if match is None:
            continue
        stage = heart_failure_stage(sentence[match.end():match.end() + 30])
        if stage is not None:
            card.put(FEATURE, stage, 'dx', section, sentence)
            return card.values.get(FEATURE)

    if has_diagnosis(card):
        card.put(FEATURE, 5, 'absent', None, 'ХСН нет в диагнозе госпитализации')
    return card.values.get(FEATURE)


def heart_failure_stage(text_after):
    arabic = STAGE_ARABIC_BEFORE.search(text_after) or STAGE_ARABIC_AFTER.search(text_after)
    if arabic:
        return int(arabic.group(1))
    roman = STAGE_ROMAN.match(text_after)
    if roman:
        return ROMAN_STAGE_TO_COLUMN[roman.group(1)]
    return None
