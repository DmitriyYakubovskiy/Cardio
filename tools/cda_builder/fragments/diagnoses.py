"""Коды МКБ в разделе диагноза -> observation с кодом диагноза (режим coded).

«(I20.0) ИБС. Острый коронарный синдром…» -> код I20.0, название «ИБС» (до первой точки).
"""
import re

from cda_builder.common import codes, xml_text

# «(I20.0) текст диагноза» — код в скобках и 3–160 символов после него до следующей скобки или плейсхолдера
CODE_WITH_NAME = re.compile(r'\(([A-Z]\d\d(?:\.\d{1,2})?)\)\s*([^()\[]{3,160})')


def build(blocks):
    """Записи <entry> через перевод строки или ''."""
    texts = []
    for block in blocks:
        texts.append(block.plain_text())
    text = '\n'.join(texts)

    entries = []
    for match in CODE_WITH_NAME.finditer(text):
        code = match.group(1)
        name = match.group(2).split('.')[0].strip()
        entries.append(entry(code, name))
    return '\n'.join(entries)


def entry(code, name):
    return ('<entry><observation classCode="OBS" moodCode="EVN">'
            f'<code code="DX" codeSystem="{codes.LOCAL_OBSERVATIONS}" displayName="Диагноз"/>'
            f'<value xsi:type="CD" code="{code}" codeSystem="{codes.ICD10}" codeSystemName="МКБ-10" '
            f'displayName="{xml_text.attribute(name)}"/>'
            '</observation></entry>')
