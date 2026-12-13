"""Где искать: эпикриз, диагноз госпитализации, коды МКБ, протоколы обследований."""
import re
from dataclasses import dataclass

from extraction.common.text import sentences_of

# «…(8 койко-дней) с диагнозом: <диагноз> Поступил … / С ЖАЛОБАМИ … / ИЗ АНАМНЕЗА …»
DISCHARGE_DIAGNOSIS = re.compile(r'с диагнозом:?(.*?)(?=Поступил|С ЖАЛОБАМИ|ИЗ АНАМНЕЗА|$)', re.S | re.IGNORECASE)
# «ОБОСНОВАНИЕ ДИАГНОЗА: … факторы риска – ГБ, гиперлипидемия, курение» — тоже утверждение врача
DIAGNOSIS_JUSTIFICATION = re.compile(r'ОБОСНОВАНИЕ ДИАГНОЗА:(.*?)(?=\n[А-ЯЁ][А-ЯЁ \-]{5,}:|$)', re.S)
DIAGNOSIS_SECTION = re.compile(r'(^|/ )(Диагноз|ДИАГНОЗ)\s*$')
VISIT_RESULT_SECTION = re.compile(r'(^|/ )Результат обращения')
ICD_CODE = re.compile(r'\(([A-Z]\d\d(?:\.\d{1,2})?)\)')


@dataclass
class IcdCode:
    section: object
    code: str        # 'I25.2'
    context: str     # кусок текста вокруг кода — цитата


def hospital_sections(card):
    """Документы госпитализации: день поступления + эпикриз + осмотры до выписки."""
    return card.admission_sections + card.in_hospital_sections


def epicrisis_sections(card):
    result = []
    for section in card.admission_sections:
        if section.date is None and 'эпикриз' in section.title.lower():
            result.append(section)
    return result


def examination_summary_sections(card):
    """Эпикриз и раздел «ДАННЫЕ ОБСЛЕДОВАНИЙ» — там строки вида «ЭХОКГ – атеросклероз аорты…»."""
    result = epicrisis_sections(card)
    for section in card.admission_sections:
        if 'ОБСЛЕДОВАН' in section.title:
            result.append(section)
    return result


def diagnosis_texts(card):
    """[(раздел, текст)] — диагноз этой госпитализации: диагноз выписки, обоснование диагноза,
    разделы «Диагноз» и «Результат обращения»."""
    if 'diagnosis' in card.cache:
        return card.cache['diagnosis']

    result = []
    for section in epicrisis_sections(card):
        match = DISCHARGE_DIAGNOSIS.search(section.text)
        if match:
            result.append((section, match.group(1)))

    for section in examination_summary_sections(card):
        for match in DIAGNOSIS_JUSTIFICATION.finditer(section.text):
            result.append((section, match.group(1)))

    for section in hospital_sections(card):
        path = section.path_text()
        if DIAGNOSIS_SECTION.search(path) or VISIT_RESULT_SECTION.search(path):
            result.append((section, section.text))

    card.cache['diagnosis'] = result
    return result


def diagnosis_sentences(card):
    """[(раздел, предложение)] диагноза госпитализации."""
    result = []
    for section, text in diagnosis_texts(card):
        for sentence in sentences_of(text):
            result.append((section, sentence))
    return result


def diagnosis_section_list(card):
    result = []
    for section, _text in diagnosis_texts(card):
        result.append(section)
    return result


def has_diagnosis(card):
    for _section, text in diagnosis_texts(card):
        if len(text.strip()) > 20:
            return True
    return False


def has_anamnesis(card):
    return len(card.blocks('ANAM', 'PAST')) > 0


def icd_codes(card, scope='hospital'):
    """Коды МКБ в скобках «(I25.2)».
    scope='hospital'  — документы госпитализации, цитата +80 символов после кода;
    scope='admission' — только день поступления, цитата +60 (так считались АГ и ИМ в первой версии)."""
    key = 'icd_' + scope
    if key in card.cache:
        return card.cache[key]

    if scope == 'hospital':
        sections = hospital_sections(card)
        context_after = 80
    else:
        sections = card.admission_sections
        context_after = 60

    result = []
    for section in sections:
        for match in ICD_CODE.finditer(section.text):
            start = max(0, match.start() - 10)
            context = section.text[start:match.end() + context_after].replace('\n', ' ')
            result.append(IcdCode(section=section, code=match.group(1), context=context))

    card.cache[key] = result
    return result


def examination_texts(card, title_pattern, line_pattern=None):
    """[(раздел, текст)] протоколов обследований: разделы, чей заголовок подходит под title_pattern,
    плюс отдельные строки эпикриза вроде «ЭХОКГ – …», подходящие под line_pattern."""
    result = []
    for section in hospital_sections(card):
        if title_pattern.search(section.path_text()):
            result.append((section, section.text))

    if line_pattern is not None:
        for section in examination_summary_sections(card):
            for sentence in sentences_of(section.text):
                if line_pattern.search(sentence):
                    result.append((section, sentence))
    return result


def block_text(section, block):
    return section.text[block.start:block.end]
