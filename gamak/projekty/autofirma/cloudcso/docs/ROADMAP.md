# ROADMAP: CLOUDCSO

Cloud CSO rozwijamy etapami. Zasada stała: system może analizować, rekomendować i przygotowywać drafty, ale nie wysyła nic bez jawnego TAK Daniela.

Fazy 2, 3 i 4 nie są automatyzacją aktywną. To plan. Wdrożenie schedulerów, integracji MAILE, DynamoDB, Bedrock, tygodniowych raportów albo outboundu wymaga osobnego OK Daniela i review COSTSEC.

## Codzienny rytm operacyjny

1. Sprawdzic zakladke `CSO` w MAILE PWA.
2. Przy nowych rekordach otworzyc draft i podjac decyzje `TAK`, `POPRAW` albo `NIE`.
3. Przy pierwszym realnym leadzie przetestowac pelna petle `Draft -> POPRAW -> v2 po Agent Harness Quality Gate`.
4. Powtarzalne bledy lub braki dopisywac do `context/oferta.md`, `context/persona.md`, `context/ghost.md` albo `context/cso.md`.
5. Nie wlaczac automatycznej wysylki, CRM write, LinkedIn automation, lead magnetu publicznego ani nowych sekretow bez osobnego TAK wlasciciela.

## Codzienne okno CTO — 2026-05-14

**Raport uczenia:** `scripts/learning_report.py --days 7`, tryb read-only, tylko metadane z `cloudcso-decisions`.

**Wynik:**
- Liczba rekordow: 6.
- Statusy: OWNER_REJECTED 3, WAITING_OWNER_DECISION 1, CONTEXT_SYNC_DONE 1, OWNER_ACCEPTED_DRAFT 1.
- Intencje: SUPPORT 2, KLIENT 1.
- Rekomendowane akcje: CUSTOMER_SUCCESS 2, ESKALUJ 1.
- Tematy do korekty/odrzucenia: SUPPORT/CUSTOMER_SUCCESS, serwis roczny, Przetarg Padel Branice.

**Wniosek CTO:** Cloud CSO nadal miesza czesc watkow support/customer success ze sprzedaza. To nie jest awaria, ale sygnal do doprecyzowania `context/cso.md` i Agent Harness Quality Gate: Cloud CSO ma priorytetowo wybierac leady, przetargi, zapytania ofertowe i follow-upy handlowe, a support/serwis oznaczac jako `NIE CSO` albo eskalowac bez draftu sprzedazowego.

**Nastepny maly krok:** dopisac do `cloudcso/context/cso.md` twardy filtr: support, serwis roczny, reklamacje i customer success nie sa okazja sprzedazowa, chyba ze mail zawiera wyrazne zapytanie ofertowe, budzet, produkt albo prosbe o cene.

## Faza 0 - dokumentacja i kontekst

**Status:** aktywna.

Cel: zbudować lekką warstwę dokumentacji, źródeł kontekstu i decyzji właściciela.

Zakres:
- README systemu.
- Mapa źródeł w `docs/SOURCE_MAP.md`.
- Karty kontekstu: oferta, persona, Ghost, CSO.
- Kanał decyzji v0: lokalna kolejka terminalowa.
- Agent Harness Quality Gate jako obowiązkowa bramka przed decyzją właściciela.
- SECURITY zgodny z COSTSEC.
- Przykładowy lead i przykładowy output bez danych klientów.
- Karta systemu w COSTSEC.

Poza zakresem Fazy 0:
- backend,
- panel,
- scheduler,
- automatyczne wysyłanie,
- zmiany w MAILE,
- zapis do CRM,
- integracja z Telegramem,
- mail do właściciela jako kanał decyzyjny.

## Faza 1 - Sales Radar

**Status:** Lambda v1 wdrożona, scheduler 30 minut włączony, zdalny kanał decyzji w MAILE PWA aktywny, bez wysyłki automatycznej.

**Checkpoint 2026-05-11:**
- kanał wejścia testowego: MAILE / DynamoDB read only,
- jeden realny lead Padel Raze przeanalizowany,
- źródła i braki danych wypisane,
- draft przygotowany bez ceny i bez obietnicy transportu,
- Agent Harness Quality Gate: `PASS`,
- decyzja właściciela: `OWNER_ACCEPTED_DRAFT`,
- wysyłka: nie wykonano,
- CRM: bez zmian,
- MAILE: bez zmian.
- baza decyzji: `cloudcso-decisions` aktywna od 2026-05-11, zawiera tylko metadane bez PII i bez sekretów.
- Lambda `cloudcso-sales-radar` aktywna od 2026-05-11, manual invoke PASS, bez API Gateway.
- EventBridge `cloudcso-sales-radar-30min` aktywny od 2026-05-11, `rate(30 minutes)`, payload `limit=1`.
- Owner Decision Loop remote aktywny: zakładka `CSO` w MAILE PWA pokazuje decyzje i zapisuje `TAK`, `POPRAW` albo `NIE` w `cloudcso-decisions`, przez `mail-agent-api`, bez wysyłki.
- Owner Decision Loop lokalny zostaje jako fallback: `scripts/decision_queue.py`, bez wysyłki.
- Aktywna kolejka decyzji sprzedażowych v0 wyczyszczona po decyzjach `OWNER_REJECTED` dla tematów po terminie oraz support/customer success.
- Lokalny raport uczenia v0 aktywny: `scripts/learning_report.py`, bez maila tygodniowego i bez automatycznych zmian w promptach.

Cel: Cloud CSO ma wykrywać okazje sprzedażowe w nowych mailach i przygotowywać bezpieczne drafty do decyzji Daniela.

Zakres:
1. Nowe maile sprawdzane co 15 do 30 minut.
2. Klasyfikacja intencji.
3. Draft odpowiedzi.
4. Stały Agent Harness Quality Gate dla każdego draftu.
5. Decyzja właściciela.
6. Obsługa decyzji `POPRAW` jako pętla: instrukcja właściciela, przepisanie maila, ponowny Agent Harness Quality Gate, nowa decyzja.
7. Dopasowanie do profilu biznesu.
8. Wysyłka tylko po `TAK`.
9. Zapis decyzji właściciela do bazy uczenia.

Domyślny kanał wejścia:
- preferowany: MAILE / `@mail`, jeśli Daniel zatwierdzi integrację,
- fallback: lokalny plik testowy albo ręcznie wskazany mail.

Minimalny output Fazy 1:
- profil biznesu,
- intencja,
- temperatura,
- produkt lub temat,
- dopasowanie do persony,
- źródła sprawdzone,
- braki danych,
- powód klasyfikacji,
- rekomendowana następna akcja,
- ryzyko sprzedażowe,
- ryzyko bezpieczeństwa,
- draft odpowiedzi,
- pytanie do właściciela.

### Definition of Done Faza 1

1. Jest wybrany jeden kanał wejścia maili.
2. System przeanalizował jeden mail read only.
3. Wskazał źródła sprawdzone i braki danych.
4. Przygotował czysty draft bez markdown.
5. Draft przeszedł stały Agent Harness Quality Gate.
6. Nic nie wysłał bez `TAK`.
7. Jeśli właściciel wybrał `POPRAW`, system przepisał mail według instrukcji i ponownie przepuścił go przez Agent Harness Quality Gate.
8. Decyzja właściciela została zapisana jako sygnał uczenia.

**Status DoD 2026-05-11:** punkty 1-6 są wykonane; punkt 8 jest wykonany dla pierwszych decyzji w `cloudcso-decisions`. Scheduler co 30 minut jest włączony. Zdalna obsługa decyzji `TAK / POPRAW / NIE` w MAILE PWA jest gotowa i przetestowana. Automatyczne przepisanie po `POPRAW` i wysyłka po `TAK` pozostają kolejnymi krokami.

**Status DoD 2026-05-12:** punkt 7 jest przygotowany w kodzie jako remote POPRAW loop: nowe drafty sa prywatnymi artefaktami S3, `POPRAW` przepisuje aktualny draft, uruchamia Agent Harness Quality Gate i zwraca nowa wersje do decyzji wlasciciela. Wysylka po `TAK` nadal nie jest wlaczona.

## Faza 2 - Historical Miner

**Status:** pierwszy mały test read only wykonany, bez automatyzacji.

**Checkpoint 2026-05-11:**
- przeanalizowano kategorię `LEAD` z MAILE w trybie read only,
- wybrano maksymalnie 10 pozycji sprzedażowo istotnych,
- wskazano najlepsze okazje: Padel Cluj-Napoca, Branice padel, Gorzyce lodowisko, Rajcza nawierzchnia,
- wykryto fałszywe pozytywy: e-commerce, newslettery, bank/ubezpieczenia, testy, dostawcy techniczni,
- dopisano filtr `STOP_FALSE_POSITIVE` w `context/cso.md`,
- utworzono lokalną kolejkę decyzji v0 w `docs/DECISION_CHANNEL.md`,
- nie przygotowano masowych follow upów,
- nie zmieniono CRM, skrzynki ani archiwum.

Cel: Cloud CSO ma czytać historię maili w trybie read only i pokazywać sprzedażowe szanse do decyzji Daniela.

Zakres:
1. Analiza historii maili.
2. Ciepłe kontakty.
3. Niedomknięte rozmowy.
4. Propozycje follow up.
5. Wszystko po `TAK`.

Reguły:
- maksymalnie małe paczki na start,
- bez zmian w skrzynce,
- bez archiwizacji,
- bez zapisu CRM,
- bez automatycznych follow upów,
- bez kopiowania danych klientów do dokumentacji.

### Definition of Done Faza 2

1. System przeanalizował maksymalnie 10 historycznych maili read only.
2. Znalazł okazje i obiekcje.
3. Przygotował follow upy do zatwierdzenia.
4. Nie zmienił CRM, skrzynki ani archiwum.
5. Pokazał decyzje właściciela.

## Faza 3 - Outbound Research

Cel: Cloud CSO ma pomagać w bezpiecznym przygotowaniu pierwszych kontaktów outbound, bez automatycznej wysyłki.

Zakres:
1. Lista firm i osób.
2. Research sygnałów.
3. Hipoteza rozmowy.
4. Draft pierwszego kontaktu.
5. Wysyłka tylko po `TAK`.

Reguły:
- outbound nie miesza się z obsługą maili przychodzących,
- każda hipoteza ma źródło albo oznaczenie `BRAK W ŹRÓDLE`,
- nie zgadujemy relacji, budżetu, LTV ani intencji,
- nie obiecujemy wyników,
- automatyzacja outbound jest późniejszą pracą domową.

### Definition of Done Faza 3

1. Powstała hipoteza outbound.
2. Powstał bezpieczny draft pierwszej wiadomości.
3. Nie było automatycznej wysyłki.
4. Właściciel widzi ryzyka i decyzje.
5. Automatyzacja jest oznaczona jako późniejsza praca domowa.

## Faza 4 - Decision Learning Loop

Cel: Cloud CSO ma uczyć się z decyzji Daniela, ale nie zmieniać samodzielnie promptów, plików ani konfiguracji.

Zakres:
1. Zbieranie decyzji właściciela: `TAK`, `POPRAW`, `NIE`, ręczna edycja, komentarz i finalna wersja.
2. Zapis decyzji w DynamoDB albo istniejącej bazie decyzji Cloud CSO.
3. Porównanie draftu AI z poprawką właściciela.
4. Wykrywanie powtarzalnych błędów w ofercie, personie, stylu, regułach sprzedaży i Agent Harness Quality Gate.
5. Tygodniowy mail do właściciela przez istniejący kanał mailowy albo `@mail`, jeśli istnieje.
6. Mail ma zawierać gotowy metaprompt dla `@cto`, który mówi, co poprawić w systemie.
7. `@cto` ma pokazać plan zmian przed edycją plików.
8. Status `POPRAW` ma zapisywać instrukcję właściciela, wersję przed poprawką, wersję po poprawce i wynik ponownego Agent Harness Quality Gate.

Checkpoint 2026-05-11:
- gotowy lokalny raport `scripts/learning_report.py`,
- raport czyta tylko bezpieczne metadane z `cloudcso-decisions`,
- raport drukuje metaprompt dla `@cto`,
- brak maila tygodniowego, brak schedulera i brak automatycznej edycji plików.

Reguły:
- baza decyzji nie zapisuje sekretów,
- baza decyzji nie zapisuje zbędnych danych osobowych,
- pełna treść maila klienta nie jest potrzebna, jeśli wystarczy skrót i bezpieczne metadane,
- decyzje właściciela są sygnałem uczenia, nie automatyczną zmianą systemu,
- raport tygodniowy nie edytuje sam plików kontekstu.

### Definition of Done Faza 4

1. Każda decyzja ma status, datę, źródło, draft, finalną wersję i komentarz właściciela, jeśli istnieje.
2. Baza decyzji nie zapisuje sekretów ani zbędnych danych osobowych.
3. Tygodniowy raport pokazuje wzorce decyzji, częste poprawki i błędy jakości.
4. Raport zawiera metaprompt dla `@cto` do poprawy `oferta.md`, `persona.md`, `ghost.md`, `cso.md` albo Agent Harness Quality Gate.
5. System nie przerabia sam promptów, plików ani konfiguracji bez OK Daniela.
6. Raport pokazuje, które poprawki właściciela były jednorazowe, a które powinny stać się regułą systemu.

## Agent Harness Quality Gate

Od v0 każdy draft sprzedażowy przechodzi przez `docs/AGENT_HARNESS_QUALITY_GATE.md` przed decyzją Daniela.

Bramka sprawdza:
1. Checklistę sprzedażową z `context/cso.md`.
2. Zgodność z `context/ghost.md`.
3. Fake data check: ceny, terminy, bonusy, wyniki, case studies, warunki i status produktu.
4. Symulację klienta: czy mail jest jasny, wiarygodny, pomocny i bez presji.

Docelowo w AWS:
1. Lambda analizuje maila i przygotowuje draft.
2. Bedrock albo inny mocny model robi Agent Harness Quality Gate.
3. Wynik `PASS`, `POPRAW` albo `STOP` zapisuje się w DynamoDB jako decyzja do obsłużenia.
4. Daniel widzi draft dopiero po `PASS` albo po poprawionej wersji.
5. Błędy z bramki wracają jako reguły do Cloud CSO.

To jest plan architektury, nie aktywna implementacja. Wdrożenie wymaga osobnego OK Daniela i review COSTSEC.

## Checklist przed włączeniem automatyzacji Cloud CSO

1. Sprawdzam, czy `oferta.md` jest aktualna.
2. Sprawdzam, czy `persona.md` istnieje, a jeśli nie istnieje, zapisuję decyzję, że persona powstanie później.
3. Sprawdzam, czy `ghost.md` opisuje aktualny styl pisania.
4. Sprawdzam, czy `cso.md` ma aktualne zasady sprzedaży i domykania.
5. Testuję 10 maili w trybie read only.
6. Pokazuję wyniki testu właścicielowi.
7. Dopiero po OK synchronizuję kontekst do chmury.
8. Dopiero po OK włączam scheduler.
9. Dopiero po OK włączam tygodniowy raport uczenia na decyzjach właściciela.

## Granice automatyzacji

Bez osobnego OK Daniela nie wdrażamy:
- automatyzacji Fazy 2,
- automatyzacji Fazy 3,
- automatyzacji Fazy 4,
- schedulera,
- DynamoDB dla Cloud CSO,
- integracji technicznej z MAILE,
- tygodniowego raportu uczenia,
- synchronizacji kontekstu do chmury,
- wysyłki maili.

## Krok 8 - sync kontekstu do chmury

**Status:** jednorazowy sync v0 wykonany 2026-05-11.

Plan i wynik walidacji są w `docs/CLOUD_SYNC_PLAN.md`. Użyto istniejącego prywatnego zasobu S3 od MAILE jako osobnego prefiksu Cloud CSO, bez zmiany działania MAILE i bez tworzenia nowego bucketa.

Bez kolejnego osobnego OK Daniela nie wykonujemy kolejnych uploadów, nie tworzymy zasobów cloud, nie dodajemy IAM policy i nie zmieniamy konfiguracji MAILE.
