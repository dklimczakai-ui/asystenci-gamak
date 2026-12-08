"""Testy silnika H-CC-SETUP-1 na danych syntetycznych (bez sieci). python -B -m pytest -q test_cc_setup.py"""
import numpy as np
import pandas as pd

import cc_setup as S

T0 = 1762732800  # pon. 10.11.2025 00:00 UTC


def _frame(prices, lows=None, highs=None, delta=None):
    n = len(prices)
    p = np.asarray(prices, float)
    o = np.r_[p[0], p[:-1]]
    hi = np.maximum(o, p) if highs is None else np.asarray(highs, float)
    lo = np.minimum(o, p) if lows is None else np.asarray(lows, float)
    return pd.DataFrame({"t": T0 + 60 * np.arange(n), "open": o, "high": hi, "low": lo, "close": p,
                         "volume": np.ones(n), "delta_usd": np.zeros(n) if delta is None else delta})


def _day1():
    x = np.arange(1440)
    return list(105 + 5 * np.sin(x / 1440 * 2 * np.pi * 3))   # range 100–110


def _sfp_long(after):
    """Dzień 2: zejście pod pdL=100 knotem w jednej świecy 30m, close z powrotem, potem `after`."""
    d1 = _day1()
    lo1, hi1 = min(d1), max(d1)
    d2 = list(np.linspace(104, 100.6, 240))            # 4h zejścia, nad poziomem
    seg = list(np.linspace(100.6, 100.4, 30))           # świeca 30m SFP
    p = d1 + d2 + seg + after
    lows = list(np.minimum(np.r_[p[0], p[:-1]], p))
    k = 1440 + 240 + 10
    lows[k] = 99.0                                      # knot
    return p, lows, k, lo1, hi1


def _market(prices, lows=None, highs=None, delta=None):
    df = _frame(prices, lows, highs, delta)
    return S.Market("SOL", df, None)


def test_sfp_long_detected_and_levels_from_closed_day():
    after = list(np.linspace(100.4, 111.5, 1500))
    p, lows, k, lo1, hi1 = _sfp_long(after)
    mk = _market(p, lows)
    sig = [s for s in S.signals(mk) if s["typ"] == "sfp"]
    assert sig, "brak SFP"
    s = sig[0]
    assert s["dir"] == "LONG" and s["range"]["kind"] == "d"
    assert abs(s["level"] - lo1) < 1e-9 and s["ext"] == 99.0
    assert s["t_close"] == T0 + (1440 + 240 + 30) * 60


def test_no_lookahead_prefix():
    after = list(np.linspace(100.4, 111.5, 1500))
    p, lows, k, _, _ = _sfp_long(after)
    full = S.signals(_market(p, lows))
    cut = 1440 + 240 + 30 + 60
    part = S.signals(_market(p[:cut], lows[:cut]))
    f = [(s["t_close"], s["dir"], s["level"], s["ext"], s["konf"], s["pivot"]) for s in full
         if s["t_close"] <= T0 + cut * 60]
    q = [(s["t_close"], s["dir"], s["level"], s["ext"], s["konf"], s["pivot"]) for s in part]
    assert f == q


def test_plan_targets_ordered():
    after = list(np.linspace(100.4, 111.5, 1500))
    p, lows, *_ = _sfp_long(after)
    mk = _market(p, lows)
    s = [x for x in S.signals(mk) if x["typ"] == "sfp"][0]
    for mode in S.STOPS:
        pl = S.plan(s, 100.4, mode)
        assert pl and pl["risk"] > 0
        tp1, tp2, run = pl["tp"]
        assert 100.4 < tp1 <= tp2 < run
        assert run == s["range"]["H"]


def test_runner_hit_full_exit_positive():
    after = list(np.linspace(100.4, 111.5, 1500))
    p, lows, *_ = _sfp_long(after)
    mk = _market(p, lows)
    s = [x for x in S.signals(mk) if x["typ"] == "sfp"][0]
    tr = S.simulate(mk, s, "A", S.Costs(), [], 10 ** 12)
    assert tr["legs"] == ["TP1", "TP2", "TP3"]
    pl = S.plan(s, float(mk.o[mk.idx[s["t_close"]]]), "A")
    exp = sum(f * (x - tr["entry"]) for f, x in zip(S.SIZES, pl["tp"])) / (tr["entry"] - pl["hard"])
    assert abs(tr["gross_r"] - exp) < 1e-9 and tr["net_r"] > 0


def test_stop_loss_about_minus_one_r():
    after = list(np.linspace(100.4, 98.0, 300)) + [98.0] * 1200
    p, lows, *_ = _sfp_long(after)
    mk = _market(p, lows)
    s = [x for x in S.signals(mk) if x["typ"] == "sfp"][0]
    tr = S.simulate(mk, s, "A", S.Costs(0, 0, 0), [], 10 ** 12)
    assert tr["legs"] == ["STOP"] and abs(tr["gross_r"] + 1) < 1e-9


def test_reclaim_exit_variant_c():
    # po wejściu cena wraca pod poziom i 5m zamyka się pod nim, ale nie dochodzi do stopu awaryjnego
    after = list(np.linspace(100.4, 99.7, 40)) + [99.7] * 1500
    p, lows, *_ = _sfp_long(after)
    mk = _market(p, lows)
    s = [x for x in S.signals(mk) if x["typ"] == "sfp"][0]
    tr = S.simulate(mk, s, "C", S.Costs(0, 0, 0), [], 10 ** 12)
    assert tr["legs"] == ["RECLAIM_5M"] and -1 < tr["gross_r"] < 0


def test_failed_auction_two_closes_below_then_back():
    d1 = _day1()
    d2 = list(np.linspace(104, 100.5, 240))
    out = list(np.linspace(100.5, 99.5, 30)) + [99.5] * 30 + list(np.linspace(99.5, 99.4, 30))
    back = list(np.linspace(99.4, 100.8, 30))
    after = list(np.linspace(100.8, 111.5, 1500))
    p = d1 + d2 + out + back + after
    mk = _market(p)
    fa = [s for s in S.signals(mk) if s["typ"] == "fa"]
    assert fa and fa[0]["dir"] == "LONG"
    assert fa[0]["t_close"] == T0 + (1440 + 240 + 120) * 60
    assert not [s for s in S.signals(mk) if s["typ"] == "sfp" and s["range"]["kind"] == "d"
                and s["dir"] == "LONG"]


def test_split_end_blocks_trade():
    after = list(np.linspace(100.4, 111.5, 1500))
    p, lows, *_ = _sfp_long(after)
    mk = _market(p, lows)
    s = [x for x in S.signals(mk) if x["typ"] == "sfp"][0]
    assert S.simulate(mk, s, "A", S.Costs(), [], s["t_close"] + 3600) is None


def test_funding_only_on_open_fraction():
    after = list(np.linspace(100.4, 111.5, 1500))
    p, lows, *_ = _sfp_long(after)
    mk = _market(p, lows)
    s = [x for x in S.signals(mk) if x["typ"] == "sfp"][0]
    base = S.simulate(mk, s, "A", S.Costs(0, 0, 0), [], 10 ** 12)
    late = base["exit_t"] + 3600
    tr = S.simulate(mk, s, "A", S.Costs(0, 0, 0), [(late, 0.01)], 10 ** 12)
    assert tr["funding_r"] == 0.0           # po wyjściu — bez kosztu
    mid = s["t_close"] + 120
    tr2 = S.simulate(mk, s, "A", S.Costs(0, 0, 0), [(mid, 0.001)], 10 ** 12)
    assert tr2["funding_r"] > 0
