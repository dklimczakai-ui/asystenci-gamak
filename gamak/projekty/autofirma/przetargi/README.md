# PRZETARGI

Lokalny radar przetargow GAMAK. Modul pobiera ogloszenia z publicznego API BZP
na e-Zamowieniach i nadaje im score pod potrzeby GAMAK.

## Status

**2026-09-06 — poprawa jakości lokalnego radaru:** pełny JSON do importu bez
ucinania limitem podglądu, ochrona ręcznych decyzji, usługi BZP, rozpoznawanie
odmian nazw produktów, materiał oceniany w kontekście segmentu, jawna świeżość
danych i niepełny odczyt PFU. Szczegóły i priorytety:
`docs/AUDYT_SKUTECZNOSCI_2026-09-06.md`.

Uzupełnienie danych z 14 lipca–6 września: 18 776 ogłoszeń BZP, 119 nowych
trafień, 614 rekordów w bazie. 48 ma nieprzekroczony termin w ogłoszeniu.
Późniejsze zmiany SWZ, terminów i unieważnienia trzeba potwierdzać w źródle.

Testy regresji na danych syntetycznych:

```powershell
python -m pytest projekty/autofirma/przetargi/tests/test_radar_quality.py -q
```

Parametr `--limit` ogranicza podgląd HTML/MD. Raport JSON oraz import SQLite
otrzymują wszystkie trafienia powyżej progu. `--dry-run` nie zapisuje plików.
W razie zablokowanej paginacji pobieranie kończy się błędem, a nie pozornym
sukcesem z niekompletną listą. Statystyki SQLite są odczytywane bez zapisu.

### Historia startu Radaru 2.0

Radar 2.0 jest planowany jako następny etap: lokalna platforma przetargowa dla
GAMAK inspirowana najlepszymi funkcjami systemów typu Mimira, ale zawężona do
realnego procesu GAMAK: lodowiska, rolby, boiska 2w1/3w1, nawierzchnie PP,
padel, PFU/SWZ, decyzje GO/NO-GO, zadania i przygotowanie wsadu do oferty.
Start: lokalnie, bez AWS, bez schedulera, bez dodatkowych kosztów.

v0.4 lokalny system roboczy działa z CRM. Uruchamiany ręcznie na komputerze Daniela
przez `python .\crm\local_server.py 8010`. Bez AWS, bez schedulera, bez dodatkowych
kosztów. Nowe przetargi pobiera przycisk `Pobierz najnowsze` w radarze albo w CRM.

Radar 2.0 ma pierwszy fundament techniczny: lokalna baza SQLite
`data/radar2.sqlite` tworzona przez `scripts/radar2_store.py`. Baza importuje
obecne `data/notices_2026.jsonl`, rozdziela `objectId` i `tenderId`, trzyma
postępowania, profile, dokumenty, analizy, kryteria, zadania, raporty i zdarzenia
źródeł. Plik SQLite jest lokalny i ignorowany przez git.

v0.3 lokalny, read-only. Brak sekretów, brak schedulera, brak deployu.
Radar zapisuje bezpieczne dane do plików lokalnych i daje status decyzyjny dla każdego trafienia.

## Aktualny sposób pracy

1. Uruchom lokalny serwer z folderu `gamak`:

```powershell
python .\crm\local_server.py 8010
```

2. Otwórz CRM:

```text
http://localhost:8010/crm/
```

3. Otwórz radar:

```text
http://localhost:8010/projekty/autofirma/przetargi/reports/radar_przetargow.html
```

4. Kliknij `Pobierz najnowsze`, żeby pobrać świeże przetargi.

System działa tylko lokalnie: komputer włączony, serwer lokalny uruchomiony,
klik użytkownika. To świadoma decyzja na etap dopracowania scoringu i filtrów.
Nie jest to jeszcze część automatycznej firmy w AWS.

## Radar 2.0 - lokalna baza SQLite

Inicjalizacja i import aktualnej bazy historycznej:

```powershell
python .\projekty\autofirma\przetargi\scripts\radar2_store.py init
python .\projekty\autofirma\przetargi\scripts\radar2_store.py import-notices
python .\projekty\autofirma\przetargi\scripts\radar2_store.py stats
```

Stan po pierwszym imporcie i synchronizacji najnowszego raportu 26.05.2026:
475 rekordów, 90 aktywnych terminów, 196 przetargów ze score 80+, decyzje:
297 ARCHIVE, 73 NO-GO, 63 WATCH, 40 CHECK, 2 GO. Endpointy lokalnego serwera:
`GET /api/radar2/stats`, `GET /api/radar2/tenders`, `GET /api/radar2/tender?id=...`.

Pierwszy ekran Radaru 2.0:

```text
http://localhost:8010/projekty/autofirma/przetargi/reports/radar2.html
```

Dashboard Radaru 2.0:

```text
http://localhost:8010/projekty/autofirma/przetargi/reports/radar2_dashboard.html
```

Duży kalendarz terminów:

```text
http://localhost:8010/projekty/autofirma/przetargi/reports/radar2_calendar.html
```

Widok działa jak inbox: lista postępowań po lewej, karta analizy po prawej,
filtry po decyzji, nawierzchni, aktywnych terminach i sortowanie po publikacji,
terminie ofert albo score. Przycisk `Pobierz najnowsze` uruchamia lokalny refresh
BZP i importuje najnowszy raport JSON do SQLite.

Przycisk `Raport dzienny` generuje lokalny tekstowy raport z SQLite: aktywne
postępowania `GO` / `CHECK` / `WATCH`, terminy ofert, linki i otwarte zadania.
Raport zapisuje się w tabeli `reports` jako `daily_radar2` i kopiuje do schowka.
Raport pokazuje się też w prawym panelu jako edytowalne pole tekstowe, więc można
go ręcznie sprawdzić, poprawić i skopiować. Nie wysyła maila automatycznie.

Lewy skrót `Kalendarz terminów` pokazuje widok miesiąca z przetargami wpisanymi
w dni terminów składania ofert. Klik w pozycję w kalendarzu otwiera kartę
postępowania. Kalendarz ma własny zakres dat: ładuje cały wybrany miesiąc przez
`deadline_from` / `deadline_to` i ma przyciski poprzedni/następny miesiąc.
Pod siatką miesiąca jest `Agenda miesiąca`, czyli pełna lista terminów z
aktualnego widoku. Skrót `Najbliższe terminy` przestawia kalendarz na miesiąc
z najwcześniejszym aktywnym terminem.

## Radar 2.0 - plan architektury

Cel: przejść od listy trafień do pełnego kokpitu przetargowego GAMAK: od
znalezienia postępowania, przez analizę dokumentów, po decyzje, zadania,
raport dzienny i przygotowanie wsadu do oferty.

### Kontrakt startowy przed budową

- Nie ruszamy działającego Radaru 1.x bez potrzeby. Radar 2.0 budujemy obok,
  a przepięcie robimy dopiero po działającym MVP.
- Start jest lokalny: komputer Daniela, lokalny serwer, lokalna baza, brak AWS,
  brak schedulera, brak kosztów i brak automatycznego składania ofert.
- Pierwszy priorytet to workflow pracy, nie fajerwerki: inbox, karta postępowania,
  analiza dokumentów, decyzja GO/NO-GO, zadania, raport dzienny.
- Każda decyzja AI musi mieć źródło: link, dokument, cytat albo jasne oznaczenie
  "brak danych".
- Dane i logika mają być rozdzielone od UI, żeby później dało się wymienić wygląd
  bez rozbijania pobierania, PFU, scoringu i CRM.

### Podział pracy na agentów

Gdy zaczynamy budowę, praca powinna iść równolegle w czterech strumieniach:

- `Architekt danych` - projekt SQLite, modele: postępowania, dokumenty, analizy,
  kryteria, zadania, raporty i historia zmian.
- `Backend/Integracje` - adaptery BZP/e-Zamówienia, potem TED/Baza Konkurencyjności,
  pobieranie dokumentów, hash plików, endpointy lokalnego serwera.
- `AI/Dokumenty` - ekstrakcja PDF/DOCX/ZIP, sekcje SWZ/PFU/OPZ, cytaty, analiza
  wymagań, scoring GO/NO-GO i asystent pytań do dokumentów.
- `Frontend/UX` - inbox przetargów, karta postępowania, dashboard, kalendarz,
  zadania, raport dzienny i ustawienia profili.

Koordynator CTO scala te strumienie, pilnuje granic lokalności, bezpieczeństwa,
braku sekretów i kompatybilności z aktualnym CRM.

### Warstwa 1: źródła i pobieranie

- `BZP/e-Zamówienia` - obecne źródło główne, zostaje.
- `TED` - etap 2, dla większych zamówień unijnych.
- `Baza Konkurencyjności` - etap 2, dla projektów unijnych i podprogowych.
- `Platformy zakupowe / BIP JST` - etap 3, jako lista wybranych źródeł, nie od razu cały internet.
- Każde źródło ma adapter: `fetch -> normalize -> dedupe -> store`.

### Warstwa 2: lokalna baza postępowań

Docelowo jedna lokalna baza robocza zamiast rozproszonych JSON/IndexedDB:

- `tenders` - podstawowe dane postępowania, źródło, linki, daty, status.
- `documents` - lista SWZ/PFU/załączników, hash pliku, wersja, data pobrania.
- `analyses` - wynik analizy AI/regułowej: opis, wymagania, ryzyka, nawierzchnia.
- `criteria_results` - kryteria GAMAK: GO/NO-GO, warunki udziału, referencje,
  technologia, termin, potencjalna marża.
- `tasks` - zadania do ludzi: sprawdź PFU, zadaj pytanie, wyceń, przygotuj ofertę.
- `reports` - historia raportów dziennych i informacja, co już było wysłane.

Etap 1 może zostać na plikach JSONL + IndexedDB. Etap 2 powinien przejść na SQLite,
bo będzie potrzebne wersjonowanie dokumentów, historia zmian i szybkie filtrowanie.

### Warstwa 3: profile wyszukiwania

Radar 2.0 ma mieć wiele profili:

- `GAMAK Lodowiska` - budowa, wynajem, montaż, demontaż, bandy, agregaty.
- `GAMAK Rolby` - dostawy, serwis, maszyny elektryczne/spalinowe.
- `NS Pro / nawierzchnie PP` - polipropylen, modułowe, boiska wielofunkcyjne.
- `Padel Raze` - korty padel, zadaszenia, fundamenty, JST/kluby.
- `PFU sport` - projektuj i wybuduj, obiekty sportowe, modernizacje.

Profil składa się z: słów kluczowych, CPV, słów wykluczających, wymagań
technicznych, czerwonych flag, progów scoringu i osób odpowiedzialnych.

### Warstwa 4: analiza dokumentów

Pipeline dla każdego postępowania:

1. Pobierz listę dokumentów.
2. Zapisz metadane i hash dokumentu.
3. Wyciągnij tekst z PDF/DOCX/ZIP.
4. Podziel tekst na sekcje: SWZ, OPZ/PFU, formularz ofertowy, wzór umowy,
   przedmiar, odpowiedzi/zmiany.
5. Wykryj: zakres, terminy, kryteria oceny, wadium, warunki udziału,
   referencje, wymagane dokumenty, kary umowne, technologie nawierzchni
   i pytania do zamawiającego.
6. Zapisz cytaty/źródła, żeby asystent mógł odpowiadać skąd to wie.

### Warstwa 5: scoring i GO/NO-GO

Scoring ma być jawny, nie magiczny:

- `dopasowanie segmentu` - lodowisko, rolba, boisko, padel, nawierzchnia.
- `technologia` - PP/modułowa plus, trawa/poliuretan/EPDM minus.
- `warunki udziału` - czy GAMAK ma referencje i zasoby.
- `termin ofert` - ile czasu na reakcję.
- `wartość / potencjał` - jeśli znana lub estymowana.
- `ryzyko formalne` - wadium, zabezpieczenie, kary, dokumenty.
- `historia decyzji` - czy podobne przetargi były odrzucane albo wygrywane.

Każdy score musi mieć wyjaśnienie tekstowe dla człowieka.

### Warstwa 6: widok aplikacji

Radar 2.0 powinien mieć widoki:

- `Dashboard` - nowe trafienia, terminy, zadania, statystyki profili.
- `Inbox przetargów` - lista po lewej, analiza po prawej.
- `Postępowanie` - karta szczegółowa z dokumentami, wymaganiami, ryzykami i cytatami.
- `Asystent dokumentów` - pytania do SWZ/PFU z odpowiedzią i źródłem.
- `Kalendarz` - terminy ofert, pytań, wizji lokalnych, realizacji.
- `Zmiany w dokumentach` - co doszło, co zmieniono, kiedy.
- `Zadania zespołu` - kto ma sprawdzić PFU, wycenę, pytania, ofertę.
- `Raport dzienny` - gotowy mail do współpracowników, bez powtórek.
- `Ustawienia profili` - edycja kryteriów bez grzebania w JSON.

### Warstwa 7: oferta i dokumenty

Nie generujemy automatycznie gotowej oferty do złożenia bez człowieka. Etapami:

1. `Wsad do oferty` - streszczenie, terminy, wymagania, lista dokumentów, ryzyka.
2. `Checklist formalny` - co trzeba podpisać, załączyć, wysłać.
3. `Draft pytań do zamawiającego`.
4. `Draft maila/oferty technicznej` dla Wieska/CSO.
5. Dopiero po weryfikacji człowieka można budować generator paczki dokumentów.

### Etapy budowy

1. `2.0 MVP lokalny`: inbox przetargów, profile, karta postępowania, analiza
   podstawowa, zadania, raport dzienny.
2. `2.1 Dokumenty`: stabilne pobieranie SWZ/PFU, ekstrakcja tekstu, cytaty,
   asystent pytań do dokumentów.
3. `2.2 Zmiany i kalendarz`: hash dokumentów, wykrywanie zmian, terminy,
   eksport ICS.
4. `2.3 Uczenie na decyzjach`: etykiety historyczne, feedback Daniela,
   poprawa scoringu.
5. `2.4 Wsad ofertowy`: checklisty, pytania do zamawiającego, drafty dokumentów.
6. `3.0 Chmura opcjonalna`: dopiero po osobnej decyzji; hosting, scheduler,
   powiadomienia, backup i praca wieloużytkownikowa.

## PFU/SWZ i link do postępowania

Radar zapisuje teraz dla każdego trafienia:

- `procedureUrl` - link do strony postępowania na e-Zamówieniach,
- `noticeDetailsUrl` - link do szczegółów ogłoszenia BZP,
- `pfuReview` - status, czy trzeba wejść w PFU/SWZ.

Jeżeli ogłoszenie nie określa technologii nawierzchni, a przetarg jest w segmencie
sportowym albo ma score powyżej progu, radar oznacza go jako `PFU/SWZ do sprawdzenia`.
W radarze i CRM jest wtedy widoczny znacznik oraz przycisk `Postępowanie`.
Automatyczne pobieranie i czytanie załączników PFU/SWZ jest następnym etapem; obecny
krok daje szybki link i priorytet ręcznej weryfikacji.

Aktualizacja 25.05.2026: ten kolejny etap zostal uruchomiony lokalnie jako probe
PFU/SWZ opisany nizej.

## Lokalny probe PFU/SWZ

Dodany jest lokalny probe PFU/SWZ: `scripts/pfu_probe.py`. Skrypt korzysta
z publicznych endpointow e-Zamowien, pobiera liste zalacznikow, probuje czytac
PDF/DOCX/ZIP i szuka sygnalow materialowych: polipropylen/modulowa, poliuretan,
EPDM, tartan, sztuczna trawa. Wynik jest robocza klasyfikacja do decyzji
czlowieka, a nie automatycznym zlozeniem oferty.

Endpoint lokalnego CRM: `POST /api/tenders/pfu-probe?tender_id=ocds-...`.
Przycisk `PFU` w CRM i radarze dziala tylko przez lokalny serwer:
`python .\crm\local_server.py 8010`.

## Co ulepszono w v0.3

- Każdy przetarg dostaje status: `GO`, `CHECK`, `WATCH`, `NO-GO`, `ARCHIVE`.
- `NO-GO` pojawia się automatycznie przy sztucznej trawie, poliuretanie, EPDM, tartanie albo mączce.
- `GO` pojawia się przy wysokim score i potwierdzonej nawierzchni polipropylenowej/modułowej.
- Raport HTML ma szybkie filtry: wyszukiwarka, decyzja, nawierzchnia.
- Tabela w raporcie ma klikalne nagłówki: `Score`, `Publikacja`, `Termin ofert`.
  Domyślnie widok pokazuje najnowsze publikacje jako pierwsze.
- Raport pokazuje pilność po terminie składania ofert: krytyczne, do 7 dni, później, po terminie.
- Dane JSON/JSONL mają pola `decision`, `urgency`, `surface_status`, więc CRM i przyszły trening mogą korzystać z tej samej klasyfikacji.

## Co nas interesuje

Kryteria startowe wynikaja z kontekstu CEO/CSO/Wiesiek:

- lodowiska sezonowe, stale, rekreacyjne i hokejowe,
- boiska-lodowiska 2w1 i 3w1,
- modernizacje obiektow sportowych,
- nawierzchnie sportowe, Orliki, boiska wielofunkcyjne i polipropylen,
- korty padel,
- rolby, lyzwy rentalowe i wyposazenie lodowisk,
- PFU i formule "zaprojektuj i wybuduj" dla infrastruktury sportowej JST.

Pelny profil jest w `config/radar_profile.json`.

## Filtr nawierzchni

Radar rozroznia technologie nawierzchni, jesli sa wskazane w ogloszeniu:

- polipropylen / nawierzchnia modulowa = zielony sygnal i plus do score,
- sztuczna trawa / poliuretan / EPDM / tartan / maczka ceglana = czerwony sygnal,
  kara do score i akcja "odrzucic albo sprawdzic tylko zakres poboczny",
- ogolne "nawierzchnia syntetyczna" = znacznik ostroznosci.

## Uruchomienie

```powershell
python .\projekty\autofirma\przetargi\scripts\bzp_radar.py --days 2 --min-score 55
```

## Radar z przyciskiem "Pobierz najnowsze"

Przycisk w samym raporcie HTML działa po uruchomieniu lokalnego serwera:

```powershell
cd C:\Users\klimc\Desktop\Asystenci\gamak
python .\crm\local_server.py 8010
```

Otwórz radar przez:

```text
http://localhost:8010/projekty/autofirma/przetargi/reports/radar_przetargow.html
```

Radar 2.0 jest rozwijany jako jeden kanoniczny ekran:

```text
http://localhost:8010/projekty/autofirma/przetargi/reports/radar2.html
```

W tym samym pliku dzialaja: pulpit, skrzynka odbiorcza, kalendarz terminow,
karta postepowania, PFU/SWZ, decyzje GO/CHECK/WATCH/NO-GO, notatki, zadania,
raport dzienny i pobieranie najnowszych danych. Pliki `radar2_dashboard.html`
i `radar2_calendar.html` sa tylko kompatybilnymi skrotami przekierowujacymi do
`radar2.html?view=dashboard` i `radar2.html?view=calendar`.

Klik **Pobierz najnowsze** uruchamia lokalnie `scripts/bzp_radar.py`, pobiera
najnowsze interesujące ogłoszenia z BZP, generuje świeży raport i przeładowuje
widok. Przy otwarciu pliku przez `file://` przycisk nie może działać, bo
przeglądarka nie ma prawa uruchamiać lokalnego Pythona.

Przyklady:

```powershell
python .\projekty\autofirma\przetargi\scripts\bzp_radar.py --from 2026-05-20 --to 2026-05-21 --min-score 55
python .\projekty\autofirma\przetargi\scripts\bzp_radar.py --days 7 --min-score 65 --limit 20
```

## Historia 2026

Backfill historyczny pobiera ogloszenia dzien po dniu, zapisuje baze lokalna i
generuje widok treningowy:

```powershell
python .\projekty\autofirma\przetargi\scripts\bzp_backfill.py --from 2026-01-01 --to 2026-05-21 --min-score 55
```

Pliki wynikowe:

- `data/notices_2026.jsonl` - baza historycznych trafien,
- `data/labels.csv` - miejsce na reczne etykiety Daniela: INTERESUJE / ODRZUCIC / SPRAWDZIC / ZLOZYLISMY / WYGRANE / PRZEGRANE,
- `reports/historia_2026.html` - wizualny widok historyczny,
- `reports/historia_YYYY-MM-DD_YYYY-MM-DD.md/json` - podsumowania.

Raporty zapisuja sie do `reports/` jako JSON, Markdown i HTML. Staly widok do otwierania
w przegladarce to `reports/radar_przetargow.html`.

Skrypt nie zapisuje pelnego
`htmlBody`, zeby nie robic lokalnego smietnika z pelnych ogloszen. v0.1 pobiera do
500 ogloszen na jedno zapytanie; przy szerszym oknie daty uruchamiaj skrypt dzien po
dniu albo dodaj paginacje `SearchAfter`. Backfill v0.2 dziala dzien po dniu, ale
w dniach z dokladnie 500 wynikami nadal moze brakowac czesci ogloszen z danego dnia.
Do pelnego audytu potrzebny jest podzial takich dni na mniejsze okna czasowe albo
paginacja.

## Zrodlo

Oficjalne API: `https://ezamowienia.gov.pl/mo-board/api/v1/notice`.
Wedlug strony integracyjnej e-Zamowienia odczyt ogloszen BZP nie wymaga procedury
integracyjnej.

## Granice

- Nie wysyla powiadomien.
- Nie tworzy zadan w CRM.
- Nie odpala sie cyklicznie.
- Nie pobiera dokumentow SWZ z platform zewnetrznych.
- Nie podejmuje decyzji GO/NO-GO.

Nastepny krok po trafieniu: Daniel albo CSO/Wiesiek sprawdza SWZ i decyduje,
czy robimy oferte.
