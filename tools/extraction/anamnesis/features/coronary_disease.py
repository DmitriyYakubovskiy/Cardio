"""ИБС_анамнез — ИБС до поступления. Коды текущей госпитализации — не анамнез, поэтому только упоминания."""
from extraction.common.matching import any_of
from extraction.common.rules import history_by_mentions

FEATURE = 'ИБС_анамнез'

CORONARY_DISEASE = any_of(r'ИБ[СC]')    # «ИБC» бывает с латинской C


def find(card):
    history_by_mentions(card, FEATURE, CORONARY_DISEASE)
    return card.values.get(FEATURE)
