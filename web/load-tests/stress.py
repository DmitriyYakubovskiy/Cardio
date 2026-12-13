"""Стресс-тест формирования выборки анамнеза на копии тестовой БД."""
import argparse
import asyncio
from collections import Counter
import ctypes
import json
import re
import subprocess
import sys
import time
from uuid import uuid4

import httpx

from run import FILTER, RESULT_ROOT, Stand, distribution, docker, require_free_port, utc, write_json


SOURCE_CONTAINER = 'cardio-load-visit-batch-web-20261123'
DATABASE_PORT = 15436
RATES = (2, 3, 4, 6, 8, 12, 16, 24, 32, 48)
REPEATED_RATES = (2, 3, 4)
SELECTION_ROUTE = f'/selections?{FILTER}'
FAILURE_RATE = 0.01
MAX_START_LAG = 0.25


def clone_stand(stand):
    require_free_port(stand.app_port)
    if docker('inspect', '--format', '{{.State.Running}}', SOURCE_CONTAINER).strip() != 'false':
        raise RuntimeError('Контейнер исходного нагрузочного стенда должен быть остановлен')
    stand.container = SOURCE_CONTAINER
    docker('start', stand.container)
    stand.db_started = True
    stand.wait_until(lambda: docker('exec', stand.container, 'pg_isready', '-h', '127.0.0.1',
                                    '-U', 'benchmark', '-d', 'postgres'), 90)
    database = f'stress_{uuid4().hex[:12]}'
    docker('exec', stand.container, 'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', 'benchmark', '-d', 'postgres',
           '-c', f'CREATE DATABASE {database} TEMPLATE cardio_load')
    stand.db_password = docker('exec', stand.container, 'printenv', 'POSTGRES_PASSWORD').strip()
    count = docker('exec', stand.container, 'psql', '-XAt', '-U', 'benchmark', '-d', database,
                   '-c', 'SELECT count(*) FROM ingest_jobs WHERE state=2').strip()
    stand.start_app(database, processing_enabled=False)
    return {'database': database, 'source_container': SOURCE_CONTAINER, 'processed_cda': int(count)}


async def request(client, planned, timeout, request_id):
    start = time.perf_counter()
    result = {'id': request_id, 'operation': 'selection', 'started_at': utc(), 'status': None,
              'start_lag_s': max(0.0, start - planned), 'bytes': 0}

    async def receive():
        async with client.stream('GET', SELECTION_ROUTE) as response:
            result['status'] = response.status_code
            if not 200 <= response.status_code < 300:
                return 'http_5xx' if response.status_code >= 500 else 'unexpected_status'
            tail = b''
            has_table = False
            async for chunk in response.aiter_bytes():
                result['bytes'] += len(chunk)
                if not has_table:
                    text = tail + chunk
                    has_table = b'<tbody>' in text
                    tail = text[-7:]
            return 'ok' if has_table else 'unexpected_body'

    try:
        result['outcome'] = await asyncio.wait_for(receive(), timeout)
    except TimeoutError:
        result['outcome'] = 'deadline'
    except httpx.RequestError as exc:
        result['outcome'] = 'transport'
        result['exception'] = type(exc).__name__
    result['latency_s'] = time.perf_counter() - start
    return result


async def stage(stand, client, identifier, rate, seconds, timeout, status):
    stand.check_app()
    count = rate * seconds
    start = time.perf_counter()
    status.update(phase=identifier, phase_started_at=utc(), target_rps=rate,
                  planned=count, scheduled=0, in_flight=0)
    write_json(stand.output / 'status.json', status)
    tasks = []
    peak_in_flight = 0
    in_flight = 0

    def completed(_task):
        nonlocal in_flight
        in_flight -= 1

    for index in range(count):
        planned = start + index / rate
        await asyncio.sleep(max(0, planned - time.perf_counter()))
        task = asyncio.create_task(request(client, planned, timeout, index + 1))
        task.add_done_callback(completed)
        tasks.append(task)
        in_flight += 1
        peak_in_flight = max(peak_in_flight, in_flight)
        if (index + 1) % (rate * 15) == 0:
            status.update(scheduled=index + 1, in_flight=in_flight)
            write_json(stand.output / 'status.json', status)
    rows = await asyncio.gather(*tasks)
    with (stand.output / f'{identifier}.jsonl').open('w', encoding='utf-8') as log:
        for row in rows:
            log.write(json.dumps(row, ensure_ascii=False) + '\n')

    outcomes = Counter(row['outcome'] for row in rows)
    lag = distribution([row['start_lag_s'] for row in rows])
    started_on_time = sum(row['start_lag_s'] + index / rate < seconds for index, row in enumerate(rows))
    generator_ok = lag['p95'] <= MAX_START_LAG and started_on_time == count
    failure_count = outcomes['http_5xx'] + outcomes['deadline']
    summary = {'target_rps': rate, 'duration_s': seconds, 'request_deadline_s': timeout,
               'planned': count, 'started': len(rows), 'started_within_window': started_on_time,
               'actual_start_rps': round(started_on_time / seconds, 3),
               'peak_in_flight': peak_in_flight, 'start_lag_s': lag, 'generator_ok': generator_ok,
               'outcomes': dict(outcomes), 'http_statuses': dict(Counter(str(row['status']) for row in rows)),
               'http_5xx_or_deadline': failure_count,
               'http_5xx_or_deadline_pct': round(100 * failure_count / len(rows), 4),
               'threshold_reached': generator_ok and failure_count / len(rows) >= FAILURE_RATE,
               'app_exit_code': stand.app.poll(),
               'elapsed_including_drain_s': round(time.perf_counter() - start, 3)}
    summary['operations'] = {'selection': {
        'outcomes': dict(outcomes),
        'successful_full_response_s': distribution([row['latency_s'] for row in rows if row['outcome'] == 'ok']),
    }}
    errors = [row for row in rows if row['outcome'] != 'ok']
    if errors:
        summary['first_error'] = min(errors, key=lambda row: row['started_at'])
    write_json(stand.output / f'{identifier}-summary.json', summary)
    print(f"{identifier}: {started_on_time}/{count} started within window; "
          f"HTTP 5xx={outcomes['http_5xx']}, deadline={outcomes['deadline']}, "
          f"transport={outcomes['transport']}; peak in flight={peak_in_flight}", flush=True)
    return summary


async def repeat_profiles(stand, client, args, report, status):
    runs = {rate: [] for rate in REPEATED_RATES}
    report['repetitions_per_rate'] = args.repetitions
    report['profiles'] = {}
    status.update(completed_runs=0, total_runs=len(REPEATED_RATES) * args.repetitions)
    for number in range(1, args.repetitions + 1):
        offset = (number - 1) % len(REPEATED_RATES)
        for rate in REPEATED_RATES[offset:] + REPEATED_RATES[:offset]:
            identifier = f'rate-{rate}-run-{number}'
            for attempt in range(1, 4):
                key = identifier if attempt == 1 else f'{identifier}-attempt-{attempt}'
                stage_result = await stage(stand, client, key, rate, args.seconds, args.timeout, status)
                report['stages'][key] = stage_result
                write_json(stand.output / 'report.json', report)
                stand.check_app()
                if stage_result['generator_ok']:
                    runs[rate].append(key)
                    break
                await asyncio.sleep(10)
            else:
                raise RuntimeError(f'Генератор трижды не выдержал темп для {identifier}')

            valid = [report['stages'][name] for name in runs[rate]]
            totals = Counter()
            for result in valid:
                totals.update(result['outcomes'])
            sent = sum(result['started_within_window'] for result in valid)
            other = sent - totals['ok'] - totals['deadline']
            report['profiles'][str(rate)] = {
                'runs': runs[rate], 'run_count': len(valid), 'total_requests': sent,
                'total_successful': totals['ok'], 'total_timeouts': totals['deadline'],
                'total_other_failures': other, 'failure_outcomes': dict(totals - Counter(ok=totals['ok'])),
                'mean_requests': sent / len(valid), 'mean_successful': totals['ok'] / len(valid),
                'mean_timeouts': totals['deadline'] / len(valid), 'mean_other_failures': other / len(valid),
            }
            status['completed_runs'] += 1
            write_json(stand.output / 'report.json', report)
            write_json(stand.output / 'status.json', status)
            if status['completed_runs'] < status['total_runs']:
                await asyncio.sleep(10)


async def run(stand, args, report, status):
    cookie = stand.login()
    limits = httpx.Limits(max_connections=None, max_keepalive_connections=64)
    async with httpx.AsyncClient(base_url=stand.url, headers={'Cookie': cookie},
                                 limits=limits, timeout=None, trust_env=False) as client:
        sample = await request(client, time.perf_counter(), args.timeout, 0)
        if sample['outcome'] != 'ok':
            raise RuntimeError(f'Прогрев выборки завершился статусом {sample["status"]} ({sample["outcome"]})')
        if args.repetitions:
            await repeat_profiles(stand, client, args, report, status)
            return
        for rate in RATES:
            identifier = f'rate-{rate}'
            current = await stage(stand, client, identifier, rate, args.seconds, args.timeout, status)
            report['stages'][identifier] = current
            write_json(stand.output / 'report.json', report)
            if current['app_exit_code'] is not None:
                report['application_stopped_at_rps'] = rate
                return
            if not current['generator_ok']:
                report['invalid_generator_at_rps'] = rate
                return
            await asyncio.sleep(10)
            if current['threshold_reached']:
                report.setdefault('first_threshold_rps', rate)
                repetition = await stage(stand, client, f'rate-{rate}-repeat', rate, args.seconds, args.timeout, status)
                report['stages'][f'rate-{rate}-repeat'] = repetition
                report['threshold_reproduced'] = repetition['threshold_reached']
                if report['threshold_reproduced']:
                    report['confirmed_threshold_rps'] = rate
                write_json(stand.output / 'report.json', report)
                if repetition['app_exit_code'] is None:
                    await asyncio.sleep(10)
                    recovery = f'recovery-after-{rate}'
                    report['stages'][recovery] = await stage(stand, client, recovery, 2, 30, args.timeout, status)
                if report['threshold_reproduced'] or repetition['app_exit_code'] is not None:
                    return
                await asyncio.sleep(10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', default='web-stress-' + uuid4().hex[:8])
    parser.add_argument('--app-port', type=int, default=18090)
    parser.add_argument('--seconds', type=int, default=120)
    parser.add_argument('--timeout', type=int, default=30)
    parser.add_argument('--repetitions', type=int, default=0,
                        help='Число отдельных прогонов на каждой нагрузке 2, 3 и 4 запроса/с')
    args = parser.parse_args()
    if (not re.fullmatch(r'[a-z0-9-]{1,30}', args.name) or args.seconds < 15 or args.timeout < 1
            or args.repetitions < 0):
        parser.error('Укажите корректное имя, этап от 15 секунд, тайм-аут и число повторов')
    output = RESULT_ROOT / args.name
    output.mkdir(parents=True, exist_ok=False)
    status = {'name': args.name, 'phase': 'start', 'started_at': utc()}
    report = {'operation': 'selection', 'route': SELECTION_ROUTE, 'filter': FILTER,
              'duration_s': args.seconds, 'timeout_s': args.timeout,
              'failure_rate': FAILURE_RATE, 'stages': {}}
    write_json(output / 'status.json', status)
    stand = Stand(output, args.app_port, DATABASE_PORT, login_email=f'{args.name}@cardio-stress.invalid')
    if sys.platform == 'win32':
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    try:
        report['stand'] = clone_stand(stand)
        write_json(output / 'report.json', report)
        asyncio.run(run(stand, args, report, status))
        status['phase'] = 'complete'
        return 0
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        status['phase'] = 'failed'
        status['error'] = str(exc) if isinstance(exc, RuntimeError) else type(exc).__name__
        print(status['error'], flush=True)
        return 1
    finally:
        status['finished_at'] = utc()
        write_json(output / 'report.json', report)
        write_json(output / 'status.json', status)
        stand.stop()


if __name__ == '__main__':
    raise SystemExit(main())

