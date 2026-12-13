"""ЖЭ — желудочковая экстрасистолия (0/1)."""
from extraction.common.matching import any_of
from extraction.common.rules import diagnosis_flag
from extraction.common.sources import hospital_sections
from extraction.common.text import sentences_of

FEATURE = 'ЖЭ'

# \b перед «желудочков»: иначе совпадёт внутри «наджелудочковая»
VENTRICULAR_EXTRASYSTOLE = any_of(r'\bжелудочков\w*\s+экстрасистол\w*', r'\bЖЭС?\b', r'\bЖЭ\b')
VENTRICULAR_EXTRASYSTOLE_ICD = any_of(r'I49\.3', ignore_case=False)
# Одиночные ЖЭ на холтере — норма; берём «частые» и «желудочковую экстрасистолию» как вывод ЭКГ
FREQUENT_EXTRASYSTOLES = any_of(
    r'част\w+\s+(одиночн\w+\s+)?\bжелудочков\w+\s+экстрасистол',
    r'\bжелудочков\w+\s+экстрасистоли[яи]',
)
NOT_FOUND = any_of(r'не\s+(выявл|обнаруж|зарегистр)')


def find(card):
    """ЖЭ: диагноз / анамнез; если там нет — «частая желудочковая экстрасистолия» в ЭКГ или холтере."""
    diagnosis_flag(card, 'ЖЭ', VENTRICULAR_EXTRASYSTOLE, icd=VENTRICULAR_EXTRASYSTOLE_ICD)
    if card.value_of('ЖЭ') != 0:
        return card.values.get(FEATURE)

    for section in hospital_sections(card):
        for sentence in sentences_of(section.text):
            if FREQUENT_EXTRASYSTOLES.search(sentence) and not NOT_FOUND.search(sentence):
                card.forget('ЖЭ')
                card.put('ЖЭ', 1, 'instr', section, sentence)
                return card.values.get(FEATURE)
    return card.values.get(FEATURE)
