"""Таблица анализов -> структурированные записи (режим coded).

Таблица из ЛИС:
  Наименование | Результат | Ед.изм. | Норма   | Флаг  | Дата
  Лейкоциты    | 9.0       | 10е9/л  | 4.0:8.8 | Повыш | 23.01.2023 11:48:22

Каждая строка -> <observation>: код (из названия), дата, значение (число PQ или текст ST),
интерпретация по флагу, референсный интервал по норме. Все строки таблицы -> один <organizer>.
"""
from cda_builder.common import codes, xml_text
from cda_builder.common.values import hl7_timestamp, parse_number, slug

FLAG_KEY_LENGTH = 6    # «Повыш», «Пониж.», «Норм» -> первые буквы в нижнем регистре


def build(blocks, document_title):
    """<entry> со всеми анализами раздела или '' — если таблиц анализов нет."""
    observations = []
    for block in blocks:
        if block.kind != 'lab_table':
            continue
        header = block.rows[0]
        for row in block.rows[1:]:
            observation = observation_from_row(header, row)
            if observation:
                observations.append(f'<component>{observation}</component>')

    if not observations:
        return ''
    return ('<entry><organizer classCode="BATTERY" moodCode="EVN">'
            f'<code code="{slug(document_title)}" codeSystem="{codes.LOCAL_LAB_TESTS}" '
            f'displayName="{xml_text.attribute(document_title)}"/>'
            '<statusCode code="completed"/>' + ''.join(observations) + '</organizer></entry>')


def observation_from_row(header, row):
    name = cell(header, row, 'Наименование')
    if not name:
        return ''
    value = cell(header, row, 'Результат')
    unit = cell(header, row, 'Ед.изм.')
    norm = cell(header, row, 'Норма')
    flag = cell(header, row, 'Флаг')
    date = cell(header, row, 'Дата')

    parts = ['<observation classCode="OBS" moodCode="EVN">',
             f'<code code="{slug(name)}" codeSystem="{codes.LOCAL_LAB_TESTS}" '
             f'displayName="{xml_text.attribute(name)}"/>']
    if date:
        parts.append(effective_time(date))
    parts.append(value_element(value, unit))
    interpretation = interpretation_element(flag)
    if interpretation:
        parts.append(interpretation)
    if norm:
        parts.append(reference_range(norm, unit))
    parts.append('</observation>')
    return ''.join(parts)


def cell(header, row, column_name):
    """Значение ячейки по названию колонки; колонки нет или строка короче — ''."""
    index = None
    for position, name in enumerate(header):
        if name == column_name:
            index = position    # при повторе названия берём последнюю колонку
    if index is None or index >= len(row):
        return ''
    return row[index].strip()


def effective_time(date):
    """'23.01.2023 11:48:22' -> <effectiveTime value="20230123114822"/>"""
    parts = date.split()
    if len(parts) > 1:
        timestamp = hl7_timestamp(parts[0], parts[1])
    else:
        timestamp = hl7_timestamp(parts[0])
    return f'<effectiveTime value="{timestamp}"/>'


def value_element(value, unit):
    number = parse_number(value)
    if number is not None:
        return f'<value xsi:type="PQ" value="{number}" unit="{xml_text.attribute(unit or "1")}"/>'
    return f'<value xsi:type="ST">{xml_text.text(value)}</value>'


def interpretation_element(flag):
    if not flag:
        return ''
    key = flag.lower()[:FLAG_KEY_LENGTH].rstrip('.')
    if key not in codes.LAB_FLAGS:
        return ''
    code, name = codes.LAB_FLAGS[key]
    return f'<interpretationCode code="{code}" codeSystem="{codes.INTERPRETATION}" displayName="{name}"/>'


def reference_range(norm, unit):
    """Норма «4.0:8.8» -> интервал low..high; «>60» -> только low; «<5» -> только high; иначе — только текст."""
    low = None
    high = None
    if ':' in norm:
        low_text, high_text = norm.split(':', 1)
        low = parse_number(low_text)
        high = parse_number(high_text)
    elif norm.startswith('>'):
        low = parse_number(norm[1:])
    elif norm.startswith('<'):
        high = parse_number(norm[1:])

    bounds = ''
    if low:
        bounds += f'<low value="{low}" unit="{xml_text.attribute(unit)}"/>'
    if high:
        bounds += f'<high value="{high}" unit="{xml_text.attribute(unit)}"/>'

    if bounds:
        return ('<referenceRange><observationRange>'
                f'<value xsi:type="IVL_PQ">{bounds}</value><text>{xml_text.text(norm)}</text>'
                '</observationRange></referenceRange>')
    return f'<referenceRange><observationRange><text>{xml_text.text(norm)}</text></observationRange></referenceRange>'
