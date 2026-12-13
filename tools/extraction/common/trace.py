"""Пояснения хода разбора — для учебного запуска (learning/full_card/main.py).

По умолчанию ВЫКЛЮЧЕНО: process_cda.py печатает в stdout только JSON для ручного запуска,
и лишний текст там его сломает. Включает пояснения только enable().

Два уровня:
  step(...)   — общие шаги: чтение CDA, раскладка разделов, какое правило запущено и что оно нашло;
  detail(...) — подробности внутри правила: блоки, упоминания, отрицания, каждая запись в карту.
                Печатаются только для признаков из фильтра (enable(features=[...])), чтобы вывод
                по одной карте не растянулся на тысячи строк.
"""
ENABLED = False
DETAIL_FEATURES = set()    # подробно — только эти признаки; пусто — подробностей нет
DETAIL_ALL = False          # подробно — все признаки

_current_feature = None
_current_group = set()


def enable(features=None, all_features=False):
    global ENABLED, DETAIL_FEATURES, DETAIL_ALL
    ENABLED = True
    DETAIL_FEATURES = set(features or [])
    DETAIL_ALL = all_features


def start_rule(name, features):
    """Правило начинает работу. features — признаки, которые оно заполняет (для фильтра подробностей)."""
    global _current_feature, _current_group
    _current_feature = name
    _current_group = set(features)


def end_rule():
    global _current_feature, _current_group
    _current_feature = None
    _current_group = set()


def step(text=""):
    if ENABLED:
        print(text)


def detail(text):
    if ENABLED and _detailed():
        print("      " + text)


def detailed():
    """Нужны ли сейчас подробности (чтобы не собирать дорогой текст зря)."""
    return ENABLED and _detailed()


def _detailed():
    if DETAIL_ALL:
        return True
    return bool(_current_group & DETAIL_FEATURES)


def short(text, limit=110):
    """Строка в одну линию, не длиннее limit."""
    one_line = " ".join(str(text).split())
    if len(one_line) <= limit:
        return one_line
    return one_line[:limit - 1] + "…"
