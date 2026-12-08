"""Poziomy CC do narysowania w TradingView (@cctrader).

Czyta wyniki/<SYMBOL>_latest.json (snapshot.py) + świece 1h z publicznego API Bybit
i wypisuje JSON: linie (horizontal ray od świecy źródła) i strefy fib CC (prostokąty),
z dokładnym czasem świecy, z której poziom pochodzi. Nic nie rysuje i nic nie wysyła.

Użycie: python tv_poziomy.py BTCUSDT  ->  wyniki/<SYMBOL>_tv.json
"""
import json
import sys
import urllib.request
from pathlib import Path

import os
API = "https://api.bybit.com/v5/market/kline?category=" + os.environ.get("CC_KATEGORIA", "linear") + "&symbol={s}&interval=60&limit=1000"
TU = Path(__file__).resolve().parent
H = 3600_000
D = 24 * H


def klines_1h(sym):
    req = urllib.request.Request(API.format(s=sym), headers={"User-Agent": "cc-tv-poziomy/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rows = json.loads(r.read())["result"]["list"]
    return sorted(([int(x[0]), float(x[2]), float(x[3])] for x in rows), key=lambda x: x[0])


def czas_ekstremum(k, od, do, cena, gora):
    """Czas świecy 1h, w której padło ekstremum (high/low) w oknie [od, do)."""
    kand = [x for x in k if od <= x[0] < do]
    if not kand:
        return od
    x = min(kand, key=lambda x: abs((x[1] if gora else x[2]) - cena))
    return x[0]


def main(sym):
    d = json.load(open(TU / "wyniki" / f"{sym}_latest.json", encoding="utf-8"))
    k = klines_1h(sym)
    cena = d["cena"]
    teraz = d["now_ms"]
    dzis = teraz // D * D
    p = d["poziomy"]
    pon = dzis - ((dzis // D + 3) % 7) * D  # poniedziałek 00:00 UTC bieżącego tygodnia
    mies = int(d.get("miesiac_ts", 0)) or None
    linie, strefy = [], []

    def L(t, cena_, txt, kol, st=2):
        linie.append({"t": int(t // 1000), "p": round(cena_, 8), "txt": txt, "kol": kol, "st": st})

    # KROK 1: HTF
    import datetime as dt
    t_now = dt.datetime.utcfromtimestamp(teraz / 1000)
    mies = int(dt.datetime(t_now.year, t_now.month, 1).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
    L(mies, p["miesiac"]["open"], "mOpen", "wh", 0)
    L(pon, p["tydzien"]["open"], "wOpen", "wh", 0)
    pw = p["poprz_tydzien"]
    L(czas_ekstremum(k, pon - 7 * D, pon, pw["high"], True), pw["high"], "pwH", "rd")
    L(czas_ekstremum(k, pon - 7 * D, pon, pw["low"], False), pw["low"], "pwL", "gn")
    mo = p["monday"]
    L(czas_ekstremum(k, pon, pon + D, mo["high"], True), mo["high"], "Monday High", "yl")
    L(czas_ekstremum(k, pon, pon + D, mo["low"], False), mo["low"], "Monday Low", "yl")
    L(pon, mo["mid"], "Monday Mid", "yl", 1)
    # KROK 2: dzienne
    pd = p["poprz_dzien"]
    L(dzis, p["dzien"]["open"], "dOpen", "wh", 0)
    L(czas_ekstremum(k, dzis - D, dzis, pd["high"], True), pd["high"], "PDH", "rd")
    L(czas_ekstremum(k, dzis - D, dzis, pd["low"], False), pd["low"], "PDL", "gn")
    L(dzis - D, pd["eq"], "pdEQ", "gr", 1)
    for u in d["stare_otwarcia_untapped"].get("D", []):
        if abs(u["poziom"] / cena - 1) < 0.12 and u["ts"] >= dzis - 6 * D:
            dzien = dt.datetime.utcfromtimestamp(u["ts"] / 1000).strftime("%d.%m")
            L(u["ts"], u["poziom"], f"dOpen {dzien} (niezamknięty)", "gr")
    # KROK 3: profil
    pr = d["profil"]["dni"][-1]
    t0 = pr["ts_koniec"] - D
    L(t0, pr["vah"], "pdVAH", "pu")
    L(t0, pr["poc"], "pdPOC", "pu", 0)
    L(t0, pr["val"], "pdVAL", "pu")
    for n in d["profil"].get("naked_poc_D", []):
        if abs(n["poziom"] / cena - 1) < 0.15:
            L(n["ts_koniec"] - D, n["poziom"], f"nPOC {n['dzien']}", "pu", 1)
    # KROK 4: fib CC
    okno = {"1D": D, "4H": 4 * H, "1H": H}
    kol = {"1D": "gd", "4H": "rd", "1H": "rl"}
    for tf, f in d["fib"].items():
        gora = f["kierunek"] == "w górę"
        tA = czas_ekstremum(k, f["start_ts"], f["start_ts"] + okno[tf], f["start"], not gora)
        tB = czas_ekstremum(k, f["koniec_ts"], f["koniec_ts"] + okno[tf], f["koniec"], gora)
        lo, hi = sorted([f["poziomy"]["0.618"], f["poziomy"]["0.66"]])
        strefy.append({"t1": int(tB // 1000), "lo": round(lo, 8), "hi": round(hi, 8),
                       "txt": f"fib {tf} CC 0.618–0.66", "kol": kol[tf], "tA": int(tA // 1000), "pA": f["start"], "pB": f["koniec"]})
    out = {"symbol": sym, "cena": cena, "linie": linie, "strefy": strefy}
    (TU / "wyniki" / f"{sym}_tv.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1].upper())
