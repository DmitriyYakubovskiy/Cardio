"""Чтение Word: document.xml -> последовательность блоков (Block).

Карта в Word — это череда абзацев и таблиц. Таблицы бывают пяти видов, и мы их различаем сразу:
  title      — таблица из одной ячейки: заголовок документа или раздела («Общий анализ крови»)
  header     — шапка вложенного документа: «Пациент: PT-… | № карты | Дата выполнения: 23.01.2023»
  lab_table  — таблица анализов: «Наименование | Результат | Ед.изм. | Норма | Флаг | Дата»
  table      — любая другая таблица (осмотр «Рост, см: | 178», текст эпикриза в ячейках)
  paragraph  — обычный абзац
"""
import zipfile
from dataclasses import dataclass
from xml.etree import ElementTree

WORD = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
TITLE_MAX_LENGTH = 160


@dataclass
class Block:
    kind: str                 # 'paragraph', 'title', 'header', 'lab_table', 'table'
    text: str = ''            # для paragraph и title
    rows: list = None         # для таблиц: [[текст ячейки, ...], ...]

    def is_table(self):
        return self.kind in ('header', 'lab_table', 'table')

    def plain_text(self):
        """Текст блока одной строкой: у таблиц — все ячейки через пробел."""
        if not self.is_table():
            return self.text
        cells = []
        for row in self.rows:
            for cell in row:
                cells.append(cell)
        return ' '.join(cells)


def read_blocks(path):
    with zipfile.ZipFile(path) as archive:
        root = ElementTree.fromstring(archive.read('word/document.xml'))

    blocks = []
    for element in root.find(WORD + 'body'):
        if element.tag == WORD + 'p':
            text = element_text(element)
            if text:
                blocks.append(Block(kind='paragraph', text=text))
        elif element.tag == WORD + 'tbl':
            block = table_block(element)
            if block is not None:
                blocks.append(block)
    return blocks


def element_text(element):
    """Текст абзаца или ячейки: строки абзацев через перевод строки, пустые пропускаем."""
    lines = []
    for paragraph in element.iter(WORD + 'p'):
        pieces = []
        for text_node in paragraph.iter(WORD + 't'):
            pieces.append(text_node.text or '')
        line = ''.join(pieces)
        if line.strip():
            lines.append(line)
    return '\n'.join(lines).strip()


def table_block(table):
    rows = []
    for row in table.iter(WORD + 'tr'):
        cells = []
        for cell in row.findall(WORD + 'tc'):
            cells.append(element_text(cell))
        if any_filled(cells):
            rows.append(cells)
    if not rows:
        return None

    filled_cells = []
    for row in rows:
        for cell in row:
            if cell:
                filled_cells.append(cell)

    first_row = rows[0]
    is_single_cell = len(rows) == 1 and len(filled_cells) == 1 and first_row[0]
    if is_single_cell and len(first_row[0]) < TITLE_MAX_LENGTH:
        return Block(kind='title', text=filled_cells[0])
    if contains_patient_label(rows):
        return Block(kind='header', rows=rows)
    if first_row and first_row[0].startswith('Наименование') and 'Результат' in first_row:
        return Block(kind='lab_table', rows=rows)
    return Block(kind='table', rows=rows)


def any_filled(cells):
    for cell in cells:
        if cell:
            return True
    return False


def contains_patient_label(rows):
    for row in rows:
        for cell in row:
            if 'Пациент:' in cell:
                return True
    return False
