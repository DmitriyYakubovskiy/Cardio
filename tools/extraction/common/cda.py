"""Чтение CDA: XML -> разделы (Section) и шапка карты.

Каждый раздел CDA (<section>) превращается в Section: путь заголовков, дата и плоский текст.
Вложенные разделы (например, «Осмотр кардиолога / ДИАГНОЗ») идут отдельными Section,
дату они наследуют от родителя.
"""
from dataclasses import dataclass, field
from xml.etree import ElementTree

from extraction.common import trace

HL7 = '{urn:hl7-org:v3}'


@dataclass
class Section:
    path: list          # заголовки от корня: ['Осмотр кардиолога', 'ДИАГНОЗ']
    title: str
    date: str | None    # 'ГГГГММДД'; None — у разделов самого эпикриза
    text: str           # абзацы и ячейки таблиц, по одной строке на каждый
    tables: list = field(default_factory=list)   # таблицы раздела: [[[ячейка, ...], ...строки], ...]
    position: tuple[int, ...] = ()
    effective_time: str | None = None

    def path_text(self):
        return ' / '.join(self.path)

    def where(self):
        """Короткое «откуда» для отчёта."""
        names = []
        for name in self.path:
            if name:
                names.append(name)
        return ' / '.join(names)[:60]


@dataclass
class CdaFile:
    patient: str | None
    admission: str | None   # 'ГГГГММДД' — начало госпитализации из шапки
    discharge: str | None   # 'ГГГГММДД' — выписка
    sections: list


def read_cda(path):
    return read_cda_root(ElementTree.parse(path).getroot(), path)


def read_cda_root(root, source):
    sections = []
    top_sections = root.findall(f'{HL7}component/{HL7}structuredBody/{HL7}component/{HL7}section')
    for index, element in enumerate(top_sections, start=1):
        _read_section(element, parent_path=[], parent_date=None, position=(index,), result=sections)

    patient = root.find(f'.//{HL7}patientRole/{HL7}id')
    low = root.find(f'.//{HL7}encompassingEncounter/{HL7}effectiveTime/{HL7}low')
    high = root.find(f'.//{HL7}encompassingEncounter/{HL7}effectiveTime/{HL7}high')

    result = CdaFile(
        patient=patient.get('extension') if patient is not None else None,
        admission=low.get('value')[:8] if low is not None else None,
        discharge=high.get('value')[:8] if high is not None else None,
        sections=sections,
    )
    if trace.ENABLED:
        _trace_cda(source, result)
    return result


def _trace_cda(path, cda):
    with_tables = 0
    nested = 0
    for section in cda.sections:
        if section.tables:
            with_tables += 1
        if len(section.path) > 1:
            nested += 1
    trace.step(f"ШАГ 1. Чтение CDA (common/cda.py · read_cda): {path}")
    trace.step(f"   шапка: пациент {cda.patient}, поступление {cda.admission}, выписка {cda.discharge}")
    trace.step(f"   разделов <section>: {len(cda.sections)} (вложенных {nested}, с таблицами {with_tables})")
    trace.step("   у каждого раздела: путь заголовков, дата из effectiveTime (или от родителя), текст, таблицы")


def _read_section(element, parent_path, parent_date, position, result):
    title = (element.findtext(HL7 + 'title') or '').strip()

    effective_time = element.find(HL7 + 'effectiveTime')
    if effective_time is not None:
        timestamp = effective_time.get('value')
        date = timestamp[:8] if timestamp else parent_date
    else:
        timestamp = None
        date = parent_date

    path = parent_path + [title]
    text_element = element.find(HL7 + 'text')
    lines = _text_lines(text_element)
    tables = _tables(text_element)
    result.append(Section(path=path, title=title, date=date, text='\n'.join(lines), tables=tables,
                          position=position, effective_time=timestamp))

    for index, child in enumerate(element.findall(f'{HL7}component/{HL7}section'), start=1):
        _read_section(child, parent_path=path, parent_date=date, position=(*position, index), result=result)


def _text_lines(text_element):
    """Строки narrative-блока: каждая ячейка таблицы и каждый непустой абзац.
    Одинаковые строки (объединённые ячейки таблиц Word) берём один раз."""
    if text_element is None:
        return []

    lines = []
    seen = set()
    for element in text_element.iter():
        is_cell = element.tag == HL7 + 'td'
        is_paragraph = element.tag == HL7 + 'paragraph' and element.text is not None
        if not is_cell and not is_paragraph:
            continue

        line = ''.join(element.itertext()).strip()
        if line and line not in seen:
            seen.add(line)
            lines.append(line)
    return lines


def _tables(text_element):
    """Таблицы narrative-блока со структурой: таблица -> строки -> ячейки (текст)."""
    if text_element is None:
        return []

    tables = []
    for table in text_element.iter(HL7 + 'table'):
        rows = []
        for row in table.iter(HL7 + 'tr'):
            cells = []
            for cell in row.findall(HL7 + 'td'):
                cells.append(''.join(cell.itertext()).strip())
            rows.append(cells)
        tables.append(rows)
    return tables
