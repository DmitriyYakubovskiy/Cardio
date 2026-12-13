"""Контекст упоминания: отрицание, родственник, текущий эпизод, неопределённость.

Отвечает на вопрос «что значит найденное слово»: «ИБС отрицает» — нет; «ИМ у отца» — не про пациента;
«ухудшение с 21.04, доставлен с ИМ» — текущий эпизод, а не анамнез; «ХОБЛ?» — предположение.
"""
import re

from extraction.common import trace
from extraction.common.dates import has_date_near_admission
from extraction.common.matching import any_of

NEGATION = any_of(
    r'рица(ет|ют|л|ние)',            # отрицает, «орицает» (опечатка)
    r'не выставля', r'не верифици', r'не зарегистр', r'не регистрир', r'не отмеча',
    r'\bнет\b', r'\bне было\b',
    r'не отягощ', r'без особенност', r'не выявл', r'не диагностир',
    r'не выставл', r'не установл', r'не ставил',
    r'не выполнял', r'не выполнен', r'не проводил', r'не проводи', r'не делал',
)

# Шаблон «Перенесённые заболевания: Туберкулез, гепатит, сахарный диабет, …, ЧМТ — отрицает»
TEMPLATE_DENIAL_LIST = re.compile(r'^\W*Туберкул[её]з\s*,', re.IGNORECASE)
POSITIVE_IN_TEMPLATE = any_of(r'в анамнезе', r'перен[её]с', r'страдает')

FAMILY_MEMBER = any_of(r'\b(у\s+)?(мат(ь|ери)|от(ец|ца)|родител|брат|сестр|бабушк|дедушк|сын|доч)')

# Слова, по которым понятно, что речь о текущей госпитализации, а не об анамнезе
CURRENT_EPISODE_WORDS = any_of(
    r'ухудшени', r'доставлен', r'обратил\w*', r'госпитализир', r'поступ',
    r'считает себя больн', r'вызвал\w*', r'\bБСМП\b', r'скор\w+ помощ', r'догоспитальн',
    r'в настоящее время',
)

# После термина идёт дата события или «манифестировал» — это утверждение, даже если дальше в
# предложении стоит «отрицает» про другой пункт: «ИБС… манифестировала инфарктом от 1986…, НРС отрицает».
STATEMENT_AFTER_TERM = any_of(
    r'^[^,;]{0,30}?\b(от|в|с)\s+(\d{1,2}\.)?(\d{1,2}\.)?\d{4}',
    r'^.{0,60}?манифест',
)

# Явное прошлое: «перенёс», «ранее», «5 лет назад», «в 2019»
PAST_MARK = any_of(r'перен[её]с', r'в анамнезе', r'ранее', r'лет назад', r'\bв\s+(19|20)\d\d')

# Предположение, план или рекомендация — не установленный факт
UNCERTAIN = any_of(
    r'\?', r'исключ', r'под вопрос', r'возможно', r'вероятно', r'сомнительн',
    r'рекоменд', r'показан\w*', r'консультаци', r'планов\w* порядк', r'для решения вопроса',
)

# Разделы, которые не являются анамнезом: диагнозы, заключения, рекомендации, протоколы операций
# и обследований («Остаточный стеноз: Нет» в протоколе ТБКА — не «ТБКА в прошлом нет»).
NOT_ANAMNESIS_SECTIONS = ['диагноз', 'заключен', 'рекоменд', 'операци', 'коронароангиограф', 'протокол',
                          'ангиопластик', 'эхокардиограф', 'узи', 'электрокардиограф', 'холтер',
                          'мониторир', 'стресс']

NEGATION_WINDOW_BEFORE = 40    # «отрицает ИБС»
NEGATION_WINDOW_AFTER = 110    # «ИБС, инфаркт миокарда, нарушение ритма, АГ отрицает»
LIST_ITEM_MAX_WORDS = 6


def is_negated(sentence, match):
    """Относится ли отрицание к найденному термину."""
    text_after_term = sentence[match.end():]

    # «ИБС … манифестировала инфарктом от 1986» — утверждение
    if STATEMENT_AFTER_TERM.search(text_after_term):
        _trace_negation(match, False, 'после термина дата события или «манифестировал» — утверждение')
        return False

    # Отрицание в окне вокруг термина. Окно ограничено: в записях неврологов без точек
    # «нет» через полстраницы относится уже к другому.
    window_start = max(0, match.start() - NEGATION_WINDOW_BEFORE)
    window = sentence[window_start:match.end() + NEGATION_WINDOW_AFTER]
    found = NEGATION.search(window)
    if found:
        _trace_negation(match, True, f'«{found.group(0)}» в окне {NEGATION_WINDOW_BEFORE} симв. до / {NEGATION_WINDOW_AFTER} после термина')
        return True

    # Длинное перечисление до «отрицает»: между термином и отрицанием только короткие пункты через запятую
    negation = NEGATION.search(text_after_term)
    if negation:
        items = text_after_term[:negation.start()].split(',')
        all_items_short = True
        for item in items:
            if len(item.split()) > LIST_ITEM_MAX_WORDS:
                all_items_short = False
                break
        if all_items_short:
            _trace_negation(match, True, f'длинное перечисление коротких пунктов до «{negation.group(0)}»')
            return True

    # Шаблонный список «Туберкулез, …» — перечень отрицаемого, даже если «отрицает» потерялось
    if TEMPLATE_DENIAL_LIST.search(sentence) and not POSITIVE_IN_TEMPLATE.search(sentence):
        _trace_negation(match, True, 'шаблонный список «Туберкулез, …» — перечень отрицаемого')
        return True
    _trace_negation(match, False, 'отрицания рядом с термином нет')
    return False


def _trace_negation(match, negated, reason):
    if trace.detailed():
        verdict = 'ОТРИЦАНИЕ' if negated else 'не отрицание'
        trace.detail(f"   ? «{match.group(0)}»: {verdict} — {reason}")


def is_current_episode(text, admission):
    """Предложение о текущей госпитализации: слова-маркеры или дата около поступления."""
    if CURRENT_EPISODE_WORDS.search(text):
        return True
    return has_date_near_admission(text, admission)


def is_not_anamnesis_section(section):
    path = section.path_text().lower()
    for word in NOT_ANAMNESIS_SECTIONS:
        if word in path:
            return True
    return False


def text_near(sentence, match, before=40, after=70):
    """Окно вокруг термина. Дата процедуры стоит рядом с ней («ТБКА … от 06.02.2018»), а не где-то
    в предложении: иначе «кардиосклероз от 2014 …, ТБКА от <сегодня>» даст «ТБКА в прошлом»."""
    start = max(0, match.start() - before)
    return sentence[start:match.end() + after]
