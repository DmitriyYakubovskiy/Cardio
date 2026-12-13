"""Определение приёмов по разделам CDA и запуск правил в пределах одного источника."""
import re
from dataclasses import replace

from extraction.anamnesis.pipeline import process
from extraction.common.card import Card
from extraction.common.text import find_blocks


ENCOUNTER_TITLE = re.compile(r'^\s*(?:(?:первичный|повторный|при[её]мный)\s+)?'
                             r'(?:осмотр|при[её]м|консультация)\b', re.IGNORECASE)
HISTORY_TITLE = re.compile(r'^(?:анамнез(?: заболевания| жизни)?|перенес[её]нные заболевания)\s*:?$',
                           re.IGNORECASE)
EPICRISIS_TITLE = re.compile(r'\bэпикриз\b', re.IGNORECASE)


def section_key(section):
    return '.'.join(map(str, section.position))


def group_sections(document):
    """Ближайший раздел приёма определяет принадлежность дочернего раздела."""
    encounters = {}
    owner_by_position = {}
    outside_encounters = []
    for section in document.sections:
        owner = owner_by_position.get(section.position[:-1])
        if ENCOUNTER_TITLE.match(section.title):
            owner = section.position
            encounters[owner] = []
        owner_by_position[section.position] = owner
        if owner is None:
            outside_encounters.append(section)
        else:
            encounters[owner].append(section)
    return encounters.values(), outside_encounters


def extract_history(document, sections, date, *, require_history=False):
    if not sections:
        return None

    sources = []
    has_history = False
    for section in sections:
        blocks = find_blocks(section.text)
        if HISTORY_TITLE.match(section.title) and section.text and not any(
            block.label in ('ANAM', 'PAST') for block in blocks
        ):
            section = replace(section, text='Анамнез:\n' + section.text)
            blocks = find_blocks(section.text)
        has_history |= any(
            block.label in ('ANAM', 'PAST') and section.text[block.start:block.end].strip()
            for block in blocks
        )
        sources.append(section)

    if require_history and not has_history:
        return None
    card = Card(replace(document, sections=sources, admission=date))
    process(card)
    if has_history or any(value.method not in ('absent', 'derived') for value in card.values.values()):
        return card
    return None


def epicrisis_history(document, outside_encounters):
    sections = [
        section for section in outside_encounters
        if EPICRISIS_TITLE.search(section.path[0]) or HISTORY_TITLE.match(section.path[0])
    ]
    return extract_history(document, sections, document.admission, require_history=True)
