# Умная выгрузка (Cardio)

Извлечение данных из CDA медицинской информационной системы (МИС) кардиоцентра в реляционную исследовательскую базу. Пилот — иследоватльский научный кардиоцентр, работа в закрытом контуре без интернета.

## Структура

| Папка | Что в ней |
|---|---|
| [docs/](docs/) | **Проектная документация** |
| [docs/concept.md](docs/concept.md) | Концепция продукта и протокол научного сравнения методов (бывший `README_Smart_Export.md`) |
| [docs/architecture.md](docs/architecture.md) | Архитектура: контур, поток обработки, профили CDA, схема БД, советы и риски |
| [docs/adr/](docs/adr/) | Архитектурные решения (ADR-001…005) с рассмотренными вариантами |
| [docs/roadmap.md](docs/roadmap.md) | План работ по этапам |
| [reference/](reference/) | **Справочная информация**: что извлекаем и по каким правилам |
| [reference/dictionaries/](reference/dictionaries/) | Словари признаков исследования от кардиоцентра: «Таблица анамнез», «Результаты биохимического анализа крови» |
| [reference/anamnesis_rules.md](reference/anamnesis_rules.md) | Правила извлечения по колонкам «Таблицы анамнез», договорённости на утверждение, статус проверки |
| [reference/lab_rules.md](reference/lab_rules.md) | Правила разбора анализов: виды анализов, коды словаря, пробы, проверка, замечания по данным |
| [data/](data/) | **Исходные данные кардиоцентра** (обезличенные Word-карты). Не публиковать |
| `data/Доки2/` | 130 карт госпитализации: выписной эпикриз и вложенные документы |
| `data/Доки1/` | Те же карты без эпикриза, другой режим обезличивания |
| [samples/](samples/) | **Производные тестовые данные** |
| `samples/cda/corpus/` | 130 синтетических CDA, собранных из `data/Доки2` |
| `samples/cda/narrative/`, `samples/cda/*.xml` | 4 карты для быстрых проверок (без кодов / с кодами) |
| `samples/gold/` | Ручная разметка 30 карт для оценки качества |
| `samples/labs/` | Анализы из корпуса: таблица на каждый вид анализа + все измерения |
| [tools/](tools/) | **Скрипты** |
| `tools/docx2cda.py` | Запуск: Word → CDA (`--narrative` — без кодов, как у МИС) |
| `tools/cda_builder/common/` | Общие функции конвертера: чтение Word, разбиение на документы и разделы, значения, справочники кодов, экранирование XML |
| `tools/cda_builder/fragments/` | Сборка XML по фрагментам: шапка, текст раздела, таблица анализов, измерения осмотра, диагнозы |
| `tools/cda_builder/builder.py` | Сборка разделов и всего документа |
| `tools/extract_anamnesis.py` | Запуск: извлечь все 58 колонок «Таблицы анамнез» (печать или CSV) |
| `tools/evaluate_anamnesis.py` | Запуск: сравнение анамнеза с ручной разметкой |
| `tools/extract_labs.py` | Запуск: анализы → таблица на каждый вид анализа + все измерения |
| `tools/extraction/common/` | Общие функции: чтение CDA (текст и таблицы), блоки и предложения, даты, отрицания и контекст, карта, источники, общие шаблоны правил |
| `tools/extraction/anamnesis/` | Анамнез: правило на каждый признак (`features/`), порядок вызова (`pipeline.py`), список колонок — см. [ADR-006](docs/adr/ADR-006-feature-rules.md) |
| `tools/extraction/labs/` | Анализы: разбор таблицы, виды анализов, коды словаря, вычисляемые NLR/PLR, сборка проб |
| `tools/process_cda.py` | Запуск из веб-приложения: один CDA → JSON с анамнезом и анализами |
| [web/](web/) | **Веб-приложение** ASP.NET (Razor) + PostgreSQL + фейковая МИС в Docker — см. [web/README.md](web/README.md) |
| `smart_export_dataset_creator/` | Сервис ручной разметки анамнезов (отдельный git-репозиторий) |
| `smart_export_2_0/` | Легаси: результаты прогонов OCR-прототипа, кода нет |

## Быстрый старт

Пересобрать тестовый корпус CDA из Word:

```bash
for f in data/Доки2/*.docx; do python tools/docx2cda.py --narrative "$f" "samples/cda/corpus/$(basename "$f" .docx).xml"; done
```

Посмотреть, что извлекается из одной карты (значение, метод, цитата):

```bash
python tools/extract_anamnesis.py samples/cda/narrative/epicrisis_1.xml
```

Извлечь все колонки «Таблицы анамнез» из корпуса в CSV:

```bash
python tools/extract_anamnesis.py --csv samples/cda/all58.csv samples/cda/corpus/*.xml
```

Проверить качество на ручной разметке:

```bash
python tools/evaluate_anamnesis.py samples/gold/anamnesis_holdout_v0.csv samples/cda/corpus
```

Извлечь анализы — таблица на каждый вид анализа (`lab_oak.csv`, `lab_biochemistry.csv`, …) и все измерения (`lab_measurements.csv`):

```bash
python tools/extract_labs.py --out samples/labs samples/cda/corpus/*.xml
```

### Как добавить или поправить правило

1. Анамнез: найти правило признака в `tools/extraction/anamnesis/features/` (список «признак → файл» — в `features/__init__.py`); новый признак — новый файл и вызов в `anamnesis/pipeline.py`.
   Анализы: новый вид анализа — в `tools/extraction/labs/panels.py`, новое название показателя — в `labs/dictionary.py`.
2. Словари терминов лежат вверху файла: по варианту на строку, через `any_of(...)`.
3. Общие вещи — отрицания, «текущий эпизод», поиск упоминаний в анамнезе, чтение CDA — не дублировать, а брать из `tools/extraction/common/`.
4. После правки анамнеза запустить `evaluate_anamnesis.py` на обоих файлах `samples/gold/`; после правки анализов — посмотреть сводку `extract_labs.py` (показатели без кода, разные единицы).

## Данные

`data/`, `samples/cda/` и `samples/labs/` содержат обезличенные медицинские документы и производные от них. В публичные репозитории их не класть.
