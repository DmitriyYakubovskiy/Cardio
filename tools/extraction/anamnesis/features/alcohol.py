"""Алкоголь: 1 — не употребляет, 2 — несколько раз в год, 3 — в месяц, 4 — в неделю, 5 — ежедневно."""
import re

from extraction.common.matching import any_of
from extraction.common.sources import block_text, hospital_sections
from extraction.common.text import sentences_of

FEATURE = 'Алкоголь'

ABOUT_ALCOHOL = any_of(r'алкогол', r'спиртн', r'\bпиво', r'водк')
NOT_ABOUT_DRINKING = any_of(r'отказ\w*\s+от', r'рекоменд', r'спиртосодерж', r'аллерг')   # «аллергия на спиртосодержащие»
# В одном предложении часто «алкоголь …, курит …» — берём кусок между запятыми, где речь об алкоголе
ALCOHOL_PIECE = re.compile(r'[^,;]*(?:алкогол|спиртн|\bпиво|водк)[^,;]*', re.IGNORECASE)

# Порядок проверок важен: «не злоупотребляет» раньше «злоупотребляет»
ALCOHOL_LEVELS = [
    (2, any_of(r'не злоупотребл')),
    (5, any_of(r'ежедневн', r'злоупотребл', r'запо[ий]', r'алкоголизм', r'зависимост\w* от алкогол')),
    (4, any_of(r'еженедельн', r'раз\w* в неделю', r'по выходным', r'в выходные')),
    (3, any_of(r'раз\w* в месяц', r'ежемесячн')),
    (2, any_of(r'редко', r'эпизодич', r'изредка', r'по праздникам', r'раз\w* в год', r'в небольших количеств',
               r'умеренн', r'ситуационн')),
    (1, any_of(r'не употребля', r'не пь[её]т', r'отрица', r'не принимает')),
]
HABITS_DENIED = re.compile(r'отрицает|нет', re.IGNORECASE)


def find(card):
    evidence = []    # [(значение, раздел, текст)]

    for section in hospital_sections(card):
        if 'рекоменд' in section.path_text().lower():
            continue
        for sentence in sentences_of(section.text):
            if not ABOUT_ALCOHOL.search(sentence) or NOT_ABOUT_DRINKING.search(sentence):
                continue
            piece = ALCOHOL_PIECE.search(sentence).group()
            value = classify_alcohol(piece)
            if value is not None:
                evidence.append((value, section, sentence))

    # «Вредные привычки: Отрицает» — слабое «не употребляет»
    for section, block in card.blocks('HABITS'):
        text = block_text(section, block).strip(' :|\n.')
        if HABITS_DENIED.fullmatch(text):
            evidence.append((1, section, text))

    for value, section, text in evidence:
        card.put(FEATURE, value, 'rule', section, text)
    return card.values.get(FEATURE)


def classify_alcohol(text):
    for value, pattern in ALCOHOL_LEVELS:
        if pattern.search(text):
            return value
    return None
