# Diagnoza Firmy AI

Firma: GAMAK  
Data baseline: 2026-08-04  
Root projektu: `C:\Users\klimc\Desktop\Asystenci\gamak`

> Baseline rozróżnia dokumentację od dowodu działania. Statusy opisane jako aktywne w źródłach firmy nie zostały automatycznie uznane za kompetencje potwierdzone działaniem.

## Co już działa

| Obszar | Stan | Dowód |
|---|---|---|
| Kontekst firmy | Udokumentowany i aktualizowany | `dane/profil.md`, aktualizacja 2026-08-04 |
| Priorytety operacyjne | Istnieje bieżący plan tygodnia 2026-08-03–2026-08-09 | `dane/plan.md` |
| Portfel projektów i marek | Istnieje centralny przegląd statusów | `dane/projekty-status.md` |
| Zespół asystentów | Zdefiniowane role CEO, COO, CTO, CMO, CSO, Ghost, Content Machine, MAIL i Wiesiek | instrukcje ról wskazane w sekcji „Zespół asystentów” |
| Systemy AUTOFIRMA | README, roadmapy i changelogi opisują działające lub zbudowane elementy | `projekty/autofirma/README.md` oraz changelogi modułów; aktualnego testu Master nie wykonano |
| Granice autonomii | Źródła wymagają zgody na wysyłkę, zapis zewnętrzny, deploy i operacje produkcyjne | `projekty/autofirma/README.md`, `AGENTS.md` |

## Czego brakuje

| Brak | Co blokuje | Dowód albo NIE MAM DOWODU |
|---|---|---|
| Dowody kompetencji w standardzie Master | Nie można uczciwie nadać statusu `POTWIERDZONE_DZIALANIEM` | katalog `.master/evidence/` jest pusty na baseline |
| Test `wejście → proces → wynik` dla komunikacji CSO | Nie wiadomo, czy odpowiedź lub follow-up uwzględnia pełną historię, ofertę i następny krok klienta | NIE MAM DOWODU |
| Pokrycie pięciu wymiarów kompetencji | Wiedza, narzędzia, proces, autonomia i wynik nie zostały sprawdzone w jednym przebiegu | NIE MAM DOWODU |
| Rejestr ponownych użyć | Nie wiadomo, które zdolności działają powtarzalnie | NIE MAM DOWODU |
| Cotygodniowy puls Master | Brak porównania zmian z baseline’em według jednolitego kryterium | NIE MAM DOWODU |

## Zespół asystentów

| Asystent | Rola | Stan | Źródło |
|---|---|---|---|
| CEO | Priorytety, decyzje i orkiestracja zespołu | ZDEFINIOWANY, bez testu Master | `dane/ceo.md` |
| COO | Planowanie, wykonanie, wąskie gardła i health check | ZDEFINIOWANY, bez testu Master | `coo.md` |
| CTO | Architektura, integracje, deploy, obserwowalność i bezpieczeństwo | ZDEFINIOWANY, bez testu Master | `dane/cto.md` |
| CMO | Strategia marketingowa i Content Machine | ZDEFINIOWANY, bez testu Master | `dane/cmo.md` |
| CSO | Komunikacja i proces sprzedażowy | GOTOWY DO PIERWSZEGO TESTU | `dane/cso.md` |
| Ghost | Styl komunikacji Daniela | ZDEFINIOWANY, bez testu Master | `dane/ghost.md` |
| Content Machine | Research, planowanie i generowanie treści | ZDEFINIOWANY, bez testu Master | `dane/contentmachine.md` |
| MAIL | Obsługa procesu mailowego | ZDEFINIOWANY, bez odczytu skrzynek | `dane/mail.md` |
| Wiesiek | Wsparcie PFU i wiedza domenowa | ZDEFINIOWANY, bez testu Master | `dane/wiesiek.md` |

## Pierwszy rekomendowany ruch

Rezultat: sprawdzony draft follow-upu do B.R.A., zgodny z pełną historią i następnym krokiem partnera, bez wysyłki.  
Dlaczego teraz: `dane/plan.md` wskazuje gotową, niewysłaną ofertę i dwie zaległości wobec B.R.A., więc jeden krótki test CSO łączy rozwój kompetencji z aktualną wartością sprzedażową.  
Dowód zakończenia: plik w `.master/evidence/` zawierający opis wejścia, przebiegu, kryteriów sprawdzenia, wynik `PASS` albo `FAIL` oraz wskazanie draftu; odczyt prawdziwej historii wymaga osobnej zgody.

## Źródła diagnozy

| Źródło | Zakres użycia | Sprawdzono |
|---|---|---|
| `AGENTS.md` | Instrukcje projektu i granice trybu CTO | 2026-08-04 |
| `dane/profil.md` | Kontekst firmy, model działania i portfel marek | 2026-08-04 |
| `dane/plan.md` | Aktualny tydzień, priorytety i blokady | 2026-08-04 |
| `dane/projekty-status.md` | Status projektów i marek | 2026-08-04 |
| `projekty/autofirma/README.md` | Mapa automatyzacji, status modułów i granice bezpieczeństwa | 2026-08-04 |
| `dane/ceo.md`, `coo.md`, `dane/cto.md`, `dane/cmo.md`, `dane/cso.md`, `dane/ghost.md`, `dane/contentmachine.md`, `dane/mail.md`, `dane/wiesiek.md` | Mapa istniejących ról asystentów | 2026-08-04 |
| Changelogi modułów AUTOFIRMA | Deklarowane wdrożenia i kandydaci na późniejsze dowody | 2026-08-04 |
