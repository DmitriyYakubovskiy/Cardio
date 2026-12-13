"""ЩЖ_анамнез (0/1) — заболевания щитовидной железы: анамнез, препараты, коды E00–E07."""
from extraction.common.matching import any_of
from extraction.common.rules import history_flag

FEATURE = 'ЩЖ_анамнез'

THYROID = any_of(
    r'гипотире\w*', r'гипертире\w*', r'тиреотоксик\w*', r'аутоиммунн\w+\s+тиреоид\w*', r'\bАИТ\b', r'\bзоб\w*',
    r'тиреоидит', r'узл\w*\s+(образовани\w+\s+)?щитовидн', r'заболевани\w+\s+щитовидн', r'эутиреоз',
    r'тироксин', r'эутирокс', r'тирозол', r'мерказолил',    # препараты щитовидной железы
)
THYROID_ICD = any_of(r'E0[0-7](\.\d+)?', ignore_case=False)


def find(card):
    history_flag(card, FEATURE, THYROID, icd=THYROID_ICD, absent_value=0)
    return card.values.get(FEATURE)
