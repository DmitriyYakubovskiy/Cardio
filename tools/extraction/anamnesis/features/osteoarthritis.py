"""Остеоартроз (0/1): остеоартрит, гонартроз, коксартроз."""
from extraction.common.matching import any_of
from extraction.common.rules import diagnosis_flag

FEATURE = 'остеоартроз'

OSTEOARTHRITIS = any_of(r'остеоартр', r'гонартроз', r'коксартроз', r'деформирующ\w+\s+артроз', r'полиостеоартроз')
OSTEOARTHRITIS_ICD = any_of(r'M1[5-9](\.\d+)?', ignore_case=False)


def find(card):
    diagnosis_flag(card, FEATURE, OSTEOARTHRITIS, icd=OSTEOARTHRITIS_ICD)
    return card.values.get(FEATURE)
