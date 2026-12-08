# CHANGELOG — skaner trading (gate-trader / shadow-eval / shadow-trader)

## [2026-11-11 wieczór] Silnik setupów CC na 1m (@quant)
- `laboratorium/cc_setup.py`: H-CC-SETUP-1. Range d/w/m z profilem wolumenu 1m, SFP/FA 30m, konfluencje (≤0,15%), TRAPPED (delta knota ≥1,5× mediany 24h + OI↑), stop A/B/C, TP1/TP2/runner z przesuwaniem stopu wg trybu swing.
- Koszty: taker 6 / maker 2 / poślizg 3 pb; stres 10/4/5. Wybór stopu na treningu → walidacja → holdout tylko dla finalistów.
- Testy `test_cc_setup.py` 9/9 (bez lookahead, FA, reclaim 5m, częściowe wyjścia, funding od otwartej części).

## [2026-11-11 popołudnie] Dane order flow z archiwum Bybit (@quant)
- `laboratorium/of_archiwum.py`: publiczne archiwum transakcji Bybit (`public.bybit.com/trading/`, od 03.2020) → świece 1m: OHLC, wolumen, buy/sell, delta (base i USD), zlecenia agresora ≥100k / ≥1M USD, max zlecenie; plus OI 5m z API. Surowe pliki kasowane, wznawianie per dzień, błędy w `data/of/status.json`.
- Walidacja SOL 10.11.2026: close i wolumen 1440/1440 = świece 1m Bybit; open/high/low 1440/1440 po konwencji Bybit (open = poprzedni close). Testy `test_of` 5/5.
- Uruchomione 11.11 14:18 UTC w tle (PID 50848): 11.11.2025–10.11.2026, BTC/ETH/SOL/AVAX, 1460 dni-symboli, ~57 GB pobierania, szac. ~7 h. `OF_STATUS.cmd` = postęp; `OF_START.cmd` = wznowienie po przerwie.

## [2026-11-11 noc, 2] SFP + trend 1D (@quant)
- `cechy.structure()` zwraca `trend_seria` (trend po każdej świecy, test zgodności z prefiksami). `cc_strategies.prepare_sfp_htf`, zestaw `--zestaw cc_sfp_htf`. Testy: lab 30/30, snapshot 31/31.
- Run `runs/56d28893fb89dcfe`: obalony.

## [2026-11-11 noc] SFP w laboratorium (@quant)
- `cc_strategies.py`: `prepare_sfp` (pierwsze dotknięcie pdH/pdL, pwH/pwL, swing 1D; akceptacja zużywa poziom; obie strony naraz = brak), rejestr `CC_SETS`; `lab.py --zestaw cc_sfp`. Testy 28/28.
- Run `runs/3c874f9eaf37e320`: SFP obalony. Uwaga: hash `cc_strategies.py` jest w specu, więc zmiana pliku daje nowy run_id także dla `cc` — powtórka Sequence (`runs/bc06debe618ff732`) dała identyczny wynik.

## [2026-11-11 wieczór] Długa historia Bybit dla laboratorium (@quant)
- `laboratorium/bybit_fetch.py`: Bybit v5 4h + funding w formacie zbioru laboratorium (manifest, SHA-256, `validate_bars`, kontrola luk fundingu ≤ 12 h). Zbiór `data/bybit_1640995200_1779278400` (01.2022–05.2026, 9 843 świece/symbol).
- Run `runs/fe9af051b6f69188` (H-CC-SEQ-2): Sequence 9 obalony przy n ≈ 265; 13 bez przewagi.

## [2026-11-11] Sequence (TD Igora) + laboratorium CC (@quant)
- `narzedzia/cc_snapshot/sequence.py`: port 1:1 Pine „TD_Sequential_by_Igor” (setup, perfekcja, TDST, countdown 13 z kwalifikatorem, recycling Q1/Q2, anulacje). Snapshot pokazuje Sequence 1W/1D/4H/1H; świeże TDST (≤ 60 świec) w strefach. Testy cc_snapshot 31/31.
- `laboratorium/`: `simulate()` przyjmuje sygnał `(kierunek, stop)` — stop strukturalny; wejście już za stopem = brak transakcji. Nowy zestaw `--zestaw cc` (`cc_strategies.py`, osobny `latest_cc.json`), spec z hashami kodu cc_snapshot. Zestaw bazowy bez zmian (ten sam spec/run_id). Testy 20/20 + 5/5 nowych.
- Pierwszy run CC `runs/698891be54b40cc1`: brak finalistów (wynik w `dane/strategie/2026-11-11_HIPOTEZA_cc_sequence.md`).
- Rollback: `trading/backup/cc_snapshot_20261111/lab.py`.

## [2026-11-11] cc_snapshot v1.0 — warstwy DANE + CECHY systemu CC (@quant)

Nowe narzędzie `trading/narzedzia/cc_snapshot/` (zastępuje prototyp `analiza.py` z 08.11).
- `bybit.py`: publiczne API Bybit v5 (kline z paginacją, OI 1h, funding, ticker, instrument); błąd = `DataError`, brak snapshotu.
- `cechy.py`: czyste funkcje bez sieci i bez lookahead (pivot znany dopiero po n świecach) — do ponownego użycia w laboratorium.
- `snapshot.py`: raport + `wyniki/<SYM>_latest.json` (gitignore). ~9 s/symbol.
- Definicje: VWAP z hl2 (Multi VWAP Igora); BOS/MSB tylko na zamknięciu; knot bez zamknięcia = kandydat SFP; fraktal n=2 z remisem „pierwszy wygrywa”; fib bieżącej nogi (gdy cena złamie start impulsu, liczona noga w toku).
- Hipotezy do pomiaru: tolerancja stref 0,15%, wagi tierów 3/2/1, kubełek profilu 0,07% ceny.
- Testy: 25/25 (bez sieci, w tym brak lookahead struktury, fail-closed API, paginacja, pełny build na danych syntetycznych). Live: BTC/ETH/SOL OK, zły symbol = exit 2.
- Zero zleceń, zero kluczy. Rollback: `trading/backup/cc_snapshot_20261111/`.

## [2026-08-03 wieczór] Sesja "żeby po prostu działało" — 5 napraw

### 1. Bariera ekspozycji `SHADOW_REAL_SYMBOLS` (wdrożona PRZED poszerzeniem)

Mostek real jest **lustrem** paper trackera: czyta `paper_state.json` i kopiuje każdy
otwarty trade. Poszerzenie `SYMBOLS` w `shadow_evaluator` automatycznie poszerzyłoby to,
czym obraca REAL. Nowa allowlista w `real_trader_shadow.py` rozspaja te dwie rzeczy —
paper mierzy szeroko, real dotyka tylko wskazanych symboli.
Unit: `SHADOW_REAL_SYMBOLS=SOL,AVAX`. Pusta = bez ograniczenia.

### 2. Uniwersum shadow 2 → 12 symboli (tylko pomiar, `SHADOW_EVAL_SYMBOLS`)

`shadow_evaluator.py:44` miał `SYMBOLS = ["SOL","AVAX"]` **zahardkodowane** — cały system
shadow widział 2 monety, przy uniwersum gate-tradera = 26. Teraz z ENV.
Ustawione: `SOL,AVAX,ETH,BTC,XRP,DOGE,ZEC,HYPE,BNB,WLD,SUI,NEAR` (płynne, bez świeżych
memecoinów ze spreadem 3-5 bps).
**Budżet czasu zmierzony przed zmianą:** 2 symbole = 11 s wall-clock, timer 180 s.
Po zmianie: **12 symboli = ~20 s**, CPU 2,2 s, load 0,07. Zapas ~9×.

### 3. `config.py` — składnia rozwalona przez własny skrypt (przyczyna + skutek)

`weekly-report` i `blacklist-refresh` padały od **26.07** na `SyntaxError: config.py:207`.
Przyczyna: `update_blacklist.py:75` budował blok tak:
```python
sym_lines = ",\n".join(f'    "{s}",' for s in sorted(new_blacklist))   # element JUŻ ma przecinek
```
Separator `",\n"` dokładał **drugi przecinek** → skrypt zapisywał niepoprawny Python do
`config.py`, a przy następnym uruchomieniu nie mógł go zaimportować. Samobój z 24.05.
Naprawione **oba**: separator → `"\n"` (zweryfikowane testem syntetycznym: wygenerowany
blok parsuje się przez `ast.parse`) oraz `config.py` (usunięte podwójne przecinki,
`import config` OK, 12 symboli na czarnej liście, `import risk_guard` OK).
`v6_zones/*` NIE importuje `config.py` — gate-trader/shadow były nietknięte.

### 4. Raport tygodniowy przepięty na realne dane (`weekly_report_real.py`)

Po naprawie crashu stary raport wysłał się z treścią **„Wszystkich: 0 | Win rate: 0%"**
w okresie, w którym systemy zrobiły 20 realnych wejść — bo czytał stan `risk_guard`
(system v3, wyłączony) i `logs/skipped_alerts.log`. Formalnie działał, ale kłamał.

Nowy moduł liczy z audytu S3 obu systemów produkcyjnych + `paper_report.json`:
wejścia, zamknięcia, W/L, PnL USD, najlepszy/najgorszy, symbole, top-3 powody odrzuceń,
edge per silnik w paper, ostrzeżenie `n<30`, oraz alarm **„ZERO WEJSC przy aktywnych
bramkach"** gdy egzekucji jest 0 przy tysiącach skipów.
Przetestowany lokalnie na pobranym audycie — liczby zgodne co do centa.

**Dwie pułapki po drodze (obie naprawione):**
- `EnvironmentFile=/opt/scanner/.env` w unicie **nie wstrzykuje** zmiennych; stary skrypt
  jawnie wołał `load_dotenv`. Nowy robi to samo, **przed** importem modułów czytających
  token w momencie importu.
- `telegram_send` z `real_trader_weex` wymusza `parse_mode="Markdown"`. Raport zawiera
  `skip_auction_gate` — Telegram czyta `_` jako kursywę i przy nieparzystej liczbie
  zwraca **HTTP 400 "can't parse entities"**, a funkcja zwraca tylko `False`, więc raport
  **cicho nie dochodził**. Własna wysyłka `send_plain()` bez `parse_mode`.
  Potwierdzenie: HTTP 200, message_id 1955.

Unit: `ExecStart=... weekly_report_real.py --days 7`. Stary plik i unit zachowane jako
`.bak_20260803_pre_real`.

### 5. Martwy `scanner.service` (v3) wyłączony

`scanner.timer` disabled, stan `failed` wyczyszczony. **0 failed units** na maszynie.

**Rollback całości:** usuń linie `Environment=` z unitów + `daemon-reload`; pliki `.bak_20260803_*`
na EC2 (`real_trader_shadow.py`, `shadow_evaluator.py`, `config.py`, `update_blacklist.py`,
`weekly-report.service`), snapshot lokalny `trading/backup/v6_zones_20260803_pre_engine_filter/`.

**Testy:** 59/59. **Koszt:** 0 zł.


## [2026-08-03] TREND_RUNNER odcięty od realu (`SHADOW_REAL_BLOCK_ENGINES`)

**Powód:** silnik jest ujemny w dwóch niezależnych próbkach.
- Paper (`state/shadow/paper_report.md`, n=79): TREND_RUNNER **39 tradów, −21,82R, śr. −0,5595R**;
  ENSEMBLE_BREAKOUT 40 tradów, +18,15R, śr. +0,4537R. Wynik łączny strategii **−3,67R**
  — czyli promocja na real z 12.07 opierała się na n=9 (+9,65R), co było szumem.
- Real (audit S3 `shadow_fable5_real/`, 13.07–03.08): TREND_RUNNER **n=10, 2 wygrane,
  −$10,28**; BREAKOUT n=5, +$1,15. Całe −$9,13 straty mostka to praktycznie ten jeden silnik.

**Zmiana (`v6_zones/real_trader_shadow.py`):** czarna lista silników z ENV
`SHADOW_REAL_BLOCK_ENGINES` (CSV, case-insensitive, default pusty = nic nie blokuje).
Sprawdzana w `open_new_legs()` zaraz po statusie, przed wiekiem sygnału; zablokowany
sygnał dostaje `decisions[key] = skipped_engine_blocked` + wpis audytowy
`entry_skip / engine_blocked:<SILNIK>`.

**⚠️ Pułapka nazewnicza (pokryta testem):** filtr idzie po polu `pt["strategy"]`
(`ENSEMBLE_BREAKOUT` / `TREND_RUNNER`), **NIE** po drugim polu `signal_key` — tam ten sam
silnik nazywa się `BREAKOUT`. Filtr po kluczu blokowałby nie to, co trzeba.

**Config (unit `shadow-trader.service`):** `Environment=SHADOW_REAL_BLOCK_ENGINES=TREND_RUNNER`.

**Testy:** 54/54 (`v6_zones/tests/`, nowa klasa `BlockEnginesTests` — 5 przypadków:
blokada, przepuszczenie, pusta lista, pułapka signal_key, case-insensitivity).

**Deploy:** S3 `deploy/engine_filter_20260803/` → EC2 `i-077c2802ffdf4b818` przez SSM,
md5 `5fdfef9f1d22a9bd2300f97697c96b6d` zgodne po podmianie, `py_compile` OK.
W chwili wdrożenia **0 otwartych nóg i 0 otwartych trejdów paper** — zero ryzyka pozycyjnego.
Przebieg po zmianie (18:44:38 UTC, naturalny cykl timera) czysty, timer 3-min działa dalej.

**Rollback:** usuń linię `Environment=SHADOW_REAL_BLOCK_ENGINES=...` z
`/etc/systemd/system/shadow-trader.service` + `systemctl daemon-reload` (~30 s).
Awaryjnie: `/opt/scanner/v6_zones/real_trader_shadow.py.bak_20260803_pre_engine_filter`
(+ `shadow-trader.service.bak_20260803_pre_engine_filter`), snapshot lokalny
`trading/backup/v6_zones_20260803_pre_engine_filter/`.

**Zastrzeżenie:** to zatrzymuje krwawienie, nie dowodzi że ENSEMBLE_BREAKOUT ma przewagę
(n=40 to za mało). Skutek uboczny: tempo wejść mostka spada do ~5/3 tyg., więc problem
z wielkością próby się POGŁĘBIA. TREND_RUNNER mierzy się dalej w paper — jeśli odbuduje
statystykę, wraca jedną linijką.

**Znane, niezałatwione:** `shadow_evaluator.py:44` ma `SYMBOLS = ["SOL", "AVAX"]`
zahardkodowane — cały system shadow (paper i real) widzi tylko dwie monety, przy uniwersum
gate-tradera liczącym 26. Osobny temat, wymaga osobnego TAK.


## [2026-07-12 wieczór] Limity OSOBNE per system (decyzja Daniela)

Wcześniej cap pozycji i daily DD liczone były z całego konta (wspólne dla obu systemów).
Teraz każdy system ma własne liczniki:
- **gate-trader:** max 2 pozycje (liczone z własnych nóg w `v61_gate_state.json`),
  daily DD -$15 z własnych zamknięć (estymata `realized_est_usd` per noga).
- **shadow-trader:** max 3 pozycje (własne nogi w `shadow_real_state.json`),
  daily DD -$15 z własnych zamknięć.
- **Wspólna zostaje tylko kolizja per-symbol** (konieczność techniczna: Gate one-way
  merguje pozycje na tym samym symbolu — dwa systemy nie mogą go dzielić) oraz cooldown
  24h po SL (jeden rynek = jedna spalona idea).
- Worst case łącznie: 5 pozycji × $3 = $15 ryzyka jednocześnie, do -$30/dzień (2×15).

Mechanika: `GateV61Executor(count_mode=, pnl_mode=, open_count_provider=, daily_pnl_provider=)`;
komunikat guardu `total_open_cap` → `system_open_cap`. Testy 49/49. Deploy `deploy/limits_20260712/`,
md5 zgodne, oba serwisy przeszły czyste cykle po podmianie.
Rollback: `*.bak_20260712_pre_limits`.


## [2026-07-12] Shadow Fable 5 → REAL bridge (`shadow-trader`), $3/trade na Gate.io

**Decyzja Daniela:** strategia paper (Shadow Fable 5: Sweep&Reclaim + Ensemble Breakout +
Trend Runner, +9.65R na 9 zamkniętych paper) wchodzi na real równolegle do gate-tradera.
Świadome ryzyko: n<30 — to forward-test za realne, kontrolowane $.

**Nowe:** `v6_zones/real_trader_shadow.py` + systemd `shadow-trader.service/.timer`
(co 3 min, minuty ≡2 mod 3 — offset vs gate-trader ≡1 i shadow-eval ≡0).

**Zasada — LUSTRO paper trackera:**
- wejście tylko na ŚWIEŻY sygnał (≤9 min, dryf ceny ≤0.3%), market + SL; TP na giełdzie
  tylko dla silnika A, runnery B/C bez TP (zgodnie z "nie duś zysków"),
- co cykl SL na giełdzie ratchetowany do `sl_current` trackera (BE po +2R, trailing 3×1h ±0.25×ATR),
- paper zamyka trade (SL/BE/TP/TIMEOUT_72H) a real żyje → mirror-close market,
- guardy WSPÓLNE z gate-traderem (`guards_ok`): max 3 otwarte na koncie, kolizja per symbol,
  cooldown 24h po realnej stracie (trailing-stop w zysku NIE odpala cooldownu), daily DD $15.

**Zmiany w `gate_executor.py`:** `_place` obsługuje `tp=None` (tryb runner), `attach_tp1`,
`record_leg`, `client_prefix` (mostek: `t-shdw-`). Zlecenia mostka NIE trafiają do managera
v6.4 (TP1/BE) — zarządza nimi wyłącznie mirror.

**Config (unit):** `SHADOW_REAL_RISK_USD=3`, `SHADOW_REAL_MAX_OPEN=3`, `SHADOW_REAL_MAX_DD_USD=15`.
**Stan mostka:** `/opt/scanner/state/shadow_real_state.json`.
**Audit:** S3 `shadow_fable5_real/audit/YYYY-MM-DD/trades.jsonl`. Telegram tag `SHADOW-REAL`.
**Testy:** 46/46 (`test_shadow_real_bridge.py` — 9 nowych). Pierwszy run czysty,
backlog 7 starych sygnałów poprawnie `skipped_stale`.
**Rollback:** `systemctl disable --now shadow-trader.timer` + `gate_executor.py.bak_20260712_pre_shadowreal`.

**Znany szum (PRZED zmianami, do posprzątania):** gate-trader loguje per-symbol
`TypeError: NAType` z pandas rolling na dziurawych świecach części symboli dynamicznego
uniwersum (386 wystąpień 11.07 vs 42 po deployu 12.07 — nie regresja). Łapane try/except,
skan leci dalej; fix = dropna/min_periods w zones przy fetchu.


## [2026-07-12] v6.4 — poprawki po serii 6 SL (10-11.07), deploy na EC2

**Kontekst:** 6 realnych wejść na Gate.io 10-11.07 (LINK×2, SOL×3, HYPE) — wszystkie SL, 0 TP (~-$18).
Analiza audit logu wykazała: wejścia w środku value area, targety RR≥3 nieosiągalne w balansie,
brak TP1/BE w live, piramidowanie SOL (3 nogi zabite jednym dumpem), HYPE long w środku dumpa BTC.

**Zmiany (`v6_zones/gate_executor.py` + `v6_zones/real_trader_weex.py`):**
1. **TP1 + break-even** — TP1 na +1R zamyka 50% pozycji, po fillu TP1 SL reszty → entry (BE).
   Wariant B z `backtest_v6_tp1be.py`. Env: `V61_TP1_ENABLE=1`, `V61_TP1_R=1.0`, `V61_TP1_FRACTION=0.5`.
2. **Piramidowanie OFF** — `V61_ALLOW_SAME_SIDE_ADD` default `0`.
3. **Cooldown 24h po SL** na symbol+kierunek (BE-stop nie liczy się jako strata). Env: `V61_SL_COOLDOWN_HOURS=24`.
4. **Quality gate dla wszystkich playbooków** (wcześniej tylko PB2) + zakaz wejść <0.4% od POC/VWAP
   wewnątrz value (`V62_MID_VALUE_BUFFER_PCT=0.004`).
5. **Ban `rr_fallback`** — bez strukturalnego targetu nie ma trade'u; w balansie target ≤ krawędź value area.
6. **Kill-switch BTC** — dump 1h ≥1.5% / 4h ≥3% blokuje nowe longi (pump → shorty).
   Env: `V61_KILLSWITCH=1`, `V61_KILLSWITCH_1H_PCT=1.5`, `V61_KILLSWITCH_4H_PCT=3.0`.

**Retro-walidacja:** wszystkie 6 przegranych wejść z 10-11.07 zablokowane przez punkty 4-5.
**Testy:** 37/37 pass (`v6_zones/tests/`, nowy `test_v64_improvements.py`).
**Deploy:** EC2 `i-077c2802ffdf4b818` przez S3 `deploy/v64_20260712/` + SSM, md5 zgodne,
`py_compile` OK, ręczny run czysty, timer 3-min działa dalej.
**Rollback:** `/opt/scanner/v6_zones/*.bak_20260712_pre_v64` (kopiuj z powrotem + koniec);
lokalny snapshot `trading/backup/v6_zones_20260712_1826_pre_tp1be/`.
**Oczekiwany efekt uboczny:** znacznie mniej wejść (bramki tną sygnały w balansie) —
shadow-eval (Shadow Fable 5) zbiera równolegle statystykę nowej strategii.
