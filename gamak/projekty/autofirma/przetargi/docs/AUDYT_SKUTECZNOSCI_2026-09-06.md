# Radar przetargów GAMAK — audyt skuteczności

Data: 6 września 2026. Zakres: lokalny radar BZP, profil wyszukiwania,
SQLite, PFU/SWZ, obsługa odświeżania i panel Radar 2.0.

## Wynik zakończonej pracy

- Uzupełniono zakres publikacji **2026-07-14–2026-09-06**: **18 776** pobranych
  ogłoszeń ContractNotice. Liczba zgadza się ze statystyką publicznego API BZP
  dla tego samego zakresu. Uwzględniono Works, Delivery i Services.
- **119** trafień z oceną co najmniej 55 zapisano i zaimportowano bez obcięcia
  limitem 80. Wszystkie 119 to nowe rekordy. Wcześniejszy mechanizm ograniczania
  listy do 80 pominąłby 39 z tych wyników w imporcie.
- Baza: **495 → 614** rekordów. Wszystkie 495 dotychczasowych rekordów
  porównano pole po polu ze snapshotem — bez zmian, z zachowanymi decyzjami.
- **48** rekordów ma nieprzekroczony termin ofert według ogłoszenia BZP:
  24 CHECK, 21 WATCH, 1 GO i 2 NO-GO. To nie jest potwierdzenie braku późniejszej
  zmiany terminu lub unieważnienia — obsługa NoticeUpdateNotice jest następnym etapem.
- Kontrola SQLite: integrity_check = ok. Panel i API na `localhost:8010`
  zwracają 200; lista aktywnych dat zwraca 48 rekordów, ostrzeżenie o starym
  imporcie zniknęło. Odczyty HTTP nie zmieniły sumy SHA-256 bazy.
- **28 testów PASS** i poprawna składnia JavaScript obu paneli.
- Raport wyników: `reports/bzp_radar_2026-07-14_2026-09-06_20260906_163614.json`.
  Kontrola liczności: `reports/quality_verification_2026-09-06.json`.
  Ten import ma wersję reguł `2026-09-06` i czas końca partii oznaczony
  `scored_at_precision=batch_completion`. Kolejne uruchomienia zapisują czas
  oceny każdego ogłoszenia bezpośrednio w klasyfikatorze.

Najbliższe przykłady do sprawdzenia w aktualnej dokumentacji:

| Przedmiot | Termin z ogłoszenia, dzień | Źródło |
|---|---|---|
| Mobilna tafla lodowa w Goleniowie | 2026-09-07 | [Postępowanie](https://ezamowienia.gov.pl/mp-client/search/list/ocds-148610-c55bc192-92de-4793-80f2-4d1f6f1eaf30) |
| Montaż, serwis i demontaż lodowiska w Szczecinie | 2026-09-08 | [Postępowanie](https://ezamowienia.gov.pl/mp-client/search/list/ocds-148610-c5b25700-005d-4835-a53a-f36b5fbfcbb9) |
| Zadaszone lodowisko sezonowe w Skokach | 2026-09-09 | [Postępowanie](https://ezamowienia.gov.pl/mp-client/search/list/ocds-148610-44378315-49c6-4ef7-a0c4-50d59fc949be) |

## Najważniejszy wniosek

Największy zysk daje kompletność i świeżość danych, właściwe rozpoznanie
produktu oraz potwierdzenie wymagań w dokumentach. Samo zwiększanie liczby
trafień lub punktów nie dowodzi większej skuteczności sprzedażowej.

## Stan zastany — odczyt lokalnej bazy

| Pomiar | Wynik przed zmianami |
|---|---:|
| Rekordy | 495 |
| Ostatni import trafień | 2026-07-14, 54 dni przed audytem |
| Najnowsza publikacja w bazie | 2026-07-13 |
| Najpóźniejszy termin ofert w bazie | 2026-07-31 |
| Aktywne terminy 6 września | 0 |
| Zapisane dokumenty | 0 |
| Zapisane analizy | 1 |
| Zadania | 0 |
| Ręczne decyzje oznaczone `local_user` | 1 |
| Wiersze etykiet w `labels.csv`, poza nagłówkiem | 0 |
| Rekordy z maksymalnym score 100 | 91 |

To pomiar tej lokalnej kopii. Nie dowodzi braku pracy nad ofertami poza
radarem. Brak aktywnych terminów wynikał z wieku danych, nie z braku zamówień
na rynku. Nie znaleziono zduplikowanych niepustych `tender_id` w tej próbce.

## Poprawione mechanizmy

1. **Gubienie wyników przed importem.** Kod obcinał wyniki przez `--limit`,
   a potem zapisywał tę skróconą listę do JSON importowanego do SQLite.
   Teraz JSON zachowuje wszystkie trafienia powyżej progu. Limit dotyczy
   podglądu HTML/MD. Radar 2.0 nadal ma własny limit wyświetlanej listy.
2. **Nadpisywanie decyzji człowieka.** Ponowny import zastępował decyzję i jej
   uzasadnienie. Teraz decyzje `updated_by=local_user` pozostają, a świeży
   score i dane ogłoszenia nadal są aktualizowane.
3. **Materiał bez kontekstu.** Wzmianka o trawie lub poliuretanie odrzucała
   całe zamówienie także przy padlu/lodowisku. Teraz taki zakres oraz
   mieszanka PP + inna nawierzchnia dostają CHECK. Czyste wykluczenie
   nawierzchniowe dla NS Pro nadal działa. Ogłoszenie po terminie najpierw
   trafia do ARCHIVE.
4. **Słownik i próg.** Uzupełniono odmiany nazw produktów; powtarzające się
   warianty z polskimi znakami i bez oraz zagnieżdżone frazy nie mnożą
   punktów. Produkt strategiczny w tytule bez negatywnego kontekstu ma
   co najmniej 55 punktów do weryfikacji.
5. **Pominięte usługi.** Profil pobierał tylko Works i Delivery. Dodano
   Services, żeby wyszukiwanie obejmowało też m.in. wynajem i serwis.
6. **Pozornie kompletna analiza PFU.** Nazwa pliku nie potwierdza materiału.
   Wynik rozdziela treść i nazwy, pokazuje dokumenty z odczytanym tekstem,
   niepełny odczyt oraz fragmenty z nazwą źródła w panelu. Nie rozpoznaje
   jeszcze niezawodnie negacji, starych wymagań i poszczególnych części.
7. **Pozornie udane odświeżenie.** Zablokowana paginacja kończy się błędem;
   przejściowe błędy HTTP mają do trzech prób. Błąd importu SQLite jest
   przekazywany do panelu, a nieudane pobranie nie zwraca starego raportu
   jako nowego wyniku.
8. **Widoczny wiek danych.** Panel podaje datę ostatniego importu trafień
   i ostrzega po ponad dwóch dniach. Statystyki są odczytywane bez zapisu
   do bazy. Data importu nie jest dowodem pełnego pokrycia wszystkich źródeł.
9. **Windows i długie odpowiedzi.** Kontrola na nowych danych odtworzyła
   błąd dekodowania cp1250. Procesy potomne i serwer używają teraz jawnie UTF-8.
   Usunięto obcinanie stdout do 6000 znaków, które niszczyło większe odpowiedzi
   JSON. Komunikat timeoutu z częściowym wyjściem daje poprawny JSON.

## Porównanie na kontrolowanych przykładach

Przykłady syntetyczne: Gmina Testowa, termin za 14 dni, bez dodatkowego CPV
i treści HTML. Porównanie ze snapshotem kodu sprzed zmian, próg 55.

| Tytuł | Przed | Po |
|---|---|---|
| Budowa kortu do padla — sztuczna trawa | 0, NO-GO, poza listą | 55, CHECK |
| Budowa kortu padel | 54, poza listą | 55, CHECK |
| Dostawa rolby | 18, poza listą | 55, CHECK |
| Budowa lodowiska i boiska — nawierzchnia poliuretanowa | 20, NO-GO, poza listą | 55, CHECK |
| Modernizacja Orlika — sztuczna trawa | NO-GO | NO-GO |
| Budowa drogi obok lodowiska | Poniżej progu | Nadal poniżej progu |

Nie jest to pomiar precyzji ani odsetka wszystkich wykrytych okazji na rynku.
Testy dowodzą naprawy konkretnych mechanizmów. Zmiana dopasowania fraz może
zmienić pozycję dotychczasowych wyników — dlatego należy zbierać etykiety.

## Weryfikacja

- 28 testów regresji PASS: odmiany nazw, materiały mieszane, negatywny zakres,
  archiwizacja, kompletność JSON, paginacja, ponowienia HTTP, decyzja właściciela,
  read-only SQLite, jakość PFU, wersja oceny, strumieniowe pobieranie
  bez częściowego raportu, Unicode, pełny JSON, timeout i błędy synchronizacji.
- Kompilacja czterech plików Python PASS; składnia skryptu panelu `node --check`
  PASS.
- Rzeczywiste żądania HTTP do odizolowanego lokalnego serwera: panel 200,
  statystyki 200, ostrzeżenie o wieku danych działa. SHA-256 bazy nie zmieniło
  się po odczycie.
- BZP na żywo: odczyt Works + Delivery dla 2026-09-04–2026-09-06 zwrócił
  385 ogłoszeń i 3 trafienia co najmniej 55 punktów. To kandydaci do sprawdzenia,
  nie potwierdzone okazje sprzedażowe. Jeden dotyczył pomieszczenia w obiekcie
  lodowiska, co pokazuje dalszą potrzebę oddzielenia produktu od miejsca robót.
- Osobne żądanie dla `OrderType=Services`, `PageSize=1` zwróciło jeden rekord
  z `orderType=Services`. Nazwa kategorii została wcześniej potwierdzona
  w oficjalnym słowniku ENUM.002.

## Następne kroki według wartości

| Priorytet | Zmiana | Kryterium odbioru |
|---|---|---|
| 1 | Oceniony przez człowieka zestaw trafień i pominięć: osobno padel, lodowiska, rolby, PP, PFU | Min. 100 oznaczonych przypadków, w tym negatywne i mieszane; precyzja TOP 20 i recall na niezależnym zestawie |
| 2 | Potwierdzanie produktu w opisie konkretnej części, nie po samym miejscu robót | Każda rekomendacja wskazuje zakres i fragment źródła; remont pokoju w lodowisku nie staje się ofertą dostawy lodowiska |
| 3 | Regularne pobieranie i odrabianie przerw, historia zakresów udanych skanów | Widoczne ostatnie udane pobranie i luki w datach; awaria źródła odróżniona od zera trafień |
| 4 | Ogłoszenia o zmianach, wersje dokumentów, przesunięcia terminów i unieważnienia | Ta sama sprawa ma historię; zmiana SWZ/terminu tworzy zadanie ponownej oceny |
| 5 | TED, potem Baza Konkurencyjności i wybrane platformy/BIP | Liczba nowych unikalnych, potwierdzonych okazji z każdego źródła; wspólna deduplikacja postępowań |
| 6 | Trwały tekst PDF/DOCX, OCR skanów, podział na dokument/stronę/część | Każde wymaganie ma cytat z lokalizacją; brak tekstu nigdy nie udaje spełnienia kryterium |
| 7 | Profil formalny i handlowy GAMAK: referencje, zasoby, wadium, termin, marża | CHECK zmienia się w decyzję dopiero po potwierdzeniu warunków; braki stają się zadaniami |
| 8 | Zamknięta historia szans: podjęte, oferta, wygrane/przegrane i powód | Miesięczny raport liczby ofert, wygranych, wartości i czasu reakcji per źródło/segment |

Regularna praca przy wyłączonym komputerze wymaga osobnej decyzji o sposobie
uruchamiania. W tej zmianie zachowany jest lokalny tryb bez harmonogramu
i bez automatycznej wysyłki wiadomości. Nie dodano TED ani OCR do obecnego kodu.

## Źródła i granice

- Kod: `scripts/bzp_radar.py`, `scripts/radar2_store.py`, `scripts/pfu_probe.py`,
  `config/radar_profile.json`, `crm/local_server.py`, `reports/radar2.html`.
- Dane: lokalna SQLite odczytana w `mode=ro`, daty i liczności, pusty zbiór etykiet.
- [Oficjalna integracja e-Zamówienia](https://ezamowienia.gov.pl/pl/integracja/):
  publiczny odczyt BZP, załącznik 3 z instrukcją API i słownikiem ENUM.002.
- [TED Search API](https://docs.ted.europa.eu/api/latest/search.html):
  wyszukiwanie opublikowanych ogłoszeń bez uwierzytelnienia.
- [TED — paginacja i iteracja](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html):
  tryb iteracyjny do kompletnego pobierania.

Nie ma podstaw do deklarowania procentowego wzrostu skuteczności, liczby
dodatkowych wygranych ani ROI przed weryfikacją trafień przez człowieka.

## Backup i cofnięcie zmian

Snapshot: `backup/radar_quality_20260906_160234/` — pliki sprzed zmian,
manifest SHA-256, kopia SQLite wykonana przez API backup (integrity_check: ok),
oraz poprzedni podgląd `radar_przetargow.html`.

Cofnięcie kodu: zatrzymać lokalny serwer, przywrócić tylko wymienione pliki
ze snapshotu, uruchomić ponownie. Kopię bazy przywracać wyłącznie, gdy potrzebne
jest cofnięcie importu, po sprawdzeniu, czy od backupu nie dopisano nowych
decyzji lub zadań. Brak migracji schematu. Nie wykonano commit ani push.
