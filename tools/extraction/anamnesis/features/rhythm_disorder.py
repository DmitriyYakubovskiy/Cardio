"""Наруш_ритма: 1, если есть ФП, ТП или ЖЭ; иначе по анамнезу и диагнозу; иначе 0 (absent).

Вычисляемая часть: значения ФП, ТП и ЖЭ правило получает аргументами.
"""
from extraction.common.card import value_of
from extraction.common.matching import any_of
from extraction.common.rules import history_flag
from extraction.common.sources import has_diagnosis

FEATURE = 'Наруш_ритма'

ANY_ARRHYTHMIA = any_of(
    r'фибрилляци\w*\s+предсерди', r'\bФП\b', r'мерцательн\w+\s+аритми', r'трепетани\w*\s+предсерди',
    r'нарушени\w+\s+ритма', r'\bНРС\b', r'экстрасистол',
    r'тахикарди\w*\s+(пароксизм|желудочк|наджелудочк)', r'пароксизм\w*\s+тахикард',
)
ARRHYTHMIA_ICD = any_of(r'I4[7-9](\.\d+)?', ignore_case=False)


def find(card, atrial_fibrillation, atrial_flutter, ventricular_extrasystole):
    """Аргументы — результаты find() правил ФП, ТП, ЖЭ (Value или None)."""
    af = value_of(atrial_fibrillation)
    if af in (1, 2, 3) or (atrial_fibrillation is not None and af is None):
        card.put_derived(FEATURE, 1, 'ФП есть')
        return card.values.get(FEATURE)
    if value_of(atrial_flutter) == 1:
        card.put_derived(FEATURE, 1, 'ТП есть')
        return card.values.get(FEATURE)
    if value_of(ventricular_extrasystole) == 1:
        card.put_derived(FEATURE, 1, 'ЖЭ есть')
        return card.values.get(FEATURE)

    history_flag(card, FEATURE, ANY_ARRHYTHMIA, icd=ARRHYTHMIA_ICD)
    if not card.has(FEATURE) and has_diagnosis(card):
        card.put(FEATURE, 0, 'absent', None, 'нарушений ритма нет в диагнозе')
    return card.values.get(FEATURE)
