"""Сборка XML по фрагментам. У каждого файла одна задача:

  header.py        шапка ClinicalDocument: пациент, автор, период госпитализации
  narrative.py     текст раздела <text>: абзацы, подзаголовки, таблицы       (оба режима)
  lab_table.py     таблица анализов -> entry/organizer/observation          (режим coded)
  measurements.py  «Рост, см: | 178» из таблиц осмотра -> observation       (режим coded)
  diagnoses.py     коды МКБ «(I20.0) …» в разделе диагноза -> observation   (режим coded)
"""
