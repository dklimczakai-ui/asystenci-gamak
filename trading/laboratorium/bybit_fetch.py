"""Długa historia Bybit (perp USDT) w formacie zbioru laboratorium.

python -B bybit_fetch.py --start 2022-01-01 --end-ts 1779278400
Tworzy data/bybit_<start>_<end>/ z <SYM>.csv (t, open, high, low, close, volume),
<SYM>_funding.json i manifest.json z sumami SHA-256 — tak jak lab.fetch() dla Gate,
więc lab.py run --dataset ... działa bez zmian. Dane publiczne, bez kluczy.
"""
from __future__ import annotations

import argparse
import datetime as dt
import math
import time

import pandas as pd
import requests

import lab

BASE = "https://api.bybit.com/v5/market/"


def get(endpoint: str, **params) -> list:
    for attempt in range(5):
        try:
            r = requests.get(BASE + endpoint, params=params, timeout=30,
                             headers={"User-Agent": "lab-research/1.0"})
            r.raise_for_status()
            data = r.json()
            if data.get("retCode") != 0:
                raise ValueError(f"{endpoint}: {data.get('retCode')} {data.get('retMsg')}")
            return data["result"]["list"]
        except (requests.RequestException, ValueError):
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def klines(symbol: str, start: int, end: int) -> pd.DataFrame:
    """Świece 4h z [start, end) w sekundach."""
    rows: dict[int, dict] = {}
    cur = (end - lab.BAR) * 1000
    while True:
        batch = get("kline", category="linear", symbol=symbol, interval="240",
                    start=start * 1000, end=cur, limit=1000)
        if not batch:
            break
        for x in batch:
            t = int(x[0]) // 1000
            if start <= t < end:
                rows[t] = dict(t=t, open=float(x[1]), high=float(x[2]), low=float(x[3]),
                               close=float(x[4]), volume=float(x[5]))
        oldest = min(int(x[0]) for x in batch)
        if oldest <= start * 1000 or len(batch) < 1000:
            break
        cur = oldest - lab.BAR * 1000
        time.sleep(0.12)
    return pd.DataFrame([rows[t] for t in sorted(rows)])


def funding(symbol: str, start: int, end: int) -> dict:
    out: dict[int, float] = {}
    cur = end * 1000
    while True:
        batch = get("funding/history", category="linear", symbol=symbol,
                    startTime=start * 1000, endTime=cur, limit=200)
        if not batch:
            break
        for x in batch:
            t, r = int(x["fundingRateTimestamp"]) // 1000, float(x["fundingRate"])
            if not math.isfinite(r):
                raise ValueError("Invalid funding rate")
            if start <= t < end:
                out[t] = r
        oldest = min(int(x["fundingRateTimestamp"]) for x in batch)
        if oldest <= start * 1000 or len(batch) < 200:
            break
        cur = oldest - 1
        time.sleep(0.12)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2022-01-01")
    ap.add_argument("--end-ts", type=int, required=True, help="koniec (s UTC), wyrównany do 4h")
    a = ap.parse_args()
    start = int(dt.datetime.fromisoformat(a.start).replace(tzinfo=dt.timezone.utc).timestamp())
    end = a.end_ts // lab.BAR * lab.BAR
    warmup = start - 240 * lab.BAR
    dest = lab.ROOT / "data" / f"bybit_{start}_{end}"
    if (dest / "manifest.json").exists():
        print("Existing immutable data:", dest)
        return
    dest.mkdir(parents=True, exist_ok=True)
    checksums, coverage = {}, {}
    for sym in lab.SYMBOLS:
        df = klines(sym + "USDT", warmup, end)
        lab.validate_bars(df, warmup, end)
        f = funding(sym + "USDT", start - 86400, end)
        ft = sorted(f)
        if not ft or ft[0] > start or end - ft[-1] > 12 * 3600 or \
                max((b - a_ for a_, b in zip(ft, ft[1:])), default=0) > 12 * 3600:
            raise ValueError("Funding coverage incomplete for " + sym)
        df.to_csv(dest / (sym + ".csv"), index=False)
        lab.save(dest / (sym + "_funding.json"), [{"t": t, "r": f[t]} for t in ft])
        for file in (sym + ".csv", sym + "_funding.json"):
            checksums[file] = lab.digest(dest / file)
        coverage[sym] = {"candles": len(df), "funding_events": len(ft), "first_funding": ft[0],
                         "last_funding": ft[-1]}
        print(sym, coverage[sym], flush=True)
    lab.save(dest / "manifest.json", {"source": "Bybit USDT perpetual public API (v5)",
             "created_at": lab.now(), "start": start, "end": end, "warmup_start": warmup,
             "bar_seconds": lab.BAR, "sha256": checksums, "coverage": coverage})
    print(dest)


if __name__ == "__main__":
    main()
