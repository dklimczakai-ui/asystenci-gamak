"""Lokalny skaner paper: publiczne dane Gate, bez AWS i bez zlecen."""
from __future__ import annotations

import argparse
import asyncio
import html
import json
import os
from pathlib import Path
import socket
import sys
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / '.deps'))
STATE = ROOT / 'state'
STOP = STATE / 'stop.request'
HEALTH = STATE / 'health.json'
STALE_AFTER_SEC = 600


def replace_with_retry(source, target):
    # Windows może chwilowo blokować plik czytany przez inny proces.
    for attempt in range(4):
        try:
            source.replace(target)
            return
        except PermissionError:
            if attempt == 3:
                raise
            time.sleep(0.05 * (2 ** attempt))


def acquire_guard(port=47631):
    guard = socket.socket()
    try:
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            guard.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        guard.bind(('127.0.0.1', port))
    except OSError:
        guard.close()
        raise
    return guard


def checked_health(health, now=None):
    health = dict(health)
    if health.get('status') in ('zatrzymany', 'błąd uruchomienia'):
        return health
    try:
        stamp = datetime.fromisoformat(health['updated_at'])
        age = ((now or datetime.now(timezone.utc)) - stamp).total_seconds()
    except (KeyError, TypeError, ValueError):
        age = float('inf')
    if age > health.get('stale_after_sec', STALE_AFTER_SEC):
        health['status'] = 'brak świeżego zapisu — sprawdź proces'
    return health


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    replace_with_retry(tmp, path)


def configure(symbols):
    for name, path in {
        'SHADOW_STATE_DIR': STATE / 'shadow',
        'SHADOW_PAPER_STATE_PATH': STATE / 'shadow/paper_state.json',
        'CROWDING_STATE_DIR': STATE / 'crowding',
        'V61_OF_STATE_DIR': STATE / 'of_live',
        'V61_UNIVERSE_STATE_PATH': STATE / 'universe.json',
    }.items():
        os.environ[name] = str(path)
    os.environ['SHADOW_EVAL_SYMBOLS'] = ','.join(symbols)
    os.environ['SHADOW_REAL_ENABLE'] = '0'
    os.environ['V61_WEEX_EXECUTION_MODE'] = 'paper'
    os.environ['AWS_EC2_METADATA_DISABLED'] = 'true'


def panel(health, report):
    esc = lambda x: html.escape(str(x))
    overall = report.get('overall', {})
    rows = ''.join('<tr>' + ''.join(f'<td>{esc(v)}</td>' for v in
        [s, d['closed'], d['open'], d['net_r'], d['avg_r']]) + '</tr>'
        for s, d in report.get('by_strategy', {}).items())
    errors = ''.join(f'<li>{esc(e)}</li>' for e in health.get('errors', []))
    text = f'''<!doctype html><html lang="pl"><meta charset="utf-8">
<meta http-equiv="refresh" content="30"><title>Trading lokalny — symulacja</title>
<style>body{{font:17px system-ui;background:#101827;color:#e7eef8;max-width:1050px;margin:45px auto;padding:20px}}
h1{{color:#75e1bf}}td,th{{padding:12px;text-align:left;border-bottom:1px solid #344055}}table{{width:100%}}
.box{{background:#1b293e;padding:20px;border-radius:12px;margin:20px 0}}small{{color:#b4c1d4}}</style>
<h1>Trading lokalny · symulacja</h1>
<div class="box">Status: <b id="scanner-status">{esc(health['status'])}</b><br>
Ostatni zapis: {esc(health['updated_at'])}<br>Rynek: {esc(', '.join(health['symbols']))}<br>
Proces: {health['pid']} · Realne zlecenia: wyłączone · AWS: nieużywany</div>
<p>Sygnały: {overall.get('total', 0)} · Otwarte: {overall.get('open', 0)} ·
Zamknięte: {overall.get('closed', 0)} · Wynik symulacji: {overall.get('net_r', 0)} R</p>
<table><tr><th>Strategia</th><th>Zamknięte</th><th>Otwarte</th><th>Wynik R</th><th>Średnia R</th></tr>{rows}</table>
<div class="box">Świeży przepływ transakcji: {health.get('of_ready', 0)}/{len(health['symbols'])}<br>
Dane funding/OI dostępne: {health.get('crowding_ready', 0)}/{len(health['symbols'])}<br>
Pełniejsze okno OI (minimum 120 próbek): {health.get('oi_sufficient', 0)}/{len(health['symbols'])}</div>
<ul>{errors}</ul><small>R oznacza początkowe ryzyko wirtualnej transakcji.
Koszty w symulacji są szacowane. Wynik paper nie jest wynikiem konta giełdowego.
Nowy pomiar od 01.10.2026; historia z EC2 nie została odzyskana.
Skan co 3 minuty podczas działania komputera. Po uśpieniu lub zamknięciu procesu dane przestają napływać.
Sprawdź datę ostatniego zapisu — stary status nie potwierdza pracy procesu.</small>
<script>
const updatedAt = Date.parse({json.dumps(health['updated_at'])});
const savedStatus = {json.dumps(health['status'])};
function checkFreshness() {{
  if (!['zatrzymany', 'błąd uruchomienia'].includes(savedStatus) &&
      (!Number.isFinite(updatedAt) || Date.now() - updatedAt > {health.get('stale_after_sec', STALE_AFTER_SEC)} * 1000)) {{
    const status = document.getElementById('scanner-status');
    status.textContent = 'brak świeżego zapisu — sprawdź proces';
    status.style.color = '#ffba75';
  }}
}}
checkFreshness();
setInterval(checkFreshness, 1000);
</script></html>'''
    tmp = ROOT / 'PANEL.tmp'
    tmp.write_text(text, encoding='utf-8')
    replace_with_retry(tmp, ROOT / 'PANEL.html')


def publish(status, symbols, errors=None, **extra):
    previous = {}
    if HEALTH.exists():
        previous = json.loads(HEALTH.read_text(encoding='utf-8'))
    retained = {k: previous[k] for k in ('of_ready', 'crowding_ready', 'oi_sufficient', 'last_scan_at')
                if k in previous and previous.get('pid') == os.getpid()}
    retained.update(extra)
    health = dict(status=status, updated_at=datetime.now(timezone.utc).isoformat(),
                  pid=os.getpid(), mode='paper_only', aws=False, orders_enabled=False,
                  symbols=symbols, errors=errors or [], stale_after_sec=STALE_AFTER_SEC, **retained)
    write_json(HEALTH, health)
    p = STATE / 'shadow/paper_report.json'
    report = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    panel(health, report)
    print(json.dumps(health, ensure_ascii=True), flush=True)
    return health


def scan(symbols, refresh_crowding):
    from v6_zones import shadow_evaluator as evaluator, crowding_poller as crowding
    from v6_zones.orderflow_live import load_of_state
    from v6_zones.shadow_paper_tracker import write_report
    errors = []
    # Ujawniaj takze wyjatki przechwycone wewnatrz silnikow.
    original_append = evaluator.append_shadow
    def append(record):
        if record.get('type') == 'error':
            errors.append(f"{record.get('symbol', '')} {record.get('engine', '')}: {record.get('error')}")
        return original_append(record)
    evaluator.append_shadow = append
    try:
        ex = evaluator._gate_public()
        ex.timeout = 15000
        for sym in symbols:
            # Brakujące lub stare dane ponawiamy w następnym skanie (3 min).
            # Godzinny harmonogram dotyczy tylko zdrowych danych.
            if refresh_crowding or not crowding.read_crowding(sym):
                crowding.poll_symbol(sym, f'{sym}_USDT')
            try:
                evaluator.evaluate_symbol(ex, sym)
            except Exception as exc:
                errors.append(f'{sym}: {type(exc).__name__}: {exc}')
        write_report(evaluator.PAPER_STATE_PATH, evaluator.SHADOW_DIR / 'paper_report.json',
                     evaluator.SHADOW_DIR / 'paper_report.md')
    finally:
        evaluator.append_shadow = original_append
    of = [load_of_state(s) for s in symbols]
    cr = [crowding.read_crowding(s) for s in symbols]
    of_ok = [bool(x and x.get('connection_ok') and not x.get('_stale')) for x in of]
    for sym, flow_ok, crowd in zip(symbols, of_ok, cr):
        if not flow_ok:
            errors.append(f'{sym}: brak świeżych danych transakcyjnych')
        if not crowd:
            errors.append(f'{sym}: brak danych funding/OI; ponowienie w następnym skanie')
    return publish('działa' if not errors else 'wymaga uwagi', symbols, errors,
                   last_scan_at=datetime.now(timezone.utc).isoformat(),
                   of_ready=sum(of_ok),
                   crowding_ready=sum(bool(x) for x in cr),
                   oi_sufficient=sum(bool(x and x.get('oi_sufficient')) for x in cr))


async def run(args):
    from v6_zones import of_state_writer as writer, crowding_poller as crowding
    symbols = args.symbols
    publish('uruchamianie', symbols)
    rows = []
    for sym in symbols:
        market = await asyncio.to_thread(crowding._get, f'/futures/usdt/contracts/{sym}_USDT')
        if market.get('in_delisting'):
            raise RuntimeError(f'{sym}: rynek jest wycofywany')
        multiplier = float(market['quanto_multiplier'])
        if multiplier <= 0:
            raise RuntimeError(f'{sym}: niepoprawny mnoznik kontraktu')
        rows.append(dict(symbol=sym, contract=f'{sym}_USDT', contract_size=multiplier))
    write_json(STATE / 'universe.json', {'orderflow_watch': rows})
    states = {}
    tasks = [asyncio.create_task(writer.stream_gate(states)), asyncio.create_task(writer.dump_loop(states))]
    try:
        for _ in range(args.warmup):
            if STOP.exists():
                return 0
            await asyncio.sleep(1)
        last_crowding = None
        while not STOP.exists():
            began = time.monotonic()
            refresh = last_crowding is None or began - last_crowding >= 3600
            try:
                health = await asyncio.to_thread(scan, symbols, refresh)
                if refresh and health.get('crowding_ready') == len(symbols):
                    last_crowding = began
            except Exception as exc:
                health = publish('błąd cyklu', symbols, [f'{type(exc).__name__}: {exc}'])
            if args.once:
                return 1 if health['errors'] or health.get('of_ready', 0) != len(symbols) else 0
            while not STOP.exists() and time.monotonic() - began < args.interval:
                await asyncio.sleep(1)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        for state in states.values():
            state.connection_ok = False
            writer.atomic_dump(state.symbol, state.snapshot())


def main():
    global STALE_AFTER_SEC
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--symbols', default='BTC,ETH,SOL,AVAX')
    parser.add_argument('--interval', type=int, default=180)
    parser.add_argument('--warmup', type=int, default=20)
    parser.add_argument('--once', action='store_true')
    parser.add_argument('--status', action='store_true')
    parser.add_argument('--stop', action='store_true')
    args = parser.parse_args()
    if args.status:
        print(json.dumps(checked_health(json.loads(HEALTH.read_text(encoding='utf-8'))),
                         ensure_ascii=True, indent=2) if HEALTH.exists() else 'Jeszcze nie uruchomiono.')
        return 0
    if args.stop:
        STATE.mkdir(parents=True, exist_ok=True)
        STOP.write_text('stop', encoding='utf-8')
        print('Zlecono zatrzymanie po biezacym cyklu.')
        return 0
    args.symbols = list(dict.fromkeys(s.strip().upper() for s in args.symbols.split(',') if s.strip()))
    if not args.symbols or len(args.symbols) > 12 or any(not s.isalnum() for s in args.symbols):
        parser.error('Podaj od 1 do 12 symboli, np. BTC,ETH,SOL,AVAX')
    if args.interval < 180 or args.warmup < 10:
        parser.error('Minimalny odstep 180 s, rozgrzewka 10 s.')
    STALE_AFTER_SEC = max(600, args.interval * 2)
    # Lokalny bind bez listen: blokada drugiej kopii, bez serwera HTTP.
    try:
        guard = acquire_guard()
    except OSError:
        print('Skaner jest juz uruchomiony lub port blokady 47631 jest zajety.')
        return 2
    configure(args.symbols)
    STATE.mkdir(parents=True, exist_ok=True)
    STOP.unlink(missing_ok=True)
    code = 0
    errors = []
    try:
        code = asyncio.run(run(args)) or 0
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        errors = [f'{type(exc).__name__}: {exc}']
        code = 1
    finally:
        publish('zatrzymany' if not errors else 'błąd uruchomienia', args.symbols, errors)
        guard.close()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
