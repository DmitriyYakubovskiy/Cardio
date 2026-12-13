"""Коронар_арт_аорта — атеросклероз коронарных артерий или аорты: ЭхоКГ или диагноз."""
from extraction.common.matching import any_of
from extraction.common.rules import examination_flag
from extraction.anamnesis.features.atherosclerosis import ECHO_LINE, ECHO_TITLE

FEATURE = 'Коронар_арт_аорта'

ATHEROSCLEROSIS_AORTA_CORONARY = any_of(r'атеросклероз\w*\s+(аорты|коронарн|венечн)')
ATHEROSCLEROSIS_AORTA_CORONARY_DX = any_of(r'атеросклероз\w*\s+(аорты|коронарн)')


def find(card):
    examination_flag(card, FEATURE, ECHO_TITLE, ECHO_LINE, ATHEROSCLEROSIS_AORTA_CORONARY,
                     diagnosis_term=ATHEROSCLEROSIS_AORTA_CORONARY_DX)
    return card.values.get(FEATURE)
