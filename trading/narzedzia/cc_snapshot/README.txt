CC SNAPSHOT v1.0 (11.11.2026, @quant)
Mapa poziomów i struktury metodą Chart Champions z PUBLICZNYCH danych Bybit (perp USDT).
Bez kluczy, bez zleceń. To fakty z danych, nie werdykt — werdykt wydaje @cctrader.

URUCHOMIENIE (z tego folderu):
  python snapshot.py BTCUSDT        raport tekstowy + wyniki/BTCUSDT_latest.json
  python snapshot.py ETH --json     sam JSON (sufiks USDT dopisuje się sam)
  python -m pytest -q               testy (25), bez sieci
Czas: ~9 s na symbol (ok. 20 zapytań do API).

PLIKI:
  bybit.py   warstwa DANE: kline (paginacja), OI 1h, funding, ticker, instrument. Błąd = DataError (fail-closed).
  cechy.py   warstwa CECHY: czyste funkcje bez sieci i bez lookahead — ten sam kod pójdzie do laboratorium.
  snapshot.py  składa snapshot + raport. test_cc_snapshot.py  testy.

CO LICZY (definicje: dane/cc-wiedza/karty/{poziomy,fib-vwap,profil-tpo,struktura}.md, sekcja 7):
  - otwarcia D/W/M (UTC; tydzień od poniedziałku), pdH/pdL/pdEQ, pw/pm H/L/EQ, Monday range, pivot klasyczny
  - kwartyl dOpen w pdRange, klasa otwarcia (w pdVA / poza pdVA w pdRange / poza pdRange)
  - untapped opens D/W/M, naked POC dzienne (21 dni)
  - VWAP hl2 D/W/M + zamknięcia poprzednich okresów, nachylenie dVWAP (bp/1h)
  - profil wolumenu (5m rozłożony na H–L, VA 70%) dni/tygodnie/miesiąc; TPO 30m z single prints
  - struktura 1D/4H/1H/15m: fraktal 5 świec, BOS/MSB TYLKO na zamknięciu, inwalidacja, kandydat SFP (knot bez zamknięcia)
  - OTF 30m, fib ostatniej nogi (CC 0.618–0.66, ujemne cele), EMA55/200, SMA50, OI zmiana, funding
  - strefy konfluencji: poziomy bliżej niż 0,15% łączone, siła = wagi tierów 3/2/1

HIPOTEZY (nie z materiału CC — do zmierzenia w laboratorium):
  tolerancja stref 0,15%; przydział tierów; kubełek profilu ≈ 0,07% ceny; fraktal n=2; profil z 5m zamiast trades.

CZEGO NIE MA: footprint, delta/CVD, DOM, likwidacje (tylko live w ATAS), sesje ES/CME, poor high/low, day type.
Na krypto dOpen ≈ pdClose (rynek 24/7) — statystyki kwartyli z ES nie przenoszą się 1:1.

Prototyp 08.11 (analiza.py) zastąpiony; kopia: trading/backup/cc_snapshot_20261111/.
