# Модульные тесты «Умной выгрузки»

Идентификаторы сценариев входят в имена тестовых методов. Все карты, идентификаторы пациентов, даты и показатели в сценариях вымышлены. Тесты xUnit вызывают сервисы с заглушками репозиториев, хранилища и запуска обработчика. Тесты `unittest` передают в `read_cda` временные XML-файлы.

## Обработка очереди

[Тесты ProcessingService](../web/SmartExport.UnitTests/ProcessingServiceTests.cs)

| ID и сценарий | Функция | Входные данные | Ожидаемый результат | Программное утверждение | Статус |
| --- | --- | --- | --- | --- | --- |
| `PROC_01` · успешная обработка | `ProcessingService.ProcessNextAsync` | Воркер `test-worker`, задание `42`, файл `11` карты `5`. Обработчик получает полный путь с пробелом и кириллицей и возвращает пациента `TEST-1` и показатель `TEST=42`. | Возвращается `true`. Обработчик вызывается один раз, пока файл в `Processing`. Показатель сохраняется для файла `11` и карты `5`. Задание и файл переходят в `Done`, версия становится текущей. | `Assert.True(...)`. `runner.Verify(..., Times.Once)`. `Assert.Equal(ProcessingStatus.Processing, file.Status)` при вызове обработчика. `Assert.Equal((file.Id, card.Id, "TEST", "42"), (...))` для сохранённого показателя. `Assert.Equal(JobState.Done, job.State)`. `Assert.Equal(ProcessingStatus.Done, file.Status)`. `Assert.True(file.IsCurrent)`. `Assert.Equal("TEST-1", card.PatientRef)`. | PASS |
| `PROC_02` · пустая очередь, граница | `ProcessingService.ProcessNextAsync` | Репозиторий возвращает `null` для `test-worker`. | Возвращается `false`. Сделан только один запрос к очереди. | `Assert.False(...)`. `jobs.Verify(..., Times.Once)` и `VerifyNoOtherCalls()` у всех заглушек. | PASS |
| `PROC_03` · ошибка и повтор | `ProcessingService.ProcessNextAsync` | Задание взято на попытке `2` из `3`. Обработчик выбрасывает `ExtractionException`. Задержка на попытку — `30` секунд. | Возвращается `true`. Задание снова `Ready`, файл снова `Queued`. Блокировка воркера снята, сообщение сохранено у задания. Следующая попытка назначена через `60` секунд. Результаты не записаны. | `Assert.True(processed)`. `Assert.Equal(JobState.Ready, job.State)`. `Assert.Equal(ProcessingStatus.Queued, file.Status)`. `Assert.Equal(error, job.LastError)`. `Assert.Null(job.LockedBy)`. `Assert.InRange(job.AvailableAt, before.AddSeconds(60), after.AddSeconds(60))`. `results.VerifyNoOtherCalls()`. | PASS |
| `PROC_04` · достигнут лимит, граница | `ProcessingService.ProcessNextAsync` | Задание взято на попытке `3` из `3`. Обработчик выбрасывает `IOException`. | Возвращается `true`. Задание переходит в `Dead`, файл — в `Failed`. Сообщение сохранено у обоих, блокировка воркера снята, время следующей попытки не назначено. Результаты не записаны. | `Assert.True(...)`. `Assert.Equal(JobState.Dead, job.State)`. `Assert.Equal(ProcessingStatus.Failed, file.Status)`. `Assert.Equal(error, job.LastError)` и `Assert.Equal(error, file.Error)`. `Assert.Null(job.LockedBy)`. `Assert.Equal(originalAvailableAt, job.AvailableAt)`. `results.VerifyNoOtherCalls()`. | PASS |

## Исследовательские выборки

[Тесты SelectionService](../web/SmartExport.UnitTests/SelectionServiceTests.cs)

| ID и сценарий | Функция | Входные данные | Ожидаемый результат | Программное утверждение | Статус |
| --- | --- | --- | --- | --- | --- |
| `SEL_01` · лабораторная таблица | `SelectionService.BuildAsync` | `lab:oak`. Две пробы с одинаковым временем у разных карт. Измерения перечислены в порядке «Лейкоциты», «Гемоглобин», «Комментарий». Словарь ставит гемоглобин первым. | После служебных полей следуют «Гемоглобин», «Лейкоциты», «Комментарий». У `CARD-1` значения `""`, `"8.1"`, `"Контрольная проба"`, у `CARD-2` — `"140"`, `""`, `""`. | `Assert.True(result.Success)`. `Assert.Equal(...)` для полного порядка `table.Columns` и подсказки гемоглобина. `Assert.Equal(["Пациент", "Карта", "Взятие", "Гемоглобин", "Лейкоциты", "Комментарий"], table.Columns)`. `Assert.Collection(table.Rows, ...)` с `Assert.Equal(...)` для каждой полной строки. | PASS |
| `SEL_02` · анамнез по картам | `SelectionService.BuildAsync` | `anamnesis` за 1–2 марта 2023 года. Карты `CARD-1` и `CARD-2`, версии `11` и `12`. Словарь возвращает `TEST-B`, `TEST-A`, `TEST-C`. Значения поступают в порядке `12/A=0`, `11/B=42`, `11/A=7`. | Порядок признаков совпадает со словарём. Хвост строки `CARD-1` — `"42"`, `"7"`, `""`. Хвост строки `CARD-2` — `""`, `"0"`, `""`. Пустая дата выписки остаётся пустой. | `Assert.True(result.Success)`. `Assert.Equal(...)` для `table.Columns` и подсказки `TEST-C`. `Assert.Equal(["Пациент", "Карта", "Поступление", "Выписка", "TEST-B", "TEST-A", "TEST-C"], table.Columns)`. `Assert.Collection(table.Rows, ...)` с `Assert.Equal(...)` для обеих полных строк. | PASS |
| `SEL_03` · обратный диапазон | `SelectionService.BuildAsync` | `anamnesis`, начало `02.03.2023`, конец `01.03.2023`. | Ошибка `Validation` у поля `From`. Репозитории не вызываются. | `Assert.False(result.Success)`. `Assert.Equal(ErrorKind.Validation, result.Error!.Kind)`. `Assert.Equal(...)` для единственного сообщения `From`. `VerifyNoOtherCalls()` у обоих репозиториев. | PASS |
| `SEL_04` · неизвестный вид | `SelectionService.BuildAsync` | `Kind = "unknown"`. | Ошибка `Validation` у поля `Kind` с сообщением «Неизвестный вид выборки». Репозитории не вызываются. | `Assert.False(result.Success)`. `Assert.Equal(ErrorKind.Validation, result.Error!.Kind)`. `Assert.Equal("Неизвестный вид выборки", Assert.Single(...))`. `VerifyNoOtherCalls()` у обоих репозиториев. | PASS |
| `SEL_05` · один день, граница | `SelectionService.BuildAsync` | `lab:oak`, обе даты `02.03.2023`. Репозиторий возвращает пробу в `23:59:59` и измерения из двух проб той же карты. Вторая проба относится к полуночи следующего дня. | В репозиторий передаётся диапазон с `02.03.2023 00:00` до `03.03.2023 00:00` исключительно. В таблице остаётся одна строка `CARD-1` и `TEST-IN-PERIOD="0"`. | `results.Verify(repo => repo.ListLabSamplesAsync("oak", start, endExclusive, CancellationToken.None), Times.Once)`. `Assert.Equal(["Пациент", "Карта", "Взятие", "TEST-IN-PERIOD"], table.Columns)`. `Assert.Equal(["TEST-1", "CARD-1", "02.03.2023 23:59", "0"], Assert.Single(table.Rows))`. | PASS |

## Чтение CDA

[Тесты read_cda](../tools/tests/test_extraction.py)

| ID и сценарий | Функция | Входные данные | Ожидаемый результат | Программное утверждение | Статус |
| --- | --- | --- | --- | --- | --- |
| `CDA_01` · шапка и вложенная таблица | `read_cda` | XML с пациентом `TEST-1`, поступлением `20230305100000`, выпиской `20230307100000`, разделом `Осмотр` от 6 марта и вложенным разделом `Таблица`. | Пациент `TEST-1`, даты `20230305` и `20230307`. Два раздела. Путь вложенного раздела `["Осмотр", "Таблица"]`, дата `20230306`, таблица `[[["Код", "Значение"], ["TEST", "42"]]]`. | `self.assertEqual((cda.patient, cda.admission, cda.discharge), ('TEST-1', '20230305', '20230307'))`. `self.assertEqual(child.path, ['Осмотр', 'Таблица'])`. `self.assertEqual(child.tables, [[['Код', 'Значение'], ['TEST', '42']]])`. | PASS |
| `CDA_02` · повреждённый XML | `read_cda` | XML с незакрытым тегом `<component>`. | Вызов выбрасывает `ParseError`. | `with self.assertRaises(ParseError):` вокруг вызова `read_cda(path)`. | PASS |
| `CDA_03` · минимальный XML, граница | `read_cda` | Пустой элемент `<ClinicalDocument xmlns="urn:hl7-org:v3" />`. | Пациент и даты имеют значение `None`, разделов нет. | `self.assertEqual(cda, CdaFile(patient=None, admission=None, discharge=None, sections=[]))`. | PASS |
| `CDA_04` · пустая ячейка и дата без времени, граница | `read_cda` | XML с пациентом `TEST-2`, датой `20240229` без выписки, заголовками с пробелами и строкой таблицы из трёх ячеек. В первой есть `<content>02</content>`, средняя пустая, последняя содержит `0` с пробелами. | Поступление `20240229`, выписка и дата раздела `None`, путь `["Осмотр", "Результаты"]`. Ячейки сохраняются как `["TEST 02", "", "0"]`. | `self.assertEqual((cda.patient, cda.admission, cda.discharge), ('TEST-2', '20240229', None))`. `self.assertEqual(child.path, ['Осмотр', 'Результаты'])`. `self.assertEqual(child.tables, [[['TEST 02', '', '0']]])`. `self.assertIsNone(child.date)`. | PASS |

## Запуск из корня репозитория

```powershell
dotnet test web/SmartExport.UnitTests/SmartExport.UnitTests.csproj --logger 'console;verbosity=normal'
python -B -m unittest discover -s tools/tests -t tools -v
```

В проверочном запуске xUnit прошли 14 из 14 тестов, в том числе 9 сценариев из таблиц. В `unittest` прошли 6 из 6 тестов, в том числе 4 сценария `read_cda`. Для запуска xUnit использован отдельный каталог артефактов и локальное соединение VSTest с `testhost` вне изолированной среды.
