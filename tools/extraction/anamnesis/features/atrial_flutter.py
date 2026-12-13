"""ТП — трепетание предсердий (0/1): диагноз, код МКБ, анамнез."""
from extraction.common.matching import any_of
from extraction.common.rules import diagnosis_flag

FEATURE = 'ТП'

ATRIAL_FLUTTER = any_of(r'трепетани\w*\s+предсерди')    # «ТП» не берём: в ЭхоКГ «ТП 16 мм» — размер
ATRIAL_FLUTTER_ICD = any_of(r'I48\.[34]', ignore_case=False)


def find(card):
    diagnosis_flag(card, FEATURE, ATRIAL_FLUTTER, icd=ATRIAL_FLUTTER_ICD)
    return card.values.get(FEATURE)
