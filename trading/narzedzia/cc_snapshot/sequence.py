"""TD Sequential — wierny port wskaźnika „TD_Sequential_by_Igor” (Pine v2, CC).

Źródło prawdy: dane/cc-wiedza/materialy/Igor TradingView Layouts and Indicators/.../TD_Sequential_by_Igor.txt
Weryfikacja 11.11.2026 (@quant) — różnice wobec propozycji z karty wskazniki §7.1:
  1) setup po 9 liczy dalej (10, 11, …) — „9” pada raz na serię; karta zerowała licznik,
  2) odroczone 13 kończy się na świecy z low ≤ close baru countdown 8 (bez ponownego close ≤ low[2]),
  3) filtra „8 vs 5” NIE ma w kodzie Igora (ściąga i film są sprzeczne) — tu go nie ma,
  4) „perfekcja później” (strzałka) NIE występuje w kodzie Igora.
Semantyka Pine zachowana: porównanie z na = fałsz, nz() = 0. Potrzebna rozgrzewka historii
(do pojawienia się pierwszych 9 w obu kierunkach countdown jest anulowany — tak działa oryginał).

Strona sell liczona jako lustro buy na cenach ujemnych (dowód symetrii w teście).
Każda wartość na świecy i zależy tylko od świec 0..i (bez lookahead).
"""
from __future__ import annotations


def _lt(a, b):
    return a is not None and b is not None and a < b


def _setup(c: list) -> list:
    """Licznik buy setupu (close < close[4]) z wymogiem price flip, jak w oryginale."""
    n = len(c)
    s = [0] * n
    for i in range(n):
        if i >= 4 and c[i] < c[i - 4]:
            flip = i >= 5 and c[i - 1] > c[i - 5]
            prev = s[i - 1] if i else 0
            s[i] = prev + 1 if (flip or prev > 0) else 0
    return s


def _barssince_series(cond: list) -> list:
    out, last = [], None
    for i, x in enumerate(cond):
        if x:
            last = i
        out.append(None if last is None else i - last)
    return out


def _buy_side(h: list, l: list, c: list, bs: list, ss: list) -> dict:
    n = len(c)
    since_b9 = _barssince_series([x == 9 for x in bs])
    since_s9 = _barssince_series([x == 9 for x in ss])
    perf = [False] * n
    tdst = [0.0] * n
    lowest_val = [0.0] * n
    rng = [0.0] * n
    sec_rng = [0.0] * n
    hi_close = [0.0] * n
    lo_close = [0.0] * n
    sec_hi = [0.0] * n
    sec_lo = [0.0] * n
    since_sec = [0] * n
    cd = [0] * n
    nine = [False] * n
    thirteen = [False] * n
    deferred = [False] * n
    last_low_gt_tdst = None       # barssince(low > TDSTResistance)
    last_c1_le_l3 = None          # barssince(close[1] <= low[3])
    last_cd1 = None               # barssince(buyCountdown[1] == 1)
    close_at_prev7 = None         # valuewhen(nz(buyCountdown[1]) == 7, close, 0)
    for i in range(n):
        p = lambda arr: arr[i - 1] if i else 0
        b = bs[i]
        if b == 8 and i >= 2:
            perf[i] = l[i] <= l[i - 1] and l[i] <= l[i - 2]
        elif b == 9 and i >= 3:
            perf[i] = l[i] <= l[i - 2] and l[i] <= l[i - 3]
        nine[i] = b == 9
        w = slice(max(0, i - 8), i + 1)
        tdst[i] = max(h[w]) if b == 9 else p(tdst)
        if l[i] > tdst[i]:  # Pine: przed pierwszym 9 TDST = nz() = 0
            last_low_gt_tdst = i
        sb, ss9 = since_b9[i], since_s9[i]
        last_is_buy = _lt(sb, ss9)
        broke = _lt(None if last_low_gt_tdst is None else i - last_low_gt_tdst, sb)
        cancel = (not last_is_buy) or broke
        # kwalifikatory recyclingu
        lowest_val[i] = min(l[w]) if b == 9 else (min(p(lowest_val), l[i]) if b > 9 else p(lowest_val))
        rng[i] = tdst[i] - lowest_val[i]
        sec_rng[i] = p(rng) if b == 9 else p(sec_rng)
        q1 = sec_rng[i] <= rng[i] < 1.618 * sec_rng[i]
        hi_close[i] = max(c[w]) if b == 9 else (max(p(hi_close), c[i]) if b > 9 else p(hi_close))
        lo_close[i] = min(c[w]) if b == 9 else (min(p(lo_close), c[i]) if b > 9 else p(lo_close))
        sec_hi[i] = p(tdst) if b == 9 else p(sec_hi)
        sec_lo[i] = p(lowest_val) if b == 9 else p(sec_lo)
        prev_sb = since_b9[i - 1] if i else None
        since_sec[i] = ((prev_sb or 0) + 1) if b == 9 else (p(since_sec) + 1)
        between = _lt(ss9, since_sec[i]) and _lt(sb, ss9)
        q2 = hi_close[i] > sec_hi[i] or lo_close[i] < sec_lo[i] or between
        # pomocnicze barssince/valuewhen liczone na serii z bieżącą świecą
        if i >= 3 and c[i - 1] <= l[i - 3]:
            last_c1_le_l3 = i
        prev_cd = cd[i - 1] if i else 0
        if prev_cd == 1:
            last_cd1 = i
        if prev_cd == 7:
            close_at_prev7 = c[i]
        cond = i >= 2 and c[i] <= l[i - 2]
        bs_c1 = None if last_c1_le_l3 is None else i - last_c1_le_l3
        initiate = cond and (b == 9 or _lt(sb, None if bs_c1 is None else bs_c1 + 1))
        new_setup = _lt(sb, None if last_cd1 is None else i - last_cd1)
        c8 = close_at_prev7  # None = valuewhen bez wartości (na) → porównanie fałszywe
        completed = i >= 1 and c8 is not None and l[i - 1] <= c8
        if cancel:
            v = 0
        elif prev_cd == 0:
            v = 1 if initiate else 0
        elif prev_cd < 13:
            v = 1 if (new_setup and (q1 or q2)) else (prev_cd + 1 if cond else prev_cd)
        else:
            v = 1 if (new_setup and (q1 or q2)) else (0 if completed else 13)
        cd[i] = v
        if v == 13:
            if c8 is not None and l[i] <= c8:
                thirteen[i] = True
            elif cond:
                deferred[i] = True
    return {"setup": bs, "perf": perf, "nine": nine, "tdst": tdst, "countdown": cd,
            "thirteen": thirteen, "deferred13": deferred}


def td_sequential(candles: list) -> dict:
    """candles = [(ts, o, h, l, c, v)] zamknięte, rosnąco. Zwraca serie buy i sell.
    buy.tdst = TDST Resistance (najwyższe high buy setupu); sell.tdst = TDST Support."""
    h = [x[2] for x in candles]
    l = [x[3] for x in candles]
    c = [x[4] for x in candles]
    bs = _setup(c)
    ss = _setup([-x for x in c])
    buy = _buy_side(h, l, c, bs, ss)
    sell = _buy_side([-x for x in l], [-x for x in h], [-x for x in c], ss, bs)
    sell["tdst"] = [-x for x in sell["tdst"]]
    return {"buy": buy, "sell": sell}


def summary(candles: list, lookback: int = 60) -> dict:
    """Stan Sequence na ostatniej świecy + ostatnie 9 / 13 w oknie lookback."""
    r = td_sequential(candles)
    n = len(candles)
    out = {}
    for side in ("buy", "sell"):
        s = r[side]
        ev = []
        for i in range(max(0, n - lookback), n):
            if s["nine"][i]:
                ev.append({"strona": side, "ts": candles[i][0], "typ": "9", "perfect": bool(s["perf"][i] or s["perf"][i - 1]),
                           "swiec_temu": n - 1 - i})
            if s["thirteen"][i]:
                ev.append({"strona": side, "ts": candles[i][0], "typ": "13", "swiec_temu": n - 1 - i})
        nines = [i for i, x in enumerate(s["nine"]) if x]
        cd = s["countdown"][-1]
        out[side] = {"setup": s["setup"][-1], "countdown": cd,
                     "countdown_13_odroczone": cd == 13 and not s["thirteen"][-1],
                     "tdst": s["tdst"][-1] or None,
                     "tdst_wiek_swiec": (n - 1 - nines[-1]) if nines else None,
                     "zdarzenia": ev[-4:]}
    return out
