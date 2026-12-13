"""Курение: 1 — никогда не курил, 2 — бросил, 3 — курит.

Ищем не только в блоке «Вредные привычки»: курение часто описано в приёмном осмотре, у психотерапевта
или в обосновании диагноза («факторы риска: …, курение»).
"""
import re
from dataclasses import dataclass

from extraction.common import trace
from extraction.common.matching import any_of
from extraction.common.sources import hospital_sections
from extraction.common.text import sentences_of

FEATURE = 'Курение'

ABOUT_SMOKING = any_of(
    r'кур(ит|ил|ени|ильщ|ят)',    # курит, курил, курение, курильщик
    r'табакокур',
    r'сигарет',
)
REFUSAL_RECOMMENDATION = any_of(r'отказ\w*\s+от\b[^.]*кур', r'рекоменд')   # «отказ от курения» — совет, не статус
REFUSAL_WORDS = re.compile(r'отказ\w*\s+от\b', re.IGNORECASE)
QUIT = any_of(
    r'бросил', r'прекратил', r'ранее курил', r'в прошлом курил', r'бывш\w+ курильщ', r'курил\w*\s+ранее',
    r'не курит\s+(с\b|в течение|около|более|уже|последн|\d)',   # «не курит около 30 лет»
    r'после\s+\S+\s*-?\s*не курит',                             # «после ИМ - не курит»
    r'до\s+\S+\s+курил',                                        # «до ИМ курил»
)
NEVER = any_of(r'\bне курит\b', r'никогда не курил', r'сигареты не курит')
DENIES_EVERYTHING = re.compile(r'\W*(отрицает|нет|не имеет)\W*', re.IGNORECASE)    # «Вредные привычки: Отрицает»
SMOKES_NOW = any_of(
    r'продолжает курить', r'\bкурит\b', r'курени\w*,?\s+стаж', r'стаж курени', r'курильщ',
)

STRONG = 'strong'    # явная фраза: «продолжает курить», «бросил 8 лет назад», «не курит»
WEAK = 'weak'        # косвенно: «Курение.» в диагнозе, «факторы риска: курение», шаблонное «Отрицает»


@dataclass
class SmokingEvidence:
    value: int
    strength: str
    section: object
    sentence: str


def find(card):
    """Из сильных свидетельств: курит > бросил > не курит. Сильных нет — решаем по слабым.
    Остальные свидетельства идут проверкой на противоречие."""
    strong = []
    weak = []

    trace.detail("1) блоки «Вредные привычки» дня поступления:")
    for section, block in card.blocks('HABITS'):
        for sentence in sentences_of(section.text, block.start, block.end):
            add_smoking_evidence(strong, weak, section, sentence, in_habits_block=True)

    trace.detail("2) все разделы госпитализации (кроме рекомендаций), предложения о курении:")
    for section in hospital_sections(card):
        if 'рекоменд' in section.path_text().lower():
            continue
        for sentence in sentences_of(section.text):
            if ABOUT_SMOKING.search(sentence) and not REFUSAL_WORDS.search(sentence):
                add_smoking_evidence(strong, weak, section, sentence, in_habits_block=False)

    if strong:
        main = strong
    else:
        main = weak
    if not main:
        trace.detail("о курении ничего нет")
        return None
    trace.detail(f"3) сильных свидетельств {len(strong)}, слабых {len(weak)}; решают "
                 f"{'сильные' if strong else 'слабые'}: курит(3) > бросил(2) > не курит(1), остальное — проверка")

    ordered = strongest_value_first(main)
    if strong:
        ordered = ordered + weak
    for item in ordered:
        card.put(FEATURE, item.value, 'rule', item.section, item.sentence)
    return card.values.get(FEATURE)


def add_smoking_evidence(strong, weak, section, sentence, in_habits_block):
    value, strength = classify_smoking(sentence, in_habits_block)
    if value is None:
        return
    trace.detail(f"   · {section.date or 'эпикриз'} «{trace.short(section.path_text(), 25)}»: "
                 f"«{trace.short(sentence, 70)}» -> {value}, {'сильное' if strength == STRONG else 'слабое'}")
    evidence = SmokingEvidence(value, strength, section, sentence)
    if strength == STRONG:
        strong.append(evidence)
    else:
        weak.append(evidence)


def classify_smoking(sentence, in_habits_block):
    if REFUSAL_RECOMMENDATION.search(sentence):
        return None, None
    if QUIT.search(sentence):
        return 2, STRONG
    if NEVER.search(sentence):
        return 1, STRONG
    if in_habits_block and DENIES_EVERYTHING.fullmatch(sentence):
        return 1, WEAK
    if SMOKES_NOW.search(sentence):
        return 3, STRONG
    if ABOUT_SMOKING.search(sentence):
        return 3, WEAK    # «Курение.», «Табакокурение», «факторы риска (…, курение)», Z71.6
    return None, None


def strongest_value_first(evidence):
    best = 0
    for item in evidence:
        best = max(best, item.value)

    first = []
    rest = []
    for item in evidence:
        if item.value == best:
            first.append(item)
        else:
            rest.append(item)
    return first + rest
