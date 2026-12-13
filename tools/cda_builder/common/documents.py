"""Разбиение блоков Word на документы карты и разделы.

Карта = выписной эпикриз + вложенные документы (анализы, осмотры, протоколы). Вложенный документ
начинается с шапки «Пациент: …». Заголовок документа стоит перед шапкой («Общий анализ крови» -> шапка)
или после неё («[ОРГАНИЗАЦИЯ]» -> шапка -> «Основные данные»).
"""
import re
from dataclasses import dataclass, field

DEPARTMENT_PREFIX = 'Отделение рентгенохирургических методов диагностики и лечения'
DEFAULT_TITLE = 'Документ'

PATIENT_AFTER_LABEL = re.compile(r'Пациент:\s*(PT-[0-9A-F]+)')
PATIENT_ANYWHERE = re.compile(r'(PT-[0-9A-F]+)')
# «Дата выполнения:», «Дата осмотра:», «Дата исследования:»… (но не «Дата рождения:»)
DOCUMENT_DATE = re.compile(r'Дата\s+(?!рождения)[а-яё]+:\s*(\d\d\.\d\d\.\d{4})')
HOSPITALIZATION_PERIOD = re.compile(r'с (\d\d\.\d\d\.\d{4}) по (\d\d\.\d\d\.\d{4})')


@dataclass
class Document:
    title: str | None
    header: list | None             # строки таблицы-шапки или None
    blocks: list = field(default_factory=list)


@dataclass
class Subsection:
    title: str                      # '' — текст до первого заголовка
    blocks: list = field(default_factory=list)


@dataclass
class HeaderInfo:
    patient: str | None = None      # 'PT-6810FF52A4'
    gender: str | None = None       # 'M' / 'F'
    date: str | None = None         # '23.01.2023'


def is_placeholder(text):
    """Плейсхолдер обезличивания: «[ОРГАНИЗАЦИЯ]», «[АДРЕС]»."""
    return text.startswith('[') and text.endswith(']')


def clean_title(title):
    """Убираем приклеенное название отделения: «Отделение … леченияКоронароангиография»."""
    cleaned = title.replace(DEPARTMENT_PREFIX, '').strip()
    return cleaned or title


def split_documents(blocks):
    """Блоки -> [Document]. Эпикриз — тоже один из документов (ищется по названию)."""
    documents = []
    current = None
    for block in blocks:
        if block.kind == 'header':
            title = take_title_before_header(current)
            current = Document(title=title, header=block.rows)
            documents.append(current)
            continue
        if current is None:
            current = Document(title=None, header=None)
            documents.append(current)
        current.blocks.append(block)

    if documents and is_placeholder_only(documents[0]):
        documents.pop(0)

    for document in documents:
        if document.title is None:
            document.title = first_real_title(document.blocks)
        document.title = clean_title(document.title or DEFAULT_TITLE)
    return documents


def take_title_before_header(current):
    """Заголовок прямо перед шапкой («Общий анализ крови» -> шапка) принадлежит новому документу."""
    if current is None or not current.blocks:
        return None
    last = current.blocks[-1]
    if last.kind == 'title' and not is_placeholder(last.text):
        current.blocks.pop()
        return last.text
    return None


def is_placeholder_only(document):
    """Кусок до первой шапки, где одни плейсхолдеры-заголовки: «[ОРГАНИЗАЦИЯ]»."""
    if document.header is not None:
        return False
    for block in document.blocks:
        if block.kind != 'title':
            return False
        if not is_placeholder(block.text):
            return False
    return True


def first_real_title(blocks):
    for block in blocks:
        if block.kind == 'title' and not is_placeholder(block.text):
            return block.text
    return None


def is_empty_document(document):
    """Документ без шапки, где весь текст — плейсхолдеры или пусто."""
    if document.header is not None:
        return False
    for block in document.blocks:
        text = block.plain_text().strip()
        if text and not is_placeholder(text):
            return False
    return True


def find_epicrisis(documents):
    """(эпикриз, остальные документы). Эпикриз — первый документ с «эпикриз» в названии, иначе первый."""
    index = 0
    for position, document in enumerate(documents):
        if 'эпикриз' in document.title.lower():
            index = position
            break
    others = documents[:index] + documents[index + 1:]
    return documents[index], others


def split_subsections(blocks):
    """Блоки документа -> разделы по заголовкам (плейсхолдеры заголовками не считаются)."""
    subsections = []
    current = Subsection(title='')
    for block in blocks:
        if block.kind == 'title' and not is_placeholder(block.text):
            if current.blocks or current.title:
                subsections.append(current)
            current = Subsection(title=block.text)
        else:
            current.blocks.append(block)
    if current.blocks or current.title:
        subsections.append(current)
    return subsections


def has_content(blocks):
    """Есть ли что-то кроме заголовков."""
    for block in blocks:
        if block.kind != 'title':
            return True
    return False


def read_header(rows):
    """Пациент, пол и дата документа из таблицы-шапки."""
    info = HeaderInfo()
    if not rows:
        return info

    cells = []
    for row in rows:
        for cell in row:
            cells.append(cell)
    text = ' '.join(cells)

    patient = PATIENT_AFTER_LABEL.search(text) or PATIENT_ANYWHERE.search(text)
    if patient:
        info.patient = patient.group(1)

    if 'Мужской' in text:
        info.gender = 'M'
    elif 'Женский' in text:
        info.gender = 'F'

    date = DOCUMENT_DATE.search(text)
    if date:
        info.date = date.group(1)
    return info


def hospitalization_period(document):
    """«Находился на лечении … с 23.01.2023 по 30.01.2023» -> ('23.01.2023', '30.01.2023') или None."""
    texts = []
    for block in document.blocks:
        texts.append(block.plain_text())
    match = HOSPITALIZATION_PERIOD.search(' '.join(texts))
    if match:
        return match.group(1), match.group(2)
    return None
