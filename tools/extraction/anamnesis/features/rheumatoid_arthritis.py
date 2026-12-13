"""Ревматоидный артрит (0/1)."""
from extraction.common.matching import any_of
from extraction.common.rules import diagnosis_flag

FEATURE = 'Ревм_артрит'

RHEUMATOID_ARTHRITIS = any_of(r'ревматоидн\w+\s+артрит')
RHEUMATOID_ARTHRITIS_ICD = any_of(r'M0[56](\.\d+)?', ignore_case=False)


def find(card):
    diagnosis_flag(card, FEATURE, RHEUMATOID_ARTHRITIS, icd=RHEUMATOID_ARTHRITIS_ICD)
    return card.values.get(FEATURE)
