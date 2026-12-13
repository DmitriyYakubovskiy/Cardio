"""Остеопороз (0/1)."""
from extraction.common.matching import any_of
from extraction.common.rules import diagnosis_flag

FEATURE = 'остеопороз'

OSTEOPOROSIS = any_of(r'остеопороз')
OSTEOPOROSIS_ICD = any_of(r'M8[01](\.\d+)?', ignore_case=False)


def find(card):
    diagnosis_flag(card, FEATURE, OSTEOPOROSIS, icd=OSTEOPOROSIS_ICD)
    return card.values.get(FEATURE)
