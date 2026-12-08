"""Hipotezy metody Chart Champions dla laboratorium (H-CC-SEQ-1).

Specyfikacja zapisana z góry: trading/dane/strategie/2026-11-11_HIPOTEZA_cc_sequence.md
Sygnał zwraca (kierunek, stop) — stop strukturalny zamiast ATR. Cechy liczone tym samym
kodem co cc_snapshot (narzedzia/cc_snapshot), bez zaglądania w przyszłość.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

CC_DIR = Path(__file__).resolve().parents[1] / "narzedzia" / "cc_snapshot"
if str(CC_DIR) not in sys.path:
    sys.path.insert(0, str(CC_DIR))
import cechy as C          # noqa: E402
import sequence as Q       # noqa: E402

BAR_MS = 14_400_000
TRIGGER_WINDOW = 4      # świece na przeciwny price flip po sygnale
LOC_ATR = 0.5           # odległość ekstremum setupu od poziomu, w ATR14
LEVEL_KEYS = (("poprz_dzien", ("high", "low")), ("poprz_tydzien", ("high", "low")),
              ("poprz_miesiac", ("high", "low")), ("dzien", ("open",)),
              ("tydzien", ("open",)), ("miesiac", ("open",)))


def _daily_from_4h(candles: list) -> list:
    out: dict[int, list] = {}
    for c in candles:
        k = C.day_start(c[0])
        if k not in out:
            out[k] = list(c)
            out[k][0] = k
        else:
            x = out[k]
            x[2] = max(x[2], c[2]); x[3] = min(x[3], c[3]); x[4] = c[4]; x[5] += c[5]
    return [tuple(out[k]) for k in sorted(out)]


def levels_at(candles: list, k: int) -> list:
    """Poziomy CC znane po zamknięciu świecy k (tylko świece 0..k)."""
    now_ms = candles[k][0] + BAR_MS
    d1 = _daily_from_4h(candles[:k + 1])
    kl = C.key_levels(d1, now_ms)
    out = []
    for key, fields in LEVEL_KEYS:
        x = kl.get(key)
        if x:
            out += [x[f] for f in fields]
    return out


def _flip(c: list, t: int, bullish: bool) -> bool:
    if t < 5:
        return False
    if bullish:
        return c[t] > c[t - 4] and c[t - 1] < c[t - 5]
    return c[t] < c[t - 4] and c[t - 1] > c[t - 5]


def _signals(candles: list, atr: np.ndarray) -> dict:
    """Zwraca {wariant: {indeks_triggera: (kierunek, stop)}}."""
    r = Q.td_sequential(candles)
    h = [x[2] for x in candles]
    l = [x[3] for x in candles]
    c = [x[4] for x in candles]
    n = len(candles)
    out = {"cc_seq9": {}, "cc_seq9_loc": {}, "cc_seq13": {}}
    conflict = {k: set() for k in out}

    def put(name, t, val):
        # LONG i SHORT na tej samej świecy = brak sygnału
        if t in conflict[name]:
            return
        if t in out[name] and out[name][t][0] != val[0]:
            del out[name][t]
            conflict[name].add(t)
            return
        out[name][t] = val

    def trigger(k, bullish):
        for t in range(k + 1, min(n, k + 1 + TRIGGER_WINDOW)):
            if _flip(c, t, bullish):
                return t
        return None

    for side, bullish, direction in (("buy", True, "LONG"), ("sell", False, "SHORT")):
        s = r[side]
        nines = [k for k in range(n) if s["nine"][k]]
        for k in nines:
            if not (s["perf"][k] or (k and s["perf"][k - 1])):
                continue
            t = trigger(k, bullish)
            if t is None:
                continue
            start = k - 8
            stop = min(l[start:t + 1]) if bullish else max(h[start:t + 1])
            put("cc_seq9", t, (direction, stop))
            ext = min(l[start:k + 1]) if bullish else max(h[start:k + 1])
            a = atr[k]
            if np.isfinite(a) and a > 0:
                if any(abs(ext - lv) <= LOC_ATR * a for lv in levels_at(candles, k)):
                    put("cc_seq9_loc", t, (direction, stop))
        for k in range(n):
            if not s["thirteen"][k]:
                continue
            prev9 = [x for x in nines if x <= k]
            if not prev9:
                continue
            t = trigger(k, bullish)
            if t is None:
                continue
            start = prev9[-1] - 8
            stop = min(l[start:t + 1]) if bullish else max(h[start:t + 1])
            put("cc_seq13", t, (direction, stop))
    return out


def prepare(df: pd.DataFrame) -> pd.DataFrame:
    """Dodaje kolumny sygnałów CC. df: kolumny t (s), open/high/low/close/volume, atr14."""
    df = df.copy()
    candles = [(int(t) * 1000, o, h, lo, c, v) for t, o, h, lo, c, v in
               df[["t", "open", "high", "low", "close", "volume"]].itertuples(index=False)]
    sig = _signals(candles, df["atr14"].to_numpy())
    for name, events in sig.items():
        d = np.full(len(df), "", dtype=object)
        st = np.full(len(df), np.nan)
        for t, (direction, stop) in events.items():
            d[t], st[t] = direction, stop
        df[name + "_dir"] = d
        df[name + "_stop"] = st
    return df


def _sfp_signals(candles: list) -> dict:
    """H-CC-SFP-1. {wariant: {indeks: (kierunek, stop)}} — pierwsze dotknięcie poziomu,
    close z powrotem = SFP; close za poziomem = akceptacja (brak transakcji)."""
    n = len(candles)
    out = {"cc_sfp_pd": {}, "cc_sfp_pw": {}, "cc_sfp_swing": {}}
    d1 = _daily_from_4h(candles)
    day_idx = {c[0]: k for k, c in enumerate(d1)}
    # tygodnie z dziennych
    weeks: dict[int, list] = {}
    for c in d1:
        weeks.setdefault(C.week_start(c[0]), []).append(c)
    wk = {k: (max(c[2] for c in v), min(c[3] for c in v), len(v)) for k, v in weeks.items()}
    # swingi 1D: pivot znany, gdy dzień potw zamknięty
    pv = C.pivots(d1, 2)
    known_at: dict[int, list] = {}
    for p in pv:
        known_at.setdefault(d1[p["potw"]][0] + C.DAY, []).append(p)  # ms od którego znany

    def first_touch(name, key, level, i, c, side):
        """side 'R' = opór (high), 'S' = wsparcie (low). key = identyfikator poziomu w okresie."""
        if key in used:
            return None
        hit = c[2] > level if side == "R" else c[3] < level
        if not hit:
            return None
        used.add(key)
        back = c[4] < level if side == "R" else c[4] > level
        if not back:
            return None
        return ("SHORT", c[2]) if side == "R" else ("LONG", c[3])

    used: set = set()
    active_swings: list = []  # [poziom, typ, id]
    for i, c in enumerate(candles):
        ds = C.day_start(c[0])
        ws = C.week_start(c[0])
        sig = {k: [] for k in out}
        k = day_idx.get(ds)
        if k and d1[k - 1][0] == ds - C.DAY:
            pd_ = d1[k - 1]
            for side, lvl in (("R", pd_[2]), ("S", pd_[3])):
                r = first_touch("cc_sfp_pd", ("pd", ds, side), lvl, i, c, side)
                if r:
                    sig["cc_sfp_pd"].append(r)
        pw = wk.get(ws - C.WEEK)
        if pw and pw[2] == 7:
            for side, lvl in (("R", pw[0]), ("S", pw[1])):
                r = first_touch("cc_sfp_pw", ("pw", ws, side), lvl, i, c, side)
                if r:
                    sig["cc_sfp_pw"].append(r)
        for p in known_at.pop(ds, []) if ds in known_at else []:
            active_swings.append(p)
        still = []
        for p in active_swings:
            side = "R" if p["typ"] == "H" else "S"
            r = first_touch("cc_sfp_swing", ("sw", p["ts"], side), p["cena"], i, c, side)
            if r:
                sig["cc_sfp_swing"].append(r)
            if ("sw", p["ts"], side) not in used:
                still.append(p)
        active_swings = still
        for name, lst in sig.items():
            dirs = {x[0] for x in lst}
            if len(dirs) == 1:
                d = lst[0][0]
                stop = max(x[1] for x in lst) if d == "SHORT" else min(x[1] for x in lst)
                out[name][i] = (d, stop)
    return out


def _htf_filter(candles: list, events: dict) -> dict:
    """Zostawia sygnały zgodne z trendem struktury 1D po zamknięciu poprzedniego dnia."""
    d1 = _daily_from_4h(candles)
    trend = C.structure(d1, n=2)["trend_seria"]
    by_day = {c[0]: trend[k] for k, c in enumerate(d1)}
    out = {}
    for i, (d, stop) in events.items():
        t = by_day.get(C.day_start(candles[i][0]) - C.DAY)
        if (d == "LONG" and t == "wzrostowy") or (d == "SHORT" and t == "spadkowy"):
            out[i] = (d, stop)
    return out


def _fill(df: pd.DataFrame, sig: dict) -> pd.DataFrame:
    for name, events in sig.items():
        d = np.full(len(df), "", dtype=object)
        st = np.full(len(df), np.nan)
        for t, (direction, stop) in events.items():
            d[t], st[t] = direction, stop
        df[name + "_dir"] = d
        df[name + "_stop"] = st
    return df


def _candles(df: pd.DataFrame) -> list:
    return [(int(t) * 1000, o, h, lo, c, v) for t, o, h, lo, c, v in
            df[["t", "open", "high", "low", "close", "volume"]].itertuples(index=False)]


def prepare_sfp_htf(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    candles = _candles(df)
    sig = {k + "_htf": _htf_filter(candles, v) for k, v in _sfp_signals(candles).items()}
    return _fill(df, sig)


def prepare_sfp(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    candles = [(int(t) * 1000, o, h, lo, c, v) for t, o, h, lo, c, v in
               df[["t", "open", "high", "low", "close", "volume"]].itertuples(index=False)]
    for name, events in _sfp_signals(candles).items():
        d = np.full(len(df), "", dtype=object)
        st = np.full(len(df), np.nan)
        for t, (direction, stop) in events.items():
            d[t], st[t] = direction, stop
        df[name + "_dir"] = d
        df[name + "_stop"] = st
    return df


def _make(name: str):
    def fn(df: pd.DataFrame, i: int):
        d = df[name + "_dir"].iat[i]
        if d not in ("LONG", "SHORT"):
            return None
        return (d, float(df[name + "_stop"].iat[i]))
    fn.__name__ = name
    return fn


CC_STRATEGIES = {name: _make(name) for name in ("cc_seq9", "cc_seq9_loc", "cc_seq13")}
SFP_STRATEGIES = {name: _make(name) for name in ("cc_sfp_pd", "cc_sfp_pw", "cc_sfp_swing")}
SFP_HTF_STRATEGIES = {name: _make(name) for name in ("cc_sfp_pd_htf", "cc_sfp_pw_htf", "cc_sfp_swing_htf")}

# zestawy: nazwa → (strategie, przygotowanie, plik hipotezy)
CC_SETS = {
    "cc": (CC_STRATEGIES, prepare, "trading/dane/strategie/2026-11-11_HIPOTEZA_cc_sequence.md"),
    "cc_sfp": (SFP_STRATEGIES, prepare_sfp, "trading/dane/strategie/2026-11-11_HIPOTEZA_cc_sfp.md"),
    "cc_sfp_htf": (SFP_HTF_STRATEGIES, prepare_sfp_htf, "trading/dane/strategie/2026-11-11_HIPOTEZA_cc_sfp_htf.md"),
}
