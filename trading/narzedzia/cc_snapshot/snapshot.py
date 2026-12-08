"""cc_snapshot — mapa poziomów i struktury wg Chart Champions z publicznych danych Bybit.

Użycie:  python snapshot.py BTCUSDT            (raport tekstowy + JSON w wyniki/)
         python snapshot.py ETHUSDT --json     (tylko JSON na stdout)

To są FAKTY z danych, nie werdykt. Werdykt (setup / brak setupu) wydaje @cctrader.
Bez kluczy API, bez zleceń. Brak danych = błąd i koniec (fail-closed).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time

import bybit
import cechy as C
import sequence as Q

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "wyniki")
VERSION = "1.0"
H = 3_600_000


def _t(ms: int | None) -> str:
    if ms is None:
        return "-"
    return dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc).strftime("%d.%m %H:%M")


def _d(ms: int) -> str:
    return dt.datetime.fromtimestamp(ms / 1000, tz=dt.timezone.utc).strftime("%d.%m.%y")


def fetch(symbol: str, now_ms: int) -> dict:
    ds = C.day_start(now_ms)
    pms = C.prev_month_start(now_ms)
    pws = C.week_start(now_ms) - C.WEEK
    kat = os.environ.get("CC_KATEGORIA", "linear")  # "inverse" dla BTCUSD (wykres BYBIT:BTCUSD.P)
    k = lambda iv, start: bybit.klines(symbol, iv, start, now_ms, category=kat)
    return {
        "inst": bybit.instrument(symbol, category=kat),
        "tick": bybit.ticker(symbol, category=kat),
        "W": k("W", now_ms - 300 * C.WEEK),
        "D": k("D", now_ms - 420 * C.DAY),
        "240": k("240", now_ms - 120 * C.DAY),
        "60": k("60", min(pms, now_ms - 30 * C.DAY)),
        "30": k("30", ds - 21 * C.DAY),
        "15": k("15", ds - 4 * C.DAY),
        "5": k("5", min(pws, ds - 21 * C.DAY)),
        "oi": bybit.open_interest(symbol, "1h", 200, category=kat),
        "fund": bybit.funding(symbol, 30, category=kat),
    }


def build(symbol: str, raw: dict, now_ms: int) -> dict:
    ms = bybit.INTERVAL_MS
    tk = raw["tick"]
    price = float(tk["lastPrice"])
    tick_size = float(raw["inst"]["priceFilter"]["tickSize"])
    bucket = max(C.bucket_size(price), tick_size)
    cl = {iv: C.closed(raw[iv], ms[iv], now_ms) for iv in ("W", "D", "240", "60", "30", "15", "5")}
    d1, m5, m30 = raw["D"], raw["5"], raw["30"]
    ds, ws, mst = C.day_start(now_ms), C.week_start(now_ms), C.month_start(now_ms)
    pws, pms = ws - C.WEEK, C.prev_month_start(now_ms)

    snap: dict = {"symbol": symbol, "wersja": VERSION, "czas_utc": _t(now_ms), "now_ms": now_ms,
                  "cena": price, "mark": float(tk["markPrice"]), "kubelek_profilu": bucket,
                  "uwagi": []}

    # --- poziomy D/W/M
    kl = C.key_levels(d1, now_ms)
    snap["uwagi"] += kl.pop("uwagi")
    snap["poziomy"] = kl
    snap["stare_otwarcia_untapped"] = {
        "D": C.untapped_opens(d1, d1, now_ms, n=8),
        "W": C.untapped_opens(raw["W"], d1, now_ms, n=6),
        "M": C.untapped_opens(C.monthly_candles(d1), d1, now_ms, n=6),
    }

    # --- VWAP (hl2) bieżące i zamknięcia poprzednich okresów
    snap["vwap"] = {
        "D": C.vwap(C.window(m5, ds, now_ms)),
        "W": C.vwap(C.window(m5, ws, now_ms)),
        "M": C.vwap(C.window(raw["60"], mst, now_ms)),
        "poprz_D_close": C.vwap(C.window(cl["5"], ds - C.DAY, ds)),
        "poprz_W_close": C.vwap(C.window(cl["5"], pws, ws)),
        "poprz_M_close": C.vwap(C.window(cl["60"], pms, mst)),
        "nachylenie_D_bps_1h": C.vwap_slope_bps(C.window(m5, ds, now_ms), 12),
    }

    # --- profile
    days = []
    for k in range(6, 0, -1):
        s = ds - k * C.DAY
        vp = C.volume_profile(C.window(cl["5"], s, s + C.DAY), bucket)
        if vp:
            vp.update({"dzien": _t(s)[:5], "ts_koniec": s + C.DAY})
            days.append(vp)
    today_vp = C.volume_profile(C.window(m5, ds, now_ms), bucket)
    prof = {
        "dzis_do_teraz": today_vp,
        "dni": days,
        "poprz_tydzien": C.volume_profile(C.window(cl["5"], pws, ws), bucket),
        "tydzien_do_teraz": C.volume_profile(C.window(m5, ws, now_ms), bucket),
        "poprz_miesiac": C.volume_profile(C.window(cl["60"], pms, mst), bucket * 2),
        "tpo_poprz_dzien": C.tpo_profile(C.window(cl["30"], ds - C.DAY, ds), bucket),
        "tpo_dzis": C.tpo_profile(C.window(m30, ds, now_ms), bucket),
    }
    # naked POC dzienne z 21 dni (5m)
    reg = []
    for k in range(21, 0, -1):
        s = ds - k * C.DAY
        vp = C.volume_profile(C.window(cl["5"], s, s + C.DAY), bucket)
        if vp:
            reg.append({"dzien": _t(s)[:5], "ts_koniec": s + C.DAY, "poziom": vp["poc"]})
    prof["naked_poc_D"] = C.naked_levels(reg, m5, now_ms)
    snap["profil"] = prof
    pd_vp = days[-1] if days else None
    if pd_vp and kl.get("dzien"):
        o = kl["dzien"]["open"]
        pdr = kl.get("poprz_dzien") or {}
        if pd_vp["val"] <= o <= pd_vp["vah"]:
            klasa = "w pdVA"
        elif pdr and pdr["low"] <= o <= pdr["high"]:
            klasa = "poza pdVA, w pdRange"
        else:
            klasa = "poza pdRange"
        snap["otwarcie_dnia_klasa"] = klasa  # karta profil-tpo §7 pkt 3

    # --- struktura per TF
    st = {}
    for iv, name in (("D", "1D"), ("240", "4H"), ("60", "1H"), ("15", "15m")):
        s = C.structure(cl[iv], n=2)
        s.pop("pivoty")
        s.pop("trend_seria")
        st[name] = s
    snap["struktura"] = st
    snap["otf_30m"] = C.one_time_framing(cl["30"][-48:])

    # --- fib ostatniego impulsu
    snap["fib"] = {}
    for iv, name in (("D", "1D"), ("240", "4H"), ("60", "1H")):
        snap["fib"][name] = C.fib_last_impulse(cl[iv], C.pivots(cl[iv], 2))

    # --- Sequence / TD (port wskaźnika Igora, karta wskazniki)
    snap["sequence"] = {name: Q.summary(cl[iv], 30) for iv, name in
                        (("W", "1W"), ("D", "1D"), ("240", "4H"), ("60", "1H"))}

    # --- średnie (karta struktura §7.1 pkt 13)
    sr = {}
    for iv, name in (("D", "1D"), ("240", "4H")):
        c = [x[4] for x in cl[iv]]
        e55, e200, s50 = C.ema(c, 55), C.ema(c, 200), C.sma(c, 50)
        sr[name] = {"EMA55": e55[-1], "EMA200": e200[-1], "SMA50": s50[-1],
                    "SMA50_zmiana_10_swiec_pct": (round((s50[-1] / s50[-11] - 1) * 100, 3)
                                                  if s50[-1] and s50[-11] else None)}
    wc = [x[4] for x in cl["W"]]
    sr["1W"] = {"EMA50": C.ema(wc, 50)[-1], "EMA200": C.ema(wc, 200)[-1], "swiec": len(wc)}
    snap["srednie"] = sr

    # --- derywaty
    oi = raw["oi"]
    snap["derywaty"] = {
        "OI": oi[-1][1], "OI_ts": _t(oi[-1][0]), "OI_zmiana_pct": C.oi_change(oi),
        "funding_teraz": float(tk["fundingRate"]),
        "funding_ostatnie": [round(r * 100, 4) for _, r in raw["fund"][-6:]],
        "funding_srednia_30_pct": round(sum(r for _, r in raw["fund"]) / len(raw["fund"]) * 100, 4),
        "zmiana_24h_pct": round(float(tk["price24hPcnt"]) * 100, 3),
    }

    # --- pozycja w zakresach
    pdr, tw = kl.get("poprz_dzien"), kl.get("tydzien")
    snap["pozycja"] = {
        "w_pdRange": C.range_position(price, pdr["low"], pdr["high"]) if pdr else None,
        "w_tygodniu": C.range_position(price, tw["low"], tw["high"]) if tw else None,
        "nad_VWAP_D": (price > snap["vwap"]["D"]) if snap["vwap"]["D"] else None,
    }

    # --- konfluencje
    snap["strefy"] = _zones(snap, price)

    # --- świeżość danych (fail-closed: stare dane = ostrzeżenie w raporcie)
    lag = (now_ms - (cl["5"][-1][0] + ms["5"])) / 60_000 if cl["5"] else None
    snap["opoznienie_5m_min"] = round(lag, 1) if lag is not None else None
    if lag is None or lag > 15:
        snap["uwagi"].append(f"dane 5m nieświeże (opóźnienie {lag} min)")
    return snap


def _zones(s: dict, price: float) -> dict:
    """Lista poziomów z tierami. Przydział tierów: propozycja @quant na bazie karty poziomy §7
    (tier 1 = pw/pm VA i zakresy, tier 2 = otwarcia, VWAP, nPOC, pd, tier 3 = fib, pivoty)."""
    L = []
    add = lambda n, p, t: p is not None and L.append({"nazwa": n, "cena": p, "tier": t})
    kl, pr, vw = s["poziomy"], s["profil"], s["vwap"]
    for key, tag, t in (("poprz_tydzien", "pw", 1), ("poprz_miesiac", "pm", 1), ("poprz_dzien", "pd", 2)):
        x = kl.get(key)
        if x:
            add(f"{tag}H", x["high"], t)
            add(f"{tag}L", x["low"], t)
            add(f"{tag}EQ", x["eq"], 3)
    for key, tag, t in (("poprz_tydzien", "pw", 1), ("poprz_miesiac", "pm", 1)):
        x = pr.get(key)
        if x:
            add(f"{tag}VAH", x["vah"], t)
            add(f"{tag}POC", x["poc"], t)
            add(f"{tag}VAL", x["val"], t)
    if pr["dni"]:
        x = pr["dni"][-1]
        add("pdVAH", x["vah"], 2)
        add("pdPOC", x["poc"], 2)
        add("pdVAL", x["val"], 2)
    for key, tag in (("dzien", "dOpen"), ("tydzien", "wOpen"), ("miesiac", "mOpen")):
        if kl.get(key):
            add(tag, kl[key]["open"], 2)
    if kl.get("monday"):
        add("MonH", kl["monday"]["high"], 2)
        add("MonL", kl["monday"]["low"], 2)
        add("MonMid", kl["monday"]["mid"], 3)
    for k, tag in (("D", "dVWAP"), ("W", "wVWAP"), ("M", "mVWAP"), ("poprz_D_close", "pdVWAP"),
                   ("poprz_W_close", "pwVWAP"), ("poprz_M_close", "pmVWAP")):
        add(tag, vw.get(k), 2)
    for x in pr["naked_poc_D"]:
        add(f"nPOC {x['dzien']}", x["poziom"], 2)
    for tf, lst in s["stare_otwarcia_untapped"].items():
        for x in lst:
            add(f"old {tf}open {_d(x['ts'])}", x["poziom"], 2)
    for tf, f in s["fib"].items():
        if f:
            add(f"fib{tf} 0.618", f["poziomy"]["0.618"], 3)
            add(f"fib{tf} 0.66", f["poziomy"]["0.66"], 3)
    for tf, q in s.get("sequence", {}).items():
        if tf in ("1D", "4H"):  # tylko świeże TDST (≤ 60 świec od 9) — HIPOTEZA
            for side, lab in (("buy", "res"), ("sell", "sup")):
                if (q[side]["tdst_wiek_swiec"] or 999) <= 60:
                    add(f"TDST {lab} {tf}", q[side]["tdst"], 3)
    pv = kl.get("pivot_d")
    if pv:
        for k in ("P", "R1", "S1"):
            add(f"pivot {k}", pv[k], 3)
    zones = C.confluence_zones(L)
    for z in zones:
        z["odl_pct"] = round((z["srodek"] / price - 1) * 100, 3)
    above = [z for z in zones if z["od"] > price][:6]
    below = [z for z in zones if z["do"] < price][-6:][::-1]
    at = [z for z in zones if z["od"] <= price <= z["do"]]
    return {"nad": above, "pod": below, "na_cenie": at, "liczba_poziomow": len(L)}


# ---------------------------------------------------------------- raport

def _f(x, d=0):
    if x is None:
        return "-"
    return f"{x:,.{d}f}".replace(",", " ")


def report(s: dict) -> str:
    p = s["cena"]
    d = 0 if p >= 10_000 else 1 if p >= 1_000 else 2 if p >= 10 else 4
    f = lambda x: _f(x, d)
    kl, st, dv = s["poziomy"], s["struktura"], s["derywaty"]
    out = [f"=== CC SNAPSHOT {s['symbol']} · {s['czas_utc']} UTC · cena {f(p)} (mark {f(s['mark'])}) ===",
           "Fakty z danych Bybit, nie werdykt. Werdykt: @cctrader.", ""]
    if s["uwagi"]:
        out += ["UWAGI: " + "; ".join(s["uwagi"]), ""]
    out.append("STRUKTURA (fraktal 5 świec, BOS/MSB tylko na zamknięciu):")
    for tf, x in st.items():
        ev = x["ostatnie_zdarzenie"]
        evs = (f"{ev['typ']} {ev['kier']} {_t(ev['ts'])} przez {f(ev['poziom'])}, inwalidacja {f(ev['inwalidacja'])}"
               if ev else "brak zdarzeń")
        sfp = x["sfp_kandydat"]
        sfps = f" | SFP-kandydat {sfp['strona']} {f(sfp['poziom'])}" if sfp else ""
        out.append(f"  {tf:>3}: {x['trend']:<10} | {evs} | highs {x['highs_etykiety']} lows {x['lows_etykiety']}"
                   f" | swing H {f(x['swing_high'])}{'✗' if x['swing_high_zlamany'] else ''}"
                   f" L {f(x['swing_low'])}{'✗' if x['swing_low_zlamany'] else ''}{sfps}")
    o = s["otf_30m"]
    out.append(f"  OTF 30m: w górę {o['w_gore']} świec, w dół {o['w_dol']} świec")
    out.append("")
    out.append("POZIOMY:")
    dz, pd_, tw, pw, mc, pm = (kl.get(k) for k in ("dzien", "poprz_dzien", "tydzien", "poprz_tydzien",
                                                   "miesiac", "poprz_miesiac"))
    if dz and pd_:
        q = kl.get("dopen_w_pdrange", {})
        out.append(f"  D: dOpen {f(dz['open'])} | pdH {f(pd_['high'])} pdL {f(pd_['low'])} pdEQ {f(pd_['eq'])}"
                   f" pdC {f(pd_['close'])} | dziś H {f(dz['high'])} L {f(dz['low'])}"
                   f" | dOpen w pdRange: kwartyl {q.get('kwartyl')} ({q.get('frac')})"
                   f" | otwarcie: {s.get('otwarcie_dnia_klasa', '-')}")
    if tw and pw:
        out.append(f"  W: wOpen {f(tw['open'])} | pwH {f(pw['high'])} pwL {f(pw['low'])} pwEQ {f(pw['eq'])}"
                   f" | tydz. H {f(tw['high'])} L {f(tw['low'])}")
    if mc and pm:
        out.append(f"  M: mOpen {f(mc['open'])} | pmH {f(pm['high'])} pmL {f(pm['low'])} pmEQ {f(pm['eq'])}")
    if kl.get("monday"):
        m = kl["monday"]
        out.append(f"  Monday range: H {f(m['high'])} L {f(m['low'])} mid {f(m['mid'])}"
                   f"{' (w trakcie)' if m['w_trakcie'] else ''}")
    uo = s["stare_otwarcia_untapped"]
    out.append("  Untapped opens: " + " | ".join(
        f"{tf}: " + (", ".join(f"{f(x['poziom'])}({_d(x['ts'])})" for x in v) or "-") for tf, v in uo.items()))
    vw = s["vwap"]
    out.append(f"  VWAP(hl2): D {f(vw['D'])} W {f(vw['W'])} M {f(vw['M'])} | prev close D {f(vw['poprz_D_close'])}"
               f" W {f(vw['poprz_W_close'])} M {f(vw['poprz_M_close'])} | nachylenie D {_f(vw['nachylenie_D_bps_1h'], 1)} bp/1h")
    out.append("")
    pr = s["profil"]
    out.append(f"PROFIL (kubełek {_f(s['kubelek_profilu'], 4).rstrip('0').rstrip('.')}; VA 70%; wolumen z 5m rozłożony na H–L):")
    for x in pr["dni"][-3:]:
        out.append(f"  {x['dzien']}: POC {f(x['poc'])} VAH {f(x['vah'])} VAL {f(x['val'])}")
    for key, lab in (("dzis_do_teraz", "dziś (do teraz)"), ("poprz_tydzien", "poprz. tydzień"),
                     ("tydzien_do_teraz", "tydzień (do teraz)"), ("poprz_miesiac", "poprz. miesiąc (1h)")):
        x = pr.get(key)
        if x:
            out.append(f"  {lab}: POC {f(x['poc'])} VAH {f(x['vah'])} VAL {f(x['val'])}")
    t = pr.get("tpo_poprz_dzien")
    if t:
        out.append(f"  TPO poprz. dzień: TPOC {f(t['poc'])} VAH {f(t['vah'])} VAL {f(t['val'])}, single prints {t['single_prints']}")
    out.append("  Naked POC (D, 21 dni): " + (", ".join(f"{f(x['poziom'])}({x['dzien']})" for x in pr["naked_poc_D"]) or "brak"))
    out.append("")
    out.append("FIB ostatniego impulsu (CC = 0.618–0.66):")
    for tf, x in s["fib"].items():
        if not x:
            out.append(f"  {tf}: brak potwierdzonych swingów")
            continue
        lv = x["poziomy"]
        out.append(f"  {tf}: {x['kierunek']} {f(x['start'])}→{f(x['koniec'])} ({_t(x['koniec_ts'])})"
                   f"{' [noga w toku, koniec niepotwierdzony]' if x['koniec_niepotwierdzony'] else ''} | 0.382 {f(lv['0.382'])}"
                   f" 0.5 {f(lv['0.5'])} CC {f(lv['0.618'])}–{f(lv['0.66'])} 0.786 {f(lv['0.786'])}"
                   f" | −0.272 {f(lv['-0.272'])} −0.618 {f(lv['-0.618'])} | cena na {x['retracement_ceny']}")
    out.append("")
    out.append("SEQUENCE (TD Igora; setup 1–9, countdown 1–13; TDST):")
    for tf, q in s["sequence"].items():
        b, se = q["buy"], q["sell"]
        ev = sorted(b["zdarzenia"] + se["zdarzenia"], key=lambda e: e["ts"])[-3:]
        evs = ", ".join(f"{e['strona']} {e['typ']}{'P' if e.get('perfect') else ''} {_t(e['ts'])}"
                        for e in ev) or "brak 9/13 w 30 świecach"
        cdl = lambda x: f"{x['countdown']}{' (13 odroczone)' if x['countdown_13_odroczone'] else ''}"
        out.append(f"  {tf}: buy setup {b['setup']} cd {cdl(b)} | sell setup {se['setup']} cd {cdl(se)}"
                   f" | TDST res {f(b['tdst'])} ({b['tdst_wiek_swiec']} św.) sup {f(se['tdst'])} ({se['tdst_wiek_swiec']} św.)"
                   f" | ostatnie: {evs}")
    out.append("  (P = perfected; 9/13 to sygnał tylko w lokalizacji — karta wskazniki §3.4)")
    out.append("")
    sr = s["srednie"]
    out.append("ŚREDNIE: " + " | ".join(
        f"{tf}: " + " ".join(f"{k} {f(v) if 'pct' not in k and k != 'swiec' else v}" for k, v in x.items())
        for tf, x in sr.items()))
    out.append(f"DERYWATY: OI {_f(dv['OI'])} ({dv['OI_ts']}) zmiana {dv['OI_zmiana_pct']} | funding teraz "
               f"{dv['funding_teraz'] * 100:.4f}% ostatnie {dv['funding_ostatnie']} śr.30 {dv['funding_srednia_30_pct']}%"
               f" | 24h {dv['zmiana_24h_pct']}%")
    po = s["pozycja"]
    out.append(f"POZYCJA: w pdRange {po['w_pdRange']} | w tygodniu {po['w_tygodniu']} | nad dVWAP: {po['nad_VWAP_D']}")
    out.append("")
    z = s["strefy"]
    out.append(f"STREFY KONFLUENCJI (tolerancja 0,15%, siła = suma wag tierów 3/2/1; {z['liczba_poziomow']} poziomów):")
    fmt = lambda q: (f"  {f(q['od'])}–{f(q['do'])} ({q['odl_pct']:+.2f}%) siła {q['sila']}: "
                     + ", ".join(x["nazwa"] for x in q["poziomy"]))
    for q in z["na_cenie"]:
        out.append("  [NA CENIE]" + fmt(q)[1:])
    out.append(" Nad ceną:")
    out += [fmt(q) for q in z["nad"]]
    out.append(" Pod ceną:")
    out += [fmt(q) for q in z["pod"]]
    out.append("")
    out.append("Brak w snapshot: footprint, delta/CVD, DOM, likwidacje — do oceny w ATAS (dane live).")
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description="CC snapshot z publicznych danych Bybit")
    ap.add_argument("symbol", nargs="?", default="BTCUSDT")
    ap.add_argument("--json", action="store_true", help="tylko JSON na stdout")
    a = ap.parse_args()
    sym = a.symbol.upper()
    if not sym.endswith("USDT") and os.environ.get("CC_KATEGORIA", "linear") != "inverse":
        sym += "USDT"
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    now = int(time.time() * 1000)
    try:
        raw = fetch(sym, now)
        s = build(sym, raw, now)
    except bybit.DataError as e:
        print(f"BŁĄD DANYCH: {e}. Snapshot nie powstał — nie oceniaj na niepełnych danych.", file=sys.stderr)
        return 2
    os.makedirs(OUT_DIR, exist_ok=True)
    path = os.path.join(OUT_DIR, f"{sym}_latest.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(s, fh, ensure_ascii=False, indent=1, default=str)
    if a.json:
        print(json.dumps(s, ensure_ascii=False, default=str))
    else:
        print(report(s))
        print(f"\nJSON: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
