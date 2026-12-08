"""H-CC-SETUP-1 — silnik setupów CC na danych 1m z order flow (laboratorium, PAPER).

Specyfikacja zapisana z góry: trading/dane/strategie/2026-11-11_HIPOTEZA_cc_setup.md
Dane: data/of/<SYM>/<YYYY-MM-DD>.parquet (of_archiwum.py), data/of/<SYM>/oi_5m.parquet,
funding z publicznego API Bybit (cache data/of/<SYM>/funding.json).

Zasady pomiaru (te same co lab.py): wybór konfiguracji na treningu, walidacja, stres,
holdout tylko dla finalistów i raz. Bez zaglądania w przyszłość: poziomy i profile tylko
z zamkniętych okresów, trigger na zamknięciu świecy 30m, pivoty 30m od potwierdzenia,
TRAPPED z minut świecy SFP i OI sprzed zamknięcia.

Uruchomienie: python -B cc_setup.py            (po zakończeniu pobierania archiwum)
              python -B cc_setup.py --symbole BTC --bez-holdoutu   (szybka próba)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OF = ROOT / "data" / "of"
CC_DIR = ROOT.parent / "narzedzia" / "cc_snapshot"
if str(CC_DIR) not in sys.path:
    sys.path.insert(0, str(CC_DIR))
import cechy as C  # noqa: E402

HIPOTEZA = "trading/dane/strategie/2026-11-11_HIPOTEZA_cc_setup.md"
SYMBOLS = ["BTC", "ETH", "SOL", "AVAX"]
OF_SYMBOLS = {"BTC", "ETH"}            # R20
M30, M5, DAY = 1800, 300, 86400
WARMUP_DAYS = 21
FA_MIN_OUT, FA_MAX_SPAN = 2, 16        # R8 + [TECH]
CONF_TOL = 0.0015                       # 0,15%
TRAP_RATIO, TRAP_LOOKBACK = 1.5, 48     # [TECH]
MIN_TP_R, MIN_RUNNER_R = 0.3, 1.0       # [TECH]
VWAP_MIN_H = 4                          # [TECH]
MAX_HOLD_MIN = 144 * 30                 # 3 doby
SIZES = (0.15, 0.30, 0.55)              # TP1, TP2, runner
BUF_A, PCT_B, EMERG_C = 0.0005, 0.01, 0.01
RANK = {"d": 1, "w": 2, "m": 3}
VARIANTS = ("setup_sfp", "setup_sfp_konf", "setup_sfp_trapped", "setup_fa")
STOPS = ("A", "B", "C")


@dataclass(frozen=True)
class Costs:
    taker_bps: float = 6.0
    maker_bps: float = 2.0
    slippage_bps: float = 3.0


STRESS = Costs(10.0, 4.0, 5.0)


# ---------------------------------------------------------------- dane

def load_1m(sym: str) -> pd.DataFrame:
    files = sorted((OF / sym).glob("????-??-??.parquet"))
    if not files:
        raise FileNotFoundError(f"brak danych 1m dla {sym} w {OF / sym}")
    df = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
    df = df.sort_values("t", kind="mergesort").drop_duplicates("t").reset_index(drop=True)
    return df


def load_oi(sym: str) -> pd.DataFrame | None:
    p = OF / sym / "oi_5m.parquet"
    return pd.read_parquet(p).sort_values("t").reset_index(drop=True) if p.exists() else None


def load_funding(sym: str, start: int, end: int) -> list:
    p = OF / sym / "funding.json"
    if p.exists():
        d = json.loads(p.read_text(encoding="utf-8"))
        if d.get("start") <= start and d.get("end") >= end:
            return [(t, r) for t, r in d["f"] if start <= t < end]
    import bybit_fetch  # tylko publiczne API, bez kluczy
    f = bybit_fetch.funding(sym + "USDT", start - DAY, end + DAY)
    rows = sorted(f.items())
    p.write_text(json.dumps({"start": start - DAY, "end": end + DAY, "f": rows}), encoding="utf-8")
    return [(t, r) for t, r in rows if start <= t < end]


def resample(m1: pd.DataFrame, sec: int) -> pd.DataFrame:
    g = m1.groupby(m1.t // sec * sec, sort=True)
    out = pd.DataFrame({"open": g.open.first(), "high": g.high.max(), "low": g.low.min(),
                        "close": g.close.last(), "volume": g.volume.sum(),
                        "delta_usd": g.delta_usd.sum(), "n": g.t.count()})
    out.index.name = "t"
    return out.reset_index()


def week_key(t: int) -> int:
    return C.week_start(t * 1000) // 1000


def month_key(t: int) -> int:
    return C.month_start(t * 1000) // 1000


def next_month(k: int) -> int:
    d = datetime.fromtimestamp(k, timezone.utc)
    y, m = (d.year + 1, 1) if d.month == 12 else (d.year, d.month + 1)
    return int(datetime(y, m, 1, tzinfo=timezone.utc).timestamp())


class Market:
    """Wszystkie cechy jednego rynku, liczone raz; dostęp tylko „po czasie”."""

    def __init__(self, sym: str, m1: pd.DataFrame, oi: pd.DataFrame | None):
        self.sym = sym
        self.m1 = m1
        self.t = m1.t.to_numpy()
        self.o = m1.open.to_numpy(); self.h = m1.high.to_numpy()
        self.l = m1.low.to_numpy(); self.c = m1.close.to_numpy()
        self.v = m1.volume.to_numpy(); self.dl = m1.delta_usd.to_numpy()
        self.idx = {int(x): i for i, x in enumerate(self.t)}
        self.k30 = resample(m1, M30)
        self.k5 = resample(m1, M5)
        self.oi = oi
        self.oi_t = oi.t.to_numpy() if oi is not None else None
        self.oi_v = oi.oi.to_numpy() if oi is not None else None
        self._prof: dict = {}
        self.t0, self.t1 = int(self.t[0]), int(self.t[-1]) + 60
        c30 = [(int(r.t) * 1000, r.open, r.high, r.low, r.close, r.volume)
               for r in self.k30.itertuples(index=False)]
        self.piv = C.pivots(c30, 2)
        self.c5_close = dict(zip(self.k5.t.astype(int), self.k5.close))
        self.c5_n = dict(zip(self.k5.t.astype(int), self.k5.n))

    def span(self, a: int, b: int) -> tuple[int, int]:
        return int(np.searchsorted(self.t, a)), int(np.searchsorted(self.t, b))

    def range_(self, kind: str, start: int) -> dict | None:
        """Range zamkniętego okresu [start, koniec): H, L, POC, VAH, VAL. None, jeśli niepełny."""
        key = (kind, start)
        if key in self._prof:
            return self._prof[key]
        end = {"d": start + DAY, "w": start + 7 * DAY, "m": next_month(start) if kind == "m" else 0}[kind]
        res = None
        if start >= self.t0 and end <= self.t1:
            a, b = self.span(start, end)
            if b - a == (end - start) // 60:      # wszystkie minuty obecne
                hi, lo = float(self.h[a:b].max()), float(self.l[a:b].min())
                bucket = C.bucket_size(float(self.c[b - 1]))
                cnd = [(0, 0, self.h[i], self.l[i], 0, self.v[i]) for i in range(a, b)]
                vp = C.volume_profile(cnd, bucket)
                if vp:
                    res = {"kind": kind, "start": start, "end": end, "H": hi, "L": lo,
                           "poc": vp["poc"], "vah": vp["vah"], "val": vp["val"]}
        self._prof[key] = res
        return res

    def ranges_at(self, t: int) -> list:
        ds = t // DAY * DAY
        ws = week_key(t)
        ms = month_key(t)
        pm = month_key(ms - 1)
        out = [self.range_("d", ds - DAY), self.range_("w", ws - 7 * DAY), self.range_("m", pm)]
        return [r for r in out if r]

    def first_open(self, a: int) -> float | None:
        i = self.idx.get(a)
        return float(self.o[i]) if i is not None else None

    def conf_levels(self, t: int, ranges: list) -> list:
        """Poziomy do liczenia konfluencji (znane w chwili t)."""
        lv = []
        for r in ranges:
            lv += [r["H"], r["L"]]
            if r["kind"] in ("d", "w"):
                lv += [r["poc"], r["vah"], r["val"]]
        for a in (t // DAY * DAY, week_key(t), month_key(t)):
            x = self.first_open(a)
            if x is not None:
                lv.append(x)
        ds = t // DAY * DAY
        for k in range(2, WARMUP_DAYS + 1):          # nagie POC dzienne (pd POC już wyżej)
            r = self.range_("d", ds - k * DAY)
            if not r:
                continue
            a, b = self.span(r["end"], t)
            if b > a and not (self.l[a:b].min() <= r["poc"] <= self.h[a:b].max()):
                lv.append(r["poc"])
        return lv

    def oi_at(self, t: int) -> float | None:
        if self.oi_t is None:
            return None
        k = int(np.searchsorted(self.oi_t, t, side="right")) - 1
        return float(self.oi_v[k]) if k >= 0 else None

    def vwap_day(self, t: int) -> float | None:
        ds = t // DAY * DAY
        if t - ds < VWAP_MIN_H * 3600:
            return None
        a, b = self.span(ds, t)
        vol = self.v[a:b]
        if b <= a or vol.sum() <= 0:
            return None
        return float(((self.h[a:b] + self.l[a:b]) / 2 * vol).sum() / vol.sum())


# ---------------------------------------------------------------- sygnały

def _side_level(r: dict, side: str) -> float:
    return r["H"] if side == "R" else r["L"]


def signals(mk: Market) -> list:
    """Lista sygnałów (SFP i FA) — każdy z pełnym kontekstem do zarządzania."""
    k30 = mk.k30
    T = k30.t.to_numpy().astype(int)
    H, L, Cl, D = k30.high.to_numpy(), k30.low.to_numpy(), k30.close.to_numpy(), k30.delta_usd.to_numpy()
    N = k30.n.to_numpy()
    state: dict = {}
    raw = []
    for k in range(1, len(T)):
        t = T[k]
        if N[k] < 30 or N[k - 1] < 30:
            continue
        ranges = mk.ranges_at(t)
        cand = []
        for r in ranges:
            for side in ("R", "S"):
                lvl = _side_level(r, side)
                key = (r["kind"], r["start"], side)
                st = state.get(key)
                beyond = (lambda x: x > lvl) if side == "R" else (lambda x: x < lvl)
                if st is None:
                    # [TECH] poprzednie zamknięcie już za poziomem = cena nie przyszła z range
                    st = state[key] = {"s": "used" if beyond(Cl[k - 1]) else "fresh"}
                if st["s"] == "used":
                    continue
                wick = H[k] if side == "R" else L[k]
                if st["s"] == "fresh":
                    if not beyond(wick):
                        continue
                    if not beyond(Cl[k]):
                        cand.append(("sfp", r, side, lvl, wick))
                        st["s"] = "used"
                    else:
                        st.update(s="out", n=1, k0=k, ext=wick)
                    continue
                # st == out
                st["ext"] = max(st["ext"], H[k]) if side == "R" else min(st["ext"], L[k])
                if k - st["k0"] > FA_MAX_SPAN:
                    st["s"] = "used"
                    continue
                if beyond(Cl[k]):
                    st["n"] += 1
                    continue
                if st["n"] >= FA_MIN_OUT:
                    cand.append(("fa", r, side, lvl, st["ext"]))
                st["s"] = "used"
        for typ in ("sfp", "fa"):
            lst = [x for x in cand if x[0] == typ]
            if not lst:
                continue
            dirs = {"SHORT" if x[2] == "R" else "LONG" for x in lst}
            if len(dirs) != 1:
                continue                                     # LONG i SHORT naraz
            d = dirs.pop()
            main = max(lst, key=lambda x: RANK[x[1]["kind"]])
            ext = max(x[4] for x in lst) if d == "SHORT" else min(x[4] for x in lst)
            raw.append({"k": k, "t_close": int(t) + M30, "typ": typ, "dir": d, "range": main[1],
                        "level": main[3], "ext": float(ext), "levels_hit": [x[1]["kind"] for x in lst],
                        "ranges": ranges})
    for s in raw:
        _enrich(mk, s, T, D)
    return raw


def _enrich(mk: Market, s: dict, T, D) -> None:
    k, lvl, d = s["k"], s["level"], s["dir"]
    t0, t1 = int(T[k]), int(T[k]) + M30
    # konfluencja: inne poziomy ≤ 0,15% od poziomu triggera (sam poziom pomijam)
    others = [x for x in mk.conf_levels(t0, s["ranges"]) if abs(x - lvl) > 1e-12]
    s["konf"] = sum(1 for x in others if abs(x - lvl) <= CONF_TOL * lvl)
    # TRAPPED (R10) — tylko świeca SFP i tylko BTC/ETH
    s["trapped"] = None
    if s["typ"] == "sfp" and mk.sym in OF_SYMBOLS:
        a, b = mk.span(t0, t1)
        mask = mk.l[a:b] < lvl if d == "LONG" else mk.h[a:b] > lvl
        dk = float(mk.dl[a:b][mask].sum())
        prev = np.abs(D[max(0, k - TRAP_LOOKBACK):k])
        med = float(np.median(prev)) if len(prev) >= TRAP_LOOKBACK // 2 else np.nan
        against = dk < 0 if d == "LONG" else dk > 0
        sila = abs(dk) / med if med and np.isfinite(med) and med > 0 else 0.0
        oi0, oi1 = mk.oi_at(t0), mk.oi_at(t1 - M5)
        oi_up = oi0 is not None and oi1 is not None and oi1 > oi0
        s.update(delta_knot=dk, sila=sila, oi_up=oi_up,
                 trapped=bool(against and sila >= TRAP_RATIO and oi_up) if mk.oi is not None else None)
    # ostatni potwierdzony przeciwny pivot 30m sprzed SFP
    want = "H" if d == "LONG" else "L"
    pv = [p for p in mk.piv if p["typ"] == want and p["potw"] <= k - 1]
    s["pivot"] = float(pv[-1]["cena"]) if pv else None
    s["vwap"] = mk.vwap_day(t1)


def variant_of(s: dict, mk_sym: str) -> list:
    out = []
    if s["typ"] == "sfp":
        out.append("setup_sfp")
        if s["konf"] >= 1:
            out.append("setup_sfp_konf")
        if s.get("trapped"):
            out.append("setup_sfp_trapped")
    else:
        out.append("setup_fa")
    return out


# ---------------------------------------------------------------- symulacja

def plan(s: dict, entry: float, stop_mode: str) -> dict | None:
    """Stop twardy, R i cele. entry = cena wejścia przed poślizgiem."""
    d, ext, lvl, r = s["dir"], s["ext"], s["level"], s["range"]
    sg = 1 if d == "LONG" else -1
    if stop_mode == "A":
        hard = ext - sg * BUF_A * entry
    elif stop_mode == "B":
        hard = entry - sg * PCT_B * entry
        wick = ext - sg * BUF_A * entry
        if sg * (wick - hard) < 0:   # knot dalej niż 1%
            hard = wick
    else:
        hard = ext - sg * EMERG_C * entry
    risk = sg * (entry - hard)
    if not risk > 0:
        return None
    runner = r["H"] if d == "LONG" else r["L"]
    if sg * (runner - entry) < MIN_RUNNER_R * risk:
        return None
    ok = lambda x, lim: x is not None and sg * (x - entry) >= MIN_TP_R * risk and sg * (lim - x) > 0  # noqa: E731
    tp2 = r["poc"]
    if not ok(tp2, runner):
        tp2 = r["vah"] if d == "LONG" else r["val"]
        if not ok(tp2, runner):
            tp2 = runner
    near_va = r["val"] if d == "LONG" else r["vah"]
    c1 = [x for x in (s.get("pivot"), s.get("vwap"), near_va) if ok(x, tp2)]
    tp1 = min(c1, key=lambda x: sg * (x - entry)) if c1 else tp2
    return {"hard": hard, "risk": risk, "tp": [tp1, tp2, runner]}


def simulate(mk: Market, s: dict, stop_mode: str, costs: Costs, funding: list, end: int) -> dict | None:
    i0 = mk.idx.get(s["t_close"])
    if i0 is None:
        return None
    d = s["dir"]
    sg = 1 if d == "LONG" else -1
    slip, tk, mkr = costs.slippage_bps / 1e4, costs.taker_bps / 1e4, costs.maker_bps / 1e4
    raw = float(mk.o[i0])
    p = plan(s, raw, stop_mode)
    if p is None:
        return None
    entry = raw * (1 + sg * slip)
    risk = sg * (entry - p["hard"])
    if not risk > 0:
        return None
    t_entry = int(mk.t[i0])
    if t_entry + MAX_HOLD_MIN * 60 > end:
        return None
    stop = p["hard"]
    tps = p["tp"]
    left = [SIZES[0], SIZES[1], SIZES[2]]
    legs = []          # (udział, cena wyjścia netto przed opłatą, opłata bps, powód)
    tp2_done = False
    poc, va_stop = s["range"]["poc"], (s["range"]["val"] if d == "LONG" else s["range"]["vah"])
    lvl = s["level"]
    j_end = min(len(mk.t), i0 + MAX_HOLD_MIN)
    exit_reason, j = "TIME", i0
    pending_market = None
    for j in range(i0, j_end):
        if int(mk.t[j]) != t_entry + (j - i0) * 60:
            # luka w danych w trakcie pozycji: zamykam na open pierwszej minuty po luce
            pending_market = "LUKA_DANYCH"
        rem = sum(left)
        if rem <= 1e-12:
            break
        o, h, lo = float(mk.o[j]), float(mk.h[j]), float(mk.l[j])
        if pending_market:
            legs.append((rem, o * (1 - sg * slip), tk, pending_market, int(mk.t[j])))
            left = [0, 0, 0]; exit_reason = pending_market
            break
        # stop (najpierw, konserwatywnie); luka przez stop = fill na open
        hit = (lo <= stop) if sg == 1 else (h >= stop)
        if hit:
            px = o if ((o <= stop) if sg == 1 else (o >= stop)) else stop
            legs.append((rem, px * (1 - sg * slip), tk, "STOP", int(mk.t[j])))
            left = [0, 0, 0]; exit_reason = "STOP"
            break
        for q in range(3):
            if left[q] > 0:
                tp = tps[q]
                if (h > tp) if sg == 1 else (lo < tp):
                    legs.append((left[q], tp, mkr, f"TP{q + 1}", int(mk.t[j])))
                    left[q] = 0
                    if q == 1:
                        tp2_done = True
        # merged targets: jeśli TP1 == TP2 itp., pętla wyżej i tak je zbierze
        if sum(left) <= 1e-12:
            exit_reason = "RUNNER"
            break
        tnext = int(mk.t[j]) + 60
        if tp2_done:                                  # R32: po TP2 stop na wejście
            stop = max(stop, entry) if sg == 1 else min(stop, entry)
        if tnext % M30 == 0:                          # zamknięcie 30m: odzyskany POC → stop na VA
            if sg * (float(mk.c[j]) - poc) > 0:
                stop = max(stop, va_stop) if sg == 1 else min(stop, va_stop)
        if stop_mode == "C" and tnext % M5 == 0:      # reclaim na 5m → wyjście na open następnej
            c5 = mk.c5_close.get(tnext - M5)
            if c5 is not None and mk.c5_n.get(tnext - M5, 0) == 5 and \
                    ((c5 < lvl) if sg == 1 else (c5 > lvl)):
                pending_market = "RECLAIM_5M"
    else:
        rem = sum(left)
        if rem > 1e-12:
            legs.append((rem, float(mk.c[j]) * (1 - sg * slip), tk, "TIME", int(mk.t[j]) + 60))
            left = [0, 0, 0]
    if sum(left) > 1e-12:          # koniec danych w trakcie (nie powinno się zdarzyć przy filtrze end)
        legs.append((sum(left), float(mk.c[j]) * (1 - sg * slip), tk, "KONIEC", int(mk.t[j]) + 60))
    t_exit = int(mk.t[j]) + 60
    gross = sum(f * sg * (px - entry) for f, px, _, _, _ in legs) / risk
    fees = (tk * entry + sum(f * fee * px for f, px, fee, _, _ in legs)) / risk
    # funding: od udziału pozycji otwartego w chwili naliczenia; noga zamknięta w minucie
    # naliczenia liczona jako otwarta (konserwatywnie)
    fund = 0.0
    for ft, rate in funding:
        if t_entry < ft <= t_exit:
            frac = sum(f for f, _, _, _, tl in legs if tl >= ft // 60 * 60)
            k = mk.idx.get(ft // 60 * 60)
            px = float(mk.c[k]) if k is not None else entry
            fund += frac * sg * rate * px / risk
    reasons = [x[3] for x in legs]
    return {"symbol": mk.sym, "typ": s["typ"], "dir": d, "range": s["range"]["kind"],
            "signal_t": s["t_close"], "entry_t": t_entry, "exit_t": t_exit, "entry": entry,
            "hard": p["hard"], "risk_pct": risk / entry * 100, "tp": tps, "konf": s["konf"],
            "trapped": s.get("trapped"), "legs": reasons, "max_leg": reasons[-1],
            "gross_r": gross, "fees_r": fees, "funding_r": fund, "net_r": gross - fees - fund}


def run_variant(mk: Market, sigs: list, name: str, stop_mode: str, costs: Costs,
                funding: list, start: int, end: int) -> list:
    out, busy_until = [], 0
    for s in sigs:
        if name not in variant_of(s, mk.sym):
            continue
        if name == "setup_sfp_trapped" and mk.sym not in OF_SYMBOLS:
            continue
        if not (start <= s["t_close"] < end) or s["t_close"] < busy_until:
            continue
        tr = simulate(mk, s, stop_mode, costs, funding, end)
        if tr:
            out.append(tr)
            busy_until = tr["exit_t"]
    return out


# ---------------------------------------------------------------- metryki i bieg

def metrics(tr: list) -> dict:
    if not tr:
        return {"n": 0, "net_r": 0.0, "avg_r": None, "pf": None, "win_rate": None,
                "realized_dd_r": 0.0, "max_r": None}
    tr = sorted(tr, key=lambda x: (x["exit_t"], x["symbol"]))
    pnl = [x["net_r"] for x in tr]
    curve = np.r_[0.0, np.cumsum(pnl)]
    loss = -sum(p for p in pnl if p < 0)
    return {"n": len(pnl), "net_r": float(sum(pnl)), "avg_r": float(np.mean(pnl)),
            "pf": float(sum(p for p in pnl if p > 0) / loss) if loss else None,
            "win_rate": float(np.mean([p > 0 for p in pnl])),
            "realized_dd_r": float(max(np.maximum.accumulate(curve) - curve)),
            "max_r": float(max(pnl)), "gross_avg_r": float(np.mean([x["gross_r"] for x in tr]))}


def eligible(m: dict, n: int) -> bool:
    return m["n"] >= n and m["avg_r"] is not None and m["avg_r"] > 0 and m["pf"] is not None and m["pf"] >= 1.2


def code_hash() -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()[:16]
            for p in (Path(__file__), CC_DIR / "cechy.py")}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--symbole", default=",".join(SYMBOLS))
    ap.add_argument("--bez-holdoutu", action="store_true")
    a = ap.parse_args()
    syms = [x.strip().upper() for x in a.symbole.split(",") if x.strip()]
    markets, sigs, fund = {}, {}, {}
    for sym in syms:
        m1 = load_1m(sym)
        mk = Market(sym, m1, load_oi(sym))
        markets[sym] = mk
        sigs[sym] = signals(mk)
        print(f"{sym}: minut {len(m1)}, OI {'tak' if mk.oi is not None else 'BRAK'}, sygnałów {len(sigs[sym])}",
              flush=True)
    t0 = max(mk.t0 for mk in markets.values()) + WARMUP_DAYS * DAY
    t1 = min(mk.t1 for mk in markets.values())
    s1 = t0 + int((t1 - t0) * 0.6) // 1800 * 1800
    s2 = t0 + int((t1 - t0) * 0.8) // 1800 * 1800
    for sym in syms:
        fund[sym] = load_funding(sym, t0, t1)
    iso = lambda x: datetime.fromtimestamp(x, timezone.utc).strftime("%Y-%m-%d %H:%M")  # noqa: E731
    spec = {"hipoteza": HIPOTEZA, "symbole": syms, "trening": [iso(t0), iso(s1)],
            "walidacja": [iso(s1), iso(s2)], "holdout": [iso(s2), iso(t1)],
            "koszty": asdict(Costs()), "stres": asdict(STRESS), "kod": code_hash(),
            "brak_oi": [s for s in syms if markets[s].oi is None]}
    run_id = hashlib.sha256(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
    out = ROOT / "runs" / ("setup_" + run_id)
    out.mkdir(parents=True, exist_ok=True)
    (out / "preregistered.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")

    def ev(name, mode, a_, b_, costs=Costs()):
        tr = []
        for sym in syms:
            tr += run_variant(markets[sym], sigs[sym], name, mode, costs, fund[sym], a_, b_)
        return tr

    rows, finalists = [], []
    for name in VARIANTS:
        trials = []
        for mode in STOPS:
            m = metrics(ev(name, mode, t0, s1))
            trials.append({"stop": mode, "trening": m, "trening_ok": eligible(m, 30)})
        best = max(trials, key=lambda x: (x["trening_ok"], x["trening"]["n"] >= 30,
                                          x["trening"]["avg_r"] if x["trening"]["n"] else -1e99))
        vt = ev(name, best["stop"], s1, s2)
        vm, sm = metrics(vt), metrics(ev(name, best["stop"], s1, s2, STRESS))
        ok = best["trening_ok"] and eligible(vm, 20) and sm["n"] >= 20 and sm["net_r"] > 0
        days = max(1.0, (s2 - s1) / DAY)
        row = {"wariant": name, "proby": trials, "stop": best["stop"], "walidacja": vm,
               "stres_walidacja": sm, "transakcji_na_dzien_walidacja": vm["n"] / days,
               "status": "FINALISTA" if ok else "ODRZUCONA",
               "wyjscia_walidacja": pd.Series([x["max_leg"] for x in vt]).value_counts().to_dict() if vt else {}}
        rows.append(row)
        if ok:
            finalists.append(row)
        (out / f"{name}_walidacja.json").write_text(json.dumps(vt, ensure_ascii=False), encoding="utf-8")
        print(f"{name}: stop {best['stop']} | trening n={best['trening']['n']} avg={best['trening']['avg_r']} "
              f"pf={best['trening']['pf']} | walidacja n={vm['n']} avg={vm['avg_r']} pf={vm['pf']} | "
              f"stres {sm['net_r']:.2f} R | {row['status']}", flush=True)
    (out / "selection_before_holdout.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False),
                                                       encoding="utf-8")
    if finalists and not a.bez_holdoutu:
        for row in finalists:
            ht = ev(row["wariant"], row["stop"], s2, t1)
            row["holdout"] = metrics(ht)
            row["holdout_ok"] = eligible(row["holdout"], 20)
            print(f"HOLDOUT {row['wariant']}: {row['holdout']}", flush=True)
    report = {"run_id": run_id, "utworzono": datetime.now(timezone.utc).isoformat(), "spec": spec, "wyniki": rows}
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"raport: {out / 'report.json'}")


if __name__ == "__main__":
    main()
