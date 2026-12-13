"""Заболевания суставов (0/1): артриты, артрозы, подагра. Спондилоартрит и спондилоартроз — позвоночник, не суставы."""
from extraction.common.matching import any_of
from extraction.common.rules import diagnosis_flag

FEATURE = 'Забол_суст'

JOINT_DISEASE = any_of(
    r'(?<!спондило)артрит', r'(?<!спондило)артроз', r'остеоартр', r'подагр', r'гонартр', r'коксартр',
    r'полиартр', r'ревматоидн',
)
JOINT_DISEASE_ICD = any_of(r'M(0\d|1\d)(\.\d+)?', ignore_case=False)


def find(card):
    diagnosis_flag(card, FEATURE, JOINT_DISEASE, icd=JOINT_DISEASE_ICD)
    return card.values.get(FEATURE)
