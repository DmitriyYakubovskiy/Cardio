"""ФП: 1 — пароксизмальная, 2 — постоянная, 3 — персистирующая, 4 — нет.
ФП есть, но тип не указан — значение пустое, с цитатой."""
from extraction.common.context import UNCERTAIN, is_negated
from extraction.common.matching import any_of
from extraction.common.sources import diagnosis_sentences, has_diagnosis, icd_codes

FEATURE = 'ФП'

ATRIAL_FIBRILLATION = any_of(r'фибрилляци\w*\s+предсерди', r'\bФП\b', r'мерцательн\w+\s+аритми')
VENTRICULAR_FIBRILLATION = any_of(r'фибрилляци\w*\s+желудоч')
AF_TYPES = [
    (1, any_of(r'пароксизм')),
    (2, any_of(r'постоянн')),
    (3, any_of(r'персист')),
]
AF_ICD_TYPES = {'I48.0': 1, 'I48.1': 3, 'I48.2': 2}


def find(card):
    """ФП: 1 — пароксизмальная, 2 — постоянная, 3 — персистирующая, 4 — нет.
    ФП есть, но тип не указан — значение пустое, с цитатой."""
    candidates = diagnosis_sentences(card)
    for mention in card.find_mentions(ATRIAL_FIBRILLATION):
        if not is_negated(mention.sentence, mention.match):
            candidates.append((mention.section, mention.sentence))

    for section, sentence in candidates:
        if not ATRIAL_FIBRILLATION.search(sentence):
            continue
        if UNCERTAIN.search(sentence) or VENTRICULAR_FIBRILLATION.search(sentence):
            continue
        af_type = atrial_fibrillation_type(sentence)
        if af_type is not None:
            card.put('ФП', af_type, 'dx', section, sentence)
        else:
            card.put('ФП', None, 'dx', section, sentence + '  [тип ФП не указан]')
        break

    if not card.has('ФП'):
        for code in icd_codes(card):
            if code.code in AF_ICD_TYPES:
                card.put('ФП', AF_ICD_TYPES[code.code], f'icd {code.code}', code.section, code.context)
                break

    if not card.has('ФП') and has_diagnosis(card):
        card.put('ФП', 4, 'absent', None, 'ФП нет в диагнозе')
    return card.values.get(FEATURE)


def atrial_fibrillation_type(sentence):
    for af_type, pattern in AF_TYPES:
        if pattern.search(sentence):
            return af_type
    return None
