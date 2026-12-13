"""Vбедер — объём бёдер: «Объём бедер: 110»."""
from extraction.common.measurements import find_measurement

FEATURE = 'Vбедер'


def find(card):
    find_measurement(card, FEATURE, r'Объ[её]м бедер', 50, 200)
    return card.values.get(FEATURE)
