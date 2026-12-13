"""Текст раздела (narrative block <text>): то, что видит человек.

  абзац         -> <paragraph>текст</paragraph>
  подзаголовок  -> <paragraph><caption>текст</caption></paragraph>   (плейсхолдеры «[ОРГАНИЗАЦИЯ]» пропускаем)
  таблица       -> <table><tbody><tr><td>…</td></tr></tbody></table>   (пустые ячейки пропускаем)
"""
from cda_builder.common import xml_text
from cda_builder.common.documents import is_placeholder

EMPTY_TEXT = '<paragraph/>'


def build(blocks):
    """Содержимое <text>. Если показать нечего — пустой абзац."""
    parts = []
    for block in blocks:
        if block.kind == 'paragraph':
            parts.append(f'<paragraph>{xml_text.text(block.text)}</paragraph>')
        elif block.kind == 'title':
            if not is_placeholder(block.text):
                parts.append(f'<paragraph><caption>{xml_text.text(block.text)}</caption></paragraph>')
        elif block.kind in ('table', 'lab_table'):
            parts.append(table(block.rows))

    content = '\n'.join(parts)
    if not content:
        return EMPTY_TEXT
    return content


def table(rows):
    xml_rows = []
    for row in rows:
        filled_cells = []
        for cell in row:
            if cell:
                filled_cells.append(cell)
        if not filled_cells:
            filled_cells = ['']

        cells_xml = ''
        for cell in filled_cells:
            cells_xml += f'<td>{xml_text.text(cell)}</td>'
        xml_rows.append(f'<tr>{cells_xml}</tr>')
    return '<table><tbody>' + ''.join(xml_rows) + '</tbody></table>'
