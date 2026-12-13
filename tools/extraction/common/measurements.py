"""Числа осмотра, записанные как «метка: число» — «ИМТ: 36,3», «Объем талии: 98», «ОТ, см: 91».

Общая механика для правил ИМТ, окружности талии и объёма бёдер (anamnesis/features/).
"""
import re

# Сначала ищем поле осмотра «ИМТ: 33,58» / «ИМТ - 33,58», и только потом «ИМТ 32,6» из текста диагноза.
SEPARATORS = [
    r'\s*[:\-–]\s*\|?\s*',   # с двоеточием или тире
    r'\s*\|?\s*',            # без разделителя
]
NUMBER = r'(\d+(?:[.,]\d+)?)'


def find_measurement(card, feature, label, minimum, maximum):
    """Первое число после метки в документах дня поступления, попавшее в допустимый диапазон.
    Диапазон отсекает пустые поля: в предоперационных осмотрах встречается «ИМТ: 0»."""
    for separator in SEPARATORS:
        pattern = re.compile(label + separator + NUMBER, re.IGNORECASE)
        for section in card.admission_sections:
            for match in pattern.finditer(section.text):
                number = float(match.group(1).replace(',', '.'))
                if minimum <= number <= maximum:
                    card.put(feature, number, 'kv', section, match.group(0))
                    return
