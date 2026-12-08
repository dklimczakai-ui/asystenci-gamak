# Paszport Firmy AI

Firma: GAMAK  
Ostatnia aktualizacja: 2026-08-04

## Najbliższy rezultat

Co: ponowne użycie odpowiedzi sprzedażowej na innym realnym przypadku w kolejnym tygodniu.  
Po co: sprawdzić, czy pierwsza potwierdzona kompetencja CSO działa powtarzalnie.  
Dowód: nowy zapis typu `PONOWNE_UZYCIE` w `.master/evidence/` oraz zwiększony `reuse_count`.

## Zespół AI

| Asystent | Co potrafi | Status | Najważniejszy brak | Następny ruch |
|---|---|---|---|---|
| CEO | Wybiera priorytety i koordynuje role | POŁĄCZONY Z MASTER | Nie wykonuje zmian stanu | Rekomendować jeden priorytet na podstawie Mastera |
| COO | Pilnuje wykonania, wąskich gardeł i health checków | POŁĄCZONY Z MASTER | Nie wykonuje zmian stanu | Kontrolować walidator, dowody, Paszport i puls |
| CTO | Buduje i kontroluje systemy techniczne | ZDEFINIOWANY | Brak testu Master | Nie rozwijać przed pierwszym dowodem CSO |
| CMO | Projektuje marketing i kieruje Content Machine | ZDEFINIOWANY | Brak testu Master | Nie rozwijać przed pierwszym dowodem CSO |
| CSO | Prowadzi komunikację i proces sprzedażowy | 1 KOMPETENCJA POTWIERDZONA | Brak ponownego użycia | Użyć odpowiedzi sprzedażowej w innym przypadku |
| Ghost | Dopasowuje komunikację do stylu Daniela | ZDEFINIOWANY | Brak testu w przebiegu CSO | Wesprzeć styl draftu bez wysyłki |
| Content Machine | Przechodzi od researchu do treści | ZDEFINIOWANY | Brak testu Master | Nie rozwijać przed pierwszym dowodem CSO |
| MAIL | Wspiera proces obsługi poczty | ZDEFINIOWANY | Brak bezpiecznego testu Master | Nie odczytywać skrzynek bez osobnej zgody |
| Wiesiek | Wspiera PFU i wiedzę branżową | ZDEFINIOWANY | Brak testu Master | Nie rozwijać przed pierwszym dowodem CSO |

## Kompetencje

| Kompetencja | Asystent | Status | Dowód | Ponowne użycia |
|---|---|---|---|---|
| Odpowiedź sprzedażowa zgodna z historią rozmowy | CSO | `POTWIERDZONE_DZIALANIEM` | `.master/evidence/cso_odpowiedz_bra_2026-08-04.md` — pełny przebieg, `PASS` | 0 |
| Follow-up zgodny z historią i następnym krokiem klienta | CSO | `DO_ZBUDOWANIA` | NIE MAM DOWODU | 0 |
| Rozpoznanie intencji klienta z uzasadnieniem | CSO | `DO_ZBUDOWANIA` | NIE MAM DOWODU | 0 |

## Blokady

| Blokada | Skutek | Decyzja albo działanie |
|---|---|---|
| `dane/plan.md` nadal opisuje ofertę B.R.A. jako niewysłaną, a Gmail potwierdza wysyłkę i odpowiedź 2026-07-31 | Operacyjny plan może kierować do nieaktualnego zadania | Zsynchronizować źródło operacyjne w osobnym przebiegu |
| Brak ponownego użycia potwierdzonej kompetencji | Nie wiadomo jeszcze, czy wynik jest powtarzalny | W kolejnym tygodniu wykonać test na innym przypadku |
| Deklarowane działanie systemów nie zostało sprawdzone w bieżącym przebiegu | Nie można traktować README i changelogów jako dowodu produkcyjnego | Weryfikować osobno, gdy dana kompetencja stanie się priorytetem |
| Brak poprzedniego pulsu | Nie ma jeszcze porównania tygodniowego | Przygotować pierwszy puls po zmianie potwierdzonej dowodem |

## Historia potwierdzeń

| Data | Kompetencja | Test | Wynik | Dowód |
|---|---|---|---|---|
| 2026-08-04 | Brak | Utworzono baseline; nie wykonywano testu kompetencji | NIE MAM DOWODU DZIAŁANIA | brak |
| 2026-08-04 | Odpowiedź sprzedażowa zgodna z historią rozmowy | Realny wątek B.R.A. i oferta → intencja → lokalny draft → kontrola faktów i autonomii | PASS | `.master/evidence/cso_odpowiedz_bra_2026-08-04.md` |
