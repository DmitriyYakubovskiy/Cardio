"""НМК — нарушение мозгового кровообращения до поступления: 1 — инсульт, 2 — ОНМК, 3 — ТИА, 4 — нет."""
from extraction.common.context import is_negated
from extraction.common.matching import any_of

FEATURE = 'НМК'

STROKE = any_of(r'инсульт', r'\bОНМК\b', r'\bТИА\b', r'нарушени\w+ мозгового', r'транзиторн\w*\s+ишеми')
STROKE_KIND_INSULT = any_of(r'инсульт')
STROKE_KIND_TIA = any_of(r'\bТИА\b', r'транзиторн\w*\s+ишеми')


def find(card):
    """НМК: 1 — инсульт, 2 — ОНМК, 3 — ТИА, 4 — нет."""
    for mention in card.find_mentions(STROKE):
        sentence = mention.sentence
        if is_negated(sentence, mention.match):
            kind = 4
        elif STROKE_KIND_INSULT.search(sentence):
            kind = 1
        elif STROKE_KIND_TIA.search(sentence):
            kind = 3
        else:
            kind = 2
        card.put(FEATURE, kind, 'rule', mention.section, sentence)
    return card.values.get(FEATURE)
