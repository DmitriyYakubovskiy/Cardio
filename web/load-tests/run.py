"""Локальные нагрузочные испытания Cardio на отдельном PostgreSQL."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
from datetime import datetime, timedelta, timezone
from http.cookiejar import CookieJar
import json
import math
import os
from pathlib import Path
import platform
import re
import secrets
import socket
import statistics
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from uuid import uuid4
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / 'web' / 'SmartExport'
EXTRACTOR_IMAGE = 'smartexport-extractor:load-test'
CORPUS = ROOT / 'samples' / 'cda' / 'corpus'
RESULT_ROOT = ROOT / 'TestResults' / 'cardio-load'
HOUR = 60 * 60
DAY = 24 * HOUR
STEADY_DAILY_DOCUMENTS = 5000
STEADY_INTERVAL = DAY / STEADY_DAILY_DOCUMENTS
EMAIL = 'researcher@cardio-load.invalid'
FILTER = 'Kind=anamnesis&From=2022-01-01&To=2024-12-31'
HL7 = '{urn:hl7-org:v3}'


def prepare_doctor_visit(output):
    """Выбирает типичный по размеру осмотр кардиолога из периода веб-выборки."""
    ElementTree.register_namespace('', HL7[1:-1])
    bounds = urllib.parse.parse_qs(FILTER)
    from_date = bounds['From'][0].replace('-', '')
    to_date = bounds['To'][0].replace('-', '')
    candidates = []
    top_sections = f'{HL7}component/{HL7}structuredBody/{HL7}component/{HL7}section'
    for path in sorted(CORPUS.glob('*.xml')):
        root = ElementTree.parse(path).getroot()
        for index, section in enumerate(root.findall(top_sections), start=1):
            title = section.findtext(HL7 + 'title', '').strip().lower()
            if 'кардиолог' not in title or not any(
                word in title for word in ('осмотр', 'консультац', 'приём', 'прием')
            ):
                continue
            time_element = section.find(HL7 + 'effectiveTime')
            visit_time = time_element.get('value', '') if time_element is not None else ''
            if not from_date <= visit_time[:8] <= to_date:
                continue
            size = len(ElementTree.tostring(section, encoding='utf-8'))
            candidates.append((size, path.name, index, visit_time, section))
    if not candidates:
        raise RuntimeError('В локальном корпусе нет датированных осмотров кардиолога за период веб-выборки')
    candidates.sort(key=lambda row: row[:3])
    _, source, index, visit_time, section = candidates[len(candidates) // 2]

    document = ElementTree.Element(HL7 + 'ClinicalDocument')
    ElementTree.SubElement(document, HL7 + 'title').text = 'Протокол приёма кардиолога'
    ElementTree.SubElement(document, HL7 + 'effectiveTime', value=visit_time)
    target = ElementTree.SubElement(document, HL7 + 'recordTarget')
    role = ElementTree.SubElement(target, HL7 + 'patientRole')
    ElementTree.SubElement(role, HL7 + 'id', extension='LOAD-TEST-PATIENT')
    component_of = ElementTree.SubElement(document, HL7 + 'componentOf')
    encounter = ElementTree.SubElement(component_of, HL7 + 'encompassingEncounter')
    period = ElementTree.SubElement(encounter, HL7 + 'effectiveTime')
    ElementTree.SubElement(period, HL7 + 'low', value=visit_time)
    component = ElementTree.SubElement(document, HL7 + 'component')
    body = ElementTree.SubElement(component, HL7 + 'structuredBody')
    ElementTree.SubElement(body, HL7 + 'component').append(section)

    payload = ElementTree.tostring(document, encoding='utf-8', xml_declaration=True)
    (output / 'doctor-visit.xml').write_bytes(payload)
    return [payload], {'document_count': 1, 'source_file': source, 'source_section': index,
                       'file_bytes': len(payload)}


def prepare_inputs(output, source):
    if source == 'doctor-visit':
        return prepare_doctor_visit(output)
    inputs = [p.read_bytes() for p in sorted(CORPUS.glob('*.xml'))]
    if not inputs:
        raise RuntimeError('Локальный корпус CDA отсутствует')
    return inputs, {'document_count': len(inputs)}


def utc():
    return datetime.now(timezone.utc).isoformat()


def write_json(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


def distribution(values):
    ordered = sorted(values)
    if not ordered:
        return None
    return {
        'n': len(ordered),
        'min': round(ordered[0], 4),
        'median': round(statistics.median(ordered), 4),
        'p95': round(ordered[math.ceil(0.95 * len(ordered)) - 1], 4),
        'max': round(ordered[-1], 4),
    }


def hourly_queue(samples, final, duration):
    valid = [row for row in samples if 'received' in row and row['elapsed_s'] <= duration]
    hours = []
    previous_received = previous_resolved = 0
    for hour in range(1, math.ceil(duration / HOUR) + 1):
        end = min(hour * HOUR, duration)
        last = final if end == duration else next(
            (row for row in reversed(valid) if row['elapsed_s'] <= end), None)
        if last is None or (end != duration and end - last['elapsed_s'] > 120):
            continue
        received = last['received']
        resolved = last['done'] + last['dead']
        hours.append({'hour': hour, 'received': received - previous_received,
                      'resolved': resolved - previous_resolved,
                      'ready_and_running': last['ready'] + last['running']})
        previous_received, previous_resolved = received, resolved
    return hours


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def opener(*handlers):
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(), *handlers)


def http(client, request, timeout=60):
    try:
        response = client.open(request, timeout=timeout)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.code, response.headers, response.read()


def docker(*args, **kwargs):
    return subprocess.run(['docker', *args], check=True, capture_output=True, text=True,
                          encoding='utf-8', errors='replace', timeout=45, **kwargs).stdout


def require_free_port(port):
    with socket.socket() as connection:
        if sys.platform == 'win32':
            connection.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        connection.bind(('127.0.0.1', port))


class Stand:
    def __init__(self, output, app_port, db_port, login_email=EMAIL):
        self.output = output
        self.app_port = app_port
        self.db_port = db_port
        self.url = f'http://127.0.0.1:{app_port}'
        self.container = f'cardio-load-{output.name}'
        self.app = None
        self.db_started = False
        self.extractor_container = f'{self.container}-extractor'
        self.extractor_started = False
        self.s3_container = f'{self.container}-s3'
        self.s3_started = False
        self.s3_secret = secrets.token_hex(24)
        self.db_password = secrets.token_hex(20)
        self.login_email = login_email
        self.login_password = 'Bench-A1-' + secrets.token_hex(14)
        self.token = secrets.token_hex(24)
        self.inputs = []

    def sql(self, query):
        return docker('exec', self.container, 'psql', '-X', '-v', 'ON_ERROR_STOP=1',
                      '-U', 'benchmark', '-d', 'cardio_load', '-At', '-F', '\t', '-c', query).strip()

    def start(self):
        for port in (self.app_port, self.db_port):
            require_free_port(port)
        docker('run', '-d', '--pull', 'never', '--name', self.container, '-p',
               f'127.0.0.1:{self.db_port}:5432', '-e', 'POSTGRES_PASSWORD',
               '-e', 'POSTGRES_USER=benchmark', '-e', 'POSTGRES_DB=cardio_load', 'postgres:17',
               env={**os.environ, 'POSTGRES_PASSWORD': self.db_password})
        self.db_started = True
        self.wait_until(lambda: docker('exec', self.container, 'pg_isready', '-h', '127.0.0.1',
                                       '-U', 'benchmark', '-d', 'cardio_load'), 90)
        self.start_app('cardio_load')

    def start_app(self, database, *, processing_enabled=True):
        s3_address = self.start_storage()
        extractor_address = self.start_extractor() if processing_enabled else 'http://127.0.0.1:50051'
        env = {
            **os.environ,
            'ASPNETCORE_ENVIRONMENT': 'Production',
            'DOTNET_ENVIRONMENT': 'Production',
            'ASPNETCORE_URLS': self.url,
            'ConnectionStrings__Default': (
                f'Host=127.0.0.1;Port={self.db_port};Database={database};'
                f'Username=benchmark;Password={self.db_password}'
            ),
            'Database__MigrateOnStartup': 'true',
            'Ingest__ServiceToken': self.token,
            'Seed__Users__0__Email': self.login_email,
            'Seed__Users__0__Password': self.login_password,
            'Seed__Users__0__Role': 'Исследователь',
            'Storage__S3__Endpoint': s3_address,
            'Storage__S3__Bucket': 'cda',
            'Storage__S3__Region': 'us-east-1',
            'Storage__S3__AccessKey': 'cardio-load',
            'Storage__S3__SecretKey': self.s3_secret,
            'Storage__KeysFolder': str(self.output / 'keys'),
            'Processing__Enabled': str(processing_enabled).lower(),
            'Processing__Address': extractor_address,
        }
        with (self.output / 'app.log').open('wb') as log:
            self.app = subprocess.Popen(['dotnet', str(APP / 'bin/Release/net10.0/SmartExport.dll')],
                                        cwd=APP, env=env, stdout=log, stderr=subprocess.STDOUT)
        self.wait_until(self.login, 120)

    def start_storage(self):
        if not self.s3_started:
            docker('run', '-d', '--rm', '--name', self.s3_container, '-p', '127.0.0.1::9000',
                   '-e', 'S3_BUCKET=cda', '-e', 'S3_ACCESS_KEY=cardio-load', '-e', 'S3_SECRET_KEY',
                   '-e', 'S3_MAX_FILE_SIZE=210MB', 'notifuse/selfhost_s3:v1.3',
                   env={**os.environ, 'S3_SECRET_KEY': self.s3_secret})
            self.s3_started = True
            self.wait_until(lambda: docker('exec', self.s3_container, 'wget', '--quiet', '--spider',
                                           'http://127.0.0.1:9000/health'), 30)
        published = docker('port', self.s3_container, '9000/tcp').strip()
        return f'http://{published}'

    def start_extractor(self):
        if not self.extractor_started:
            web = ROOT / 'web'
            subprocess.run(
                ['docker', 'build', '--build-context', f'tools={ROOT / "tools"}',
                 '-f', 'SmartExport.Extractor/Dockerfile', '-t', EXTRACTOR_IMAGE, '.'],
                cwd=web, check=True, timeout=300,
            )
            docker('run', '-d', '--rm', '--name', self.extractor_container,
                   '-p', '127.0.0.1::50051', EXTRACTOR_IMAGE)
            self.extractor_started = True
        until = time.monotonic() + 30
        while time.monotonic() < until:
            try:
                docker('exec', self.extractor_container, 'python', '-m', 'grpc_server', '--check')
                published = docker('port', self.extractor_container, '50051/tcp').strip()
                return f'http://{published}'
            except subprocess.CalledProcessError:
                time.sleep(1)
        raise RuntimeError('gRPC-сервис разбора CDA не запустился')

    def wait_until(self, action, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            self.check_app()
            try:
                return action()
            except (OSError, ValueError, subprocess.CalledProcessError, RuntimeError):
                time.sleep(2)
        raise RuntimeError('Стенд не запустился в отведённое время. Проверьте app.log.')

    def check_app(self):
        if self.app is not None and self.app.poll() is not None:
            raise RuntimeError(f'SmartExport завершился с кодом {self.app.returncode}. Проверьте app.log.')

    def stop(self):
        if self.app is not None and self.app.poll() is None:
            self.app.terminate()
            self.app.wait(timeout=20)
        try:
            if self.extractor_started:
                docker('stop', self.extractor_container)
        finally:
            try:
                if self.s3_started:
                    docker('stop', self.s3_container)
            finally:
                if self.db_started:
                    docker('stop', self.container)

    def login(self):
        jar = CookieJar()
        client = opener(urllib.request.HTTPCookieProcessor(jar))
        status, _, page = http(client, self.url + '/account/login')
        if status != 200:
            raise RuntimeError(f'Форма входа вернула HTTP {status}')
        match = re.search(rb'name="__RequestVerificationToken" type="hidden" value="([^"]+)"', page)
        if not match:
            raise RuntimeError('Форма не вернула antiforgery-токен')
        form = urllib.parse.urlencode({'Email': self.login_email, 'Password': self.login_password,
                                       '__RequestVerificationToken': match[1].decode()}).encode()
        status, _, _ = http(client, urllib.request.Request(self.url + '/account/login', data=form))
        if status != 302:
            raise RuntimeError(f'Вход не выполнен, HTTP {status}')
        request = urllib.request.Request(self.url + '/selections')
        jar.add_cookie_header(request)
        cookie = request.get_header('Cookie')
        status, _, page = http(client, request)
        if status != 200 or b'id="Kind"' not in page or not cookie:
            raise RuntimeError('Сессия не открывает страницу выборок')
        return cookie

    def send(self, phase, number, planned):
        self.check_app()
        card = f'{phase}-{number:05}'
        original = self.inputs[(number - 1) % len(self.inputs)]
        # Уникальный комментарий даёт отдельный хеш и не меняет клинические разделы.
        payload = original + f'\n<!-- synthetic-load {self.output.name} {card} -->\n'.encode()
        request = urllib.request.Request(self.url + '/api/ingest/cda', data=payload, headers={
            'Content-Type': 'application/xml', 'X-Service-Token': self.token,
            'X-Mis-Card-Id': card, 'X-File-Name': f'{card}.xml',
        })
        actual_start = time.monotonic()
        sent_at = utc()
        status, file_id, duplicate, error = None, None, False, None
        try:
            status, _, response = http(opener(), request)
            if status == 202:
                receipt = json.loads(response)
                file_id = receipt['cdaFileId']
                duplicate = receipt['alreadyReceived']
        except (OSError, ValueError, KeyError) as exc:
            error = type(exc).__name__
        return {
            'card': card, 'sent_at': sent_at, 'bytes': len(payload), 'status': status, 'file_id': file_id,
            'duplicate': duplicate, 'error': error, 'latency_s': time.monotonic() - actual_start,
            'schedule_lag_s': max(0, actual_start - planned),
        }

    def counts(self, phase):
        raw = self.sql(f"""
            SELECT count(*), count(*) FILTER (WHERE j.state=0), count(*) FILTER (WHERE j.state=1),
                   count(*) FILTER (WHERE j.state=2), count(*) FILTER (WHERE j.state=3)
              FROM cards c JOIN cda_files f ON c.id=f.card_id JOIN ingest_jobs j ON j.cda_file_id=f.id
             WHERE c.mis_card_id LIKE '{phase}-%';
        """)
        return dict(zip(('received', 'ready', 'running', 'done', 'dead'), map(int, raw.split('\t'))))

    def documents(self, phase):
        raw = self.sql(f"""
            SELECT c.mis_card_id, f.id, j.state,
                   extract(epoch from f.processed_at-f.created_at), j.attempts, f.status,
                   f.created_at, f.processed_at,
                   EXISTS(SELECT 1 FROM anamnesis_values a
                          LEFT JOIN cda_encounters e ON e.id=a.encounter_id
                          WHERE a.cda_file_id=f.id OR e.cda_file_id=f.id)
                      OR EXISTS(SELECT 1 FROM lab_measurements l
                                LEFT JOIN cda_encounters e ON e.id=l.encounter_id
                                WHERE l.cda_file_id=f.id OR e.cda_file_id=f.id)
              FROM cards c JOIN cda_files f ON c.id=f.card_id JOIN ingest_jobs j ON j.cda_file_id=f.id
             WHERE c.mis_card_id LIKE '{phase}-%' ORDER BY c.mis_card_id;
        """)
        for row in raw.splitlines():
            card, file_id, state, latency, attempts, status, received, finished, has_values = row.split('\t')
            yield {
                'card': card, 'file_id': int(file_id), 'state': int(state),
                'processing_s': float(latency) if latency else None, 'attempts': int(attempts),
                'status': int(status), 'created_at': received, 'processed_at': finished or None,
                'has_values': has_values == 't',
            }


def scheduled(function, count, interval, workers, start):
    """Планирует старты независимо от ответов, отмечает нехватку отправителей."""
    semaphore = threading.BoundedSemaphore(workers)
    dropped = []
    futures = []

    def invoke(number, planned):
        try:
            return function(number, planned)
        finally:
            semaphore.release()

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for index in range(count):
            planned = start + index * interval
            time.sleep(max(0, planned - time.monotonic()))
            if not semaphore.acquire(blocking=False):
                dropped.append(index + 1)
                continue
            futures.append(pool.submit(invoke, index + 1, planned))
        results = [future.result() for future in futures]
    return results, dropped


def cda_run(stand, phase, count, duration=None):
    recovered = []
    sampling_done = threading.Event()
    start = time.monotonic()
    started_at = utc()
    sampling_period = 60 if duration else 3
    sampling_log = stand.output / f'{phase}-queue.jsonl'
    receive_log = stand.output / f'{phase}-http.jsonl'
    write_lock = threading.Lock()

    def sample():
        with sampling_log.open('a', encoding='utf-8') as log:
            while not sampling_done.is_set():
                row = {'at': utc(), 'elapsed_s': round(time.monotonic() - start, 3)}
                try:
                    row.update(stand.counts(phase))
                except (OSError, subprocess.SubprocessError, ValueError) as exc:
                    row['error'] = type(exc).__name__
                recovered.append(row)
                log.write(json.dumps(row) + '\n')
                log.flush()
                sampling_done.wait(sampling_period)

    monitor = threading.Thread(target=sample, daemon=True)
    monitor.start()
    try:
        with receive_log.open('a', encoding='utf-8') as log:
            def send_and_log(number, planned):
                record = stand.send(phase, number, planned)
                with write_lock:
                    log.write(json.dumps(record) + '\n')
                    log.flush()
                return record

            if duration:
                http_rows, dropped = scheduled(send_and_log, count, STEADY_INTERVAL, 8, start)
                load_end = start + duration
                time.sleep(max(0, load_end - time.monotonic()))
            else:
                dropped = []
                with ThreadPoolExecutor(max_workers=4) as pool:
                    http_rows = list(pool.map(lambda number: send_and_log(number, start), range(1, count + 1)))
                load_end = time.monotonic()
        sends_elapsed = time.monotonic() - start
        deadline = start + DAY if duration is None else load_end + 900
        at_load_end = None
        while True:
            stand.check_app()
            queue = stand.counts(phase)
            if at_load_end is None:
                at_load_end = queue
            if queue['ready'] + queue['running'] == 0 or time.monotonic() >= deadline:
                break
            time.sleep(min(3, max(0, deadline - time.monotonic())))
        finish = time.monotonic()
        outcomes = list(stand.documents(phase))
    finally:
        sampling_done.set()
        monitor.join()

    write_json(stand.output / f'{phase}-documents.json', outcomes)
    db_by_card = {row['card']: row for row in outcomes}
    rejected = sum(row['status'] is not None and row['status'] != 202 for row in http_rows)
    accepted = sum(row['status'] == 202 and row['file_id'] is not None and not row['duplicate'] for row in http_rows)
    missing = sorted({f'{phase}-{i:05}' for i in range(1, count + 1)} - db_by_card.keys())
    acknowledged_without_matching_row = sum(
        row['file_id'] is not None and db_by_card.get(row['card'], {}).get('file_id') != row['file_id']
        for row in http_rows
    )
    unfinished = queue['ready'] + queue['running']
    no_values = sum(row['state'] == 2 and not row['has_values'] for row in outcomes)
    clean = not missing and not dropped and not unfinished and not acknowledged_without_matching_row
    total = round(finish - start, 3)
    summary = {
        'started_at': started_at, 'finished_at': utc(), 'planned': count, 'sent': len(http_rows),
        'http_202_new': accepted, 'http_rejected': rejected,
        'http_transport_or_receipt_errors': sum(bool(row['error']) for row in http_rows),
        'http_duplicates': sum(row['duplicate'] for row in http_rows),
        'dropped_starts': len(dropped), 'missing_in_db': len(missing), 'missing_ids': missing,
        'acknowledged_without_matching_row': acknowledged_without_matching_row,
        'received_db': queue['received'], 'done': queue['done'], 'dead': queue['dead'],
        'unfinished': unfinished, 'done_without_values': no_values,
        'retried': sum(row['attempts'] > 1 for row in outcomes),
        'sending_s': round(sends_elapsed, 3), 'total_s': total,
        'drain_s': round(max(0, finish - load_end), 3),
        'sampled_peak_queue': max((row.get('ready', 0) + row.get('running', 0) for row in recovered), default=0),
        'processing_s': distribution([row['processing_s'] for row in outcomes
                                      if row['state'] == 2 and row['processing_s'] is not None]),
        'http_s': distribution([row['latency_s'] for row in http_rows]),
        'start_lag_s': distribution([row['schedule_lag_s'] for row in http_rows]) if duration else None,
        'within_24h': clean and total <= DAY if not duration else None,
    }
    if duration == HOUR:
        cutoff = datetime.fromisoformat(started_at) + timedelta(seconds=duration)
        completed_by_cutoff = sum(row['state'] == 2 and row['processed_at'] is not None
                                  and datetime.fromisoformat(row['processed_at']) <= cutoff for row in outcomes)
        summary.update(load_ends_at=cutoff.isoformat(), interval_s=STEADY_INTERVAL,
                       done_within_hour=completed_by_cutoff,
                       remaining_at_hour=count - completed_by_cutoff,
                       steady_pass=clean and accepted == count and completed_by_cutoff == count)
    elif duration == DAY:
        summary['hourly'] = hourly_queue(recovered, at_load_end, duration)
        first_half = [row['ready_and_running'] for row in summary['hourly'][:12]]
        second_half = [row['ready_and_running'] for row in summary['hourly'][12:]]
        # Один документ допускает попадание снимка на момент очередной подачи.
        summary['steady_backlog_pass'] = (len(summary['hourly']) == 24
            and statistics.median(second_half) <= statistics.median(first_half) + 1
            and summary['hourly'][-1]['ready_and_running'] <= statistics.median(first_half) + 1)
        summary['steady_error_limit_pass'] = queue['dead'] < count / 100
        summary['steady_pass'] = clean and summary['steady_backlog_pass'] and summary['steady_error_limit_pass']
    write_json(stand.output / f'{phase}-summary.json', summary)
    return summary


def web_run(stand, rate, seconds):
    cookie = stand.login()
    url_base = stand.url

    def request(number, planned):
        operation = 'csv' if number % 4 == 0 else 'selection'
        route = f'/selections/export?format=csv&{FILTER}' if operation == 'csv' else f'/selections?{FILTER}'
        req = urllib.request.Request(url_base + route, headers={'Cookie': cookie})
        start = time.monotonic()
        status, length, valid, error = None, 0, False, None
        try:
            status, headers, body = http(opener(), req)
            length = len(body)
            valid = status == 200 and (
                headers.get_content_type() == 'text/csv' and body.startswith(b'\xef\xbb\xbf')
                and b'\r\n' in body and len(body.splitlines()) > 1
                if operation == 'csv' else b'<tbody>' in body and b'<tr>' in body
            )
        except (OSError, ValueError) as exc:
            error = type(exc).__name__
        return {'operation': operation, 'status': status, 'full_response_s': time.monotonic() - start,
                'bytes': length, 'ok': valid, 'error': error, 'start_lag_s': round(max(0, start - planned), 4)}

    for i in (1, 4):
        if not request(i, time.monotonic())['ok']:
            raise RuntimeError('Прогрев HTTP не вернул таблицу или CSV с данными')
    start = time.monotonic()
    started_at = utc()
    rows, dropped = scheduled(request, rate * seconds, 1 / rate, 32, start)
    summary = {
        'started_at': started_at, 'finished_at': utc(), 'target_rps': rate, 'duration_s': seconds,
        'started_rps': len(rows) / seconds, 'elapsed_including_drain_s': round(time.monotonic() - start, 3),
        'planned_requests': rate * seconds, 'started_requests': len(rows), 'dropped_starts': len(dropped),
        'filter': FILTER, 'operations': {},
    }
    for operation in ('selection', 'csv'):
        matching = [row for row in rows if row['operation'] == operation]
        errors = sum(not row['ok'] for row in matching)
        summary['operations'][operation] = {
            'requests': len(matching), 'errors': errors,
            'error_pct': round(100 * errors / len(matching), 4) if matching else None,
            'statuses': dict(Counter(str(row['status']) for row in matching)),
            'full_response_s': distribution([row['full_response_s'] for row in matching if row['ok']]),
            'response_bytes': distribution([row['bytes'] for row in matching if row['ok']]),
            'start_lag_s': distribution([row['start_lag_s'] for row in matching]),
        }
    write_json(stand.output / f'web{rate}-requests.json', rows)
    write_json(stand.output / f'web{rate}-summary.json', summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', default=uuid4().hex[:10])
    parser.add_argument('--app-port', type=int, default=18080)
    parser.add_argument('--db-port', type=int, default=15433)
    parser.add_argument('--mode', choices=('pilot', 'web', 'batch-web', 'steady', 'all'), default='all')
    parser.add_argument('--web-seconds', type=int, default=120)
    parser.add_argument('--source', choices=('doctor-visit', 'epicrisis-corpus'), default='doctor-visit')
    parser.add_argument('--steady-hours', type=int, choices=(1, 24), default=1)
    args = parser.parse_args()
    if not re.fullmatch('[a-z0-9-]{1,30}', args.name) or args.web_seconds <= 0:
        parser.error('Некорректное имя прогона или длительность HTTP-нагрузки')
    output = RESULT_ROOT / args.name
    output.mkdir(parents=True, exist_ok=False)
    status = {'name': args.name, 'mode': args.mode, 'phase': 'start', 'started_at': utc(),
              'os': platform.platform(), 'logical_cpus': os.cpu_count(), 'web_app_port': args.app_port,
              'postgres_published_port': args.db_port, 'workers': 1, 'completed': [],
              'input_source': args.source}
    report = {}
    stand = Stand(output, args.app_port, args.db_port)
    write_json(output / 'status.json', status)
    if sys.platform == 'win32':
        # Действует только пока жив поток теста. Экран может выключаться.
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        stand.inputs, status['input'] = prepare_inputs(output, args.source)
        write_json(output / 'status.json', status)
        stand.start()
        for phase, count in [('one', 1), ('smoke20', 20)]:
            status.update(phase=phase, phase_started_at=utc())
            write_json(output / 'status.json', status)
            report[phase] = cda_run(stand, phase, count)
            if report[phase]['done'] != count or report[phase]['http_202_new'] != count:
                raise RuntimeError(f'Пробный прогон {phase} не подтвердил все результаты')
            status['completed'].append(phase)
            write_json(output / 'report.json', report)

        if args.mode in ('all', 'batch-web'):
            for phase, count in [('batch1660', 1660), ('batch5000', 5000)]:
                status.update(phase=phase, phase_started_at=utc())
                write_json(output / 'status.json', status)
                report[phase] = cda_run(stand, phase, count)
                status['completed'].append(phase)
                write_json(output / 'report.json', report)
        if args.mode in ('all', 'batch-web', 'web'):
            for rate in (2, 4, 6):
                phase = f'web{rate}'
                status.update(phase=phase, phase_started_at=utc())
                write_json(output / 'status.json', status)
                report[phase] = web_run(stand, rate, args.web_seconds)
                status['completed'].append(phase)
                write_json(output / 'report.json', report)

        if args.mode in ('all', 'steady'):
            duration = args.steady_hours * HOUR
            count = math.ceil(STEADY_DAILY_DOCUMENTS * args.steady_hours / 24)
            phase = f'steady{count}'
            started = datetime.now(timezone.utc)
            status.update(phase=phase, phase_started_at=started.isoformat(),
                          planned_load_end_at=(started + timedelta(seconds=duration)).isoformat(),
                          planned_documents=count, interval_s=STEADY_INTERVAL)
            write_json(output / 'status.json', status)
            report[phase] = cda_run(stand, phase, count, duration=duration)
            status['completed'].append(phase)
        status.update(phase='complete', finished_at=utc())
    except (OSError, RuntimeError, ValueError, ElementTree.ParseError, subprocess.SubprocessError) as exc:
        # Стек и stderr могут содержать строку подключения. Подробности приложения остаются в app.log.
        message = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        status.update(phase='failed', error=message, finished_at=utc())
        print(message, file=sys.stderr, flush=True)
    finally:
        write_json(output / 'report.json', report)
        write_json(output / 'status.json', status)
        stand.stop()
    return 0 if status['phase'] == 'complete' else 1


if __name__ == '__main__':
    sys.exit(main())
