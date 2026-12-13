"""Сонн_арт — атеросклероз сонных (брахиоцефальных) артерий: УЗИ/УЗДС БЦА или диагноз."""
from extraction.common.matching import any_of
from extraction.common.rules import examination_flag

FEATURE = 'Сонн_арт'

CAROTID_TITLE = any_of(r'сонн\w+\s+артери', r'БЦА', r'брахиоцеф')
CAROTID_LINE = any_of(r'(УЗИ|УЗДС|ДС|дуплекс\w*)\s+(БЦА|сонн|брахиоцеф)')
CAROTID_FINDING = any_of(r'атеросклероз', r'\bАСБ\b', r'бляшк', r'стеноз\w*\s+\d')
CAROTID_DX = any_of(r'атеросклероз\w*\s+(БЦА|брахиоцеф|сонн|ОСА|ВСА)')


def find(card):
    examination_flag(card, FEATURE, CAROTID_TITLE, CAROTID_LINE, CAROTID_FINDING, diagnosis_term=CAROTID_DX)
    return card.values.get(FEATURE)
