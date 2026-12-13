"""Наруш_проводим (0/1) и Наруш_проводим_вид (1–18, по словарю) — блокады в диагнозе и заключениях ЭКГ/холтера.

Группа: вид берётся из той же фразы, что и сам факт нарушения.
"""
from extraction.common.matching import any_of
from extraction.common.sources import (diagnosis_section_list, diagnosis_sentences, examination_texts, has_diagnosis,
                                      icd_codes)
from extraction.common.text import sentences_of

FEATURE = 'Наруш_проводим'
GROUP_COLUMNS = ['Наруш_проводим', 'Наруш_проводим_вид']    # все колонки, которые заполняет правило

ECG_TITLE = any_of(r'ЭКГ', r'Электрокардиограф', r'Холтер', r'суточн\w+\s+мониториров')
ECG_LINE = any_of(r'ЭКГ', r'Электрокардиограф', r'ХМ[ -]ЭКГ', r'мониторирован')
ABOUT_BLOCK = any_of(r'блокад', r'БЛНПГ', r'БПНПГ', r'ПБЛНПГ', r'ПБПНПГ', r'БПВЛНПГ', r'пнпг')
NO_FINDING = any_of(r'не\s+(обнаруж|выявл|зарегистр)', r'отсутств', r'нет\b')    # «АВ-блокада 1 ст не обнаружена»
TRANSIENT = any_of(r'преходящ', r'транзиторн', r'интермиттир')

AV = r'(АВ|AV|атриовентрикулярн\w*)[-\s]*блокад'
SA = r'(СА|синоатриальн\w*)[-\s]*блокад'

# (код в таблице, шаблон) — от частного к общему: «неполная блокада правой ножки» раньше «блокады правой ножки»
CONDUCTION_TYPES = [
    (3, any_of(r'неполн\w*\s+(блокад\w*\s+передн\w+\s+ветв\w*\s+левой\s+ножк\w*|БПВЛНПГ)')),
    (2, any_of(r'блокад\w*\s+передн\w+\s+(верхн\w+\s+)?ветв\w*\s+левой\s+ножк\w*', r'БПВЛНПГ', r'БПВ\s*ЛНПГ')),
    (1, any_of(r'полн\w*\s+блокад\w*\s+левой\s+ножк\w*', r'ПБЛНПГ', r'блокад\w*\s+левой\s+ножк\w*', r'\bБЛНПГ\b')),
    (7, any_of(r'неполн\w*\s+(блокад\w*\s+правой\s+ножк\w*|БПНПГ|пнпг)', r'НБПНПГ')),
    (6, any_of(r'полн\w*\s+блокад\w*\s+правой\s+ножк\w*', r'ПБПНПГ')),
    (5, any_of(r'блокад\w*\s+правой\s+ножк\w*', r'\bБПНПГ\b')),
    (14, any_of(r'полн\w*\s+' + AV)),
    (11, any_of(AV + r'\w*\s*(III|3)\b')),
    (10, any_of(AV + r'\w*\s*(II|2)\b')),
    (9, any_of(AV + r'\w*\s*(I|1)\b')),
    (18, any_of(SA + r'\w*\s*(III|3)\b')),
    (17, any_of(SA + r'\w*\s*(II|2)\b')),
    (16, any_of(SA + r'\w*\s*(I|1)?\b')),
]
# «преходящая» версия того же нарушения
TRANSIENT_CODE = {2: 4, 6: 8, 9: 12, 10: 13, 14: 15}
CONDUCTION_ICD = any_of(r'I4[4-5](\.\d+)?', ignore_case=False)


def find(card):
    """Наруш_проводим (0/1) и вид (1–18, по словарю): диагноз госпитализации + заключения ЭКГ и холтера."""
    sources = diagnosis_sentences(card)
    for section, text in examination_texts(card, ECG_TITLE, ECG_LINE):
        for sentence in sentences_of(text):
            sources.append((section, sentence))

    diagnosis_sections = diagnosis_section_list(card)
    for section, sentence in sources:
        if not ABOUT_BLOCK.search(sentence) or NO_FINDING.search(sentence):
            continue
        for code, pattern in CONDUCTION_TYPES:
            match = pattern.search(sentence)
            if match is None:
                continue
            text_before = sentence[max(0, match.start() - 25):match.end()]
            if TRANSIENT.search(text_before):
                code = TRANSIENT_CODE.get(code, code)
            if section in diagnosis_sections:
                method = 'dx'
            else:
                method = 'instr'
            card.put('Наруш_проводим', 1, method, section, sentence)
            card.put('Наруш_проводим_вид', code, 'dx', section, sentence)
            return card.values.get(FEATURE)

    for code in icd_codes(card):
        if CONDUCTION_ICD.fullmatch(code.code):
            card.put('Наруш_проводим', 1, f'icd {code.code}', code.section, code.context)
            return card.values.get(FEATURE)

    if has_diagnosis(card) or sources:
        card.put('Наруш_проводим', 0, 'absent', None, 'блокад нет в диагнозе и ЭКГ')
    return card.values.get(FEATURE)
