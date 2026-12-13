"""Covid19_стац — Covid-19 в эту госпитализацию (ПЦР, экспресс-тест, код U07); Covid19пневм_стац — пневмония.

Группа: пневмония определяется только для подтверждённого Covid в этой же госпитализации.
"""
import re

from extraction.common.matching import any_of
from extraction.common.sources import diagnosis_sentences, hospital_sections, icd_codes
from extraction.common.text import sentences_of

FEATURE = 'Covid19_стац'
GROUP_COLUMNS = ['Covid19_стац', 'Covid19пневм_стац']    # все колонки, которые заполняет правило

TEST_CONTEXT = any_of(r'SARS', r'ген\s+[EN]\b', r'ПЦР', r'экспресс', r'в материале', r'носоглот')
ABOUT_COVID = any_of(r'SARS', r'COVID', r'коронавирус')
# \b: «экспресс метод выявления антигена» — это название метода, а не результат
POSITIVE_RESULT = any_of(r'\bположительн', r'\bобнаружен[оа]?\b', r'\bвыявлен[оа]?\b')
NEGATIVE_RESULT = any_of(r'не\s+обнаруж', r'не\s+выявл', r'отрицат')
NEGATIVE_RESULT_SIMPLE = any_of(r'отрицат', r'не обнаруж', r'не выявл')
COVID_ICD_PREFIX = 'U07'
PNEUMONIA = re.compile(r'пневмони', re.IGNORECASE)


def find(card):
    """Covid19_стац по ПЦР / экспресс-тесту и кодам U07; Covid19пневм_стац — пневмония в диагнозе."""
    for section in hospital_sections(card):
        for sentence in sentences_of(section.text):
            if not TEST_CONTEXT.search(sentence) or not ABOUT_COVID.search(sentence):
                continue
            if POSITIVE_RESULT.search(sentence) and not NEGATIVE_RESULT.search(sentence):
                card.put('Covid19_стац', 1, 'instr', section, sentence)
            elif NEGATIVE_RESULT_SIMPLE.search(sentence):
                card.put('Covid19_стац', 0, 'instr', section, sentence)

    for code in icd_codes(card):
        if code.code.startswith(COVID_ICD_PREFIX):
            card.put('Covid19_стац', 1, f'icd {code.code}', code.section, code.context)

    had_covid = card.value_of('Covid19_стац')
    if had_covid == 1:
        for section, sentence in diagnosis_sentences(card):
            if PNEUMONIA.search(sentence):
                card.put('Covid19пневм_стац', 1, 'dx', section, sentence)
                return card.values.get(FEATURE)
        card.put('Covid19пневм_стац', 0, 'absent', None, 'пневмонии в диагнозе нет')
    elif had_covid == 0:
        card.put_derived('Covid19пневм_стац', 0, 'Covid19 в госпитализации нет')
    return card.values.get(FEATURE)
