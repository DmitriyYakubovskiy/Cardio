"""Дислипидемия (0/1): диагноз госпитализации, код E78, анамнез."""
from extraction.common.matching import any_of
from extraction.common.rules import diagnosis_flag

FEATURE = 'дислипидемия'

DYSLIPIDEMIA = any_of(r'дислипидеми', r'гиперлипидеми', r'гиперхолестеринеми', r'гипертриглицеридеми')
DYSLIPIDEMIA_ICD = any_of(r'E78(\.\d+)?', ignore_case=False)


def find(card):
    diagnosis_flag(card, FEATURE, DYSLIPIDEMIA, icd=DYSLIPIDEMIA_ICD)
    return card.values.get(FEATURE)
