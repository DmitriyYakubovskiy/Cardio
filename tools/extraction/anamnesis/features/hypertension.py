"""АГ_анамнез — артериальная гипертония до поступления: упоминания + коды I10–I15 дня поступления."""
from extraction.common.matching import any_of
from extraction.common.rules import history_by_mentions

FEATURE = 'АГ_анамнез'

HYPERTENSION = any_of(
    r'гипертон', r'гипертенз', r'\bАГ\b', r'\bГБ\b',
    r'повышени\w*\s+(?:цифр\s+)?(?:артериального\s+давления|АД)\b',    # «повышение АД до 200/100»
    r'\bАД\s+повыша',
)
HYPERTENSION_ICD = any_of(r'I1[0-5](\.\d+)?', ignore_case=False)


def find(card):
    history_by_mentions(card, FEATURE, HYPERTENSION, icd=HYPERTENSION_ICD)
    return card.values.get(FEATURE)
