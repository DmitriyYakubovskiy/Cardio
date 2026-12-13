"""ТБКА_до — ангиопластика / стентирование коронарных артерий до поступления."""
from extraction.common.matching import any_of
from extraction.common.procedures import procedure_from_anamnesis, procedure_from_diagnosis

FEATURE = 'ТБКА_до'

ANGIOPLASTY = any_of(r'\bТБКА\b', r'стентирован', r'\bЧКВ\b', r'ангиопластик')


def find(card):
    procedure_from_anamnesis(card, FEATURE, ANGIOPLASTY)
    procedure_from_diagnosis(card, FEATURE, ANGIOPLASTY)
    return card.values.get(FEATURE)
