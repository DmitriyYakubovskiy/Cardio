"""Арт_ног — атеросклероз артерий нижних конечностей: УЗИ/УЗДС или диагноз."""
from extraction.common.matching import any_of
from extraction.common.rules import examination_flag

FEATURE = 'Арт_ног'

LEG_ARTERIES_TITLE = any_of(r'нижн\w+\s+конечност', r'артери\w+\s+н/к')
LEG_ARTERIES_LINE = any_of(r'(УЗИ|УЗДС|ДС|дуплекс\w*).{0,30}нижн\w+\s+конечност')
LEG_ARTERIES_FINDING = any_of(r'атеросклероз', r'\bАСБ\b', r'бляшк', r'стеноз', r'окклюз')
LEG_ARTERIES_DX = any_of(r'атеросклероз\w*\s+(артерий\s+)?нижн\w+\s+конечност', r'I70\.2')


def find(card):
    examination_flag(card, FEATURE, LEG_ARTERIES_TITLE, LEG_ARTERIES_LINE, LEG_ARTERIES_FINDING,
                     diagnosis_term=LEG_ARTERIES_DX)
    return card.values.get(FEATURE)
