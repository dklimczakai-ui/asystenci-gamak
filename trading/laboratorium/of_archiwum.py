"""Order flow z publicznego archiwum transakcji Bybit → świece 1m z deltą + OI 5m.

Źródło: https://public.bybit.com/trading/<SYM>/<SYM><YYYY-MM-DD>.csv.gz (każda transakcja,
pole side = strona agresora/takera). Dane publiczne, bez kluczy, bez zleceń.

python -B of_archiwum.py --od 2025-11-11 --do 2026-11-10            (wszystkie 4 symbole)
python -B of_archiwum.py --od ... --do ... --symbole BTC --procesy 1
python -B of_archiwum.py --status

Wynik: data/of/<SYM>/<YYYY-MM-DD>.parquet (1440 świec 1m) i data/of/<SYM>/oi_5m.parquet.
Surowy plik dnia jest kasowany po przetworzeniu. Dzień już zapisany jest pomijany (wznawianie).
Dzień z błędem trafia do status.json jako 'bledy' — nie jest niczym uzupełniany.

Kolumny świecy 1m (t = początek minuty, s UTC):
  open high low close  volume (base) notional (USDT)  n_trades
  buy_vol sell_vol delta (base, taker kupuje − sprzedaje)  buy_usd sell_usd delta_usd
  big100k_buy_usd big100k_sell_usd big1m_buy_usd big1m_sell_usd  (zlecenia agresora ≥ próg)
  max_buy_order_usd max_sell_order_usd
Walidacja 11.11.2026 (SOL 10.11): close i wolumen = świece 1m Bybit w 1440/1440 minut; open/high/low
też 1440/1440 po przyjęciu konwencji Bybit (open świecy = close poprzedniej). Tu open = pierwsza
transakcja minuty (jak footprint w ATAS).
„Zlecenie agresora” = transakcje z identycznym znacznikiem czasu i stroną (fill jednego
zlecenia rynkowego rozbity na wiele transakcji). To przybliżenie — opisane, nie ukryte.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import tempfile
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "of"
ARCH = "https://public.bybit.com/trading/{s}/{s}{d}.csv.gz"
SYMBOLS = ["BTC", "ETH", "SOL", "AVAX"]
BIG = (100_000, 1_000_000)
UA = {"User-Agent": "lab-research/1.0"}


def log(msg: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    line = f"{dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')} {msg}"
    with open(OUT / "postep.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def aggregate(tr: pd.DataFrame) -> pd.DataFrame:
    """tr: kolumny timestamp (s, float), side ('Buy'/'Sell'), size, price, foreignNotional.
    Kolejność wierszy = kolejność transakcji w pliku (rosnąco w czasie)."""
    tr = tr.reset_index(drop=True)
    t = (np.floor(tr["timestamp"].to_numpy() / 60) * 60).astype(np.int64)
    buy = (tr["side"] == "Buy").to_numpy()
    size = tr["size"].to_numpy(dtype=float)
    usd = tr["foreignNotional"].to_numpy(dtype=float)
    df = pd.DataFrame({"t": t, "price": tr["price"].to_numpy(dtype=float), "size": size, "usd": usd,
                       "buy_vol": np.where(buy, size, 0.0), "sell_vol": np.where(buy, 0.0, size),
                       "buy_usd": np.where(buy, usd, 0.0), "sell_usd": np.where(buy, 0.0, usd)})
    g = df.groupby("t", sort=True)
    bars = pd.DataFrame({
        "open": g["price"].first(), "high": g["price"].max(), "low": g["price"].min(),
        "close": g["price"].last(), "volume": g["size"].sum(), "notional": g["usd"].sum(),
        "n_trades": g["size"].count(), "buy_vol": g["buy_vol"].sum(), "sell_vol": g["sell_vol"].sum(),
        "buy_usd": g["buy_usd"].sum(), "sell_usd": g["sell_usd"].sum(),
    })
    bars["delta"] = bars["buy_vol"] - bars["sell_vol"]
    bars["delta_usd"] = bars["buy_usd"] - bars["sell_usd"]
    # zlecenia agresora: ten sam znacznik czasu i strona
    orders = pd.DataFrame({"ts": tr["timestamp"].to_numpy(), "buy": buy, "usd": usd, "t": t})
    o = orders.groupby(["ts", "buy"], sort=False).agg(usd=("usd", "sum"), t=("t", "first")).reset_index()
    for side, lab in ((True, "buy"), (False, "sell")):
        os_ = o[o["buy"] == side]
        gm = os_.groupby("t")["usd"]
        bars[f"max_{lab}_order_usd"] = gm.max()
        for thr in BIG:
            name = f"big{thr // 1000}k_{lab}_usd" if thr < 1_000_000 else f"big{thr // 1_000_000}m_{lab}_usd"
            bars[name] = os_[os_["usd"] >= thr].groupby("t")["usd"].sum()
    bars = bars.fillna(0.0)
    bars.index.name = "t"
    return bars.reset_index()


def full_day(bars: pd.DataFrame, day_start: int) -> pd.DataFrame:
    """Uzupełnia minuty bez transakcji (OHLC = poprzedni close, wolumeny 0). Brak transakcji ≠ brak danych."""
    idx = pd.Index(np.arange(day_start, day_start + 86400, 60, dtype=np.int64), name="t")
    b = bars.set_index("t").reindex(idx)
    missing = b["close"].isna()
    b["close"] = b["close"].ffill()
    for c in ("open", "high", "low"):
        b[c] = b[c].fillna(b["close"])
    b = b.fillna(0.0)
    b["bez_transakcji"] = missing.to_numpy()
    return b.reset_index()


def process_day(sym: str, day: str) -> str:
    dest = OUT / sym / f"{day}.parquet"
    if dest.exists():
        return "pominięty"
    dest.parent.mkdir(parents=True, exist_ok=True)
    url = ARCH.format(s=sym + "USDT", d=day)
    last = None
    for attempt in range(4):
        tmp = None
        try:
            with requests.get(url, stream=True, timeout=60, headers=UA) as r:
                if r.status_code == 404:
                    raise FileNotFoundError(f"404 {url}")
                r.raise_for_status()
                fd, tmp = tempfile.mkstemp(suffix=".csv.gz", dir=OUT)
                with os.fdopen(fd, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            tr = pd.read_csv(tmp, usecols=["timestamp", "side", "size", "price", "foreignNotional"])
            ds = int(dt.datetime.fromisoformat(day).replace(tzinfo=dt.timezone.utc).timestamp())
            ts = tr["timestamp"].to_numpy()
            if len(tr) == 0 or ts.min() < ds or ts.max() >= ds + 86400:
                raise ValueError("transakcje poza dniem pliku albo pusty plik")
            if not np.all(np.diff(ts) >= 0):  # zachowaj kolejność w obrębie równych znaczników
                tr = tr.sort_values("timestamp", kind="mergesort")
            bars = full_day(aggregate(tr), ds)
            part = dest.with_suffix(".tmp")
            bars.to_parquet(part, index=False)
            os.replace(part, dest)
            return f"ok {len(tr)} transakcji"
        except FileNotFoundError as e:
            last = e
            break
        except Exception as e:  # sieć, uszkodzony plik
            last = e
            time.sleep(3 * (attempt + 1))
        finally:
            if tmp and os.path.exists(tmp):
                os.remove(tmp)
    raise RuntimeError(f"{sym} {day}: {type(last).__name__}: {last}")


def fetch_oi(sym: str, start: int, end: int) -> str:
    """OI co 5 min z API Bybit (paginacja kursorem), [start, end) w s."""
    dest = OUT / sym / "oi_5m.parquet"
    rows: dict[int, float] = {}
    cur_end = end * 1000 - 1
    while True:
        r = requests.get("https://api.bybit.com/v5/market/open-interest", headers=UA, timeout=30,
                         params={"category": "linear", "symbol": sym + "USDT", "intervalTime": "5min",
                                 "startTime": start * 1000, "endTime": cur_end, "limit": 200})
        r.raise_for_status()
        d = r.json()
        if d.get("retCode") != 0:
            raise ValueError(f"OI {sym}: {d.get('retMsg')}")
        lst = d["result"]["list"]
        if not lst:
            break
        for x in lst:
            t = int(x["timestamp"]) // 1000
            if start <= t < end:
                rows[t] = float(x["openInterest"])
        oldest = min(int(x["timestamp"]) for x in lst)
        if oldest <= start * 1000 or len(lst) < 200:
            break
        cur_end = oldest - 1
        time.sleep(0.1)
    df = pd.DataFrame({"t": sorted(rows), "oi": [rows[t] for t in sorted(rows)]})
    gaps = int((np.diff(df["t"].to_numpy()) > 300).sum()) if len(df) > 1 else 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(dest, index=False)
    return f"OI {sym}: {len(df)} punktów, luk {gaps}"


def days(od: str, do: str) -> list:
    a, b = dt.date.fromisoformat(od), dt.date.fromisoformat(do)
    return [(a + dt.timedelta(k)).isoformat() for k in range((b - a).days + 1)]


def worker(args) -> tuple:
    sym, day = args
    try:
        return sym, day, process_day(sym, day), None
    except Exception as e:
        return sym, day, None, str(e)


def status() -> dict:
    p = OUT / "status.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def save_status(st: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / "status.tmp"
    tmp.write_text(json.dumps(st, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, OUT / "status.json")


def run(od: str, do: str, syms: list, procs: int) -> None:
    jobs = [(s, d) for d in days(od, do) for s in syms]
    st = {"od": od, "do": do, "symbole": syms, "zadan": len(jobs), "gotowe": 0, "bledy": {},
          "start": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "pid": os.getpid(),
          "stan": "pracuje"}
    save_status(st)
    log(f"START {od}..{do} {syms} zadań {len(jobs)} procesów {procs}")
    with ProcessPoolExecutor(max_workers=procs) as ex:
        for sym, day, res, err in ex.map(worker, jobs):
            if err:
                st["bledy"][f"{sym} {day}"] = err
                log(f"BŁĄD {sym} {day}: {err}")
            else:
                st["gotowe"] += 1
                if res != "pominięty":
                    log(f"{sym} {day} {res}")
            st["ostatni"] = f"{sym} {day}"
            st["aktualizacja"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
            save_status(st)
    a = int(dt.datetime.fromisoformat(od).replace(tzinfo=dt.timezone.utc).timestamp())
    b = int(dt.datetime.fromisoformat(do).replace(tzinfo=dt.timezone.utc).timestamp()) + 86400
    for sym in syms:
        try:
            log(fetch_oi(sym, a, b))
        except Exception as e:
            st["bledy"][f"{sym} OI"] = str(e)
            log(f"BŁĄD OI {sym}: {e}")
    st["stan"] = "zakończone" if not st["bledy"] else "zakończone z błędami"
    st["koniec"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    save_status(st)
    log(f"KONIEC gotowe {st['gotowe']}/{st['zadan']}, błędów {len(st['bledy'])}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--od")
    ap.add_argument("--do")
    ap.add_argument("--symbole", default=",".join(SYMBOLS))
    ap.add_argument("--procesy", type=int, default=4)
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if a.status:
        st = status()
        print(json.dumps({k: v for k, v in st.items() if k != "bledy"}, ensure_ascii=False, indent=1))
        print("błędów:", len(st.get("bledy", {})))
        return
    if not (a.od and a.do):
        ap.error("podaj --od i --do")
    run(a.od, a.do, [s.strip().upper() for s in a.symbole.split(",")], a.procesy)


if __name__ == "__main__":
    main()
