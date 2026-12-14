"""Разбиение текста раздела: блоки по меткам и предложения."""
import re
from dataclasses import dataclass

# ----------------------------------------------------------------------------- блоки по меткам
# Врачи пишут по шаблону: «ИЗ АНАМНЕЗА: …», «Вредные привычки: …». Блок — текст от метки до следующей метки.

LABEL_VARIANTS = {
    'ANAM': ['из анамнеза', 'анамнез заболевания', 'анамнез'],
    'HERED': ['наследственный анамнез', 'наследственность'],
    'HABITS': ['вредные привычки'],
    'PAST': ['перенесённые заболевания', 'перенесенные заболевания'],
    'ALLERG': ['аллергологический анамнез', 'аллергоанамнез'],
    'STATUS': ['объективный статус'],
    'DIAG': ['диагноз', 'с диагнозом'],
}


def _variant_to_label():
    result = {}
    for label, variants in LABEL_VARIANTS.items():
        for variant in variants:
            if variant not in result:
                result[variant] = label
    return result


VARIANT_TO_LABEL = _variant_to_label()

# Длинные варианты раньше коротких: «наследственный анамнез» должно победить «анамнез».
_variants_longest_first = sorted(VARIANT_TO_LABEL, key=len, reverse=True)
_escaped_variants = []
for _variant in _variants_longest_first:
    _escaped_variants.append(re.escape(_variant))
KNOWN_LABEL = re.compile(r'(?P<label>' + '|'.join(_escaped_variants) + r')\s*:', re.IGNORECASE)

# Любая метка капсом («ЭКСПЕРТНЫЙ АНАМНЕЗ:») — тоже граница блока, даже если мы её не знаем.
UPPERCASE_LABEL = re.compile(r'(?:^|(?<=[\s./]))[А-ЯЁ][А-ЯЁ \-]{3,40}:')


@dataclass
class Block:
    label: str   # 'ANAM', 'HERED', ...
    start: int   # начало текста блока (после двоеточия)
    end: int


def find_blocks(text):
    label_matches = list(KNOWN_LABEL.finditer(text))

    boundaries = set()
    for match in UPPERCASE_LABEL.finditer(text):
        boundaries.add(match.start())
    for match in label_matches:
        boundaries.add(match.start())
    boundaries.add(len(text))
    boundaries = sorted(boundaries)

    blocks = []
    for match in label_matches:
        label = VARIANT_TO_LABEL[match.group('label').lower()]
        end = _first_boundary_after(boundaries, match.start())

        # Метка в ячейке таблицы «Метка: | значение» — блок заканчивается со следующей строкой.
        # Для анамнеза так не делаем: он бывает длинным и многострочным.
        if label != 'ANAM':
            line_end = text.find('\n', match.end())
            if line_end != -1 and line_end < end:
                next_line_end = text.find('\n', line_end + 1)
                if next_line_end == -1:
                    next_line_end = len(text)
                end = min(end, next_line_end)

        blocks.append(Block(label=label, start=match.end(), end=end))
    return blocks


def _first_boundary_after(boundaries, position):
    for boundary in boundaries:
        if boundary > position:
            return boundary
    return position


# ----------------------------------------------------------------------------- предложения
# Точка — конец предложения, только если дальше пробел и заглавная буква или цифра:
# «мм.рт.ст. отрицает» — одно предложение.
SENTENCE_END = re.compile(r'\n|[.!?;](?=\s+[А-ЯЁA-Z0-9«"(])')
STRAY_COMMA_AFTER_PERIOD = re.compile(r'\.[^\S\r\n]*,(?=[^\S\r\n]*[А-Яа-яЁёA-Za-z])')
STARTS_LOWERCASE = re.compile(r'\s*[а-яё]')
WORD = re.compile(r'\w+')


def split_sentences(text, start=0, end=None):
    """[(предложение, позиция начала в text)].

    Две склейки:
      - кусок с маленькой буквы — продолжение предыдущего: «ИБС.ИМ. НРС.\\nранее не отмечалось»;
      - кусок из 1–2 слов («ИБС.») приклеивается к следующему: «ИБС. ИМ, ОНМК отрицает»."""
    if end is None:
        end = len(text)

    # «. ,» разделяет фразы даже перед строчной буквой. Внутри каждой части
    # сохраняем обычные правила склейки сокращений и переносов.
    result = []
    for boundary in STRAY_COMMA_AFTER_PERIOD.finditer(text, start, end):
        result.extend(_split_sentences(text, start, boundary.start() + 1))
        start = boundary.end()
    result.extend(_split_sentences(text, start, end))
    return result


def _split_sentences(text, start, end):
    chunk = text[start:end]

    pieces = []
    last = 0
    for match in SENTENCE_END.finditer(chunk):
        pieces.append((chunk[last:match.end()], start + last))
        last = match.end()
    pieces.append((chunk[last:], start + last))

    result = []
    buffer = ''
    buffer_position = None
    for piece, position in pieces:
        if not piece.strip():
            continue

        if result and not buffer and STARTS_LOWERCASE.match(piece):
            previous_text, previous_position = result[-1]
            result[-1] = (previous_text + ' ' + piece.strip(), previous_position)
            continue

        if buffer_position is None:
            buffer_position = position
        buffer += piece

        too_short = len(WORD.findall(buffer)) <= 2
        if too_short and not buffer.endswith('\n'):
            continue

        result.append((buffer.strip(), buffer_position))
        buffer = ''
        buffer_position = None

    if buffer.strip():
        result.append((buffer.strip(), buffer_position))
    return result


def sentences_of(text, start=0, end=None):
    """Только тексты предложений, без позиций."""
    result = []
    for sentence, _position in split_sentences(text, start, end):
        result.append(sentence)
    return result
