"""Порядок обработки карты: правила признаков по очереди (docs/adr/ADR-006-feature-rules.md).

Каждое правило — features/<признак>.py с функцией find(card): записывает значение в карту через card.put
(общий механизм «первое значение побеждает, расходящееся — конфликт») и возвращает его (Value или None).

Порядок вызовов здесь важен дважды:
  - вычисляемые признаки идут после своих источников и получают их значения аргументами;
  - в этом порядке колонки попадают в выдачу process_cda.py.

run(...) только вызывает правило; если включены пояснения (common/trace.py), ещё и печатает,
какое правило запущено и что оно записало в карту.
"""
from extraction.common import trace
from extraction.common.card import Card
from extraction.common.procedures import mark_not_mentioned
from extraction.anamnesis.features import (alcohol, angiography_before, angioplasty_before, atherosclerosis,
                                           atrial_fibrillation, atrial_flutter, bmi, bypass_before, carotid_arteries,
                                           conduction, copd, coronary_atherosclerosis, coronary_disease,
                                           covid_history, covid_in_hospital, diabetes, disability, dyslipidemia, gout,
                                           heart_failure, heredity, hips, hypertension, infarction_history,
                                           joint_disease, kidney_disease, leg_arteries, oncology, osteoarthritis,
                                           osteoporosis, pacemaker_history, pacemaker_in_hospital,
                                           rheumatoid_arthritis, rhythm_disorder, smoking, stroke, thyroid, ulcer,
                                           ventricular_extrasystole, waist)


def extract_card(path):
    """CDA-файл -> Card с заполненными значениями (card.values)."""
    card = Card(path)
    trace.step("")
    trace.step("ШАГ 3. Правила признаков по очереди (anamnesis/pipeline.py)")
    process(card)
    return card


def process(card):
    group("объективный статус")
    run(bmi, card)
    run(waist, card)
    run(hips, card)

    group("наследственность, привычки, инвалидность")
    run(heredity, card)
    run(smoking, card)
    run(alcohol, card)
    run(disability, card)

    group("болезни до поступления")
    run(covid_history, card)
    run(copd, card)
    run(hypertension, card)
    run(coronary_disease, card)
    run(infarction_history, card)
    run(stroke, card)
    run(pacemaker_history, card)
    run(thyroid, card)
    run(ulcer, card)
    run(oncology, card)

    group("диагнозы этой госпитализации")
    run(heart_failure, card)
    af = run(atrial_fibrillation, card)
    flutter = run(atrial_flutter, card)
    extrasystole = run(ventricular_extrasystole, card)
    run(rhythm_disorder, card, af, flutter, extrasystole)
    run(diabetes, card)
    run(kidney_disease, card)
    run(dyslipidemia, card)
    run(joint_disease, card)
    run(rheumatoid_arthritis, card)
    run(osteoporosis, card)
    run(osteoarthritis, card)
    run(gout, card)

    group("протоколы обследований этой госпитализации")
    run(covid_in_hospital, card)
    run(conduction, card)
    run(pacemaker_in_hospital, card)
    atherosclerosis_value = run(atherosclerosis, card)
    coronary = run(coronary_atherosclerosis, card)
    carotid = run(carotid_arteries, card)
    legs = run(leg_arteries, card)
    run_step('вывод: атеросклероз любой локализации', [atherosclerosis.FEATURE],
             atherosclerosis.from_locations, card, atherosclerosis_value, [
                 (coronary_atherosclerosis.FEATURE, coronary),
                 (carotid_arteries.FEATURE, carotid),
                 (leg_arteries.FEATURE, legs),
             ])

    # вмешательства до поступления: сначала свидетельства, потом вывод для КАГ, и только потом «не упоминается»
    group("вмешательства до поступления")
    bypass = run(bypass_before, card)
    angioplasty = run(angioplasty_before, card)
    angiography = run(angiography_before, card)
    run_step('вывод: ТБКА/АКШ без КАГ невозможны', [angiography_before.FEATURE],
             angiography_before.from_other_procedures, card, angiography, angioplasty, bypass)
    for rule in (bypass_before, angioplasty_before, angiography_before):
        run_step('в анамнезе не упоминается -> 0', [rule.FEATURE], mark_not_mentioned, card, rule.FEATURE)


# ============================================================================ запуск правила с пояснениями


def group(title):
    trace.step("")
    trace.step(f"── {title} " + "─" * max(0, 60 - len(title)))


def run(rule, card, *args):
    """Вызвать правило rule.find(card, *args) и вернуть его результат."""
    if not trace.ENABLED:
        return rule.find(card, *args)
    name = rule.__name__.rsplit('.', 1)[-1] + '.py'
    return run_step(name, _features_of(rule), rule.find, card, *args)


def run_step(name, features, function, card, *args):
    """Вызвать шаг обработки; с пояснениями — напечатать, что изменилось в карте."""
    if not trace.ENABLED:
        return function(card, *args)

    before = _snapshot(card)
    trace.start_rule(name, features)
    trace.step(f"▶ {name}  [{', '.join(features)}]")
    result = function(card, *args)
    trace.end_rule()

    changed = False
    for feature, found in card.values.items():
        if before.get(feature) == _state(found):
            continue
        changed = True
        line = f"   = {feature} = {found.value} [{found.method}] «{trace.short(found.quote, 70)}»"
        if found.conflict:
            line += f"   ⚡ конфликт: {trace.short(found.conflict, 50)}"
        trace.step(line)
    if not changed:
        trace.step("   — ничего не записано")
    return result


def _snapshot(card):
    state = {}
    for feature, found in card.values.items():
        state[feature] = _state(found)
    return state


def _state(found):
    return (found.value, found.method, found.quote, found.conflict)


def _features_of(rule):
    """Признаки правила: GROUP_COLUMNS у правил-групп, иначе один FEATURE."""
    return list(getattr(rule, 'GROUP_COLUMNS', [rule.FEATURE]))
