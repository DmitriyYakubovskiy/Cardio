"""Экранирование текста для XML."""
from xml.sax.saxutils import escape


def text(value):
    """Текст внутри элемента: & < >."""
    return escape(value)


def attribute(value):
    """Значение атрибута в двойных кавычках: & < > и "."""
    return escape(value, {'"': '&quot;'})
