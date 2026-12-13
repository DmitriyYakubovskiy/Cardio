"""Измерения осмотра «метка: | число» -> observation (режим coded).

Таблица осмотра:  «Рост, см: | 178 | Вес, кг: | 110 | ИМТ: | 34,72»
Результат:        <observation> «Рост», 178 см; «Вес», 110 кг; «ИМТ», 34.72
"""
import re

from cda_builder.common import codes, xml_text
from cda_builder.common.values import parse_number, slug

LABEL_MAX_LENGTH = 40
LABEL_WITH_UNIT = re.compile(r'(.+?),\s*(.+)$')    # «Рост, см» -> «Рост» и «см»


def build(blocks):
    """Записи <entry> по строкам, разделённые переводом строки, или ''."""
    entries = []
    for block in blocks:
        if block.kind != 'table':
            continue
        for row in block.rows:
            entries.extend(entries_from_row(row))
    return '\n'.join(entries)


def entries_from_row(row):
    filled_cells = []
    for cell in row:
        if cell != '':
            filled_cells.append(cell)

    entries = []
    # смотрим пары соседних ячеек: «метка:» и число за ней
    for position in range(len(filled_cells) - 1):
        label_cell = filled_cells[position]
        value_cell = filled_cells[position + 1]
        if not label_cell.endswith(':'):
            continue
        number = parse_number(value_cell)
        if number is None or len(label_cell) > LABEL_MAX_LENGTH:
            continue
        label, unit = split_label(label_cell.rstrip(':').strip())
        entries.append(entry(label, number, unit))
    return entries


def split_label(label):
    match = LABEL_WITH_UNIT.match(label)
    if match:
        return match.group(1), match.group(2)
    return label, ''


def entry(label, number, unit):
    return ('<entry><observation classCode="OBS" moodCode="EVN">'
            f'<code code="{slug(label)}" codeSystem="{codes.LOCAL_OBSERVATIONS}" '
            f'displayName="{xml_text.attribute(label)}"/>'
            f'<value xsi:type="PQ" value="{number}" unit="{xml_text.attribute(unit or "1")}"/>'
            '</observation></entry>')
