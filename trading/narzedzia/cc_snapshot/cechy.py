"""Warstwa 2 — CECHY metody Chart Champions. Czyste funkcje, bez sieci.

Świeca = (ts_ms, open, high, low, close, volume), lista rosnąco po czasie, UTC.
Każda funkcja dostaje `now_ms` albo gotowy wycinek danych — nie patrzy w przyszłość,
więc ten sam kod liczy cechy na żywo i w laboratorium (backtest bez lookahead).

Definicje ze źródłami: dane/cc-wiedza/karty/{poziomy,fib-vwap,profil-tpo,struktura}.md, sekcja 7.
Progi oznaczone HIPOTEZA nie pochodzą z materiału CC — do zmierzenia, nie do wiary.
"""
from __future__ import annotations

import datetime as dt
import math

DAY = 86_400_000
WEEK = 7 * DAY

# ---------------------------------------------------------------- czas (UTC)

def _utc(ts: int) -> dt.datetime:
    return dt.datetime.fromtimestamp(ts / 1000, tz=dt.timezone.utc)


def _ms(d: dt.datetime) -> int:
    return int(d.timestamp() * 1000)


def day_start(ts: int) -> int:
    return ts - ts % DAY


def week_start(ts: int) -> int:
    """Poniedziałek 00:00 UTC."""
    d = day_start(ts)
    return d - _utc(d).weekday() * DAY


def month_start(ts: int) -> int:
    d = _utc(ts)
    return _ms(d.replace(day=1, hour=0, minute=0, second=0, microsecond=0))


def prev_month_start(ts: int) -> int:
    return month_start(month_start(ts) - 1)


def closed(candles: list, interval_ms: int, now_ms: int) -> list:
    """Tylko świece zamknięte przed now_ms."""
    return [c for c in candles if c[0] + interval_ms <= now_ms]


def window(candles: list, start: int, end: int) -> list:
    """Świece z ts w [start, end)."""
    return [c for c in candles if start <= c[0] < end]


# ---------------------------------------------------------------- poziomy

def hlc(candles: list) -> dict | None:
    if not candles:
        return None
    h = max(c[2] for c in candles)
    lo = min(c[3] for c in candles)
    return {"open": candles[0][1], "high": h, "low": lo, "close": candles[-1][4],
            "eq": (h + lo) / 2, "n": len(candles)}


def range_position(price: float, low: float, high: float) -> dict:
    """Pozycja ceny w zakresie: 0 = low, 1 = high; kwartyl 1..4 albo 'poniżej'/'powyżej'."""
    if high <= low:
        return {"frac": None, "kwartyl": None}
    f = (price - low) / (high - low)
    if f < 0:
        q = "poniżej"
    elif f > 1:
        q = "powyżej"
    else:
        q = min(4, int(f * 4) + 1)
    return {"frac": round(f, 4), "kwartyl": q}


def key_levels(d1: list, now_ms: int) -> dict:
    """Otwarcia i zakresy D/W/M, Monday range, pivoty klasyczne. Źródło: karta poziomy §7.

    d1 = świece dzienne (może zawierać bieżącą, niezamkniętą). Poprzednie okresy
    liczone wyłącznie ze świec zamkniętych; bieżące = „do teraz”.
    """
    ds, ws, ms_, pms = day_start(now_ms), week_start(now_ms), month_start(now_ms), prev_month_start(now_ms)
    past = closed(d1, DAY, now_ms)
    out: dict = {"uwagi": []}

    cur_d = [c for c in d1 if c[0] == ds]
    prev_d = [c for c in past if c[0] == ds - DAY]
    if not prev_d:
        out["uwagi"].append("brak zamkniętej świecy poprzedniego dnia")
    out["dzien"] = hlc(cur_d)
    out["poprz_dzien"] = hlc(prev_d)

    out["tydzien"] = hlc(window(d1, ws, ws + WEEK))
    pw = window(past, ws - WEEK, ws)
    out["poprz_tydzien"] = hlc(pw)
    if len(pw) < 7:
        out["uwagi"].append(f"poprzedni tydzień niepełny ({len(pw)}/7 dni)")

    out["miesiac"] = hlc(window(d1, ms_, now_ms + DAY))
    pm = window(past, pms, ms_)
    out["poprz_miesiac"] = hlc(pm)
    exp_days = (ms_ - pms) // DAY
    if len(pm) < exp_days:
        out["uwagi"].append(f"poprzedni miesiąc niepełny ({len(pm)}/{exp_days} dni)")

    mon = [c for c in d1 if c[0] == ws]
    out["monday"] = None
    if mon:
        m = mon[0]
        out["monday"] = {"high": m[2], "low": m[3], "mid": (m[2] + m[3]) / 2,
                         "w_trakcie": ws == ds}

    pd_ = out["poprz_dzien"]
    if pd_ and out["dzien"]:
        out["dopen_w_pdrange"] = range_position(out["dzien"]["open"], pd_["low"], pd_["high"])
    if pd_:
        p = (pd_["high"] + pd_["low"] + pd_["close"]) / 3
        out["pivot_d"] = {"P": p, "R1": 2 * p - pd_["low"], "S1": 2 * p - pd_["high"],
                          "R2": p + (pd_["high"] - pd_["low"]), "S2": p - (pd_["high"] - pd_["low"])}
    return out


def untapped_opens(period_candles: list, price_candles: list, now_ms: int,
                   period_ms: int | None = None, n: int = 10) -> list:
    """Stare otwarcia (open świecy okresu), których cena nie dotknęła od kolejnego okresu.

    period_candles: świece D/W/M (open = poziom). price_candles: świece do sprawdzania
    dotknięcia (np. 1D). Dotyk = low <= poziom <= high. Zwraca do n najnowszych untapped.
    """
    res = []
    hist = [c for c in period_candles if c[0] < now_ms]
    for k, pc in enumerate(hist[:-1]):  # bieżący okres pomijamy
        nxt = hist[k + 1][0]
        lvl = pc[1]
        later = [c for c in price_candles if nxt <= c[0] < now_ms]
        if not any(c[3] <= lvl <= c[2] for c in later):
            res.append({"ts": pc[0], "poziom": lvl})
    return res[-n:]


def monthly_candles(d1: list) -> list:
    """Świece miesięczne złożone z dziennych (open = pierwszy dzień miesiąca)."""
    groups: dict[int, list] = {}
    for c in d1:
        groups.setdefault(month_start(c[0]), []).append(c)
    out = []
    for k in sorted(groups):
        g = groups[k]
        out.append((k, g[0][1], max(c[2] for c in g), min(c[3] for c in g), g[-1][4],
                    sum(c[5] for c in g)))
    return out


# ---------------------------------------------------------------- VWAP

def vwap(candles: list) -> float | None:
    """VWAP z hl2 (jak Multi VWAP Igora; karta fib-vwap §7: wybrać jeden wzór i trzymać)."""
    v = sum(c[5] for c in candles)
    if v <= 0:
        return None
    return sum((c[2] + c[3]) / 2 * c[5] for c in candles) / v


def vwap_series(candles: list) -> list:
    pv = vol = 0.0
    out = []
    for c in candles:
        pv += (c[2] + c[3]) / 2 * c[5]
        vol += c[5]
        out.append(pv / vol if vol > 0 else None)
    return out


def vwap_slope_bps(candles: list, k: int = 12) -> float | None:
    """Zmiana VWAP sesji przez ostatnie k świec, w punktach bazowych (1 bp = 0,01%)."""
    s = [x for x in vwap_series(candles) if x is not None]
    if len(s) <= k:
        return None
    return (s[-1] / s[-1 - k] - 1) * 10_000


# ---------------------------------------------------------------- profil wolumenu / TPO

def bucket_size(price: float) -> float:
    """Szerokość kubełka profilu ≈ 0,07% ceny, zaokrąglona do 1/2/2,5/5 × 10^k.
    BTC ~74k → 50 (jak w karcie profil-tpo §7). Dla innych rynków: HIPOTEZA."""
    raw = price * 0.0007
    e = 10 ** math.floor(math.log10(raw))
    for m in (1, 2, 2.5, 5, 10):
        if raw <= m * e * 1.5:
            return m * e
    return 10 * e


def _value_area(hist: dict, bucket: float, share: float = 0.70) -> dict | None:
    if not hist:
        return None
    ks = sorted(hist)
    tot = sum(hist.values())
    if tot <= 0:
        return None
    poc = max(ks, key=lambda k: (hist[k], -abs(k - ks[len(ks) // 2])))
    i = j = ks.index(poc)
    acc = hist[poc]
    while acc < share * tot and (i > 0 or j < len(ks) - 1):
        up = hist[ks[j + 1]] if j < len(ks) - 1 else -1
        dn = hist[ks[i - 1]] if i > 0 else -1
        if up >= dn:
            j += 1
            acc += up
        else:
            i -= 1
            acc += dn
    return {"poc": poc * bucket + bucket / 2, "vah": ks[j] * bucket + bucket,
            "val": ks[i] * bucket, "kubelek": bucket}


def volume_profile(candles: list, bucket: float, share: float = 0.70) -> dict | None:
    """Profil wolumenu: wolumen świecy rozłożony równo na zakres H–L (karta profil-tpo §7 pkt 1)."""
    hist: dict[int, float] = {}
    for c in candles:
        lo, hi = int(c[3] // bucket), int(c[2] // bucket)
        n = hi - lo + 1
        for k in range(lo, hi + 1):
            hist[k] = hist.get(k, 0.0) + c[5] / n
    return _value_area(hist, bucket, share)


def tpo_profile(candles30: list, bucket: float, share: float = 0.70) -> dict | None:
    """TPO: każda świeca 30m = jedna litera w każdym kubełku swojego zakresu.
    Zwraca TPOC/VA oraz liczbę single prints (kubełki z jedną literą wewnątrz profilu)."""
    hist: dict[int, float] = {}
    for c in candles30:
        for k in range(int(c[3] // bucket), int(c[2] // bucket) + 1):
            hist[k] = hist.get(k, 0.0) + 1
    va = _value_area(hist, bucket, share)
    if va:
        ks = sorted(hist)
        va["single_prints"] = sum(1 for k in ks[1:-1] if hist[k] == 1)
    return va


def naked_levels(levels: list, price_candles: list, now_ms: int) -> list:
    """levels: [{'ts_koniec': ms, 'poziom': x, ...}] — naked, jeśli żadna świeca od ts_koniec
    do teraz go nie dotknęła."""
    out = []
    for lv in levels:
        later = [c for c in price_candles if lv["ts_koniec"] <= c[0] < now_ms]
        if not any(c[3] <= lv["poziom"] <= c[2] for c in later):
            out.append(lv)
    return out


# ---------------------------------------------------------------- struktura

def pivots(candles: list, n: int = 2) -> list:
    """Fraktale rzędu n (n=1 → 3 świece jak Igor; n=2 → 5 świec). Pivot na indeksie i jest
    znany dopiero po zamknięciu świecy i+n — pole 'potw' to indeks potwierdzenia.
    Remis: lewa strona ściśle, prawa „>=” — z kilku równych szczytów pivotem jest pierwszy."""
    out = []
    for i in range(n, len(candles) - n):
        h, lo = candles[i][2], candles[i][3]
        left, right = candles[i - n:i], candles[i + 1:i + n + 1]
        if all(h > c[2] for c in left) and all(h >= c[2] for c in right):
            out.append({"i": i, "potw": i + n, "ts": candles[i][0], "cena": h, "typ": "H"})
        if all(lo < c[3] for c in left) and all(lo <= c[3] for c in right):
            out.append({"i": i, "potw": i + n, "ts": candles[i][0], "cena": lo, "typ": "L"})
    return out


def _labels(pts: list, up: str, dn: str) -> list:
    return [up if pts[k]["cena"] > pts[k - 1]["cena"] else dn for k in range(1, len(pts))]


def structure(candles: list, n: int = 2) -> dict:
    """Maszyna stanów struktury (karta struktura §7.1 pkt 1–5):
    - BOS = zamknięcie (nie knot) za ostatnim potwierdzonym swingiem,
    - MSB = BOS przeciwny do dotychczasowego trendu (zmiana struktury),
    - inwalidacja = ostatni potwierdzony swing przeciwny w chwili BOS,
    - knot za swingiem bez zamknięcia = kandydat SFP (nie BOS).
    `candles` muszą być zamknięte."""
    pv = pivots(candles, n)
    by_conf: dict[int, list] = {}
    for p in pv:
        by_conf.setdefault(p["potw"], []).append(p)
    trend = None
    sh = sl = None
    sh_broken = sl_broken = False
    events = []
    trend_series = []
    inval = None
    for j, c in enumerate(candles):
        for p in by_conf.get(j, []):
            if p["typ"] == "H":
                sh, sh_broken = p, False
            else:
                sl, sl_broken = p, False
        if sh and not sh_broken and c[4] > sh["cena"]:
            kind = "MSB" if trend == "spadkowy" else "BOS"
            trend, sh_broken = "wzrostowy", True
            inval = sl["cena"] if sl else None
            events.append({"ts": c[0], "typ": kind, "kier": "góra", "poziom": sh["cena"],
                           "inwalidacja": inval})
        elif sl and not sl_broken and c[4] < sl["cena"]:
            kind = "MSB" if trend == "wzrostowy" else "BOS"
            trend, sl_broken = "spadkowy", True
            inval = sh["cena"] if sh else None
            events.append({"ts": c[0], "typ": kind, "kier": "dół", "poziom": sl["cena"],
                           "inwalidacja": inval})
        trend_series.append(trend)
    known = [p for p in pv if p["potw"] < len(candles)]
    hs = [p for p in known if p["typ"] == "H"][-4:]
    ls = [p for p in known if p["typ"] == "L"][-4:]
    sfp = None
    if candles:
        last = candles[-1]
        if sh and not sh_broken and last[2] > sh["cena"] >= last[4]:
            sfp = {"strona": "high", "poziom": sh["cena"], "knot": last[2], "close": last[4]}
        elif sl and not sl_broken and last[3] < sl["cena"] <= last[4]:
            sfp = {"strona": "low", "poziom": sl["cena"], "knot": last[3], "close": last[4]}
    return {
        "trend": trend or "brak (za mało swingów)",
        "ostatnie_zdarzenie": events[-1] if events else None,
        "liczba_zdarzen": len(events),
        "swing_high": sh["cena"] if sh else None, "swing_high_zlamany": sh_broken,
        "swing_low": sl["cena"] if sl else None, "swing_low_zlamany": sl_broken,
        "highs": [(p["ts"], p["cena"]) for p in hs], "highs_etykiety": _labels(hs, "HH", "LH"),
        "lows": [(p["ts"], p["cena"]) for p in ls], "lows_etykiety": _labels(ls, "HL", "LL"),
        "sfp_kandydat": sfp,
        "pivoty": pv,
        "trend_seria": trend_series,  # trend po zamknięciu każdej świecy (bez lookahead)
    }


def one_time_framing(candles: list) -> dict:
    """Licznik kolejnych świec bez złamania poprzedniego low (w górę) / high (w dół)."""
    up = dn = 0
    for k in range(len(candles) - 1, 0, -1):
        if candles[k][3] >= candles[k - 1][3]:
            up += 1
        else:
            break
    for k in range(len(candles) - 1, 0, -1):
        if candles[k][2] <= candles[k - 1][2]:
            dn += 1
        else:
            break
    return {"w_gore": up, "w_dol": dn}


# ---------------------------------------------------------------- fibonacci

FIB_RET = (0.382, 0.5, 0.618, 0.66, 0.786)
FIB_EXT = (-0.272, -0.618, -1.0)


def fib_last_impulse(candles: list, pv: list) -> dict | None:
    """Fib ostatniego impulsu między ostatnim potwierdzonym swing high i swing low.
    1 = start impulsu, 0 = koniec; poziom(r) = koniec − (koniec − start)·r.
    CC = 0,618–0,66 (karta fib-vwap); ujemne = cele za końcem impulsu."""
    known = [p for p in pv if p["potw"] < len(candles)]
    if not known:
        return None
    last = max(known, key=lambda p: (p["i"], p["typ"] == "H"))
    prev_opp = [p for p in known if p["typ"] != last["typ"] and p["i"] < last["i"]]
    after = candles[last["i"] + 1:]
    w_toku = False
    if last["typ"] == "H":
        lo_after = min(after, key=lambda c: c[3]) if after else None
        if prev_opp and lo_after and lo_after[3] >= prev_opp[-1]["cena"]:
            # cena cofa się w impulsie L→H; jeśli po H był wyższy high, koniec przesuwa się
            start = prev_opp[-1]
            hi_after = max(after, key=lambda c: c[2])
            if hi_after[2] > last["cena"]:
                a, b, end_ts, w_toku = start["cena"], hi_after[2], hi_after[0], True
            else:
                a, b, end_ts = start["cena"], last["cena"], last["ts"]
            kier, start_ts = "w górę", start["ts"]
        elif lo_after:
            # noga w dół od ostatniego swing high, koniec jeszcze niepotwierdzony
            a, b, kier, start_ts, end_ts, w_toku = last["cena"], lo_after[3], "w dół", last["ts"], lo_after[0], True
        else:
            return None
    else:
        hi_after = max(after, key=lambda c: c[2]) if after else None
        if prev_opp and hi_after and hi_after[2] <= prev_opp[-1]["cena"]:
            start = prev_opp[-1]
            lo_after = min(after, key=lambda c: c[3])
            if lo_after[3] < last["cena"]:
                a, b, end_ts, w_toku = start["cena"], lo_after[3], lo_after[0], True
            else:
                a, b, end_ts = start["cena"], last["cena"], last["ts"]
            kier, start_ts = "w dół", start["ts"]
        elif hi_after:
            a, b, kier, start_ts, end_ts, w_toku = last["cena"], hi_after[2], "w górę", last["ts"], hi_after[0], True
        else:
            return None
    lv = {str(r): b - (b - a) * r for r in FIB_RET + FIB_EXT}
    price = candles[-1][4]
    return {"kierunek": kier, "start": a, "start_ts": start_ts, "koniec": b,
            "koniec_ts": end_ts, "poziomy": lv,
            "retracement_ceny": round((b - price) / (b - a), 4) if b != a else None,
            "koniec_niepotwierdzony": w_toku}


# ---------------------------------------------------------------- średnie

def ema(values: list, n: int) -> list:
    """EMA z rozgrzewką SMA z pierwszych n wartości (None przed rozgrzewką)."""
    if len(values) < n:
        return [None] * len(values)
    k = 2 / (n + 1)
    out = [None] * (n - 1)
    e = sum(values[:n]) / n
    out.append(e)
    for x in values[n:]:
        e = x * k + e * (1 - k)
        out.append(e)
    return out


def sma(values: list, n: int) -> list:
    out = []
    for i in range(len(values)):
        out.append(sum(values[i - n + 1:i + 1]) / n if i >= n - 1 else None)
    return out


# ---------------------------------------------------------------- derywaty

def oi_change(oi: list, hours: tuple = (1, 4, 24, 72)) -> dict:
    """oi = [(ts, wartość)] co 1h, rosnąco. Zmiana % za ostatnie h godzin."""
    out = {}
    for h in hours:
        out[f"{h}h"] = round((oi[-1][1] / oi[-1 - h][1] - 1) * 100, 3) if len(oi) > h else None
    return out


# ---------------------------------------------------------------- konfluencje

TIER_WAGA = {1: 3, 2: 2, 3: 1}


def confluence_zones(levels: list, tol_pct: float = 0.15) -> list:
    """Łączy poziomy leżące bliżej niż tol_pct (%) w strefy.
    levels = [{'nazwa','cena','tier'}]. Siła strefy = suma wag tierów (tier 1 = 3, 2 = 2, 3 = 1).
    Tolerancja 0,15% i wagi tierów: HIPOTEZA @quant (karta poziomy §7 mówi „odległość X”,
    tiery to adaptacja krypto z tej samej karty)."""
    pts = sorted((lv for lv in levels if lv.get("cena")), key=lambda x: x["cena"])
    zones: list = []
    for lv in pts:
        if zones and (lv["cena"] / zones[-1]["do"] - 1) * 100 <= tol_pct:
            z = zones[-1]
            z["do"] = lv["cena"]
            z["poziomy"].append(lv)
        else:
            zones.append({"od": lv["cena"], "do": lv["cena"], "poziomy": [lv]})
    for z in zones:
        z["sila"] = sum(TIER_WAGA.get(p["tier"], 1) for p in z["poziomy"])
        z["liczba"] = len(z["poziomy"])
        z["srodek"] = (z["od"] + z["do"]) / 2
    return zones
