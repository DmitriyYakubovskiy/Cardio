"""Общие шаблоны правил. Правила признаков (anamnesis/features/) вызывают их со своими словарями терминов.

  history_flag     — болезнь «в анамнезе» (да / нет по упоминаниям, кодам МКБ и диагнозу)
  diagnosis_flag   — установленный диагноз этой госпитализации
  examination_flag — находка в протоколе обследования (ЭхоКГ, УЗИ)

Метод `absent` («нет», потому что не упомянуто, хотя источник есть) — договорённость,
которую нужно утвердить с исследователями (reference/anamnesis_rules.md).
"""
from extraction.common import trace
from extraction.common.context import FAMILY_MEMBER, UNCERTAIN, is_negated
from extraction.common.sources import (diagnosis_sentences, examination_texts, has_anamnesis, has_diagnosis,
                                      icd_codes)
from extraction.common.text import sentences_of


def history_flag(card, feature, term, icd=None, absent_value=None):
    """Болезнь в анамнезе:
      1. упоминания в анамнезе: с отрицанием -> 0, без -> 1 (предположения «?» пропускаем);
      2. код МКБ в документах госпитализации -> 1;
      3. болезнь названа в диагнозе госпитализации -> 1;
      4. если absent_value задан и ничего не нашли, а анамнез или диагноз есть -> absent_value."""
    trace.detail(f"[history_flag] {feature}: 1) упоминания в анамнезе")
    for mention in card.find_mentions(term):
        if UNCERTAIN.search(mention.sentence):
            trace.detail(f"   пропуск — предположение/план: «{trace.short(mention.sentence, 70)}»")
            continue
        if is_negated(mention.sentence, mention.match):
            card.put(feature, 0, 'rule', mention.section, mention.sentence)
        else:
            card.put(feature, 1, 'rule', mention.section, mention.sentence)

    if icd is not None:
        trace.detail(f"[history_flag] {feature}: 2) коды МКБ госпитализации")
        put_first_icd(card, feature, 1, icd)

    trace.detail(f"[history_flag] {feature}: 3) диагноз госпитализации")
    for section, sentence in diagnosis_sentences(card):
        match = term.search(sentence)
        if match is None:
            continue
        if UNCERTAIN.search(sentence) or is_negated(sentence, match) or FAMILY_MEMBER.search(sentence):
            continue
        card.put(feature, 1, 'dx', section, sentence)
        break

    if absent_value is not None and not card.has(feature):
        trace.detail(f"[history_flag] {feature}: 4) нигде не найдено, а анамнез/диагноз в карте есть -> absent")
        if has_anamnesis(card) or has_diagnosis(card):
            card.put(feature, absent_value, 'absent', None, 'не упомянуто ни в анамнезе, ни в диагнозе')


def diagnosis_flag(card, feature, term, icd=None, yes=1, no=0, also_history=True):
    """Установленный диагноз: диагноз госпитализации, код МКБ, (опционально) упоминание в анамнезе.
    Если нигде нет, а диагноз госпитализации есть -> «нет» (absent)."""
    trace.detail(f"[diagnosis_flag] {feature}: 1) диагноз госпитализации")
    for section, sentence in diagnosis_sentences(card):
        match = term.search(sentence)
        if match is None:
            continue
        if UNCERTAIN.search(sentence) or FAMILY_MEMBER.search(sentence) or is_negated(sentence, match):
            continue
        card.put(feature, yes, 'dx', section, sentence)
        break

    if icd is not None:
        trace.detail(f"[diagnosis_flag] {feature}: 2) коды МКБ госпитализации")
        put_first_icd(card, feature, yes, icd)

    if also_history:
        trace.detail(f"[diagnosis_flag] {feature}: 3) упоминания в анамнезе")
        for mention in card.find_mentions(term):
            if UNCERTAIN.search(mention.sentence) or is_negated(mention.sentence, mention.match):
                continue
            card.put(feature, yes, 'rule', mention.section, mention.sentence)
            break

    if not card.has(feature) and has_diagnosis(card):
        card.put(feature, no, 'absent', None, 'нет в диагнозе госпитализации')


def examination_flag(card, feature, title_pattern, line_pattern, finding, diagnosis_term=None):
    """Находка в протоколе обследования:
      находка есть -> 1; протокол есть, находки нет -> 0 (absent); протокола нет -> пусто.
    diagnosis_term — та же находка, записанная в диагнозе («Атеросклероз БЦА»)."""
    if diagnosis_term is not None:
        trace.detail(f"[examination_flag] {feature}: 1) находка в диагнозе")
        for section, sentence in diagnosis_sentences(card):
            if diagnosis_term.search(sentence) and not UNCERTAIN.search(sentence):
                card.put(feature, 1, 'dx', section, sentence)
                break

    documents = examination_texts(card, title_pattern, line_pattern)
    trace.detail(f"[examination_flag] {feature}: 2) протоколы обследования — найдено {len(documents)}")
    for section, text in documents:
        for sentence in sentences_of(text):
            match = finding.search(sentence)
            if match and not is_negated(sentence, match):
                card.put(feature, 1, 'instr', section, sentence)
                break
        # значение уже есть (из этого протокола или из диагноза) — остальные протоколы не смотрим
        if card.has(feature):
            break

    if not card.has(feature) and documents:
        first_section, _text = documents[0]
        card.put(feature, 0, 'absent', first_section, 'обследование есть, находки нет')


def history_by_mentions(card, feature, term, icd=None):
    """Простой вариант анамнеза (АГ, ИБС, ИМ): только упоминания + код МКБ дня поступления."""
    trace.detail(f"[history_by_mentions] {feature}: 1) упоминания в анамнезе")
    for mention in card.find_mentions(term):
        if is_negated(mention.sentence, mention.match):
            card.put(feature, 0, 'rule', mention.section, mention.sentence)
        else:
            card.put(feature, 1, 'rule', mention.section, mention.sentence)

    if icd is not None:
        trace.detail(f"[history_by_mentions] {feature}: 2) коды МКБ дня поступления")
        for code in icd_codes(card, scope='admission'):
            if icd.fullmatch(code.code):
                card.put(feature, 1, f'icd {code.code}', code.section, code.context)
                break


def put_first_icd(card, feature, value, icd):
    """Первый подходящий код МКБ из документов госпитализации."""
    for code in icd_codes(card, scope='hospital'):
        if icd.fullmatch(code.code):
            card.put(feature, value, f'icd {code.code}', code.section, code.context)
            return True
    return False
