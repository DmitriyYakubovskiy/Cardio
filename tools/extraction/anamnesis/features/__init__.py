"""Правила признаков «Таблицы анамнез»: один файл — один признак или тесно связанная группа.

В каждом файле FEATURE и функция find(card): она записывает значение через card.put и возвращает его
(Value или None). Вычисляемые признаки получают значения своих источников аргументами — см. pipeline.py.

Объективный статус
  bmi.py                       ИМТ
  waist.py                     Оталии
  hips.py                      Vбедер
Наследственность, привычки, инвалидность
  heredity.py                  Наслед
  smoking.py                   Курение
  alcohol.py                   Алкоголь
  disability.py                Инвалидность
Болезни до поступления
  covid_history.py             Covid19_анамнез, Covid19_ан_дата, Covid19пневм_анамнез    (группа)
  copd.py                      ХОБЛ_анамнез
  hypertension.py              АГ_анамнез
  coronary_disease.py          ИБС_анамнез
  infarction_history.py        ИМ_анамнез, ИМ_давность, ИМ_колич                          (группа)
  stroke.py                    НМК
  pacemaker_history.py         ИВР_анамнез, ИВР_анамн_дата, ИВРтип_анамн                  (группа)
  thyroid.py                   ЩЖ_анамнез
  ulcer.py                     язва
  oncology.py                  Bl, Bl_давность, Bl_лечение                                (группа)
Диагнозы этой госпитализации
  heart_failure.py             ХСН
  atrial_fibrillation.py       ФП
  atrial_flutter.py            ТП
  ventricular_extrasystole.py  ЖЭ
  rhythm_disorder.py           Наруш_ритма              — вычисляется из ФП, ТП, ЖЭ, иначе свой поиск
  diabetes.py                  СД, СД_тип, СД_терап                                       (группа)
  kidney_disease.py            ХБП, ХБП_стадия                                            (группа)
  dyslipidemia.py              дислипидемия
  joint_disease.py             Забол_суст
  rheumatoid_arthritis.py      Ревм_артрит
  osteoporosis.py              остеопороз
  osteoarthritis.py            остеоартроз
  gout.py                      подагра
Протоколы обследований этой госпитализации
  covid_in_hospital.py         Covid19_стац, Covid19пневм_стац                            (группа)
  conduction.py                Наруш_проводим, Наруш_проводим_вид                         (группа)
  pacemaker_in_hospital.py     ИВР_вГосп, ИВР_вГосп_дата, ИВРтип_вГосп                    (группа)
  atherosclerosis.py           Атеросклероз             — плюс вывод из локализаций ниже
  coronary_atherosclerosis.py  Коронар_арт_аорта
  carotid_arteries.py          Сонн_арт
  leg_arteries.py              Арт_ног
Вмешательства до поступления
  bypass_before.py             АКШ_До, АШК_До_дата
  angioplasty_before.py        ТБКА_до
  angiography_before.py        КАГ_до                   — плюс вывод «ТБКА/АКШ без КАГ невозможны»
"""
