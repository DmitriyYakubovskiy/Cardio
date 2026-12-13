"""Оталии — окружность талии: «Объем талии: 98», «Окружность талии: 102», «ОТ, см: 91»."""
from extraction.common.measurements import find_measurement

FEATURE = 'Оталии'

# «ОТ, см» — с учётом регистра и обязательно с «, см», иначе совпадёт предлог «от 27.02»
LABEL = r'(?:(?:Объем|Окружность) талии|(?-i:\bОТ\b),\s*см)'


def find(card):
    find_measurement(card, FEATURE, LABEL, 40, 200)
    return card.values.get(FEATURE)
