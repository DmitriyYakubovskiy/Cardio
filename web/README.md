# Умная выгрузка — веб-приложение

ASP.NET Core 10 (MVC + Razor), PostgreSQL, фоновый обработчик очереди и фейковая МИС. Всё работает без интернета:
bootstrap и jQuery лежат локально в `wwwroot/lib`.

## Что умеет

| Кто | Что |
|---|---|
| МИС (здесь — фейковая) | `POST /api/ingest/cda`: тело — CDA (XML), заголовки `X-Service-Token`, `X-Mis-Card-Id`, `X-File-Name`. Ответ 202: файл принят в очередь |
| Исследователь | Выборки анамнеза и анализов по датам, выгрузка в XLSX/CSV, ручная загрузка CDA и список своих файлов в разделе «Документы» |
| Администратор | Возможности исследователя, вкладка «Все документы» с фильтрами и пагинацией, просмотр результатов документа и отдельных приёмов, словарь признаков, просмотр очереди и повтор отказавших заданий |

Как идёт обработка: приём проверяет XML (без DTD, корень `ClinicalDocument`), сохраняет оригинал в S3 по SHA-256 и ставит
задание в таблицу `ingest_jobs`. Брокера нет, очередь — сама PostgreSQL (`FOR UPDATE SKIP LOCKED`). Воркер
(`Workers/ProcessingWorker`) читает оригинал из S3, отправляет содержимое CDA по gRPC в Python-сервис `extractor` и получает
результат разбора в Protobuf. Контракт находится в `SmartExport/Protos/extraction.proto`.
Результат сохраняется в БД, после чего новая версия карты становится текущей. Если
разбор не удался, задание повторяется с паузой; после `MaxAttempts` неудачных попыток оно получает статус «Отказ».

Повторная отправка того же файла по той же карте ничего не создаёт: приложение отвечает `alreadyReceived: true`.
Изменённый файл становится новой версией той же карты.

В «Документы → Мои загрузки» пользователь может удалить свою ручную загрузку вместе с заданием
и результатами. Во время обработки удаление недоступно. Записи МИС и чужие загрузки сохраняются.
Оригинал в S3 удаляется после последней ссылки на него. Если хранилище недоступно при очистке,
пользователь увидит предупреждение. Удалённый документ можно загрузить заново.

Приёмы из CDA хранятся в `cda_encounters`. У каждого есть заголовок, дата и позиция секции в файле.
Вложенные результаты ссылаются на приём, самостоятельные анализы и общий анамнез из эпикриза — на версию CDA.
Если в эпикризе нет общего анамнеза, при обработке строка общего анамнеза не создаётся.

Выборки читают анамнез из `anamnesis` (одна строка на приём или версию CDA), а известные анализы — из `lab_oak`,
`lab_biochemistry`, `lab_coagulation` и других. Известные показатели лежат в отдельных колонках, дополнительные
поля известного анализа — в `extra_values`. Прочие показатели остаются отдельными строками в `lab_measurements`,
из которых представление `lab_other` читает эту категорию. `anamnesis_values` и `lab_measurements` хранят цитаты,
единицы измерения и другие подробности для просмотра результата. При повторном разборе результаты обновляются
в одной транзакции.

## Запуск в Docker

```bash
cd web
cp .env.example .env    # задать пароли, токен и интенсивность МИС
docker compose up -d --build app           # веб, PostgreSQL, S3 и Python gRPC
# docker compose up -d --build fakemis     # при необходимости автоматической подачи тестовых CDA
```

Приложение откроется на `http://localhost:${APP_PORT}`. Учётные записи администратора и исследователя создаются
при первом запуске из `.env` (`ADMIN_*`, `RESEARCHER_*`). Регистрации в приложении нет.
Веб обращается к `http://extractor:50051` внутри Docker. Для отладки на хосте порт gRPC опубликован
только на `127.0.0.1` (`EXTRACTOR_PORT`, по умолчанию 50051).
Оригиналы CDA лежат в закрытом бакете сервиса `s3` на базе [selfhost_s3 (MIT)](https://github.com/Notifuse/selfhost_s3).
В `cda_files.storage_path` хранится URI вида `s3://cda/ab/<sha256>.xml`. Ключи доступа задаются в `.env`
через `CDA_S3_ACCESS_KEY` и `CDA_S3_SECRET_KEY`.

**Интенсивность фейковой МИС** задаётся в `.env`:

| Переменная | Смысл |
|---|---|
| `FAKE_MIS_DOCUMENTS_PER_MINUTE` | Сколько CDA в минуту отправлять (0 — МИС выключена) |
| `FAKE_MIS_UPDATE_SHARE` | Доля отправок, которые обновляют уже отправленную карту (новая версия) |
| `FAKE_MIS_DUPLICATE_SHARE` | Доля повторов того же файла (проверка идемпотентности) |
| `FAKE_MIS_MAX_DOCUMENTS` | Сколько всего отправить (0 — без ограничения) |

Изменить интенсивность на ходу: поправить `.env`, затем выполнить `docker compose up -d fakemis`. Источник карт —
`samples/cda/corpus`: папка монтируется только на чтение и в образ не попадает.

Начать с чистого листа (удалит БД и сохранённые CDA стенда): `docker compose down -v`.

## Запуск веба из Visual Studio или терминала

Для разработки нужен .NET SDK 10. PostgreSQL, S3 и Python-сервис запускаются через Compose.

```bash
cd web
cp SmartExport/appsettings.example.json SmartExport/appsettings.Development.json   # заполнить
docker compose up -d --build db extractor s3
dotnet run --project SmartExport
dotnet run --project SmartExport.FakeMis    # во втором терминале; токен — в его appsettings.Development.json
```

В Visual Studio запускайте проект `SmartExport`. Адрес Python-сервиса на хосте задаётся в `Processing:Address`
(по умолчанию `http://127.0.0.1:50051`). При другом `EXTRACTOR_PORT` укажите этот же порт в адресе.
В `Storage:S3` укажите адрес S3 на хосте (по умолчанию `http://127.0.0.1:19000`), бакет и ключи из `.env`.

### Перенос старых оригиналов CDA

Для старого стенда остановите веб, который принимает файлы в эту БД. Из каталога `web`:

```powershell
docker compose stop app
docker compose up -d --wait db s3
docker compose build app
docker compose run --rm --no-deps --volume smartexport_cda:/legacy-cda:ro -e Storage__LegacyCdaFolder=/legacy-cda app --migrate-cda-to-s3
docker compose up -d app
```

Для файлов на хосте укажите старую папку через `Storage__LegacyCdaFolder` и запустите
`dotnet run --project SmartExport -- --migrate-cda-to-s3`. Перенос проверяет SHA-256 каждого оригинала
после чтения из S3 и меняет ссылки в БД после проверки всего набора. Старую папку можно использовать для восстановления.

Миграции:

```bash
dotnet tool restore
dotnet tool run dotnet-ef migrations add <Имя> --project SmartExport.DataAccess --startup-project SmartExport
```

`Database:MigrateOnStartup=true` включайте только для локальной БД и стенда compose. На сервере кардиоцентра
миграции применяет администратор: `dotnet ef migrations script --idempotent`.

Миграция `RemoveCustomCdaProfiles` удаляет сохранённые профили CDA, их поля и результаты извлечения по этим профилям.
Для восстановления этих данных после миграции понадобится резервная копия БД.

Миграция `AddResultTables` заполняет новые таблицы из сохранённых результатов. Перед её применением остановите
старую версию веб-приложения с обработчиком и запустите обновлённую версию после миграции.

## Структура

| Проект | Что в нём |
|---|---|
| `SmartExport.DataAccess` | Сущности, конфигурации EF, `AppDbContext`, репозитории, миграции |
| `SmartExport` | Сервисы приёма, обработки и выборок, контроллеры, Razor-представления, обработчик очереди и API приёма |
| `SmartExport.Extractor` | Dockerfile Python-сервиса разбора CDA (`tools/grpc_server.py`) |
| `SmartExport.FakeMis` | Фейковая МИС: отправляет CDA из папки с заданной интенсивностью |
| `SmartExport.IntegrationTests` | Сценарии IT-01–IT-15 с HTTP, Identity и PostgreSQL |
| `SmartExport.UnitTests` | Модульные тесты валидатора CDA, сервиса выборок, экспорта CSV и обработки заданий |

## Интеграционные тесты

Из корня репозитория при запущенном Docker:

```powershell
dotnet test web/SmartExport.IntegrationTests/SmartExport.IntegrationTests.csproj
```

Тесты запускают ASP.NET Core TestServer, применяют миграции к временному PostgreSQL 17 и используют
синтетические записи. IT-01–IT-05 покрывают выборки и CSV, IT-06–IT-11 покрывают вход и роли,
IT-12–IT-15 покрывают загрузку CDA и запись в очередь. Для IT-09 проверяется действующий маршрут
`/account/access-denied`. Воркер выключен, чтобы проверять постановку задания независимо от разбора CDA.

## Модульные тесты

Из корня репозитория. Docker и локальный корпус для этих команд не требуются.

```powershell
dotnet test web/SmartExport.UnitTests/SmartExport.UnitTests.csproj
python -B -m unittest discover -s tools/tests -t tools -v
```

В Python проверяются функции чтения CDA, преобразования готовых результатов и выдачи JSON. Проверки
`ProcessingService` используют заглушки очереди и запуска Python для проверки передачи пути к файлу и завершения задания.

## Конфигурация и секреты

При запуске в Development Swagger доступен по адресу `/swagger`. Для вызовов, требующих роль пользователя, сначала войдите в приложение в том же браузере. API приёма CDA от МИС использует `X-Service-Token` и XML в теле запроса.

В локальной разработке секреты можно задать через **Manage User Secrets** проекта `SmartExport`. Приложение и design-time фабрика EF используют одно хранилище. Значения из него переопределяют `appsettings.Development.json`, а переменные окружения имеют более высокий приоритет.

В git попадают только `appsettings.json`, `appsettings.example.json` и `.env.example`. Файлы
`appsettings.Development.json` и `.env` содержат реальные пароли и токен; они перечислены в `.gitignore` и
`.dockerignore`.
