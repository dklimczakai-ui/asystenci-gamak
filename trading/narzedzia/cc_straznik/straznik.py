"""Strażnik CC (@cctrader): sweep poziomu, reclaim i MSB na 1m, tylko longi.

Używa wyłącznie publicznego API Bybit (bez kluczy). NIE składa zleceń.
Co minutę sprawdza poziomy z poziomy.json. Gdy dla danego poziomu jednocześnie:
  1) 1m low zszedł pod poziom (sweep) w ostatnich OKNO_MIN minutach,
  2) zamknięta świeca 1m wróciła nad poziom (reclaim),
  3) zamknięcie 1m przebiło ostatni lower high sprzed dołka (MSB / MS change),
wypisuje ALERT z wejściem, SL (1% za dołkiem sweepu) i TP, po czym kończy działanie,
żeby asystent dostał sygnał. Po 22:00 PL kończy się sam (zasada: brak tradów po 22:00).

Uruchomienie: python straznik.py poziomy.json
"""
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

API = "https://api.bybit.com/v5/market"
PL = ZoneInfo("Europe/Warsaw")
OKNO_MIN = 120          # jak dawno mógł być sweep
MAX_GLEBOKOSC = 0.03    # sweep głębszy niż 3% = to już nie SFP, ignoruj
ZAPAS_SL = 0.01         # SL 1% za dołkiem sweepu (za pulą płynności)
GODZINA_KONCA = 22
# pamięć zgłoszonych ruchów: po restarcie ten sam sweep nie dzwoni drugi raz
PLIK_ZGLOSZONE = __import__("os").path.join(__import__("os").path.dirname(__import__("os").path.abspath(__file__)), "zgloszone.json")


def get(url, proby=3):
    for i in range(proby):
        req = urllib.request.Request(url, headers={"User-Agent": "cc-straznik/1.0"})
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read())
        if d.get("retCode") == 0 and d.get("result", {}).get("list") is not None:
            return d
        time.sleep(2 + 2 * i)
    raise RuntimeError(f"API retCode={d.get('retCode')} {d.get('retMsg')}")


_CACHE = {}


def klines_1m(sym, n=180):
    # jedna odpowiedź na symbol na minutę (wszystkie poziomy liczone z tych samych świec)
    klucz = (sym, int(time.time() // 60))
    if klucz in _CACHE:
        return _CACHE[klucz]
    d = get(f"{API}/kline?category=linear&symbol={sym}&interval=1&limit={n}")
    rows = sorted(d["result"]["list"], key=lambda x: int(x[0]))
    _CACHE.clear()
    _CACHE[klucz] = wynik = [dict(t=int(x[0]), o=float(x[1]), h=float(x[2]), l=float(x[3]), c=float(x[4]), v=float(x[5])) for x in rows]
    return wynik


def oi_zmiana(sym):
    d = get(f"{API}/open-interest?category=linear&symbol={sym}&intervalTime=5min&limit=24")
    rows = sorted(d["result"]["list"], key=lambda x: int(x["timestamp"]))
    vals = [float(x["openInterest"]) for x in rows]
    if len(vals) < 4:
        return None
    szczyt = max(vals[-12:])
    return (vals[-1] / szczyt - 1) * 100, (vals[-1] / vals[-4] - 1) * 100


def powiadom(tekst):
    """Dźwięk + okienko na pulpicie, od razu, bez czekania na asystenta (tylko Windows)."""
    try:
        import subprocess
        import winsound
        for _ in range(3):
            winsound.Beep(1200, 250)
        bezp = tekst.replace("'", "")
        subprocess.Popen(["powershell", "-NoProfile", "-Command",
                          "Add-Type -AssemblyName PresentationFramework;"
                          f"[System.Windows.MessageBox]::Show('{bezp}','Strażnik CC')"])
    except Exception as e:
        print(f"  (powiadomienie nie wyszło: {e})")


def pl(ts_ms):
    return datetime.fromtimestamp(ts_ms / 1000, tz=timezone.utc).astimezone(PL).strftime("%H:%M")


def fmt(x):
    return f"{x:.8f}".rstrip("0").rstrip(".") if x < 1 else f"{x:,.2f}".replace(",", " ")


def sprawdz(sym, poziom, tp_lista, start_ms, kierunek="long"):
    """long: sweep pod poziom -> close nad poziomem i nad ostatnim LH.
    short (lustro): sweep nad opór -> close pod oporem i pod ostatnim HL."""
    k = klines_1m(sym)[:-1]  # tylko zamknięte świece
    if len(k) < 30:
        return None
    s = 1 if kierunek == "long" else -1
    # w trybie short odwracamy znak cen, logika zostaje ta sama
    lo = lambda b: b["l"] if s == 1 else -b["h"]
    hi = lambda b: b["h"] if s == 1 else -b["l"]
    cl = lambda b: s * b["c"]
    p = s * poziom
    teraz = k[-1]["t"]
    od = teraz - OKNO_MIN * 60_000
    pod = [i for i, b in enumerate(k) if b["t"] >= od and lo(b) < p]
    if not pod:
        return None
    i_ext = min(pod, key=lambda i: lo(k[i]))
    ekstremum = lo(k[i_ext])
    if (p - ekstremum) / abs(p) > MAX_GLEBOKOSC:
        return None
    # ostatni pivot (2/2) przeciwny do sweepu przed ekstremum, max 60 świec wstecz
    piv = None
    for j in range(i_ext - 2, max(i_ext - 60, 2), -1):
        if j + 2 >= len(k):
            continue
        if hi(k[j]) >= max(hi(k[j - 2]), hi(k[j - 1]), hi(k[j + 1]), hi(k[j + 2])):
            piv = hi(k[j])
            break
    if piv is None:
        return None
    ost = k[-1]
    if ost["t"] < start_ms:  # tylko świece zamknięte po starcie strażnika
        return None
    juz_bylo = any(cl(b) > piv and cl(b) > p for b in k[i_ext + 1:-1])
    if cl(ost) > p and cl(ost) > piv and not juz_bylo:
        return dict(dolek=s * ekstremum, t_dolek=k[i_ext]["t"], lh=s * piv, wejscie=ost["c"], t=ost["t"])
    return None


def main():
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    try:
        zgloszone = set(json.load(open(PLIK_ZGLOSZONE, encoding="utf-8")))
    except (OSError, ValueError):
        zgloszone = set()
    start_ms = int(time.time() * 1000) - 60_000
    print(f"Strażnik start {datetime.now(PL):%H:%M}, poziomy:", flush=True)
    for sym, c in cfg.items():
        print(f"  {sym}: long {', '.join(fmt(p) for p in c.get('poziomy', []))} | short {', '.join(fmt(p) for p in c.get('opory', []))}{'  [' + c['uwaga'] + ']' if c.get('uwaga') else ''}", flush=True)
    while True:
        if datetime.now(PL).hour >= GODZINA_KONCA:
            print("22:00, koniec pracy strażnika (zasada: brak tradów po 22:00).", flush=True)
            return
        for sym, c in cfg.items():
            zadania = [("long", p, c["tp"]) for p in c.get("poziomy", [])]
            zadania += [("short", p, c.get("tp_short", [])) for p in c.get("opory", [])]
            for kier, poziom, tps in zadania:
                try:
                    s = sprawdz(sym, poziom, tps, start_ms, kier)
                except Exception as e:  # sieć / API, próbujemy w następnej minucie
                    print(f"{datetime.now(PL):%H:%M} {sym} błąd: {e}", flush=True)
                    continue
                finally:
                    time.sleep(0.3)
                if not s:
                    continue
                klucz = f"{sym}|{kier}|{s['dolek']}|{s['t_dolek']}"
                if klucz in zgloszone:  # ten sam ruch przeciął kolejny poziom = duplikat
                    continue
                zgloszone.add(klucz)
                with open(PLIK_ZGLOSZONE, "w", encoding="utf-8") as fz:
                    json.dump(sorted(zgloszone), fz)
                znak = 1 if kier == "long" else -1
                sl = s["dolek"] * (1 - znak * ZAPAS_SL)
                ryzyko = abs(s["wejscie"] - sl)
                oi = oi_zmiana(sym)
                print("=" * 60)
                if kier == "long":
                    print(f"ALERT LONG {sym} {pl(s['t'])} PL: sweep {fmt(poziom)} -> reclaim + MSB 1m w górę")
                    print(f"  dołek sweepu: {fmt(s['dolek'])} ({pl(s['t_dolek'])}), przebity LH: {fmt(s['lh'])}")
                else:
                    print(f"ALERT SHORT {sym} {pl(s['t'])} PL: SFP oporu {fmt(poziom)} -> powrót pod + MSB 1m w dół")
                    print(f"  szczyt sweepu: {fmt(s['dolek'])} ({pl(s['t_dolek'])}), przebity HL: {fmt(s['lh'])}")
                print(f"  wejście (close 1m): {fmt(s['wejscie'])}  SL: {fmt(sl)}  ryzyko: {ryzyko / s['wejscie'] * 100:.2f}%")
                for tp in [t for t in tps if znak * (t - s["wejscie"]) > 0]:
                    print(f"  TP {fmt(tp)} = {abs(tp - s['wejscie']) / ryzyko:.1f}R")
                if oi:
                    if kier == "long":
                        opis = "spada = shorty się zamykają" if oi[1] < 0 else "rośnie = brak potwierdzenia OI"
                    else:
                        opis = "spada = longi się zamykają" if oi[1] < 0 else "rośnie = nowe longi uwięzione nad oporem?"
                    print(f"  OI: {oi[0]:+.2f}% od szczytu 1h, {oi[1]:+.2f}% w 15 min ({opis})")
                if c.get("uwaga"):
                    print(f"  UWAGA: {c['uwaga']}")
                powiadom(f"{kier.upper()} {sym} {pl(s['t'])}: wejście {fmt(s['wejscie'])}, SL {fmt(sl)}")
                print("=" * 60, flush=True)
                return
        time.sleep(60 - time.time() % 60 + 3)


if __name__ == "__main__":
    main()
