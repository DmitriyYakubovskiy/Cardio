"""язва (0/1) — язвенная болезнь желудка и ДПК: анамнез, коды K25–K27."""
from extraction.common.matching import any_of
from extraction.common.rules import history_flag

FEATURE = 'язва'

ULCER = any_of(
    r'язвенн\w+\s+болезн\w*', r'\bЯБЖ\b', r'\bЯБ\s*ДПК\b', r'\bЯБДПК\b',
    r'язв\w+\s+(желудка|луковиц|ДПК|двенадцат)',
)
ULCER_ICD = any_of(r'K2[5-7](\.\d+)?', ignore_case=False)


def find(card):
    history_flag(card, FEATURE, ULCER, icd=ULCER_ICD, absent_value=0)
    return card.values.get(FEATURE)
