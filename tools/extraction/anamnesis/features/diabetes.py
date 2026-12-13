"""Сахарный диабет — группа из трёх колонок:
  СД: 1 — нет, 2 — да, 3 — впервые выявленный;
  СД_тип: 1, 2 — тип; 3 — НТГ; 4 — нарушенная гликемия натощак; 5 — нет;
  СД_терап: 1 — нет, 2 — диета, 3 — таблетки, 4 — инсулин, 5 — инсулин + таблетки.
Тип и терапия ищутся только после того, как решено, есть ли диабет.
"""
from extraction.common.context import FAMILY_MEMBER, UNCERTAIN, is_negated
from extraction.common.matching import any_of
from extraction.common.sources import diagnosis_sentences, has_diagnosis, hospital_sections, icd_codes
from extraction.common.text import sentences_of

FEATURE = 'СД'
GROUP_COLUMNS = ['СД', 'СД_тип', 'СД_терап']    # все колонки, которые заполняет правило

DIABETES = any_of(r'сахарн\w+\s+диабет', r'\bСД\b')
DIABETES_ICD = any_of(r'E1[0-4](\.\d+)?', ignore_case=False)
FIRST_DETECTED = any_of(r'впервые\s+(выявлен|установлен|диагностир)')
TYPE_1 = any_of(r'\b(1|I)\s*тип', r'тип\w*\s*(1|I)\b', r'инсулинозависим')
TYPE_2 = any_of(r'\b(2|II)\s*тип', r'тип\w*\s*(2|II)\b', r'инсулиннезависим')
IMPAIRED_GLUCOSE_TOLERANCE = any_of(r'НТГ', r'нарушенн\w+\s+толерантност')
IMPAIRED_FASTING_GLUCOSE = any_of(r'нарушенн\w+\s+гликеми\w+\s+натощак', r'\bНГН\b')

DRUG_NOT_GIVEN = any_of(r'противопоказан', r'отмен')
INSULIN = any_of(
    r'инсулин\w*(?!\s*резист)', r'туджео', r'тужео', r'лантус', r'новорапид', r'хумалог', r'протафан',
    r'левемир', r'тресиба', r'хумулин', r'инсулинопотребн',
)
GLUCOSE_LOWERING_PILLS = any_of(
    r'метформин', r'глюкофаж', r'сиофор', r'гликлазид', r'диабетон', r'глибенкл', r'глимепирид', r'амарил',
    r'ситаглиптин', r'вилдаглиптин', r'галвус', r'янувия', r'форсига', r'дапаглифлоз', r'джардинс',
    r'эмпаглифлоз', r'сахароснижающ',
)
DIET = any_of(r'диетотерап', r'соблюдает диету', r'на диете')


def find(card):
    """СД: 1 — нет, 2 — да, 3 — впервые выявленный.
    СД_тип: 1, 2 — тип; 3 — НТГ; 4 — нарушенная гликемия натощак; 5 — нет.
    СД_терап: 1 — нет, 2 — диета, 3 — таблетки, 4 — инсулин, 5 — инсулин + таблетки."""
    diabetes_presence(card)
    has_diabetes = card.value_of('СД')
    if has_diabetes in (2, 3):
        diabetes_type(card)
        diabetes_therapy(card)
    elif has_diabetes == 1:
        prediabetes_type(card)
        card.put_derived('СД_терап', 1, 'СД нет')
    return card.values.get(FEATURE)


def diabetes_presence(card):
    for section, sentence in diagnosis_sentences(card):
        match = DIABETES.search(sentence)
        if match is None:
            continue
        if is_negated(sentence, match) or UNCERTAIN.search(sentence) or FAMILY_MEMBER.search(sentence):
            continue
        if FIRST_DETECTED.search(sentence):
            card.put('СД', 3, 'dx', section, sentence)
        else:
            card.put('СД', 2, 'dx', section, sentence)
        break

    for code in icd_codes(card):
        if DIABETES_ICD.fullmatch(code.code):
            card.put('СД', 2, f'icd {code.code}', code.section, code.context)
            break

    for mention in card.find_mentions(DIABETES):
        if FAMILY_MEMBER.search(mention.sentence):
            continue
        if is_negated(mention.sentence, mention.match):
            card.put('СД', 1, 'rule', mention.section, mention.sentence)
        else:
            card.put('СД', 2, 'rule', mention.section, mention.sentence)

    if not card.has('СД') and has_diagnosis(card):
        card.put('СД', 1, 'absent', None, 'СД нет в диагнозе')


def diabetes_type(card):
    texts = diagnosis_sentences(card)
    for section in hospital_sections(card):
        for sentence in sentences_of(section.text):
            if DIABETES.search(sentence):
                texts.append((section, sentence))

    for section, sentence in texts:
        if not DIABETES.search(sentence) or FAMILY_MEMBER.search(sentence):
            continue
        if TYPE_1.search(sentence):
            card.put('СД_тип', 1, 'dx', section, sentence)
            return
        if TYPE_2.search(sentence):
            card.put('СД_тип', 2, 'dx', section, sentence)
            return

    for code in icd_codes(card):
        if code.code.startswith('E10'):
            card.put('СД_тип', 1, f'icd {code.code}', code.section, code.context)
            return
        if code.code.startswith('E11'):
            card.put('СД_тип', 2, f'icd {code.code}', code.section, code.context)
            return


def diabetes_therapy(card):
    """По всем документам госпитализации (анамнез и назначения). «Метформин противопоказан» — не считается."""
    insulin = None
    pills = None
    diet = None
    for section in hospital_sections(card):
        for sentence in sentences_of(section.text):
            if DRUG_NOT_GIVEN.search(sentence):
                continue
            if insulin is None and INSULIN.search(sentence):
                insulin = (section, sentence)
            if pills is None and GLUCOSE_LOWERING_PILLS.search(sentence):
                pills = (section, sentence)
            if diet is None and DIET.search(sentence) and DIABETES.search(sentence):
                diet = (section, sentence)

    if insulin and pills:
        card.put('СД_терап', 5, 'rule', insulin[0], insulin[1])
    elif insulin:
        card.put('СД_терап', 4, 'rule', insulin[0], insulin[1])
    elif pills:
        card.put('СД_терап', 3, 'rule', pills[0], pills[1])
    elif diet:
        card.put('СД_терап', 2, 'rule', diet[0], diet[1])


def prediabetes_type(card):
    """Диабета нет: проверяем нарушенную толерантность и гликемию натощак."""
    for section, sentence in diagnosis_sentences(card):
        if IMPAIRED_GLUCOSE_TOLERANCE.search(sentence):
            card.put('СД_тип', 3, 'dx', section, sentence)
            break
        if IMPAIRED_FASTING_GLUCOSE.search(sentence):
            card.put('СД_тип', 4, 'dx', section, sentence)
            break
    if not card.has('СД_тип'):
        card.put_derived('СД_тип', 5, 'СД нет')
