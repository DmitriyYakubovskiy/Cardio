"""Вмешательства ДО поступления (КАГ, ТБКА, АКШ): общая механика для правил anamnesis/features/*_before.py.

Главная ловушка — процедуры этой госпитализации: «выполнена КАГ 23.01.2023» в день поступления.
Поэтому дату смотрим рядом с названием процедуры, а не во всём предложении (common/context.text_near).
"""
from extraction.common.context import PAST_MARK, UNCERTAIN, is_negated, text_near
from extraction.common.dates import format_event_date
from extraction.common.sources import diagnosis_sentences, has_anamnesis, icd_codes


def mark_not_mentioned(card, feature):
    """Анамнез есть, а процедура в нём не упоминается -> 0 (absent).
    Вызывается после всех выводов, чтобы «нет» не перебило вычисленное «да»."""
    if not card.has(feature) and has_anamnesis(card):
        card.put(feature, 0, 'absent', None, 'в анамнезе не упоминается')


def procedure_from_anamnesis(card, feature, term, date_feature=None):
    """«КАГ ранее не проводилась» -> 0; «ТБКА со стентированием в 2016» -> 1."""
    for mention in card.find_mentions(term):
        sentence = mention.sentence
        if UNCERTAIN.search(sentence):
            continue

        around = text_near(sentence, mention.match)
        if is_negated(sentence, mention.match):
            card.put(feature, 0, 'rule', mention.section, sentence)
            continue

        in_the_past = card.is_before_admission(around) or PAST_MARK.search(around)
        if in_the_past and not card.is_current(around):
            card.put(feature, 1, 'rule', mention.section, sentence)
            if date_feature is not None:
                date = format_event_date(around)
                if date:
                    card.put(date_feature, date, 'rule', mention.section, sentence)


def procedure_from_diagnosis(card, feature, term):
    """Стент или шунт из прошлого в сопутствующих диагнозах: «(Z95.5) … стентирование … от 2014»."""
    for section, sentence in diagnosis_sentences(card):
        match = term.search(sentence)
        if match is None or UNCERTAIN.search(sentence):
            continue
        around = text_near(sentence, match)
        if card.is_before_admission(around) and not card.is_current(around):
            card.put(feature, 1, 'dx', section, sentence)
            break


def put_all_icd(card, feature, icd):
    """Все подходящие коды (для проверки противоречий), а не только первый."""
    for code in icd_codes(card):
        if icd.fullmatch(code.code):
            card.put(feature, 1, f'icd {code.code}', code.section, code.context)
