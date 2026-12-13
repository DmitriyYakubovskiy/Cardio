# Работа с Cardio

- Общайся с пользователем по-русски. Перед правками проверь состояние Git и сохраняй существующие изменения. Коммиты и push выполняй только по просьбе пользователя.
- Медицинские документы, производные выгрузки, разметку и секреты используй только локально. Не добавляй в Git данные из `data/`, `ref_data/Доки1/`, `ref_data/Доки2/`, `samples/cda/`, `samples/labs/` и `samples/gold/`, а также `.env` и `appsettings.Development.json`. Для документации и примеров используй вымышленные фрагменты.

## Где работать

- `web/` — ASP.NET Core, PostgreSQL, очередь обработки и выборки. Веб-приложение вызывает Python-сервис по gRPC; контракт — `web/SmartExport/Protos/extraction.proto`. При его изменении проверь перенос полей в `web/SmartExport/Mappings/ExtractionGrpcMappings.cs` и `tools/grpc_server.py`.
- `tools/extraction/` — правила анамнеза и лабораторных показателей для веб-приложения и CLI. Порядок правил анамнеза задан в `tools/extraction/anamnesis/pipeline.py`, соглашения описаны в `docs/adr/ADR-006-feature-rules.md`.
- `data_handler/` — отдельный обработчик с результатами по блокам CDA. Перед любой задачей по нему прочитай [data_handler/AGENTS.md](data_handler/AGENTS.md), в том числе если задача начата из корня.
- `smart_export_dataset_creator/` — самостоятельный репозиторий сервиса разметки. Открывай его для задач, которые затрагивают этот сервис.

## Проверки

- Правки правил веб-обработчика анамнеза проверяй через `python tools/evaluate_anamnesis.py samples/gold/anamnesis_gold_v0.csv samples/cda/corpus` и повтори команду с `anamnesis_holdout_v0.csv`. Для проверки JSON запусти `python tools/process_cda.py samples/cda/narrative/epicrisis_1.xml`.
- Для веб-части используй `dotnet build web/SmartExport.slnx`. Конфигурация стенда описана в [web/README.md](web/README.md).
- Проверки `data_handler` описаны в его инструкциях. Если нужного локального корпуса или разметки нет, укажи, какие проверки удалось выполнить.
