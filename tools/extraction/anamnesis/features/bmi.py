"""ИМТ — «ИМТ: 36,3» в осмотре дня поступления."""
from extraction.common.measurements import find_measurement

FEATURE = 'ИМТ'


def find(card):
    find_measurement(card, FEATURE, r'ИМТ', 12, 70)
    return card.values.get(FEATURE)
