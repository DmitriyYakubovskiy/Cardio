"""«Экспертный анамнез»: Инвалидность (1, 2, 3 — группа, 4 — нет).

Пример: «после ЧМТ была оформлена 3 гр инвалидности» -> 3. Про родственников («дочь стала инвалидом») — пропуск.
"""
import re

from extraction.common.context import FAMILY_MEMBER
from extraction.common.matching import any_of
from extraction.common.sources import hospital_sections
from extraction.common.text import sentences_of

ABOUT_DISABILITY = re.compile(r'инвалид', re.IGNORECASE)
# «инвалид 2 гр» или «2 гр инвалидности»; группа арабской или римской цифрой
GROUP = re.compile(r'(?:инвалид\w*\s*(I{1,3}|[123])\s*гр|(I{1,3}|[123])\s*гр\w*\.?\s*инвалид)', re.IGNORECASE)
NO_DISABILITY = any_of(r'инвалидност\w*\s+(нет|не имеет|отрица)', r'не\s+имеет\s+инвалид')
ROMAN = {'I': 1, 'II': 2, 'III': 3}

FEATURE = 'Инвалидность'


def find(card):
    for section in hospital_sections(card):
        for sentence in sentences_of(section.text):
            if not ABOUT_DISABILITY.search(sentence) or FAMILY_MEMBER.search(sentence):
                continue

            match = GROUP.search(sentence)
            if match:
                group = match.group(1) or match.group(2)
                card.put(FEATURE, group_number(group), 'rule', section, sentence)
                return card.values.get(FEATURE)

            if NO_DISABILITY.search(sentence):
                card.put(FEATURE, 4, 'rule', section, sentence)
                return card.values.get(FEATURE)
    return None


def group_number(group):
    if group.upper() in ROMAN:
        return ROMAN[group.upper()]
    return int(group)
