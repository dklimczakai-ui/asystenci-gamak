# TRADING OPS — dashboard GATE-TRADER

Ultranowoczesny darkmode dashboard z dziennikiem tradera dla systemu GATE-TRADER v6
(+ silniki shadow/paper). Pokazuje **dlaczego system wszedł, za ile, jak się skończyło
i jakie są wnioski** — oraz czy wyniki to edge, czy losowość.

## Uruchomienie live (zalecane)

```bash
cd trading/dashboard
python dashboard_server.py
```

Otworz `http://127.0.0.1:8090/`. Serwer jest dostepny tylko na tym komputerze.
Co 15 sekund sprawdza w S3 tylko dzisiejszy plik audytu; gdy jego ETag sie zmieni,
pobiera ten jeden plik, przebudowuje lokalne dane i przeladowuje widok w przegladarce.
Przegladarka nie dostaje kluczy AWS, a proces wykonuje wylacznie odczyt S3.

Mozna zmienic port lub interwal:

```bash
python dashboard_server.py --port 8090 --poll-seconds 15
```

## Snapshot offline

To jest tylko snapshot; nie odswieza sie automatycznie.

Podwójny klik na `index.html` (działa z `file://`, zero serwera, zero zależności).

## Odświeżenie danych

```bash
cd trading/dashboard
python build_data.py --sync    # aws s3 sync (read-only) + przebudowa
python build_data.py           # tylko przebudowa z lokalnych danych
```

`dashboard_server.py` uzywa `boto3` i nie uruchamia pelnego `aws s3 sync` co
15 sekund. Pelny sync zostaw tylko do recznego uzupelnienia starszej historii.

Wymaga AWS CLI skonfigurowanego na IAM user (nie root). Sync jest wyłącznie
odczytem z S3 — zgodny z COSTSEC R2.

## Źródła danych

| Sekcja | Źródło |
|---|---|
| Egzekucje real, decyzje, lejek, skip'y | S3 `trading-scanner-state-098456445101/v6_1_weex_real/audit/*/trades.jsonl` |
| Dziennik (zamknięte trady, PnL, lekcje per-trade) | `trading/dane/dziennik.md` (ręczny) |
| Lekcje strategiczne | `trading/dane/lekcje.md` |
| Shadow/paper (WR, krzywa R, playbooki) | rekordy `paper_signal`/`paper_outcome` w audicie |

**Uwaga (runbook):** audit S3 miesza rekordy paper i real — realne rozliczenia
weryfikuj na koncie Gate. Wpisy „AUTO · nierozliczone" w Dzienniku wymagają
uzupełnienia w `dziennik.md` po zamknięciu pozycji.

## Zakładki

- **Przegląd** — kafle (PnL real, WR, paper expectancy), krzywa R paper, lejek decyzji 14 dni, ostatnie realne egzekucje.
- **Dziennik tradera** — karty: realne egzekucje automatu (z pełnym „dlaczego wszedł": playbook, score, narzędzia, order flow, kontekst rynku) + ręczne wpisy z dziennika (wynik, co zawiodło, lekcja).
- **Decyzje systemu** — które bramki blokują wejścia + strumień 150 ostatnich decyzji z powodami.
- **Shadow / Paper** — statystyki silników walidacyjnych, wynik per playbook.
- **Edge czy losowość?** — bootstrapowy 90% CI średniego R (real i paper), progi n=30/150/300, werdykt + metodologia z `dane/strategie/`.
- **Lekcje** — lekcje strategiczne z `lekcje.md`.

## Pliki

- `dashboard_server.py` - lokalny serwer live: S3 read-only -> lokalny build -> odswiezenie UI

- `index.html` — cały frontend (vanilla JS + SVG, bez CDN, działa offline)
- `build_data.py` — parser audit JSONL + dziennik.md + lekcje.md → `data/dashboard_data.js`
- `data/` — **gitignored** (audit ~60 MB + zbudowane dane)

*Utworzono: 11.07.2026 (@cto)*
