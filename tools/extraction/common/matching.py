"""Сборка регулярных выражений из списка вариантов.

Вместо одной длинной строки 'а|б|в|г' пишем список, по варианту на строку, с комментариями:

    SMOKING = any_of(
        r'кур(ит|ил|ени|ильщ|ят)',   # курит, курил, курение, курильщик
        r'табакокур',
    )
"""
import re


def any_of(*alternatives, ignore_case=True):
    """Шаблон «совпадает любой из вариантов»."""
    flags = re.IGNORECASE if ignore_case else 0
    return re.compile('|'.join(alternatives), flags)
