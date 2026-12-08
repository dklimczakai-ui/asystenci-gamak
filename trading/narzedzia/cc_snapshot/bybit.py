"""Warstwa 1 — DANE. Publiczne API Bybit v5 (bez kluczy, tylko odczyt).

Zasada: brak danych lub błąd API = wyjątek DataError. Nic nie zgadujemy.
Świece zwracane rosnąco jako krotki (ts_ms, open, high, low, close, volume).
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request

BASE = "https://api.bybit.com"
UA = "cc-snapshot/1.0"
INTERVAL_MS = {
    "1": 60_000, "3": 180_000, "5": 300_000, "15": 900_000, "30": 1_800_000,
    "60": 3_600_000, "120": 7_200_000, "240": 14_400_000, "360": 21_600_000,
    "720": 43_200_000, "D": 86_400_000, "W": 604_800_000,
}


class DataError(RuntimeError):
    pass


def _get(path: str, params: dict, retries: int = 2, timeout: int = 15) -> dict:
    url = f"{BASE}{path}?{urllib.parse.urlencode(params)}"
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = json.loads(r.read().decode("utf-8"))
            if data.get("retCode") != 0:
                raise DataError(f"{path}: retCode={data.get('retCode')} {data.get('retMsg')}")
            return data["result"]
        except DataError:
            raise
        except Exception as e:  # sieć, timeout, JSON
            last = e
            time.sleep(1.0 + attempt)
    raise DataError(f"{path}: {type(last).__name__}: {last}")


def klines(symbol: str, interval: str, start_ms: int, end_ms: int,
           category: str = "linear") -> list[tuple]:
    """Wszystkie świece z [start_ms, end_ms], z paginacją (max 1000 na zapytanie)."""
    step = INTERVAL_MS[interval]
    out: dict[int, tuple] = {}
    cur_end = end_ms
    while cur_end >= start_ms:
        res = _get("/v5/market/kline", {"category": category, "symbol": symbol,
                                         "interval": interval, "start": start_ms,
                                         "end": cur_end, "limit": 1000})
        rows = res.get("list") or []
        if not rows:
            break
        for x in rows:
            ts = int(x[0])
            if start_ms <= ts <= end_ms:
                out[ts] = (ts, float(x[1]), float(x[2]), float(x[3]), float(x[4]), float(x[5]))
        oldest = min(int(x[0]) for x in rows)
        if oldest <= start_ms or len(rows) < 1000:
            break
        cur_end = oldest - step
    if not out:
        raise DataError(f"kline {symbol} {interval}: brak danych")
    return [out[k] for k in sorted(out)]


def open_interest(symbol: str, interval: str = "1h", limit: int = 200,
                  category: str = "linear") -> list[tuple]:
    """(ts_ms, oi) rosnąco. interval: 5min/15min/30min/1h/4h/1d."""
    res = _get("/v5/market/open-interest", {"category": category, "symbol": symbol,
                                             "intervalTime": interval, "limit": limit})
    rows = res.get("list") or []
    if not rows:
        raise DataError(f"open-interest {symbol}: brak danych")
    return sorted((int(x["timestamp"]), float(x["openInterest"])) for x in rows)


def funding(symbol: str, limit: int = 30, category: str = "linear") -> list[tuple]:
    """(ts_ms, rate) rosnąco."""
    res = _get("/v5/market/funding/history", {"category": category, "symbol": symbol,
                                               "limit": limit})
    rows = res.get("list") or []
    if not rows:
        raise DataError(f"funding {symbol}: brak danych")
    return sorted((int(x["fundingRateTimestamp"]), float(x["fundingRate"])) for x in rows)


def ticker(symbol: str, category: str = "linear") -> dict:
    res = _get("/v5/market/tickers", {"category": category, "symbol": symbol})
    rows = res.get("list") or []
    if not rows:
        raise DataError(f"ticker {symbol}: brak danych")
    return rows[0]


def instrument(symbol: str, category: str = "linear") -> dict:
    res = _get("/v5/market/instruments-info", {"category": category, "symbol": symbol})
    rows = res.get("list") or []
    if not rows:
        raise DataError(f"instrument {symbol}: nie istnieje")
    return rows[0]
