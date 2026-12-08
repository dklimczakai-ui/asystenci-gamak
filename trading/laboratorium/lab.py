"""Reproducible paper research. Public market data only; no exchange order API."""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import math
import os
import time
from pathlib import Path
from datetime import datetime, timezone
from dataclasses import dataclass, asdict
import requests
import numpy as np
import pandas as pd
from strategies import STRATEGIES, add_indicators, align_btc_regime

ROOT = Path(__file__).resolve().parent
BAR = 14400
SYMBOLS = ['BTC', 'ETH', 'SOL', 'AVAX']

def now():
    return datetime.now(timezone.utc).isoformat()

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def save(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    temp.write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    for attempt in range(6):
        try:
            os.replace(temp, path)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(.15 * (attempt + 1))

def get(endpoint, **params):
    for attempt in range(4):
        try:
            r = requests.get('https://api.gateio.ws/api/v4/futures/usdt/' + endpoint,
                             params=params, timeout=30)
            r.raise_for_status()
            result = r.json()
            if not isinstance(result, list):
                raise ValueError('Unexpected Gate response')
            return result
        except (requests.RequestException, ValueError):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)

def validate_bars(df, start, end):
    expected = list(range(start, end, BAR))
    if df['t'].tolist() != expected:
        raise ValueError('Missing, duplicate or unclosed candles')
    values = df[['open','high','low','close','volume']].to_numpy()
    if not np.isfinite(values).all() or (df[['open','high','low','close']] <= 0).any().any():
        raise ValueError('Invalid prices')
    if (df.volume < 0).any() or (df.high < df[['open','close','low']].max(axis=1)).any() or (df.low > df[['open','close']].min(axis=1)).any():
        raise ValueError('Invalid OHLCV')

def fetch():
    end = int(time.time()) // BAR * BAR
    start = end - 175 * 86400
    warmup = start - 240 * BAR
    dest = ROOT / 'data' / str(end)
    if (dest / 'manifest.json').exists():
        print('Existing immutable data:', dest)
        return dest
    dest.mkdir(parents=True, exist_ok=True)
    checksums, coverage = {}, {}
    for symbol in SYMBOLS:
        candles = {}
        for lo in range(warmup, end, 1000 * BAR):
            hi = min(end, lo + 1000 * BAR)
            for r in get('candlesticks', contract=symbol+'_USDT', interval='4h', **{'from':lo,'to':hi-1}):
                t = int(r['t'])
                if lo <= t < hi:
                    candles[t] = dict(t=t, open=float(r['o']), high=float(r['h']), low=float(r['l']), close=float(r['c']), volume=float(r['v']))
        df = pd.DataFrame([candles[t] for t in sorted(candles)])
        validate_bars(df, warmup, end)
        funding = {}
        for lo in range(start-86400, end, 14*86400):
            hi = min(end, lo+14*86400)
            rows = get('funding_rate', contract=symbol+'_USDT', limit=1000, **{'from':lo,'to':hi-1})
            if len(rows) >= 1000:
                raise ValueError('Funding page may be truncated')
            for r in rows:
                t, rate = int(r['t']), float(r['r'])
                if not math.isfinite(rate):
                    raise ValueError('Invalid funding rate')
                if lo <= t < hi:
                    funding[t] = rate
        ft = sorted(funding)
        if not ft or ft[0] > start or end-ft[-1] > 12*3600 or max(np.diff(ft), default=0) > 12*3600:
            raise ValueError('Funding coverage incomplete for '+symbol)
        df.to_csv(dest / (symbol+'.csv'), index=False)
        save(dest / (symbol+'_funding.json'), [{'t':t,'r':funding[t]} for t in ft])
        for file in (symbol+'.csv', symbol+'_funding.json'):
            checksums[file] = digest(dest/file)
        coverage[symbol] = {'candles':len(df), 'funding_events':len(ft), 'first_funding':ft[0], 'last_funding':ft[-1]}
        print(symbol, coverage[symbol], flush=True)
    save(dest/'manifest.json', {'source':'Gate USDT perpetual public API', 'created_at':now(),
         'start':start,'end':end,'warmup_start':warmup,'bar_seconds':BAR,'sha256':checksums,'coverage':coverage})
    return dest

@dataclass(frozen=True)
class Params:
    atr_mult: float
    rr: float
    max_hold: int

@dataclass(frozen=True)
class Costs:
    fee_bps: float = 6.0
    slippage_bps: float = 3.0

GRID = [Params(1.5,2,12), Params(1.5,3,18), Params(2,2,18)]

def simulate(df, funding, symbol, strategy, params, costs, start, end, signal_fn=None):
    """One position per symbol/strategy. No entries whose full horizon crosses a split."""
    fn = signal_fn or STRATEGIES[strategy]
    records = []
    i = max(220, int(df.t.searchsorted(start))-1)
    slip, fee = costs.slippage_bps/10000, costs.fee_bps/10000
    while i+params.max_hold < len(df):
        entry_i = i+1
        if int(df.iloc[entry_i+params.max_hold-1].t)+BAR > end:
            break
        row = df.iloc[i]
        direction = fn(df, i)
        stop = None
        if isinstance(direction, tuple):  # (kierunek, stop strukturalny) — hipotezy CC
            direction, stop = direction
        if direction not in ('LONG','SHORT') or not np.isfinite(row.atr14) or row.atr14 <= 0:
            i += 1
            continue
        sign = 1 if direction == 'LONG' else -1
        entry_t = int(df.iloc[entry_i].t)
        if entry_t < start:
            i += 1
            continue
        entry = float(df.iloc[entry_i]['open'])*(1+sign*slip)
        risk = float(row.atr14)*params.atr_mult if stop is None else sign*(entry-float(stop))
        if not risk > 0:  # wejście już za stopem (luka) = brak transakcji
            i += 1
            continue
        sl, tp = entry-sign*risk, entry+sign*risk*params.rr
        if min(sl,tp) <= 0:
            i += 1
            continue
        outcome = 'TIME'
        exit_raw = None
        gap = False
        for j in range(entry_i, entry_i+params.max_hold):
            bar = df.iloc[j]
            o,h,l = float(bar.open),float(bar.high),float(bar.low)
            # Stop gaps fill at open; target gaps receive only the target price.
            if (sign == 1 and o <= sl) or (sign == -1 and o >= sl):
                exit_raw, outcome, gap = o, 'SL_GAP', True
            elif (sign == 1 and o >= tp) or (sign == -1 and o <= tp):
                exit_raw, outcome, gap = tp, 'TP_GAP', True
            elif (sign == 1 and l <= sl) or (sign == -1 and h >= sl):
                exit_raw, outcome = sl, 'SL'
            elif (sign == 1 and h >= tp) or (sign == -1 and l <= tp):
                exit_raw, outcome = tp, 'TP'
            if exit_raw is not None:
                break
        if exit_raw is None:
            exit_raw = float(df.iloc[j]['close'])
        exit_price = exit_raw*(1-sign*slip)
        exit_open = int(df.iloc[j].t)
        exit_t = exit_open if gap else exit_open+BAR
        funding_cost = 0.0
        for f in funding:
            if entry_t < f['t'] <= exit_t:
                # Intrabar exit time unknown: charge possible debits, exclude uncertain credits.
                debit = sign*f['r']
                if debit < 0 and not gap and outcome != 'TIME' and f['t'] >= exit_open:
                    continue
                k = min(int(df.t.searchsorted(f['t'], side='right'))-1, j)
                funding_cost += debit*float(df.iloc[k]['open'])/risk
        fees_r = fee*(entry+exit_price)/risk
        gross = sign*(exit_price-entry)/risk
        records.append({'strategy':strategy,'symbol':symbol,'direction':direction,
            'signal_t':int(row.t)+BAR,'entry_t':entry_t,'exit_t':exit_t,'entry':entry,'exit':exit_price,
            'risk':risk,'sl':sl,'tp':tp,'outcome':outcome,'gross_after_slippage_r':gross,
            'fees_r':fees_r,'funding_r':funding_cost,'net_r':gross-fees_r-funding_cost})
        # Exit candle's close is available for the next signal.
        i = j
    return records

def metrics(trades):
    if not trades:
        return {'n':0,'net_r':0.0,'avg_r':None,'pf':None,'win_rate':None,'realized_dd_r':0.0}
    ordered = sorted(trades, key=lambda t:(t['exit_t'],t['symbol']))
    pnl = [t['net_r'] for t in ordered]
    # Same-timestamp exits are simultaneous; don't invent their ordering.
    groups = {}
    for t in ordered:
        groups[t['exit_t']] = groups.get(t['exit_t'],0)+t['net_r']
    curve = np.r_[0.0, np.cumsum(list(groups.values()))]
    losses = -sum(p for p in pnl if p < 0)
    return {'n':len(pnl),'net_r':sum(pnl),'avg_r':float(np.mean(pnl)),
        'pf':sum(p for p in pnl if p>0)/losses if losses else None,
        'win_rate':sum(p>0 for p in pnl)/len(pnl),
        'realized_dd_r':float(max(np.maximum.accumulate(curve)-curve))}

def eligible(m, min_n):
    return m['n'] >= min_n and m['avg_r'] > 0 and m['pf'] is not None and m['pf'] >= 1.2

def rank_key(row):
    m = row['validation']
    return (row['validation_pass'], m['n']>0, m['avg_r'] if m['n'] else -1e99)

def dashboard(report, path):
    rows = ''
    for r in report['ranking']:
        m,h = r['validation'],r.get('holdout')
        rows += '<tr>'+''.join('<td>'+html.escape(str(v))+'</td>' for v in [r['strategy'],m['n'],round(m['net_r'],3),round(m['realized_dd_r'],3),r['status'],h['n'] if h else '—',round(h['net_r'],3) if h else '—'])+'</tr>'
    payload = html.escape(json.dumps(report['spec'], indent=2,ensure_ascii=False))
    page = '''<!doctype html><html lang="pl"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Laboratorium strategii</title><style>body{background:#111827;color:#e5e7eb;font:16px system-ui;max-width:1200px;margin:40px auto;padding:0 20px}h1{color:#67e8f9}td,th{padding:12px;border-bottom:1px solid #374151;text-align:left}table{border-collapse:collapse;width:100%}a{color:#67e8f9}.card{background:#1f2937;padding:20px;margin:18px 0;border-radius:12px}pre{white-space:pre-wrap}.table{overflow:auto}</style><h1>Laboratorium strategii · PAPER</h1>'''
    page += '<p>Raport: '+html.escape(report['created_at'])+' · Eksperyment '+report['run_id']+'</p>'
    page += '<div class="card"><b>Wynik:</b> '+html.escape(report['conclusion'])+'</div>'
    page += '<div class="table"><table><tr><th>Strategia</th><th>N walidacji</th><th>Netto R</th><th>DD R</th><th>Status</th><th>N holdout</th><th>Holdout R</th></tr>'+rows+'</table></div>'
    page += '<div class="card">R = początkowe ryzyko pojedynczej transakcji. Suma R i DD zamkniętych transakcji nie są stopą zwrotu ani obsunięciem portfela. Równoczesne pozycje nie mają wspólnego limitu kapitału. Parametry wybrane na treningu; holdout otwierany wyłącznie finalistom. Progi są filtrem badawczym, nie dowodem przewagi.</div>'
    page += '<p><a href="../../PANEL.html">Status obserwatora Jev</a> · <a href="../../../skaner-local/PANEL.html">Skaner paper</a> · <a href="report.json">Pełny raport JSON</a></p>'
    page += '<details><summary>Założenia, okresy i koszty</summary><pre>'+payload+'</pre></details></html>'
    path.write_text(page, encoding='utf-8')

CC_GRID = [Params(0,1.5,12), Params(0,2.5,12), Params(0,2.0,18)]

def run(dataset, zestaw='bazowy'):
    dataset = Path(dataset)
    if zestaw != 'bazowy':
        from cc_strategies import CC_SETS
        strategies, prepare, hypothesis = CC_SETS[zestaw]
        grid = CC_GRID
    else:
        strategies, grid, prepare = STRATEGIES, GRID, None
    manifest = json.loads((dataset/'manifest.json').read_text(encoding='utf-8'))
    for name, checksum in manifest['sha256'].items():
        if digest(dataset/name) != checksum:
            raise ValueError('Data checksum mismatch: '+name)
    start,end = manifest['start'],manifest['end']
    bars = (end-start)//BAR
    split1,split2 = start+int(bars*.6)*BAR,start+int(bars*.8)*BAR
    spec = {'version':1,'symbols':SYMBOLS,'strategies':list(strategies),'grid':[asdict(p) for p in grid],
        'costs':asdict(Costs()),'stress_costs':asdict(Costs(slippage_bps=10)),
        'cost_basis':'Assumed 6 bps taker per side, 3 bps adverse slippage per side; verify own venue fee tier. Stress: 10 bps slippage.',
        'funding_method':'Actual Gate rates; 4h open price proxy for mark. Conservative uncertain-exit funding debit; omit uncertain credit.',
        'train':[start,split1],'validation':[split1,split2],'holdout':[split2,end],
        'gates':{'train_min_n':30,'validation_min_n':20,'holdout_min_n':20,'min_pf':1.2,'stress_net_positive':True},
        'holdout_policy':'Only validation finalists; freeze selection before accessing holdout. Do not tune after reading holdout.',
        'data_sha256':digest(dataset/'manifest.json'),
        'code_sha256':{n:digest(ROOT/n) for n in ['lab.py','strategies.py']}}
    if zestaw != 'bazowy':
        cc = ROOT.parent/'narzedzia'/'cc_snapshot'
        spec['zestaw'] = zestaw
        spec['hypothesis'] = hypothesis
        spec['risk_basis'] = 'Structural stop from signal (setup extreme to trigger); grid atr_mult unused.'
        spec['code_sha256'].update({'cc_strategies.py':digest(ROOT/'cc_strategies.py'),
            'cc_snapshot/sequence.py':digest(cc/'sequence.py'),'cc_snapshot/cechy.py':digest(cc/'cechy.py')})
    run_id = hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest()[:16]
    out = ROOT/'runs'/run_id
    if (out/'report.json').exists():
        print('Immutable existing report:', out/'index.html')
        return out
    out.mkdir(parents=True,exist_ok=True)
    save(out/'preregistered.json',spec)
    raw = {s:pd.read_csv(dataset/(s+'.csv')) for s in SYMBOLS}
    for s,df in raw.items():
        validate_bars(df,manifest['warmup_start'],end)
        df['ts'] = pd.to_datetime(df.t,unit='s',utc=True)
    funding = {s:json.loads((dataset/(s+'_funding.json')).read_text()) for s in SYMBOLS}
    def frames(cutoff):
        # Holdout candles aren't passed to indicator calculation during selection.
        f = {s:add_indicators(d[d.t<cutoff].copy().reset_index(drop=True)) for s,d in raw.items()}
        if prepare:
            f = {s:prepare(d) for s,d in f.items()}
        return {s:align_btc_regime(d,f['BTC']) for s,d in f.items()}
    def evaluate(fs, name, p, lo,hi,costs=Costs()):
        return [t for s,df in fs.items() for t in simulate(df,funding[s],s,name,p,costs,lo,hi,signal_fn=strategies[name])]
    train_frames, val_frames = frames(split1),frames(split2)
    trials, ranking = [],[]
    for name in strategies:
        attempts = []
        for p in grid:
            ts = evaluate(train_frames,name,p,start,split1)
            m = metrics(ts)
            trial = {'strategy':name,'params':asdict(p),'train':m,'train_pass':eligible(m,30)}
            attempts.append((trial,p)); trials.append(trial)
        best,p = max(attempts,key=lambda x:(x[0]['train_pass'],x[0]['train']['n']>=30,x[0]['train']['avg_r'] if x[0]['train']['n'] else -1e99))
        ts = evaluate(val_frames,name,p,split1,split2)
        stress = evaluate(val_frames,name,p,split1,split2,Costs(slippage_bps=10))
        m,sm = metrics(ts),metrics(stress)
        passed = best['train_pass'] and eligible(m,20) and sm['n']>=20 and sm['net_r']>0
        row = {**best,'validation':m,'stress_validation':sm,'validation_pass':passed,
               'status':'FINALISTA' if passed else 'ODRZUCONA / ZA MAŁA PRÓBA'}
        ranking.append(row)
        save(out/(name+'_validation_trades.json'),ts)
        print(name, 'validation',m,flush=True)
    ranking.sort(key=rank_key, reverse=True)
    save(out/'all_trials.json',trials)
    frozen = {'created_at':now(),'ranking':ranking,'finalists':[r['strategy'] for r in ranking if r['validation_pass']]}
    frozen_path = out/'selection_before_holdout.json'
    if frozen_path.exists():
        previous = json.loads(frozen_path.read_text(encoding='utf-8'))
        if previous['ranking'] != ranking:
            raise ValueError('Frozen selection differs; refusing holdout')
    else:
        save(frozen_path,frozen)
    if frozen['finalists']:
        final_frames = frames(end)
        for row in ranking:
            if not row['validation_pass']:
                continue
            p = Params(**row['params'])
            ts = evaluate(final_frames,row['strategy'],p,split2,end)
            hs = evaluate(final_frames,row['strategy'],p,split2,end,Costs(slippage_bps=10))
            row['holdout'],row['stress_holdout'] = metrics(ts),metrics(hs)
            ok = eligible(row['holdout'],20) and row['stress_holdout']['n']>=20 and row['stress_holdout']['net_r']>0
            row['status'] = 'DO TESTU FORWARD PAPER' if ok else 'ODRZUCONA W HOLDOUT'
            save(out/(row['strategy']+'_holdout_trades.json'),ts)
    winners = [r['strategy'] for r in ranking if r['status']=='DO TESTU FORWARD PAPER']
    conclusion = ('Kandydaci do osobnego testu forward paper: '+', '.join(winners)) if winners else 'Brak strategii spełniającej wszystkie progi. Zbieramy kolejne dane; brak awansu.'
    report = {'created_at':now(),'run_id':run_id,'spec':spec,'ranking':ranking,'conclusion':conclusion,
              'selection_sha256':digest(frozen_path),'holdout_opened':bool(frozen['finalists'])}
    save(out/'report.json',report)
    dashboard(report,out/'index.html')
    save(ROOT/('latest.json' if zestaw == 'bazowy' else 'latest_'+zestaw+'.json'),{'run_id':run_id,'report':'runs/'+run_id+'/report.json'})
    print(conclusion, '\n', out/'index.html',flush=True)
    return out

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command',choices=['fetch','run','refresh'])
    parser.add_argument('--dataset',type=Path)
    parser.add_argument('--zestaw',choices=['bazowy','cc','cc_sfp','cc_sfp_htf'],default='bazowy')
    args = parser.parse_args()
    if args.command == 'fetch':
        fetch()
    else:
        data = fetch() if args.command == 'refresh' else args.dataset
        if data is None:
            data = sorted((ROOT/'data').glob('*/manifest.json'))[-1].parent
        run(data, args.zestaw)
