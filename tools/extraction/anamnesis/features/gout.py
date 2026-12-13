"""Подагра (0/1)."""
from extraction.common.matching import any_of
from extraction.common.rules import diagnosis_flag

FEATURE = 'подагра'

GOUT = any_of(r'подагр')
GOUT_ICD = any_of(r'M10(\.\d+)?', ignore_case=False)


def find(card):
    diagnosis_flag(card, FEATURE, GOUT, icd=GOUT_ICD)
    return card.values.get(FEATURE)
