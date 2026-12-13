"""Covid19 до поступления — группа: Covid19_анамнез (0/1), Covid19_ан_дата, Covid19пневм_анамнез (0/1).
Дата и пневмония берутся из той же фразы, что и сам перенесённый Covid.
"""
from extraction.common.context import is_negated
from extraction.common.dates import format_event_date
from extraction.common.matching import any_of
from extraction.common.sources import icd_codes

FEATURE = 'Covid19_анамнез'
GROUP_COLUMNS = ['Covid19_анамнез', 'Covid19_ан_дата', 'Covid19пневм_анамнез']    # все колонки, которые заполняет правило

COVID = any_of(r'covid', r'ковид', r'коронавирусн\w*\s+инфекц', r'\bКВИ\b', r'SARS')
COVID_TEST = any_of(r'SARS', r'ген\s+[EN]\b', r'ПЦР', r'экспресс', r'в материале', r'мазок', r'антиген')   # анализ сейчас
NOT_ILL = any_of(r'не болел')
COVID_PNEUMONIA = any_of(r'пневмони', r'%\s*поражени', r'поражени\w+ легк', r'КТ-?\s*[1-4]')


def find(card):
    """Covid19_анамнез, дата и пневмония. Анализы этой госпитализации (ПЦР, экспресс-тест) — не анамнез."""
    for mention in card.find_mentions(COVID):
        sentence = mention.sentence
        if COVID_TEST.search(sentence):
            continue

        if is_negated(sentence, mention.match) or NOT_ILL.search(sentence):
            card.put('Covid19_анамнез', 0, 'rule', mention.section, sentence)
            continue

        card.put('Covid19_анамнез', 1, 'rule', mention.section, sentence)
        date = format_event_date(sentence)
        if date:
            card.put('Covid19_ан_дата', date, 'rule', mention.section, sentence)
        if COVID_PNEUMONIA.search(sentence):
            card.put('Covid19пневм_анамнез', 1, 'rule', mention.section, sentence)
        else:
            card.put('Covid19пневм_анамнез', 0, 'rule', mention.section, sentence)

    # постковидное состояние в диагнозе
    for code in icd_codes(card):
        if code.code.startswith('U09') or code.code == 'Z86.1':
            card.put('Covid19_анамнез', 1, f'icd {code.code}', code.section, code.context)

    if card.value_of('Covid19_анамнез') == 0:
        card.put_derived('Covid19пневм_анамнез', 0, 'Covid19 в анамнезе нет')
    return card.values.get(FEATURE)
