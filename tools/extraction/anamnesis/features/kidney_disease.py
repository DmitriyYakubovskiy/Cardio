"""ХБП (0/1) и ХБП_стадия (1–5, 6 — нет). Группа: стадия берётся из той же фразы диагноза или кода N18."""
import re

from extraction.common.context import UNCERTAIN, is_negated
from extraction.common.matching import any_of
from extraction.common.sources import diagnosis_sentences, has_diagnosis, icd_codes

FEATURE = 'ХБП'
GROUP_COLUMNS = ['ХБП', 'ХБП_стадия']    # все колонки, которые заполняет правило

KIDNEY_DISEASE = any_of(r'\bХБП\b', r'хроническ\w+\s+болезн\w+\s+почек')
KIDNEY_STAGE = re.compile(r'С?\s*([1-5])\s*[аabб]?', re.IGNORECASE)    # «ХБП С3а» -> 3
KIDNEY_ICD = re.compile(r'N18\.([1-5])')


def find(card):
    """ХБП 0/1; ХБП_стадия 1–5, 6 — нет."""
    for section, sentence in diagnosis_sentences(card):
        match = KIDNEY_DISEASE.search(sentence)
        if match is None or is_negated(sentence, match) or UNCERTAIN.search(sentence):
            continue
        card.put('ХБП', 1, 'dx', section, sentence)
        stage = KIDNEY_STAGE.search(sentence[match.end():match.end() + 25])
        if stage:
            card.put('ХБП_стадия', int(stage.group(1)), 'dx', section, sentence)
        break

    if not card.has('ХБП_стадия'):
        for code in icd_codes(card):
            match = KIDNEY_ICD.fullmatch(code.code)
            if match:
                card.put('ХБП', 1, f'icd {code.code}', code.section, code.context)
                card.put('ХБП_стадия', int(match.group(1)), f'icd {code.code}', code.section, code.context)
                break

    if not card.has('ХБП') and has_diagnosis(card):
        card.put('ХБП', 0, 'absent', None, 'ХБП нет в диагнозе')
    if card.value_of('ХБП') == 0:
        card.put_derived('ХБП_стадия', 6, 'ХБП нет')
    return card.values.get(FEATURE)
