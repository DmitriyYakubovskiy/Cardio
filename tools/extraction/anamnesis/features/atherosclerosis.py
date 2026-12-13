"""Атеросклероз — в протоколе ЭхоКГ (или строке эпикриза «ЭХОКГ – …»).

Вычисляемая часть: атеросклероз любой локализации (коронарные артерии и аорта, сонные, артерии ног) —
это установленный атеросклероз. Значения локализаций правило получает аргументами.
"""
from extraction.common.card import value_of
from extraction.common.matching import any_of
from extraction.common.rules import examination_flag

FEATURE = 'Атеросклероз'

ECHO_TITLE = any_of(r'ЭХОКАРДИОГРАФ', r'Эхокардиограф', r'ЭХО-?КГ')
ECHO_LINE = any_of(r'ЭХО-?КГ\s*[-–:]')    # строка эпикриза «ЭХОКГ – атеросклероз аорты, …»
ATHEROSCLEROSIS_ANY = any_of(r'атеросклероз', r'атеросклеротическ')


def find(card):
    examination_flag(card, FEATURE, ECHO_TITLE, ECHO_LINE, ATHEROSCLEROSIS_ANY)
    return card.values.get(FEATURE)


def from_locations(card, atherosclerosis, locations):
    """atherosclerosis — результат find(); locations — [(признак, результат его find())] в порядке проверки."""
    if value_of(atherosclerosis) == 1:
        return atherosclerosis
    for feature, found in locations:
        if value_of(found) == 1:
            card.forget(FEATURE)
            card.put_derived(FEATURE, 1, f'{feature} = 1')
            break
    return card.values.get(FEATURE)
