"""Онкология — группа: Bl (0/1); Bl_давность (1 — меньше года, 2 — больше года, 3 — впервые выявлено);
Bl_лечение (2 — операция, 3 — химиотерапия, 4 — оба). Давность и лечение — только при Bl = 1.
"""
from extraction.common.context import is_negated
from extraction.common.dates import event_date
from extraction.common.matching import any_of
from extraction.common.rules import history_flag
from extraction.common.sources import diagnosis_sentences, icd_codes

FEATURE = 'Bl'
GROUP_COLUMNS = ['Bl', 'Bl_давность', 'Bl_лечение']    # все колонки, которые заполняет правило

CANCER = any_of(
    r'\bонколог\w*\s+(заболеван|патолог)', r'\bонкопатолог', r'\bрак\w*\b', r'злокачеств', r'карцином',
    r'лимфом', r'меланом', r'саркома', r'лейкоз', r'миеломн', r'\bCr\b', r'\bBl\b', r'\bC-r\b', r'cancer',
)
CANCER_ICD = any_of(r'C\d\d(\.\d+)?', r'D0\d(\.\d+)?', ignore_case=False)
MALIGNANT_ICD = any_of(r'C\d\d(\.\d+)?', ignore_case=False)
FIRST_DETECTED = any_of(r'впервые\s+(выявлен|установлен)')
SURGERY = any_of(r'операци', r'резекци', r'удален', r'эктоми', r'оперирован', r'экстирпац')
CHEMOTHERAPY = any_of(r'химиотерап', r'\bП?ХТ\b', r'курс\w*\s+ХТ')


def find(card):
    """Bl (0/1); Bl_давность: 1 — меньше года, 2 — больше года, 3 — впервые выявлено;
    Bl_лечение: 2 — операция, 3 — химиотерапия, 4 — оба."""
    history_flag(card, 'Bl', CANCER, icd=CANCER_ICD, absent_value=0)
    if card.value_of('Bl') != 1:
        return card.values.get(FEATURE)

    evidence = []    # [(раздел, текст)] всё, что говорит про онкологию
    for mention in card.find_mentions(CANCER):
        if not is_negated(mention.sentence, mention.match):
            evidence.append((mention.section, mention.sentence))
    for code in icd_codes(card):
        if MALIGNANT_ICD.fullmatch(code.code):
            evidence.append((code.section, code.context))
    for section, sentence in diagnosis_sentences(card):
        if CANCER.search(sentence):
            evidence.append((section, sentence))

    texts = []
    for _section, text in evidence:
        texts.append(text)
    all_text = ' '.join(texts)

    if FIRST_DETECTED.search(all_text):
        card.put_derived('Bl_давность', 3, 'впервые выявлено')
    else:
        dates = []
        for _section, text in evidence:
            date = event_date(text)
            if date is not None:
                dates.append(date)
        if dates and card.admission_date:
            earliest = min(dates)
            if (card.admission_date - earliest).days < 365:
                recency = 1
            else:
                recency = 2
            card.put_derived('Bl_давность', recency, f'дата: {earliest:%Y}')

    surgery = SURGERY.search(all_text)
    chemotherapy = CHEMOTHERAPY.search(all_text)
    if surgery and chemotherapy:
        card.put_derived('Bl_лечение', 4, surgery.group())
    elif surgery:
        card.put_derived('Bl_лечение', 2, surgery.group())
    elif chemotherapy:
        card.put_derived('Bl_лечение', 3, chemotherapy.group())
    return card.values.get(FEATURE)
