"""Карта пациента: разделы, сгруппированные по времени, найденные значения и поиск упоминаний."""
from dataclasses import dataclass
from datetime import datetime

from extraction.common import trace
from extraction.common.cda import CdaFile, read_cda
from extraction.common.context import (FAMILY_MEMBER, PAST_MARK, is_current_episode, is_negated,
                                      is_not_anamnesis_section)
from extraction.common.dates import has_date_before_admission
from extraction.common.matching import any_of
from extraction.common.text import find_blocks, split_sentences

# Уровень 2 поиска упоминаний: такие предложения не берём
LEVEL_2_EXCLUDE = any_of(r'наследствен', r'психопатолог', r'диагноз', r'рекоменд', r'учитывая')
# Уровень 3: строки диагнозов с кодом МКБ — это диагноз того приёма, а не анамнез
LEVEL_3_EXCLUDE = any_of(r'\([A-Z]\d\d', r'рекоменд', r'учитывая', r'наследствен', r'психопатолог')


@dataclass
class Value:
    value: object
    method: str          # kv / rule / dx / icd ... / instr / derived / absent
    where: str           # из какого раздела
    quote: str           # цитата-подтверждение
    conflict: str | None = None   # первое расходящееся значение из другого источника


@dataclass
class Mention:
    section: object      # Section
    sentence: str
    match: object        # re.Match термина в предложении


def value_of(found):
    """Значение из результата правила признака (Value или None) — для вычисляемых признаков."""
    if found is None:
        return None
    return found.value


def source_rank(section):
    """Приоритет источника: эпикриз > приёмный осмотр > кардиолог > остальные специалисты."""
    path = section.path_text().lower()
    if section.date is None:
        return 0
    for word in ('основные данные', 'поступлен', 'приемн', 'приёмн'):
        if word in path:
            return 1
    if 'кардиолог' in path:
        return 2
    return 3


def section_date(section):
    return section.date


class Card:
    """Разделы карты в трёх группах:
      admission_sections   — эпикриз (без даты) и документы дня поступления, по приоритету источника;
      in_hospital_sections — документы после дня поступления, но до выписки (осмотры специалистов);
      later_sections       — всё позже дня поступления (включая in_hospital), по дате.
    """

    def __init__(self, path):
        cda = path if isinstance(path, CdaFile) else read_cda(path)
        self.patient = cda.patient
        self.discharge = cda.discharge

        self.admission = cda.admission
        if not self.admission:
            # нет периода госпитализации в шапке — берём самый ранний документ
            dates = []
            for section in cda.sections:
                if section.date:
                    dates.append(section.date)
            if dates:
                self.admission = min(dates)

        self.later_sections = []
        admission_day = []
        if self.admission:
            for section in cda.sections:
                if section.date is None or section.date == self.admission:
                    admission_day.append(section)
                elif section.date > self.admission:
                    self.later_sections.append(section)
            self.later_sections.sort(key=section_date)
        else:
            admission_day = list(cda.sections)

        self.in_hospital_sections = []
        for section in self.later_sections:
            if self.discharge and section.date <= self.discharge:
                self.in_hospital_sections.append(section)

        # sort устойчив: внутри одного приоритета сохраняется порядок документа
        self.admission_sections = sorted(admission_day, key=source_rank)

        if self.admission:
            self.admission_date = datetime.strptime(self.admission, '%Y%m%d')
        else:
            self.admission_date = None

        self.values = {}
        self.cache = {}

        if trace.ENABLED:
            self._trace_groups()

    def _trace_groups(self):
        trace.step("")
        trace.step("ШАГ 2. Раскладка разделов по времени (common/card.py · Card)")
        trace.step(f"   день поступления {self.admission}: {len(self.admission_sections)} разделов"
                   " — в порядке приоритета источника (эпикриз > приёмный > кардиолог > остальные):")
        names = {0: 'эпикриз', 1: 'приёмный', 2: 'кардиолог', 3: 'другой'}
        for section in self.admission_sections:
            trace.step(f"      [{names[source_rank(section)]:9}] {trace.short(section.path_text(), 80)}")
        trace.step(f"   в госпитализации (после дня поступления до выписки {self.discharge}): "
                   f"{len(self.in_hospital_sections)} разделов")
        trace.step(f"   позже дня поступления всего: {len(self.later_sections)} разделов"
                   " (включая документы после выписки — например, повторные визиты)")

    # ------------------------------------------------------------------ значения
    def put(self, feature, value, method, section, quote):
        """Первое значение побеждает. Если следующий источник говорит другое — запоминаем противоречие."""
        if feature in self.values:
            existing = self.values[feature]
            if existing.value != value and existing.conflict is None:
                existing.conflict = f'{value} ({method}: «{quote[:60]}»)'
                trace.detail(f"⚡ КОНФЛИКТ {feature}: уже {existing.value}, этот источник говорит {value} "
                             f"[{method}] «{trace.short(quote, 70)}» — записано в conflict")
            elif existing.value != value:
                trace.detail(f"   {feature}: ещё одно расходящееся {value} [{method}] — конфликт уже записан, пропуск")
            else:
                trace.detail(f"   {feature} = {value} [{method}] — то же значение уже есть, подтверждение")
            return

        if section is None:
            where = '—'
        else:
            where = section.where()
        self.values[feature] = Value(value=value, method=method, where=where, quote=quote[:140])
        trace.detail(f"✔ ЗАПИСАНО {feature} = {value} [{method}] из «{trace.short(where, 40)}»: «{trace.short(quote, 80)}»")

    def put_derived(self, feature, value, reason):
        """Значение, вычисленное из других колонок или по договорённости, без своей цитаты."""
        self.put(feature, value, 'derived', None, reason)

    def has(self, feature):
        return feature in self.values

    def value_of(self, feature):
        if feature in self.values:
            return self.values[feature].value
        return None

    def forget(self, feature):
        """Убрать значение, чтобы записать другое (например, «нет» заменить найденным «да»)."""
        if feature in self.values:
            trace.detail(f"✖ стёрто {feature} = {self.values[feature].value} — будет записано другое")
            del self.values[feature]

    # ------------------------------------------------------------------ время
    def is_current(self, text):
        return is_current_episode(text, self.admission_date)

    def is_before_admission(self, text):
        return has_date_before_admission(text, self.admission_date)

    # ------------------------------------------------------------------ блоки и упоминания
    def blocks(self, *labels):
        """[(раздел, блок)] блоков с нужными метками в документах дня поступления."""
        result = []
        for section in self.admission_sections:
            for block in find_blocks(section.text):
                if block.label in labels:
                    result.append((section, block))
        if trace.detailed():
            trace.detail(f"блоки {'/'.join(labels)} в документах дня поступления: {len(result)}")
            for section, block in result:
                text = section.text[block.start:block.end]
                trace.detail(f"   · «{trace.short(section.path_text(), 35)}»: «{trace.short(text, 75)}»")
        return result

    def find_mentions(self, term):
        """Упоминания термина в анамнезе. Три уровня, следующий — только если предыдущий ничего не дал:
          1. блоки «Анамнез» / «Перенесённые заболевания» документов дня поступления;
          2. любые предложения этих документов (кроме диагнозов, заключений, протоколов, наследственности),
             но только отрицания или явное прошлое («перенёс», «ранее», «в 2023 г.»);
          3. более поздние документы — отрицания из осмотров той же госпитализации и утверждения
             с датой события раньше поступления (время записи ≠ время события).
        Везде пропускаем предложения про родственников и про текущий эпизод."""
        mentions = self._mentions_in_anamnesis_blocks(term)
        if mentions:
            self._trace_mentions(1, 'блоки «Анамнез» / «Перенесённые заболевания» дня поступления', mentions)
            return mentions
        mentions = self._mentions_in_admission_day(term)
        if mentions:
            self._trace_mentions(2, 'другие предложения дня поступления: только отрицания и явное прошлое', mentions)
            return mentions
        mentions = self._mentions_in_later_documents(term)
        self._trace_mentions(3, 'более поздние документы госпитализации', mentions)
        return mentions

    def _trace_mentions(self, level, where, mentions):
        if not trace.detailed():
            return
        if not mentions:
            trace.detail("упоминаний термина нет ни на одном из трёх уровней поиска")
            return
        trace.detail(f"упоминания — уровень {level} ({where}): {len(mentions)}")
        for mention in mentions:
            trace.detail(f"   · «{trace.short(mention.section.path_text(), 30)}» {mention.section.date or 'эпикриз'}: "
                         f"«{trace.short(mention.sentence, 80)}»  [термин: {mention.match.group(0)}]")

    def _relevant_match(self, term, sentence):
        match = term.search(sentence)
        if match is None:
            return None
        if FAMILY_MEMBER.search(sentence):
            return None
        if self.is_current(sentence):
            return None
        return match

    def _mentions_in_anamnesis_blocks(self, term):
        result = []
        for section, block in self.blocks('ANAM', 'PAST'):
            for sentence, _position in split_sentences(section.text, block.start, block.end):
                match = self._relevant_match(term, sentence)
                if match:
                    result.append(Mention(section, sentence, match))
        return result

    def _mentions_in_admission_day(self, term):
        result = []
        for section in self.admission_sections:
            if is_not_anamnesis_section(section):
                continue
            for sentence in self._sentences_outside_heredity(section):
                match = self._relevant_match(term, sentence)
                if match is None or LEVEL_2_EXCLUDE.search(sentence):
                    continue
                explicit = (is_negated(sentence, match)
                            or PAST_MARK.search(sentence)
                            or self.is_before_admission(sentence))
                if explicit:
                    result.append(Mention(section, sentence, match))
        return result

    def _mentions_in_later_documents(self, term):
        result = []
        for section in self.later_sections:
            if is_not_anamnesis_section(section):
                continue
            in_hospital = section in self.in_hospital_sections
            for sentence in self._sentences_outside_heredity(section):
                match = self._relevant_match(term, sentence)
                if match is None or LEVEL_3_EXCLUDE.search(sentence):
                    continue
                if is_negated(sentence, match):
                    # «ОНМК отрицает» в осмотре невролога на 4-й день госпитализации — это анамнез
                    if in_hospital:
                        result.append(Mention(section, sentence, match))
                elif self.is_before_admission(sentence):
                    result.append(Mention(section, sentence, match))
        return result

    def _sentences_outside_heredity(self, section):
        heredity_spans = []
        for block in find_blocks(section.text):
            if block.label == 'HERED':
                heredity_spans.append((block.start, block.end))

        result = []
        for sentence, position in split_sentences(section.text):
            inside_heredity = False
            for start, end in heredity_spans:
                if start <= position < end:
                    inside_heredity = True
                    break
            if not inside_heredity:
                result.append(sentence)
        return result
