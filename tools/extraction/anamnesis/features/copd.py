"""ХОБЛ_анамнез (0/1): анамнез, код J44, диагноз; не упомянута при наличии анамнеза — 0."""
from extraction.common.matching import any_of
from extraction.common.rules import history_flag

FEATURE = 'ХОБЛ_анамнез'

COPD = any_of(r'\bХОБЛ\b', r'хроническ\w+\s+обструктивн\w+\s+болезн')
COPD_ICD = any_of(r'J44(\.\d+)?', ignore_case=False)


def find(card):
    history_flag(card, FEATURE, COPD, icd=COPD_ICD, absent_value=0)
    return card.values.get(FEATURE)
