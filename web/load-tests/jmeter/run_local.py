"""Run one JMeter plan against an isolated local SmartExport installation."""

import argparse
from collections import Counter
import csv
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
from uuid import uuid4
from xml.etree import ElementTree

PLAN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(PLAN_DIR.parent))
from run import APP, RESULT_ROOT, Stand, distribution, docker, utc, write_json


def seed_selection(stand, count):
    stand.sql(f"""
        WITH new_cards AS (
            INSERT INTO cards (source, mis_card_id, patient_ref, admission_date, discharge_date, created_at, updated_at)
            SELECT 0, 'JM-' || i, 'DEMO-' || i, date '2022-01-01' + (i % 1095),
                   date '2022-01-03' + (i % 1095), now(), now()
            FROM generate_series(1, {count}) AS i RETURNING id, mis_card_id
        )
        INSERT INTO cda_files (card_id, sha256, storage_path, original_name, size_bytes, status,
                               processed_at, is_current, created_at, updated_at)
        SELECT id, encode(sha256(convert_to(mis_card_id, 'UTF8')), 'hex'), mis_card_id || '.xml',
               mis_card_id || '.xml', 2048, 2, now(), true, now(), now()
        FROM new_cards;
        WITH indicators AS (
            SELECT column_name, ordinal_position
            FROM information_schema.columns
            WHERE table_schema='public' AND table_name='anamnesis' AND data_type='text'
            ORDER BY ordinal_position LIMIT 33
        )
        INSERT INTO anamnesis
        SELECT result.*
        FROM cda_files f
        CROSS JOIN LATERAL jsonb_populate_record(NULL::anamnesis,
            jsonb_build_object('cda_file_id', f.id, 'extra_values', '{{}}'::jsonb) ||
            (SELECT jsonb_object_agg(column_name, (CASE WHEN column_name='ИМТ' THEN 20 + f.id % 17
                   WHEN column_name='Оталии' THEN 72 + f.id % 39
                   ELSE (f.id + ordinal_position) % 2 END)::text) FROM indicators)
        ) result;
        ANALYZE cards;
        ANALYZE cda_files;
        ANALYZE anamnesis;
    """)


def run_jmeter(stand, args, jar, prefix):
    wait = 35 if args.plan == 'selection' else 20
    deadline = 30000 if args.plan == 'selection' else 15000
    properties = {
        'port': stand.app_port,
        'rate': args.rate,
        'seconds': args.seconds,
        'drain': wait,
        'timeoutMs': deadline,
        'prefix': prefix,
        'cdaFile': str(PLAN_DIR / 'sample-cda.xml'),
        'sample_variables': 'cardioCardId,cardioFileId',
        'jmeter.save.saveservice.print_field_names': 'true',
        'httpclient4.retrycount': 0,
    }
    plan = PLAN_DIR / (args.plan + '.jmx')
    command = ['java', '-jar', str(jar), '-j', str(stand.output / 'jmeter.log')]
    timeout = None
    if args.gui:
        tree = ElementTree.parse(plan)
        children = tree.find('./hashTree/hashTree')
        report = ElementTree.SubElement(children, 'ResultCollector', {
            'guiclass': 'SummaryReport', 'testclass': 'ResultCollector', 'testname': 'Результаты — Summary Report',
            'enabled': 'true',
        })
        ElementTree.SubElement(report, 'boolProp', {'name': 'ResultCollector.error_logging'}).text = 'false'
        ElementTree.SubElement(report, 'stringProp', {'name': 'filename'}).text = str(stand.output / 'samples.jtl')
        ElementTree.SubElement(children, 'hashTree')
        plan = stand.output / plan.name
        ElementTree.indent(tree, space='  ')
        tree.write(plan, encoding='utf-8', xml_declaration=True)
        print(f'Открываю JMeter. Для запуска нажмите Start. Результаты: {stand.output}', flush=True)
    else:
        command.extend(['-n', '-l', str(stand.output / 'samples.jtl'), '-e', '-o', str(stand.output / 'html')])
        timeout = args.seconds + wait + 150
    command.extend(['-t', str(plan), *(f'-J{key}={value}' for key, value in properties.items())])
    return subprocess.run(
        command, cwd=PLAN_DIR, check=True, timeout=timeout,
        env={**os.environ, 'CARDIO_JMETER_EMAIL': stand.login_email,
             'CARDIO_JMETER_PASSWORD': stand.login_password, 'CARDIO_JMETER_TOKEN': stand.token},
    )


def monitor_queue(stand, prefix, stop, snapshots):
    while not stop.is_set():
        try:
            snapshot = stand.counts(prefix)
            snapshots.append({'sampled_at': utc(), **snapshot})
        except subprocess.CalledProcessError:
            snapshots.append({'sampled_at': utc(), 'error': 'PostgreSQL unavailable'})
        stop.wait(2)


def intake_results(stand, prefix, responses, args):
    # This PostgreSQL instance and all files were created for this run.
    rows = stand.sql(f"""
        SELECT c.mis_card_id, f.id, f.storage_path, f.size_bytes, j.id
        FROM cards c JOIN cda_files f ON c.id=f.card_id
        LEFT JOIN ingest_jobs j ON j.cda_file_id=f.id
        WHERE c.mis_card_id LIKE '{prefix}-%'
    """)
    registered = {}
    for line in rows.splitlines():
        card_id, file_id, storage_path, size, job_id = line.split('\t')
        original = stand.output / 'cda' / storage_path
        registered[card_id] = (file_id, bool(job_id), original.is_file() and original.stat().st_size == int(size))
    confirmed = {item['cardioCardId']: item['cardioFileId']
                 for item in responses if item['responseCode'] == '202'}
    result = {
        'confirmed_202': len(confirmed),
        'registered': len(registered),
        'confirmed_without_original_and_job': sum(registered.get(card) != (file_id, True, True)
                                                  for card, file_id in confirmed.items()),
        'unconfirmed_but_registered': len(registered.keys() - confirmed.keys()),
    }
    if args.plan == 'queue':
        cutoff = min(int(item['timeStamp']) for item in responses)/1000 + args.seconds
        begin_drain = time.monotonic()
        while time.monotonic() - begin_drain < args.drain_timeout:
            state = stand.counts(prefix)
            if not (state['ready'] or state['running']):
                break
            time.sleep(2)
        documents = list(stand.documents(prefix))
        done_times = [datetime.fromisoformat(item['processed_at']).timestamp()
                      for item in documents if item['state'] == 2 and item['processed_at']]
        result['finished_by_cutoff'] = sum(value <= cutoff for value in done_times)
        result['last_completion_s_after_cutoff'] = max(0, max(done_times, default=cutoff) - cutoff)
        cutoff_date = datetime.fromtimestamp(cutoff, timezone.utc)
        result['cutoff'] = cutoff_date.isoformat()
        result['accepted_by_cutoff'] = sum(datetime.fromisoformat(item['created_at']) <= cutoff_date
                                          for item in documents)
        result['final_queue_state'] = stand.counts(prefix)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('plan', choices=('selection', 'intake', 'queue'))
    parser.add_argument('--jmeter', type=Path, default=RESULT_ROOT.parent / 'jmeter-tools' / 'apache-jmeter-5.6.3')
    parser.add_argument('--rate', type=float)
    parser.add_argument('--seconds', type=int)
    parser.add_argument('--cards', type=int, default=6681)
    parser.add_argument('--name')
    parser.add_argument('--gui', action='store_true', help='Open the plan in JMeter and keep the stand running until it closes.')
    parser.add_argument('--app-port', type=int, default=18491)
    parser.add_argument('--db-port', type=int, default=15491)
    parser.add_argument('--drain-timeout', type=int, default=240)
    args = parser.parse_args()
    args.rate = args.rate if args.rate is not None else {'selection': 4, 'intake': 50, 'queue': 5}[args.plan]
    args.seconds = args.seconds if args.seconds is not None else {'selection': 60, 'intake': 15, 'queue': 60}[args.plan]
    mode = '-gui' if args.gui else ''
    name = args.name or f'jmeter-{args.plan}{mode}-{uuid4().hex[:8]}'
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,40}', name) or not (args.rate > 0) or not (args.seconds > 0):
        parser.error('Use a lowercase run name and positive rate and duration.')
    if not (args.cards > 0 and args.drain_timeout > 0):
        parser.error('Use positive --cards and --drain-timeout.')
    jar = (args.jmeter / 'bin' / 'ApacheJMeter.jar').resolve()
    if not jar.is_file() or not (APP / 'bin' / 'Release' / 'net10.0' / 'SmartExport.dll').is_file():
        parser.error('Provide --jmeter or build SmartExport in Release first.')
    out = RESULT_ROOT / name
    out.mkdir(parents=True, exist_ok=False)
    prefix = f'jm-{uuid4().hex[:10]}'
    stand = Stand(out, args.app_port, args.db_port)
    snapshots = []
    stop = threading.Event()
    watcher = None
    try:
        stand.start()
        if args.plan != 'queue':
            stand.app.terminate()
            stand.app.wait(timeout=15)
            stand.start_app('cardio_load', processing_enabled=False)
        if args.plan == 'selection':
            seed_selection(stand, args.cards)
        if args.plan == 'queue':
            watcher = threading.Thread(target=monitor_queue, args=(stand, prefix, stop, snapshots))
            watcher.start()
        run_jmeter(stand, args, jar, prefix)
        sample_path = out / 'samples.jtl'
        if args.gui and (not sample_path.is_file() or sample_path.stat().st_size == 0):
            return
        with sample_path.open(encoding='utf-8-sig', newline='') as stream:
            samples = list(csv.DictReader(stream))
        label = 'Выборка анамнеза' if args.plan == 'selection' else 'Приём CDA через API'
        responses = [item for item in samples if item['label'] == label]
        if not responses:
            if args.gui:
                return
            raise RuntimeError(f'No samples for {label}. Check {out / "jmeter.log"}.')
        successful = [item for item in responses if item['success'] == 'true']
        report = {
            'plan': args.plan, 'target_per_s': args.rate, 'arrival_window_s': args.seconds,
            'nominal_arrivals': args.rate*args.seconds, 'samples': len(responses),
            'ok': len(successful), 'errors': len(responses)-len(successful),
            'codes': dict(Counter(item['responseCode'] for item in responses)),
            'failed_codes': dict(Counter(item['responseCode'] for item in responses if item['success'] != 'true')),
            'successful_full_response_ms': distribution([int(item['elapsed']) for item in successful]),
        }
        if args.plan != 'selection':
            if args.plan == 'intake':
                stand.app.terminate()
                stand.app.wait(timeout=15)
            report.update(intake_results(stand, prefix, responses, args))
        write_json(out / 'summary.json', report)
        print(f'{label}: {report["ok"]}/{report["samples"]}, {out / "summary.json"}', flush=True)
    finally:
        stop.set()
        if watcher is not None:
            watcher.join()
            write_json(out / 'queue.json', snapshots)
        stand.stop()
        if stand.db_started:
            docker('rm', '-v', stand.container)


if __name__ == '__main__':
    main()
