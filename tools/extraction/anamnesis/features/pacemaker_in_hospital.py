"""ИВР_вГосп — имплантация ЭКС в эту госпитализацию; ИВР_вГосп_дата; ИВРтип_вГосп (1 — временный, 2 — постоянный).

Группа: дата и тип берутся из того же протокола имплантации.
"""
from datetime import datetime

from extraction.common.context import UNCERTAIN
from extraction.common.matching import any_of
from extraction.common.sources import has_diagnosis, hospital_sections
from extraction.common.text import sentences_of

FEATURE = 'ИВР_вГосп'
GROUP_COLUMNS = ['ИВР_вГосп', 'ИВР_вГосп_дата', 'ИВРтип_вГосп']    # все колонки, которые заполняет правило

PACEMAKER_IMPLANTATION = any_of(
    r'имплантац\w*\s+(\w+\s+){0,3}(ЭКС|электрокардиостимулятор|кардиостимулятор|ИКД|кардиовертер)',
    r'временн\w+\s+(трансвенозн\w+\s+)?(ЭКС|электрокардиостимуляц)',
)
TEMPORARY = any_of(r'временн')


def find(card):
    """ИВР_вГосп: протокол имплантации ЭКС в эту госпитализацию; дата — дата документа;
    тип: 1 — временный, 2 — постоянный."""
    for section in hospital_sections(card):
        path = section.path_text()
        for sentence in sentences_of(section.text):
            # название операции часто только в заголовке документа — проверяем вместе с ним
            if not PACEMAKER_IMPLANTATION.search(sentence + ' ' + path) or UNCERTAIN.search(sentence):
                continue
            card.put('ИВР_вГосп', 1, 'instr', section, sentence)
            if section.date:
                date = datetime.strptime(section.date, '%Y%m%d').strftime('%d.%m.%Y')
                card.put('ИВР_вГосп_дата', date, 'instr', section, sentence)
            if TEMPORARY.search(sentence):
                card.put('ИВРтип_вГосп', 1, 'instr', section, sentence)
            else:
                card.put('ИВРтип_вГосп', 2, 'instr', section, sentence)
            return card.values.get(FEATURE)

    if has_diagnosis(card):
        card.put('ИВР_вГосп', 0, 'absent', None, 'протокола имплантации ЭКС нет')
    return card.values.get(FEATURE)
