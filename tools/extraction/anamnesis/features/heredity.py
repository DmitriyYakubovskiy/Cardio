"""«Наследственный анамнез»: Наслед (0 — нет, 1 — отягощён по сердечно-сосудистым заболеваниям).

Примеры: «отягощен по АГ (у родителей)» -> 1, «Отец - инфаркт миокарда» -> 1,
«Без особенностей» -> 0, «СД у матери, брата» -> 0 (не ССЗ), «Не указывает» -> пропуск.
"""
import re

from extraction.common.context import FAMILY_MEMBER
from extraction.common.matching import any_of
from extraction.common.sources import block_text

FEATURE = 'Наслед'

CARDIOVASCULAR = any_of(
    r'инфаркт', r'\bО?ИМ\b', r'ИБ[СC]', r'гипертон', r'гипертенз', r'\bАГ\b', r'\bГБ\b',
    r'инсульт', r'\bОНМК\b', r'внезапн\w* смерт', r'стенокард', r'сердечно-сосудист', r'\bССЗ\b',
)
NO_INFORMATION = any_of(r'не указ', r'не знает', r'не известн', r'психопатолог')
NOT_BURDENED = any_of(r'не отягощ', r'без особенност', r'отрицает')
ONLY_WORD_BURDENED = re.compile(r'\W*отягощ\w*\W*', re.IGNORECASE)    # просто «Отягощен.»
BURDENED = any_of(r'отягощ')


def find(card):
    evidence = []    # [(значение, раздел, текст)]
    for section, block in card.blocks('HERED'):
        text = block_text(section, block).strip(' :|\n')
        value = classify(text)
        if value is not None:
            evidence.append((value, section, text))

    if not evidence:
        return None

    # Конкретное «отягощен по ИБС (у отца)» информативнее шаблонного «Без особенностей»:
    # сначала записываем «1», остальное пойдёт как противоречие.
    for value, section, text in positive_first(evidence):
        card.put(FEATURE, value, 'rule', section, text)
    return card.values.get(FEATURE)


def classify(text):
    if not text or NO_INFORMATION.search(text):
        return None
    if NOT_BURDENED.search(text):
        return 0
    if CARDIOVASCULAR.search(text) or ONLY_WORD_BURDENED.fullmatch(text):
        return 1
    if FAMILY_MEMBER.search(text) or BURDENED.search(text):
        return 0    # у родственников только не сердечно-сосудистые болезни (СД, онкология)
    return None


def positive_first(evidence):
    best = 0
    for value, _section, _text in evidence:
        best = max(best, value)

    first = []
    rest = []
    for item in evidence:
        if item[0] == best:
            first.append(item)
        else:
            rest.append(item)
    return first + rest
