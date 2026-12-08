# CHANGELOG - PRZETARGI

## 2026-09-06 - jakość wyszukiwania, kompletność importu i wiarygodność analizy

- Dodano usługi BZP (`Services`), zweryfikowane w oficjalnym słowniku ENUM.002
  i odczytem publicznego API.
- Rozpoznawanie odmian nazw padla, rolb i lodowisk; deduplikacja wariantów
  słów i fraz. Produkt strategiczny w tytule bez negatywnego kontekstu
  zachowuje próg 55 do ręcznej weryfikacji.
- Wykluczona nawierzchnia nie odrzuca całego zamówienia z padlem/lodowiskiem
  ani mieszanego PP + inny materiał. Takie przypadki trafiają do CHECK.
- Raport JSON zawiera wszystkie trafienia; limit dotyczy HTML/MD. Brak postępu
  paginacji kończy pobieranie błędem. Przejściowe błędy API mają do 3 prób.
- Import zachowuje decyzje oznaczone `updated_by=local_user`; błąd importu
  nie jest już prezentowany jako udane odświeżenie. Nieudane pobranie nie
  zwraca ścieżki starego raportu jako wyniku nowego odświeżenia.
- PFU rozdziela sygnały z treści od nazw plików, podaje faktyczną liczbę
  dokumentów z tekstem, niepełny odczyt i fragmenty z nazwą dokumentu.
- Radar 2.0 pokazuje wiek importu; endpoint statystyk nie zapisuje do SQLite.
- Zapisywane są wersja profilu i czas wykonania nowej oceny. Przyspieszono
  wyszukiwanie fraz i usunięto wielokrotną normalizację długiej treści.
  CLI ocenia strony API kolejno, bez trzymania całej treści archiwum w pamięci.
- Kontrola na świeżych danych ujawniła błąd cp1250 na Windows: jawne UTF-8
  dla procesów potomnych i serwera, pełny stdout JSON zamiast obcięcia do
  6000 znaków oraz poprawna serializacja timeoutu z częściowym wyjściem.
- Walidacja: 28 testów regresji PASS, kompilacja Python PASS, HTTP panelu i
  statystyk 200. Odczyt statystyk nie zmienił sumy SHA-256 bazy.
- Snapshot kodu, konfiguracji i bazy:
  `backup/radar_quality_20260906_160234/`. Brak zmian w usługach chmurowych.
- Zakończono uzupełnienie BZP 2026-07-14–2026-09-06: 18 776 ogłoszeń
  (zgodne z API stats), 119 nowych trafień, baza 495 → 614. Wszystkie stare
  rekordy niezmienione. 48 terminów nie minęło według ogłoszeń źródłowych;
  46 z tych rekordów ma GO/CHECK/WATCH. Późniejsze zmiany i unieważnienia
  wymagają osobnej weryfikacji. Kontrola integralności SQLite: ok.

## 2026-05-27 - Radar 2.0 Asystent SWZ/PFU w karcie przetargu

- Dodano zakładkę `Asystent SWZ/PFU` w głównej karcie postępowania `radar2.html`.
- Asystent odpowiada na bazie danych, które radar już ma lokalnie: ogłoszenie,
  summary, scoring, powody dopasowania, segmenty, wynik PFU probe, dokumenty,
  terminy i notatki.
- Dodano szybkie pytania: technologia nawierzchni, najważniejsze terminy, wadium,
  decyzja GO/CHECK/NO-GO oraz co sprawdzić w SWZ/PFU.
- Odpowiedź jest edytowalna, można ją skopiować albo utworzyć z niej zadanie.
- Asystent nie udaje pełnej analizy AI, gdy brakuje tekstu dokumentów; komunikuje
  wprost, że oficjalne dane trzeba potwierdzić w SWZ/PFU.
- Z poziomu asystenta można uruchomić istniejące lokalne `Sprawdź PFU`.

## 2026-05-27 - Radar 2.0 zadania widoczne w kalendarzu

- Lokalny endpoint `GET /api/radar2/tenders` dokłada teraz do każdego przetargu
  listę jego zadań z tabeli `tasks`.
- Kalendarz dostał checkbox `Zadania`.
- Otwarte zadania z `due_date` pojawiają się jako osobne fioletowe zdarzenia
  w siatce miesiąca, tygodniu i liście.
- Popup zadania pokazuje tytuł, termin i notatkę oraz pozwala przejść do karty
  przetargu albo oznaczyć zadanie jako zrobione.
- Zmiana nadal działa lokalnie, bez chmury i bez schedulera.

## 2026-05-27 - Radar 2.0 wsad ofertowy w karcie postępowania

- Dodano zakładkę `Wsad ofertowy` w głównej karcie postępowania `reports/radar2.html`.
- Wsad zbiera tytuł, zamawiającego, terminy, wadium, segment, score, decyzję,
  opis, nawierzchnię/PFU, powody dopasowania, checklistę weryfikacji, pytania
  robocze do zamawiającego, linki i notatki.
- Tekst jest lokalny i edytowalny w panelu radaru; można go skopiować przyciskiem
  `Kopiuj wsad`.
- Dodano akcję `Dodaj zadanie: przygotować ofertę`, która tworzy zadanie w tym
  samym lokalnym workflow Radaru 2.0.
- Nie powstała osobna aplikacja ani osobny widok bez funkcji. Zmiana jest w
  kanonicznym `radar2.html`.
- Przy okazji poprawiono widoczne uszkodzone polskie znaki w dashboardzie,
  liście, dokumentach, zadaniach, raportach i sekcjach karty postępowania.

## 2026-05-27 - Radar 2.0 zdarzenia kalendarza i działające filtry

- Checkboxy w kalendarzu są teraz realnie podpięte pod dane: terminy ofert,
  terminy pytań, dopasowane przetargi, twoje przetargi i odrzucone przetargi
  odświeżają widok po kliknięciu.
- Kalendarz dostał warstwę zdarzeń: `Oferta` oraz `Pytania`.
- `Pytania` są roboczym terminem pracy liczonym 4 dni przed terminem składania
  ofert, dopóki nie wyciągamy oficjalnej daty pytań z SWZ/PFU.
- Zdarzenia pytań mają osobny kolor w siatce i popup z ostrzeżeniem, że oficjalny
  termin trzeba potwierdzić w dokumentach.
- Z popupu zdarzenia `Pytania` można od razu utworzyć zadanie: przygotować i zadać
  pytania do zamawiającego.

## 2026-05-27 - Radar 2.0 pakiet zadań ofertowych

- Zakładka `Wsad ofertowy` dostała sekcję `Pakiet zadań ofertowych`.
- Jednym kliknięciem `Utwórz pakiet zadań` radar tworzy lokalnie 5 zadań:
  sprawdzenie SWZ/PFU, referencje, pytania do zamawiającego, kalkulacja/decyzja
  oraz finalny wsad do oferty.
- Zadania dostają robocze terminy względem terminu składania ofert: 6, 5, 4, 3
  i 2 dni przed deadline’em.
- Frontend wykorzystuje istniejący lokalny endpoint `POST /api/radar2/task`;
  nie dodano chmury, schedulera ani osobnej aplikacji.

## 2026-05-27 - Radar 2.0 raport dzienny lokalny

- Dodano osobny dashboard `reports/radar2_dashboard.html` inspirowany układem
  Mimira: lewy sidebar, górne profile, powitanie, wyszukiwarka, blok
  `Nadchodzące terminy`, `Nowe przetargi` i `Statystyki`.
- Dodano osobną dużą stronę kalendarza `reports/radar2_calendar.html`: lewy
  sidebar, mini-kalendarz, filtry źródeł, duża siatka miesiąca i popup szczegółów
  po kliknięciu terminu.
- Dodano endpoint lokalnego serwera `POST /api/radar2/daily-report`.
- Endpoint generuje tekstowy raport dzienny z SQLite: podsumowanie bazy,
  aktywne postepowania `GO` / `CHECK` / `WATCH`, terminy ofert, linki i otwarte
  zadania.
- Raport zapisuje sie lokalnie w tabeli `reports` jako `daily_radar2`.
- Dodano przycisk `Raport dzienny` w `reports/radar2.html`; klik generuje raport
  i kopiuje tekst do schowka do recznego wklejenia w maila.
- Poprawiono UX raportu: tresc raportu pokazuje sie teraz w prawym panelu jako
  edytowalne pole tekstowe z przyciskiem `Kopiuj raport`, wiec dziala takze wtedy,
  gdy przegladarka blokuje automatyczny clipboard.
- `Kalendarz terminow` w Radarze 2.0 nie jest juz tylko filtrem/sortowaniem.
  Klik w lewym menu pokazuje normalna siatke miesiaca z przetargami wpisanymi
  w dni terminow skladania ofert; klik w pozycje otwiera karte postepowania.
- Poprawiono zakres dat kalendarza: endpoint `GET /api/radar2/tenders` przyjmuje
  `deadline_from` i `deadline_to`, a frontend laduje caly wybrany miesiac. Dodano
  przyciski `Poprzedni miesiac` i `Nastepny miesiac`.
- Dodano `Agende miesiaca` pod kalendarzem, z pelna lista terminow z aktualnego
  miesiaca. Dni z wieloma pozycjami nie ukrywaja juz istotnych przetargow tylko
  w malej komorce kalendarza.
- Dodano szybki powrot `Biezacy miesiac` oraz `Najblizsze terminy`; drugi przycisk
  pyta backend o najwczesniejszy aktywny deadline i przestawia kalendarz na
  miesiac z tym terminem.
- Granice bez zmian: brak automatycznej wysylki, brak schedulera, brak AWS,
  brak powiadomien w tle.

## 2026-05-26 - Radar 2.0 fundament SQLite

- Dodano `scripts/radar2_store.py`: lokalny magazyn SQLite dla Radaru 2.0.
- Baza `data/radar2.sqlite` importuje `data/notices_2026.jsonl`, rozdziela
  `objectId` i `tenderId`, zachowuje linki, scoring, segmenty, decyzje,
  nawierzchnię, powody dopasowania i pola operacyjne CRM.
- Schemat ma tabele: `profiles`, `tenders`, `documents`, `analyses`,
  `criteria_results`, `tasks`, `reports`, `source_events`.
- Dodano lokalny endpoint `GET /api/radar2/stats` w `crm/local_server.py`.
- Po pierwszym imporcie baza ma 469 rekordów, 84 aktywne terminy, 197 rekordów
  ze score 80+, 73 materialowe `NO-GO` i 7 trafień z nawierzchnią preferred.
- Dodano `projekty/autofirma/przetargi/.gitignore`, żeby plik SQLite został
  lokalnie i nie wszedł przypadkiem do repo.
- Dodano import raportów `reports/bzp_radar_*.json` do SQLite, żeby przycisk
  `Pobierz najnowsze` w Radarze 2.0 nie zależał wyłącznie od historycznego JSONL.

## 2026-05-26 - Radar 2.0 pierwszy inbox

- Dodano `reports/radar2.html`: pierwszy ekran Radaru 2.0 w układzie inbox.
- Widok ma listę postępowań po lewej i kartę szczegółową po prawej.
- Dodano filtry: wyszukiwarka, decyzja, nawierzchnia, aktywne terminy oraz sort:
  najnowsza publikacja, najpilniejszy termin, najwyższy score.
- Karta postępowania pokazuje: score, publikację, termin ofert, segment,
  nawierzchnię, opis, powody dopasowania, link do postępowania, PDF i BZP.
- Dodano endpointy lokalnego serwera: `GET /api/radar2/tenders` i
  `GET /api/radar2/tender?id=...`.
- Test 26.05.2026: Korzenna `2026/BZP 00258740/01` jest widoczna w inboxie
  przez wyszukiwarkę, z opisem, wadium, terminem realizacji i linkami.

## 2026-05-26 - Radar 2.0 plan architektury

- Zapisano start nowego etapu: Radar 2.0 jako lokalna platforma przetargowa
  GAMAK inspirowana systemami typu Mimira, ale dopasowana do lodowisk, rolek,
  nawierzchni PP, padla, PFU/SWZ i procesu GO/NO-GO.
- Utrzymano granice operacyjne: start lokalnie, bez AWS, bez schedulera,
  bez dodatkowych kosztów i bez automatycznego składania ofert.
- W `README.md` dopisano plan warstw: źródła, baza postępowań, profile,
  analiza dokumentów, scoring, widoki aplikacji, wsad ofertowy i etapy budowy.
- Obecny Radar 1.x zostaje działającą wersją produkcyjną lokalną; Radar 2.0
  będzie rozwijany etapami, bez rozbijania obecnego pobierania i CRM.

## 2026-05-27 - Radar 2.0 jako jeden ekran roboczy

- Scalono kierunek dashboardu i kalendarza do kanonicznego `reports/radar2.html`.
- `radar2.html` ma teraz tryby: Pulpit, Skrzynka odbiorcza i Kalendarz terminow,
  ale zachowuje dotychczasowe funkcje: PFU/SWZ, dokumenty, zadania, notatki,
  decyzje GO/CHECK/WATCH/NO-GO, raport dzienny i `Pobierz najnowsze`.
- `reports/radar2_dashboard.html` oraz `reports/radar2_calendar.html` zostaly
  ograniczone do przekierowan kompatybilnosci, zeby nie powstaly osobne, ubozsze
  wersje radaru.
- Zasada dalszej pracy: Radar 2.0 rozbudowujemy przez zmiany w glownym
  `radar2.html` i wspolnych endpointach, nie przez tworzenie rownoleglych ekranow
  bez pelnej funkcjonalnosci.

## 2026-05-25 - v0.4 lokalny radar + CRM

- Radar przetargów działa lokalnie przez serwer `python .\crm\local_server.py 8010`.
- Docelowe adresy robocze:
  - CRM: `http://localhost:8010/crm/`
  - Radar: `http://localhost:8010/projekty/autofirma/przetargi/reports/radar_przetargow.html`
- Dodano zakładkę `Przetargi` w CRM z importem lokalnej bazy, filtrowaniem,
  sortowaniem po publikacji/terminie/score i akcjami roboczymi.
- Dodano przyciski `Pobierz najnowsze` w radarze i CRM. Pobieranie jest ręczne:
  komputer musi być włączony, lokalny serwer musi działać, użytkownik klika przycisk.
- Potwierdzona granica operacyjna: brak AWS, brak schedulera, brak chmury,
  brak dodatkowych kosztów, brak automatycznego pobierania w tle.
- Naprawiono problem cache przeglądarki dla CRM i radaru przez wersjonowanie `app.js`
  oraz nagłówki `Cache-Control: no-store` w lokalnym serwerze.
- Naprawiono uszkodzone kodowanie `crm/index.html`, które pokazywało znaki typu
  `dźŻ`, `Ä™`, `Ĺ‚` w interfejsie.
- Bieżący sposób dalszej pracy: najpierw używać lokalnie na realnych przetargach,
  potem dopracowywać scoring, filtry, kryteria GO/NO-GO i decyzje materiałowe.
- Dodano `procedureUrl`, `noticeDetailsUrl` i `pfuReview` do rekordu przetargu.
  Radar i CRM pokazują teraz przycisk `Postępowanie` oraz znacznik `PFU/SWZ do sprawdzenia`
  tam, gdzie ogłoszenie nie określa jasno technologii nawierzchni.
- Tworzenie dealu z przetargu dopisuje do dokumentów link do PDF ogłoszenia,
  link do postępowania e-Zamówienia i link do szczegółów ogłoszenia BZP.

- Dodano `scripts/pfu_probe.py` oraz endpoint lokalny
  `POST /api/tenders/pfu-probe?tender_id=ocds-...`. CRM i radar maja przycisk
  `PFU`, ktory lokalnie pobiera publiczne dokumenty postepowania z e-Zamowien,
  probuje czytac PDF/DOCX/ZIP i szuka sygnalow materialowych:
  polipropylen/modulowa, poliuretan, EPDM, tartan, sztuczna trawa.

## 2026-05-22 - v0.3 radar decyzyjny

- Dodano status decyzyjny dla każdego trafienia: `GO`, `CHECK`, `WATCH`,
  `NO-GO`, `ARCHIVE`.
- Dodano pola `decision`, `urgency` i `surface_status` do bezpiecznego rekordu
  przetargu, tak aby CRM i przyszły trening historyczny korzystały z tej samej
  klasyfikacji.
- Ulepszono raport `reports/radar_przetargow.html`: KPI GO/CHECK/NO-GO,
  filtry w przeglądarce, opis powodu decyzji i czytelny znacznik pilności.
- Raport historyczny `reports/historia_2026.html` wzbogacono o decyzje i
  pilność, także dla starszych rekordów ładowanych z `data/notices_2026.jsonl`.
- Dodano sortowanie tabeli w `reports/radar_przetargow.html`: domyślnie najnowsze
  publikacje jako pierwsze, klik w `Score` sortuje od 100 w dół, klik w
  `Publikacja` sortuje po dacie publikacji, klik w `Termin ofert` pokazuje
  najpilniejsze terminy na górze.

## 2026-05-22 - v0.2 baza historyczna 2026

- Dodano skrypt `scripts/bzp_backfill.py` do pobierania historii BZP dzien po dniu.
- Wygenerowano lokalna baze `data/notices_2026.jsonl` dla zakresu 2026-01-01 -
  2026-05-21.
- Dodano `data/labels.csv` jako miejsce na reczne etykiety treningowe Daniela:
  `INTERESUJE`, `ODRZUCIC`, `SPRAWDZIC`, `ZLOZYLISMY`, `WYGRANE`, `PRZEGRANE`.
- Dodano widok `reports/historia_2026.html` z podsumowaniem historycznym,
  segmentami, zamawiajacymi, nawierzchniami i linkami PDF.
- Wynik pierwszego backfillu: 452 trafienia powyzej progu 55, w tym 190 z score
  80+, 73 odrzucone materialowo, 6 z sygnalem polipropylen/modulowe.
- Znana granica v0.2: w dniach, w ktorych API zwraca dokladnie 500 ogloszen,
  wynik moze byc uciety limitem `PageSize`. Pelniejszy backfill wymaga podzialu
  dnia na mniejsze okna albo paginacji `SearchAfter`.
- Przebudowano wyglad `reports/historia_2026.html` i `reports/radar_przetargow.html`
  na ciemny dashboard GAMAK: logo, font Montserrat, kolor `#08ACF2`, tlo lodowiska,
  szklane panele KPI, statusy i nowoczesne przyciski PDF.

## 2026-05-21 - v0.1 lokalny radar BZP

- Dodano lokalny modul `projekty/autofirma/przetargi/`.
- Dodano profil scoringu `config/radar_profile.json` dla GAMAK: lodowiska, boiska,
  nawierzchnie, padel, PFU i wyposazenie.
- Dodano skrypt `scripts/bzp_radar.py`, ktory pobiera ogloszenia z publicznego
  API e-Zamowienia BZP i zapisuje bezpieczne raporty JSON/MD.
- Po pierwszym tescie zaostrzono scoring: lodowiska, padel i PFU nie moga przejsc
  tylko po szerokich kodach CPV, bo generowalo to drogowy/budynkowy szum.
- Po drugim tescie dodano wymagany kontekst sportowy dla segmentu PFU/projektuj-wybuduj
  i mocniejsza kare za slowa z drog/kanalizacji/wodociagow.
- Granice: brak sekretow, brak schedulera, brak deployu, brak CRM write, brak
  automatycznych powiadomien.
