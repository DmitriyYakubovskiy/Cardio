"""КАГ_до — коронароангиография до поступления.

Вычисляемая часть: ТБКА или АКШ в прошлом без КАГ невозможны — их значения правило получает аргументами.
"""
from extraction.common.card import value_of
from extraction.common.matching import any_of
from extraction.common.procedures import procedure_from_anamnesis, procedure_from_diagnosis

FEATURE = 'КАГ_до'

CORONARY_ANGIOGRAPHY = any_of(r'\bКАГ\b', r'коронароангиограф', r'коронарограф')


def find(card):
    procedure_from_anamnesis(card, FEATURE, CORONARY_ANGIOGRAPHY)
    procedure_from_diagnosis(card, FEATURE, CORONARY_ANGIOGRAPHY)
    return card.values.get(FEATURE)


def from_other_procedures(card, angiography, angioplasty, bypass):
    """angiography, angioplasty, bypass — результаты find() правил КАГ, ТБКА, АКШ (Value или None)."""
    if value_of(angiography) == 1:
        return angiography
    if value_of(angioplasty) == 1 or value_of(bypass) == 1:
        card.forget(FEATURE)
        card.put_derived(FEATURE, 1, 'было ТБКА/АКШ до госпитализации')
    return card.values.get(FEATURE)
