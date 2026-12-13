# ADR-002: Модель хранения — карта → документы → таблицы по группам признаков

**Status:** Proposed (ред. 3 от 2026-11-09: выбран вариант с таблицами по группам; профили неизменяемы, см. ADR-003)
**Date:** 2026-11-09
**Deciders:** команда «Умной выгрузки», исследователи (заказчики выгрузок)

## Context

Что видно по 132 картам (`data/Доки2`):
- **Карта** — это один CDA. Внутри неё **вложенные документы**: ОАК от 23.01, биохимия от 23.01 и 24.01, КАГ, осмотры, эпикриз. Видов документов около 50.
- Один показатель встречается многократно и за разные даты.
- Целевые признаки заданы **словарём исследования** (`Таблица анамнез.docx`, `Результаты биохимического анализа крови.docx`), их около 150. Словарь меняется редко, и его изменения проходят через команду.
- Часть признаков извлекается из текста (`АГ_анамнез`), и для них нужна цитата-подтверждение.

Решения от 09.11.2026:
1. Пациентов отдельно не хранить, только карты (CDA).
2. Структура обычная реляционная: карта → таблицы анализов с колонками-показателями.
3. **Профили неизменяемы** (ADR-003). Значит, новый признак появляется так: миграция добавляет колонку, затем публикуется новый профиль, который её заполняет. Старые профили колонку не знают и оставляют `NULL`.

Из пункта 3 следует, что главный довод за хранение «строками» (добавлять признаки из админки без DDL) пропадает. Колонки всё равно добавляются осознанно, миграцией.

## Decision

**Таблица на каждую группу признаков исследования**, а не на каждый вид документа CDA: `lab_oak`, `lab_biochem`, `lab_coag`, `anamnesis`… Группы задаёт словарь исследования. Колонки — это признаки. Одна строка — один вложенный документ (один анализ с его датой). Для анамнеза одна строка — это фрагмент с анамнезом.

```
card ──< card_version
  └──< document (вложенный документ: ОАК от 23.01 …)
         ├── lab_oak      (1 строка на документ ОАК, колонки = показатели)
         ├── lab_biochem  (1 строка на документ биохимии)
         └── anamnesis    (1 строка на фрагмент анамнеза)
value_source — происхождение значения (откуда, каким профилем, цитата)
feature      — каталог колонок (рус. название, единица, синонимы) для поиска в админке
```

```sql
create table card (
  id bigserial primary key,
  source text not null check (source in ('mis','upload')),
  mis_card_id text, patient_ref text, sex char(1),
  date_from date, date_to date, uploaded_by text,
  unique (source, mis_card_id)
);
create table card_version (
  id bigserial primary key, card_id bigint references card,
  sha256 char(64) not null, storage_path text not null,
  received_at timestamptz default now(), is_current boolean default true,
  status text default 'queued', error text,
  unique (card_id, sha256)
);
-- Вложенный документ живёт, пока его отпечаток встречается в версиях карты (ADR-004)
create table document (
  id bigserial primary key,
  card_id bigint references card,
  first_version_id bigint references card_version,
  last_version_id  bigint references card_version,  -- = текущая версия, если документ актуален
  profile_id int references profile,                -- каким (неизменяемым) профилем разобран
  title text, doc_date timestamptz, path text,
  fingerprint char(64) not null, text text
);

-- Таблицы групп: колонки = признаки словаря. Имена латиницей, русские — в каталоге feature.
create table lab_oak (
  document_id bigint primary key references document on delete cascade,
  observed_at timestamptz,
  wbc numeric,          -- Лейкоциты, 10^9/л
  rbc numeric,          -- Эритроциты, 10^12/л
  hgb numeric,          -- Гемоглобин, г/л
  hct numeric,          -- Гематокрит, %
  plt numeric,          -- Тромбоциты, 10^9/л
  rdw_cv numeric        -- КоэфВар_эритроц, %
  -- … остальные из словаря
);
create table lab_biochem (
  document_id bigint primary key references document on delete cascade,
  observed_at timestamptz,
  creatinine numeric, urea numeric, chol_total numeric, ldl numeric, hdl numeric, tg numeric,
  gfr_mdrd numeric, gfr_ckd_epi numeric, potassium numeric, sodium numeric, hs_ctni numeric
  -- …
);
create table anamnesis (
  document_id bigint primary key references document on delete cascade,
  ag smallint,          -- АГ_анамнез 0/1
  ibs smallint,         -- ИБС_анамнез 0/1
  smoking smallint,     -- Курение 1/2/3
  af smallint,          -- ФП 1..4
  bmi numeric           -- ИМТ
  -- …
);

-- Каталог колонок: для автоподсказок в админке, описаний и выгрузки
create table feature (
  id serial primary key,
  table_name text not null, column_name text not null,
  code text not null,               -- 'Лейкоциты', 'АГ_анамнез' (как в словаре исследования)
  name text not null, unit text, value_type text not null,
  enum_values jsonb, synonyms text[] default '{}',
  added_in_migration text,          -- с какой миграции колонка существует
  unique (table_name, column_name)
);

-- Происхождение каждого заполненного значения
create table value_source (
  document_id bigint references document on delete cascade,
  feature_id int references feature,
  profile_id int references profile,
  method text not null,             -- table|kv|regex|nlp|derived|manual
  value_raw text, unit_raw text,    -- как было в CDA: '90,7', '10е9/л'
  confidence real, evidence jsonb,  -- цитаты для NLP
  review_status text default 'unreviewed',
  primary key (document_id, feature_id)
);
```

### Как добавляется новый признак

1. Миграция: `alter table lab_oak add column retic numeric;` плюс строка в `feature`.
2. Старые профили колонку не знают, и у уже обработанных документов в ней остаётся `NULL`.
3. Админ публикует новый профиль (копия старого с добавленным полем, ADR-003). Новые документы заполняют колонку.
4. Старые карты при необходимости переобрабатываются новым профилем из сохранённых оригиналов. Делается это явной командой «переобработать карты за период», а не автоматически.

## Options Considered

### Option A: значения строками (card → document → value)
| Dimension | Assessment |
|-----------|------------|
| Complexity | Medium: для чтения нужен pivot |
| Scalability | Высокая |

**Pros:** признак добавляется без DDL. Происхождение встроено в строку значения.
**Cons:** таблицы неудобно читать «глазами». При неизменяемых профилях и миграциях главное преимущество (добавление без DDL) почти не используется.

### Option B: таблица на группу признаков (выбрано)
| Dimension | Assessment |
|-----------|------------|
| Complexity | Low для чтения, Medium для изменений (миграции) |
| Scalability | Таблиц столько же, сколько групп в словаре исследования (единицы, не десятки) |
| Team familiarity | Высокая |

**Pros:** понятная схема «карта → ОАК с колонками». Типы проверяет БД. Выгрузка — это простой `select`. Хорошо сочетается с неизменяемыми профилями и миграциями.
**Cons:** новый признак требует миграции. Происхождение хранится отдельной таблицей `value_source`. Строки биохимии разреженные: 50 документов по 1–2 теста дают много `NULL`.

### Option C: A + автоматические представления
**Pros:** читается как B, меняется как A.
**Cons:** лишний слой (генератор представлений), который при выбранном процессе изменений не окупается.

## Trade-off Analysis

Выбор между A/C и B упирался в вопрос, кто и как добавляет признаки. Ответ: признаки задаёт словарь исследования, колонки добавляются миграцией, профили неизменяемы. В этом процессе B проще и понятнее всех, а его слабые места закрываются:
- происхождение и цитаты хранит `value_source`;
- поиск полей с подсказками в админке работает по каталогу `feature`;
- таблицы делаются по группам словаря, а не по видам документов CDA, поэтому их число ограничено.

Риск: если признаки станут меняться часто и силами не-разработчиков, станет больно. Тогда можно перейти на C, данные переносятся скриптом.

## Consequences

- Проще: читать данные, выгружать, проверять типы, объяснять схему врачам и исследователям.
- Сложнее: каждый новый признак — это миграция и новый профиль. Нужно следить, чтобы `feature` совпадал со структурой таблиц (проверка в CI или при старте).
- Пересмотреть: если число групп или частота добавления признаков сильно вырастут.

## Action Items
1. [ ] Определить группы и латинские имена колонок по двум Word-словарям; миграции таблиц групп и `feature`
2. [ ] Проверка соответствия `feature` и `information_schema` при старте
3. [ ] `value_source` и запись происхождения для каждого заполненного значения
4. [ ] Нормализатор чисел и единиц (`90,7`, `10е9/л`)
5. [ ] Команда «переобработать карты за период профилем X»
6. [ ] Сервис выгрузки: выбор колонок, период, правило агрегации по карте (первое, последнее, max), CSV/XLSX
