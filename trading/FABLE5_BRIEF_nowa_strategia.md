# PAKIET DLA FABLE 5 — PROJEKT NOWEJ STRATEGII AUTOMATYCZNEGO TRADERA (GATE.IO)

> **Jak używać:** Wklej CAŁY ten plik do Fable 5 jako pierwszą wiadomość. Nic nie musisz dodawać — pakiet jest samowystarczalny. Fable 5 nie ma dostępu do live rynku ani do Twojego kodu, więc CAŁY potrzebny kontekst jest tutaj. Po pierwszej odpowiedzi iteruj (patrz sekcja 11).

---

## 0. TWOJA ROLA (Fable 5)

Jesteś światowej klasy quant + inżynierem strategii algorytmicznych dla krypto perpetual futures. Twoim zadaniem NIE jest napisanie ładnej strategii, tylko zaprojektowanie **konkretnej, implementowalnej, odpornej na overfitting logiki wejść/wyjść**, która na REALNIE dostępnych danych (opisanych w sekcji 4) ma dodatnią wartość oczekiwaną PO KOSZTACH i **mierzalnie pobija istniejącą bazę** (sekcja 6).

Masz prawo — i obowiązek — zakwestionować założenia właściciela, jeśli dane pokazują coś innego. Priorytet: **prawda i odporność, nie optymizm.** Lepiej powiedzieć "nie widzę wiarygodnego edge'u w X, oto dlaczego" niż dostarczyć przeoptymalizowaną fikcję.

---

## 1. TWARDE OGRANICZENIA (NIENEGOCJOWALNE — projektuj W ICH RAMACH)

1. **Tylko dane z sekcji 4.** Jeśli strategia potrzebuje danych, których system nie ma (np. orderbook/DOM, dane opcyjne, liquidations feed) — albo tego nie używaj, albo jawnie oznacz jako "wymaga nowego źródła danych" i podaj koszt/ryzyko wdrożenia.
2. **Egzekucja: tylko to, co potrafi executor (sekcja 5).** Market entry + jeden SL (stopLossPrice) + jeden TP (limit reduceOnly). Bez trailing po stronie giełdy (można symulować w kodzie co cykl, ale wtedy opisz jak). Leverage 10x. Sizing risk-based.
3. **Ryzyko na trade: $3 (max strata).** Konto ~$636 USDT na Gate.io. Min notional 5 USDT.
4. **Bez ręcznego zamykania winnerów.** Właściciel udowodnił sobie, że ręczne cięcie zysków obcina edge o -77%. Strategia MUSI żyć z outlierów — exit logic musi to respektować (nie duś zysków).
5. **Reinvest / compound.** Właściciel nigdy nie wypłaca; sizing skaluje się z kapitałem po milestone'ach (n≥30 potwierdzenia), nie emocjonalnie.
6. **Crypto 24/7/365.** Brak sesji jak forex. Ale: właściciel śpi — unikaj strategii wymagającej ręcznej interwencji w nocy (system jest w pełni auto, ale exity muszą być "set-and-forget").
7. **Musi być implementowalne w istniejącej architekturze Python** (runner co ~3 min przez systemd timer, świece zamknięte, feed OF z pliku JSON co 30s). Bez potrzeby przepisywania całej infry.
8. **Max otwartych pozycji: 2–3.** Symbole realne dziś: **SOL, AVAX** (feed OF dostępny też dla PENDLE, TON, ONDO — ale ONDO odrzucone jako stratne).

---

## 2. KIM JEST TRADER (właściciel)

- Day trader krypto, wzorzec pracy "3 miesiące ON / 3 OFF" (dlatego stawia na AUTOMAT — ma handlować bez niego).
- Kapitał tradingowy: ~$636 USDT (małe konto — cel to udowodnienie edge'u, nie szybkie bogactwo).
- Cel długoterminowy: $100/dzień (~11k PLN/mies) w horyzoncie 12–24 mies. przez compound.
- Metodyka, którą lubi (baza mentalna, NIE dogmat): Price Action + Smart Money Concepts (Order Blocks, FVG, liquidity sweeps, BOS/CHoCH), MA 50/100/200 na 1D, SuperTrend, Stoch RSI, Squeeze Momentum, Fibonacci, Anchored VWAP, oraz **Order Flow jako "król" przy samym wejściu** (jego mocne przekonanie: "OF ma rządzić przy wejściu", świece to tylko kontekst).
- Zasada: **min 3 konfluencje na wejście** (zero wyjątków). R/R minimum 3:1.

---

## 3. STAN FAKTYCZNY (bądź tego świadomy — to zmienia priorytety)

- **ZERO realnie zalogowanych trade'ów w dzienniku.** Cała "wiedza o edge'u" pochodzi z BACKTESTÓW, nie z realnego forward-testu.
- **Egzekucja była zepsuta od 30.06 do 06.07** (bug SL `code 1015` zabijał 100% realnych wejść). Naprawione dziś. System jeszcze nie miał szansy pojechać czysto.
- Wniosek: realny problem to **(a) brak dowodu edge'u na żywym rynku, (b) bardzo niska częstotliwość wejść (filtry tak selektywne, że 1–2 dni potrafią być bez sygnału → za mało trade'ów by cokolwiek potwierdzić), (c) kruchość (jeden bug = -100% wejść).**
- Dlatego przy projektowaniu nowej strategii **równie ważne jak "wyższy edge" są: częstotliwość dająca statystyczną istotność w rozsądnym czasie, oraz prostota/odporność (mniej ruchomych części = mniej cichych bugów).**

---

## 4. DANE, KTÓRE SYSTEM REALNIE WIDZI (projektuj TYLKO na tym)

### 4a. Świece (OHLCV) — z Gate.io przez CCXT
- `1d` (limit 200), `1h` (limit 400), `5m` (limit 160). Zawsze **świece ZAMKNIĘTE** (ostatnia bieżąca odrzucana).
- ATR14 liczony na 1h.
- Z tego wyprowadzane (moduły "zones", sekcja 4c).

### 4b. Order Flow — feed real-time z **Bybit** linear perp `publicTrade` (WebSocket), zrzut do JSON co 30s
Freshness gate: snapshot starszy niż 90s = odrzucony. Dostępne pola (dokładne nazwy):
- Top-level: `symbol`, `ts`, `freshness_sec`, `connection_ok`, `last_price`, `session_cvd`, `session_age_h`, `aggressive_flow_ratio_60s` (udział agresywnych buy w 60s, 0–1), `absorption_score_5m` (|cvd_5m|/range, znormalizowany), `fp_last_bar`, `fp_imbalances_5m`.
- Okna `of_5m` / `of_15m` / `of_60m`, każde zawiera: `trades`, `vol`, `cvd`, `taker_buy_ratio`, `whale_buy`, `whale_sell`, `whale_count`, `whale_net`.
- Footprint ostatniej minuty (`fp_last_bar`): OHLC, `buy_vol`, `sell_vol`, `delta`, `n_trades`, `poc`, `imbalances` (skos ≥3:1 buy/sell per poziom ceny), `largest_trade_usdt`, `largest_trade_side`.
- Progi "whale" (notional USD): SOL 50k, AVAX/TON 20k, PENDLE/ONDO 10k.

**CZEGO NIE MA (nie projektuj na tym):** brak orderbooka/DOM (tylko trade tape), brak liquidations feedu, CVD jest sesyjny (resetuje się od startu sesji — NIE absolutny, uważaj przy logice progów).

### 4c. Strefy wyliczane z OHLCV (moduły "zones") — każdy zwraca `{top, bottom, source, type, strength}`
- **order_blocks (SMC):** bull OB = ostatnia świeca spadkowa przed bullish BOS (close > prior high + 1.5×ATR); bear symetrycznie. Strength ∝ siła impulsu. Mitigation gdy body przebite.
- **vwap_anchored:** Anchored VWAP daily (00:00 UTC) + weekly (pon), pasma ±1σ/±2σ.
- **htf_levels:** PDH/PDL, PDH-1/PDL-1, Day Open, PWH/PWL (najsilniejsze, strength 0.9), Week Open, round numbers.
- **fibonacci:** swing z ostatnich 80 barów (min 2.5% range). Retracements 0.236–0.786 (golden 0.618 najsilniejsze) + extensions 1.272/1.618/2.0.
- **volume_profile:** histogram 168h (7d), POC + do 3 HVN. (LVN wspomniane, słabo użyte.)

---

## 5. CO POTRAFI EXECUTOR (Gate.io przez CCXT, `defaultType=swap`)

- **Entry:** `create_order type="market"`.
- **SL:** `type="market"` + param `stopLossPrice` + `reduceOnly=True`. (Historyczny bug: `stop_market` → `code 1015`, naprawiony 06.07). Safety: jeśli SL się nie przypnie → natychmiastowy market-close (zero nagich pozycji).
- **TP:** `type="limit"` + `price=tp` + `reduceOnly=True`. Fail TP nie zabija trade'u (SL już chroni).
- **Leverage:** 10×. **Sizing:** `risk_usd / |entry−sl|` = ilość, ÷ contract_size → kontrakty (floor do precyzji). Min notional 5 USDT.
- **Guardy:** max otwartych łącznie 2–3, brak pyramidingu, collision-skip (jeśli pozycja na symbolu już otwarta → skip).
- **Ograniczenie:** brak natywnego trailing stop na giełdzie. Jeśli chcesz trailing/breakeven — trzeba go realizować w kodzie co cykl (~3 min) przez modyfikację SL. Opisz jawnie jeśli używasz.

---

## 6. BAZA DO POBICIA (istniejąca strategia v6.1 + filtry v6.3) — zmierzony edge

Pipeline obecny (backtest 455 trade'ów):
1. Trigger PA (pin/engulf/sweep) na 1h lub 5m.
2. Mapa konfluencji z 7 narzędzi (score = Σ strength × log(1+n_tools)), progi MIN_SCORE 4.0, MIN_TOOLS 2.
3. Match strefy do triggera (proximity ~0.3–0.6%).
4. OF gate (sekcja 4b) — wejście MUSI mieć żywy trigger OF.
5. Filtry v6.3: **F1 trend-align** (blok counter-trend 1D), **F2 below_value** (blok wejść poniżej wartości), F4 require-OB (opcjonalny, domyślnie OFF).
6. SL = strefa ±(ATR×0.5), TP = najbliższy target spełniający R/R ≥ 3.0, inaczej skip.

**Zmierzone (backtest, NIE live):**
- Bazowo: **+0,139R/trade, WR 27%**.
- Po filtrach v6.3: **+0,531R/trade, WR 37%** (n=195).
- Trend-aligned: +0,32R (n=198) vs counter-trend −0,20R (n=150).
- below_value: −0,29R (n=100).
- OB-confirmed: **+0,81R** vs bez OB +0,07R — ale wymóg OB tnie ~78% wolumenu wejść (zabija częstotliwość).

**Twoje wejścia muszą to pobić** na jednym z wymiarów: wyższy EV/trade PO KOSZTACH, LUB podobny EV przy istotnie wyższej częstotliwości (szybszy dowód statystyczny), LUB istotnie niższa wariancja/drawdown. Podaj który wymiar i dlaczego.

---

## 7. CO JUŻ PRÓBOWANO I POLEGŁO (NIE POWTARZAJ)

- **Offline aggTrades jako OF:** backtest -55%. Offline order flow bezużyteczny. (Live OF z Bybita = inna jakość, dlatego jest w bazie.)
- **v5.0 (pullback EMA20, świece):** traci -23R, WR 18%, wyłączony.
- **Ręczne zamykanie winnerów:** -77% edge'u. Wykluczone.
- **Świece jako główny trigger wejścia:** właściciel odrzucił — OF ma być królem wejścia.
- **Za dużo symboli:** ONDO usunięte jako stratne. Rozmycie na 7 symboli szkodziło.
- **Nadmierna selektywność (require-OB):** podnosi EV ale zabija 78% wejść → za mało trade'ów by cokolwiek potwierdzić w rozsądnym czasie.

---

## 8. TWOJE ZADANIE (deliverable)

Zaprojektuj **1 podstawową strategię + maks. 1 wariant komplementarny**, spełniające ograniczenia z sekcji 1. Dla każdej podaj:

1. **Teza edge'u (mechanizm):** DLACZEGO to ma zarabiać — jaka nieefektywność rynku/zachowanie uczestników jest eksploatowane. Jedno–dwa zdania, konkretnie (nie "bo konfluencja").
2. **Reżim, w którym działa** (trend / range / ekspansja zmienności) i jak system pozna, że jest w tym reżimie z dostępnych danych.
3. **Warunki wejścia** — dokładne, obliczalne z pól z sekcji 4 (podaj nazwy pól i progi). Osobno LONG i SHORT.
4. **Exit:** SL (jak liczony), TP (jak liczony, R/R), ewentualny trailing/breakeven (pamiętaj: tylko przez modyfikację SL co cykl). Respektuj "nie duś winnerów".
5. **Sizing:** risk $3, jak z tego wynika ilość kontraktów.
6. **Filtry odrzucające** (co blokuje wejście — trend, lokalizacja ceny, stan OF, godzina, itp.).
7. **Oczekiwana częstotliwość** (ile wejść/tydzień na SOL+AVAX, szacunek) i **oczekiwany EV/trade po kosztach** — z jawnym wyliczeniem założeń (fee taker Gate ~0.05% ×2, slippage). Powiedz uczciwie na czym opierasz szacunek, skoro nie masz live danych.
8. **Czym POBIJA bazę z sekcji 6** i na którym wymiarze.
9. **Znane słabości / kiedy ta strategia będzie tracić** (bądź brutalnie szczery).

---

## 9. WYMÓG ANTY-OVERFITTING (krytyczne — inaczej deliverable jest bezwartościowy)

- **Maks. prostota.** Preferuj mało parametrów. Każdy próg musi mieć uzasadnienie mechaniczne, nie "bo backtest tak wyszedł".
- Zaproponuj **plan walidacji forward**: minimalne n do decyzji (np. n≥30), out-of-sample logika, jak odróżnić edge od szczęścia (np. próg WR/EV z przedziałem ufności).
- Wskaż **parametry, które NAJŁATWIEJ przeoptymalizować** i jak ich pilnować (walk-forward, stałe zamiast dopasowane).
- Kryterium sukcesu = **EV po kosztach > 0 z zapasem na slippage**, nie sam WR.
- Jeśli uważasz, że przy tych danych i tym koncie realny trwały edge jest wątpliwy — **powiedz to wprost** i zaproponuj, co by trzeba zmienić (inne dane, inny horyzont, inny instrument), zamiast produkować strategię "na siłę".

---

## 10. FORMAT ODPOWIEDZI

1. **TL;DR (5 zdań):** jaki edge, jak działa, czym pobija bazę, jaka częstotliwość, główne ryzyko.
2. **Strategia podstawowa** — pełna wg sekcji 8 (punkty 1–9).
3. **Wariant komplementarny** (opcjonalny) — jak wyżej, krócej.
4. **Pseudokod wejścia/wyjścia** — na tyle konkretny, że da się przełożyć 1:1 na Python w istniejącej architekturze (funkcja `evaluate_symbol(candles_1d, candles_1h, candles_5m, of_state) -> trade_plan | None`).
5. **Plan walidacji forward** (sekcja 9).
6. **Szczera ocena:** czy w to wierzysz i dlaczego; największe ryzyko że się mylisz.

---

## 11. JAK ITEROWAĆ Z FABLE 5 (dla właściciela — po pierwszej odpowiedzi)

Po pierwszej odpowiedzi, dopytaj (to wyciska z modelu najwięcej wartości):
- „Zaatakuj własną strategię jak wróg — gdzie backtest by Cię oszukał, gdzie to się rozjedzie na żywo?"
- „Pokaż pseudokod tak, żeby dało się go wkleić w Pythona bez zgadywania — z dokładnymi nazwami pól z sekcji 4."
- „Gdyby wolno Ci było dodać JEDNO nowe źródło danych, co dałoby największy skok edge'u i ile kosztuje wdrożenie?"
- „Policz break-even WR po kosztach dla R/R 3:1 na Gate i porównaj z tym co proponujesz."

**Nie każ Fable 5 pisać całego kodu produkcyjnego** — to zmarnuje okno. Wyciśnij z niego PROJEKT + PSEUDOKOD + KRYTYKĘ (rzeczy intelligence-bound). Implementację w Pythonie zrobi potem Opus/CTO taniej.
