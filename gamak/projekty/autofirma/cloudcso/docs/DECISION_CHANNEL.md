# DECISION CHANNEL: CLOUDCSO

## Decyzja v1 remote

Cloud CSO uzywa zdalnego kanalu decyzji w istniejacym MAILE PWA:

```text
https://d1bdg0m4gbjeu1.cloudfront.net/
```

Zakladka `CSO` pokazuje aktywne rekordy z DynamoDB `cloudcso-decisions` i pozwala zapisac:

```text
TAK
POPRAW
NIE
```

To jest kanal decyzji, nie kanal wysylki. `TAK` zapisuje zgode wlasciciela na kolejny krok, ale nie wysyla maila automatycznie.

Endpointy:

```text
GET /agent/cloudcso
GET /agent/cloudcso/draft
POST /agent/cloudcso/action
```

Auth: Bearer token przez istniejacy `mail-agent-api`. Token jest w AWS Secrets Manager i nie jest zapisywany w dokumentacji, repo ani logach.

## POPRAW loop v1

Od 2026-05-12 `POPRAW` nie jest tylko notatka. Dla nowych rekordow Cloud CSO:

1. PWA wysyla instrukcje poprawki do `mail-agent-api`.
2. API pobiera aktualny draft z prywatnego S3.
3. Bedrock przepisuje draft zgodnie z instrukcja wlasciciela i zrodlami prawdy.
4. Agent Harness Quality Gate sprawdza poprawiona wersje.
5. Nowy draft wraca do kolejki jako kolejna wersja i czeka na `TAK`, `POPRAW` albo `NIE`.

Stare rekordy bez artefaktu draftu w S3 nie moga byc automatycznie przepisane. W takim przypadku system zwraca blad `POPRAW unavailable: legacy decision has no draft artifact`.

## Decyzja v0 fallback

Lokalna kolejka decyzji w terminalu zostaje tylko jako fallback developerski albo awaryjny.

## Decyzja v0

Na start Cloud CSO używa lokalnej kolejki decyzji w terminalu.

To jest świadomy wybór dla v0:
- najniższe ryzyko,
- brak nowych sekretów,
- brak zmian w MAILE,
- brak Telegrama,
- brak wysyłki,
- brak archiwizacji,
- brak zapisu do CRM.

## Zasada działania

```text
mail albo plik testowy
-> analiza Cloud CSO
-> rekomendacja
-> draft
-> lokalna decyzja Daniela
```

Dozwolone decyzje:

```text
TAK
POPRAW
ODRZUĆ
ZAPISZ DO NAUKI
```

W v0 decyzja `TAK` nie wysyła maila automatycznie. Oznacza tylko, że draft jest zaakceptowany jako treść do użycia przez właściciela albo do ręcznego przekazania do MAILE w przyszłości.

## Format kolejki lokalnej

Minimalny rekord decyzji:

```text
ID:
ŹRÓDŁO:
KLASYFIKACJA:
DECYZJA CSO:
PRODUKT / TEMAT:
BRAKI DANYCH:
RYZYKA:
DRAFT:
PYTANIE DO WŁAŚCICIELA:
DECYZJA WŁAŚCICIELA:
NOTATKA DO NAUKI:
```

## Dlaczego nie @mail od razu

`@mail` istnieje i ma DRAFT protocol, ale jest systemem operacyjnym pracującym na realnych mailach. Integracja Cloud CSO z MAILE wymaga osobnego OK, bo może dotknąć produkcyjnej kolejki, API, tokenów, draftów albo akcji takich jak `send`, `amend`, `reject`, `archive`.

W v0 `@mail` może być:
- źródłem wiadomości do ręcznej analizy,
- przyszłym kanałem decyzji,
- wzorcem DRAFT protocol.

W v0 `@mail` nie jest modyfikowany.

## Dlaczego nie mail do właściciela

Mail do właściciela działa na telefonie, ale tworzy drugą pętlę mailową. Ryzyko:
- drafty z danymi klientów krążą w dodatkowym wątku,
- łatwo pomylić wiadomość roboczą z finalną,
- rośnie liczba kopii danych.

Ten kanał można rozważyć później, ale nie jest najlepszy na start.

## Dlaczego nie Telegram

Telegram jest wygodny, ale wymaga nowego bota, tokenu i reguł bezpieczeństwa. To zwiększa powierzchnię ataku i wymaga osobnej zgody.

Telegram może być dobry jako v1 dla krótkich powiadomień bez treści klientów:

```text
Cloud CSO ma 1 draft do decyzji.
Otwórz kolejkę lokalną albo @mail.
```

Nie w v0.

## Tabela porównawcza

| Kanał | Plus | Minus | Ryzyko bezpieczeństwa | Koszt wdrożenia | Działa, gdy komputer wyłączony | Nowe sekrety |
|---|---|---|---|---|---|---|
| Lokalna kolejka w terminalu | najprostsza, pełna kontrola | działa tylko lokalnie | niskie | niski | nie | nie |
| @mail | ma DRAFT protocol i realną kolejkę | dotyka produkcyjnego systemu | średnie | średni | tak, jeśli cloud działa | nie powinien, ale używa istniejących |
| Mail do właściciela | działa na telefonie | tworzy pętlę mail w mailu | średnie | średni | tak | możliwe |
| Telegram | szybkie decyzje mobile | nowy kanał i token | średnie/wysokie | średni | tak | tak |

## Reguły bezpieczeństwa

Lokalna kolejka v0:
- nie wysyła maili,
- nie archiwizuje,
- nie zapisuje do CRM,
- nie wywołuje API MAILE,
- nie tworzy nowych sekretów,
- nie przechowuje pełnych danych klientów bez potrzeby,
- nie zapisuje tokenów, magic linków, haseł ani komend technicznych.

## Ścieżka rozwoju

### v0

Lokalna kolejka decyzji w terminalu.

## Lokalna kolejka decyzji v0

**Data aktualizacji:** 2026-05-11
**Tryb:** read only
**Źródło:** Historical Miner v0 na MAILE / DynamoDB
**Status:** bez wysyłki, bez archiwizacji, bez CRM write, bez zmian w MAILE

### CLOUDCSO-DEC-001

ID: `CLOUDCSO-DEC-001`

ŹRÓDŁO: MAILE, lead Padel Raze, read only

KLASYFIKACJA: `LEAD`

DECYZJA CSO: `DRAFT_READY`

PRODUKT / TEMAT: korty padel indoor, Rumunia, transport

BRAKI DANYCH: liczba kortów, stan hali/podłoża, zakres dostawy, termin, decyzja czy obsługa bezpośrednio przez GAMAK czy przez partnera CEE

RYZYKA: nie podawać ceny ani nie obiecywać transportu bez kalkulacji

DRAFT: przygotowany w `examples/sample_cso_output.md`

PYTANIE DO WŁAŚCICIELA: czy wysłać ten draft przez MAILE / DRAFT protocol?

DECYZJA WŁAŚCICIELA: `OWNER_ACCEPTED_DRAFT`, wysyłka nadal niezatwierdzona

NOTATKA DO NAUKI: dobry wzorzec dla zagranicznego leada Padel Raze, gdy klient pyta o quote i transport

### CLOUDCSO-DEC-002

ID: `CLOUDCSO-DEC-002`

ŹRÓDŁO: MAILE, Historical Miner v0

KLASYFIKACJA: `PRZETARG / PADEL`

DECYZJA CSO: `SPRAWDŹ SWZ`

PRODUKT / TEMAT: boisko do padla, Branice

FAKT OD WŁAŚCICIELA: termin składania ofert był `02.04.2026`.

BRAKI DANYCH: SWZ, zakres, wymagane referencje, koszt budowlanki, opłacalność, czy temat ma jeszcze sens po terminie ofert

RYZYKA: termin składania ofert jest w przeszłości względem 11.05.2026, więc nie przygotowywać standardowego maila sprzedażowego bez sprawdzenia statusu postępowania i decyzji właściciela

DRAFT: brak, najpierw analiza formalna

PYTANIE DO WŁAŚCICIELA: czy oznaczyć temat jako zamknięty po terminie, czy sprawdzić wynik postępowania i potencjalny follow up przez Padel Raze / PM?

DECYZJA WŁAŚCICIELA: `OWNER_REJECTED`

NOTATKA DO NAUKI: przetargi padel nie są zwykłym leadem, wymagają ścieżki PM/PZP; jeśli termin ofert minął, Cloud CSO nie proponuje draftu sprzedażowego, tylko sprawdzenie statusu albo zamknięcie tematu. Decyzja 2026-05-11: bez draftu sprzedażowego, bo termin ofert `02.04.2026` jest po terminie względem `11.05.2026`.

### CLOUDCSO-DEC-003

ID: `CLOUDCSO-DEC-003`

ŹRÓDŁO: MAILE, Historical Miner v0

KLASYFIKACJA: `LEAD / LODOWISKO`

DECYZJA CSO: `DOPYTAJ`

PRODUKT / TEMAT: lodowisko 20 x 30 m

BRAKI DANYCH: lokalizacja, typ lodowiska, zakres technologii, termin, dokumentacja, program finansowania, czy chodzi o ofertę budżetową czy formalną

RYZYKA: nie podawać ceny ani technologii bez pełnej treści i załączników

DRAFT: do przygotowania po sprawdzeniu pełnego maila

PYTANIE DO WŁAŚCICIELA: czy Cloud CSO ma pobrać pełną treść i przygotować draft dopytujący?

DECYZJA WŁAŚCICIELA: `WAITING_OWNER_DECISION`

NOTATKA DO NAUKI: lead lodowiskowy powinien iść przez krótką kwalifikację zakresu

### CLOUDCSO-DEC-004

ID: `CLOUDCSO-DEC-004`

ŹRÓDŁO: MAILE, Historical Miner v0

KLASYFIKACJA: `LEAD / LODOWISKO / PRZETARG`

DECYZJA CSO: `SPRAWDŹ ZAKRES`

PRODUKT / TEMAT: wyposażenie lodowiska, Gorzyce

BRAKI DANYCH: zakres wyposażenia, termin, wymagane produkty, załączniki, etap postępowania

RYZYKA: projekt przetargowy, wymaga pełnej treści i dokumentów

DRAFT: brak, najpierw pełny kontekst

PYTANIE DO WŁAŚCICIELA: czy przygotować checklistę braków do odpowiedzi techniczno-handlowej?

DECYZJA WŁAŚCICIELA: `WAITING_OWNER_DECISION`

NOTATKA DO NAUKI: kompleksowe zapytania lodowiskowe nie powinny być automatyzowane na podstawie samego snippetu

### CLOUDCSO-DEC-005

ID: `CLOUDCSO-DEC-005`

ŹRÓDŁO: MAILE, Historical Miner v0

KLASYFIKACJA: `NIEDOMKNIĘTA ROZMOWA / NAWIERZCHNIA`

DECYZJA CSO: `SPRAWDŹ STATUS`

PRODUKT / TEMAT: Rajcza, boisko / nawierzchnia

BRAKI DANYCH: czy spotkanie się odbyło, jaki jest zakres po oględzinach, czy jest metraż, czy ma powstać oferta

RYZYKA: nie wysyłać follow upu bez sprawdzenia aktualnego statusu, bo temat może być już po spotkaniu

DRAFT: brak, najpierw status

PYTANIE DO WŁAŚCICIELA: czy sprawdzić historię Rajczy i przygotować zadanie ofertowe?

DECYZJA WŁAŚCICIELA: `WAITING_OWNER_DECISION`

NOTATKA DO NAUKI: rozmowy umówione na spotkanie są leadami, ale wymagają statusu przed draftem

### v0.2

Cloud CSO przekazuje analizę do `@mail` jako ręczny draft lub proposed action, ale tylko po osobnym OK.

### v1

Powiadomienia mobile bez treści klienta, np. Telegram albo mail do właściciela, po osobnym review COSTSEC.
