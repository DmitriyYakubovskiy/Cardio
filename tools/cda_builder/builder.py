"""Сборка CDA: Word -> блоки -> документы -> разделы -> XML.

Структура результата:
  шапка (пациент, госпитализация)
  разделы эпикриза («ВЫПИСНОЙ ЭПИКРИЗ», «ДАННЫЕ ОБСЛЕДОВАНИЙ», «РЕКОМЕНДАЦИИ»)
  вложенные документы — каждый своим разделом с датой и подразделами («Основные данные / Диагноз»)
"""
from cda_builder.common import codes, xml_text
from cda_builder.common.docx import read_blocks
from cda_builder.common.documents import (clean_title, find_epicrisis, has_content, hospitalization_period,
                                          is_empty_document, read_header, split_documents, split_subsections)
from cda_builder.common.values import hl7_timestamp, slug
from cda_builder.fragments import diagnoses, header, lab_table, measurements, narrative

NESTED_DOCUMENT_COMMENT = '<!-- вложенный документ -->'
DOCUMENT_DATE_COMMENT = '<!-- дата документа -->'


def build_cda(source_path, coded):
    """XML-строка CDA. coded=False — только текст (как у МИС), coded=True — с кодами и entry."""
    documents = []
    for document in split_documents(read_blocks(source_path)):
        if not is_empty_document(document):
            documents.append(document)

    epicrisis, attached_documents = find_epicrisis(documents)

    sections = []
    for subsection in split_subsections(epicrisis.blocks):
        if not subsection.title and not has_content(subsection.blocks):
            continue
        title = subsection.title or epicrisis.title
        sections.append(section_xml(title, subsection.blocks, coded))

    for document in attached_documents:
        sections.append(NESTED_DOCUMENT_COMMENT + attached_document_xml(document, coded))

    document_id = header.new_document_id()
    head = header.build(source_path, document_id, read_header(epicrisis.header), hospitalization_period(epicrisis))
    body = '\n'.join(sections)
    return head + '<component><structuredBody>\n' + body + '\n</structuredBody></component>\n</ClinicalDocument>\n'


def attached_document_xml(document, coded):
    """Вложенный документ: собственный текст + подразделы. Подраздел с тем же заголовком, что и документ,
    — это сам документ («Общий анализ крови» внутри «Общего анализа крови»)."""
    own_blocks = []
    inner_sections = []
    for subsection in split_subsections(document.blocks):
        is_document_itself = (not subsection.title
                              or subsection.title == document.title
                              or clean_title(subsection.title) == document.title)
        if is_document_itself:
            own_blocks.extend(subsection.blocks)
        else:
            inner_sections.append(section_xml(clean_title(subsection.title), subsection.blocks, coded))

    date = read_header(document.header).date
    if date:
        effective_time = hl7_timestamp(date)
    else:
        effective_time = None
    return section_xml(document.title, own_blocks, coded, effective_time, ''.join(inner_sections))


def section_xml(title, blocks, coded, effective_time=None, nested_sections=''):
    """<component><section>: [код], заголовок, [дата], текст, [записи entry], вложенные разделы."""
    parts = ['<component><section>']
    if coded:
        parts.append(section_code_xml(title))
    parts.append(f'<title>{xml_text.text(title)}</title>')

    if effective_time:
        if coded:
            parts.append(DOCUMENT_DATE_COMMENT)
        parts.append(f'<effectiveTime value="{effective_time}"/>')

    parts.append(f'<text>{narrative.build(blocks)}</text>')

    if coded:
        parts.append(lab_table.build(blocks, title))
        parts.append(measurements.build(blocks))
        found_code = codes.section_code(title)
        if found_code and found_code[0] == 'DGN':
            parts.append(diagnoses.build(blocks))

    parts.append(nested_sections)
    parts.append('</section></component>')
    return ''.join(parts)


def section_code_xml(title):
    """Код раздела из справочника по заголовку, иначе локальный код из названия."""
    found = codes.section_code(title)
    if found:
        code, name = found
        return f'<code code="{code}" codeSystem="{codes.SECTION_TYPES}" displayName="{name}"/>'
    return (f'<code code="{slug(title)}" codeSystem="{codes.LOCAL_OBSERVATIONS}" '
            f'displayName="{xml_text.attribute(title)}"/>')
