# EVENT_HISTORY

## Cel historii

Historia sygnalow ma pokazac, co systemy probowaly powiedziec wlascicielowi, co zostalo przejrzane i co nadal czeka. To jest historia wlascicielska, nie techniczny dump logow.

## Gdzie jest historia

Glowne miejsce historii:

- AWS DynamoDB,
- tabela `notification-signals`,
- region `eu-central-1`,
- konto `098456445101`,
- billing `PAY_PER_REQUEST`,
- PITR wlaczony na 35 dni,
- TTL wlaczony na atrybucie `expires_at`.

Aktualny read-only check 2026-05-18:

- `notification-signals`: `34` sygnaly przed aktywacja review missed,
- TTL: `ENABLED`, atrybut `expires_at`,
- PITR: `ENABLED`, `RecoveryPeriodInDays=35`,
- EventBridge Archive dla `autofirma-notification-hub-prod`: brak,
- CloudWatch Logs `/aws/lambda/notification-ingest-signal`: retencja 14 dni,
- CloudWatch Logs `/aws/lambda/deep-research-runner`: retencja 14 dni,
- CloudWatch Logs `/aws/lambda/notification-review-missed-checker`: retencja 14 dni.

## Rola AWS komponentow

| Warstwa | Rola | Czy to historia wlascicielska? |
|---|---|---|
| DynamoDB `notification-signals` | glowna historia notyfikacji, statusow i decyzji | TAK |
| EventBridge `autofirma-notification-hub-prod` | transport eventow miedzy systemami | NIE |
| CloudWatch Logs | diagnostyka Lambd i bledow technicznych | NIE |
| EventBridge Archive | opcjonalne odtworzenie eventow technicznych | NIE, tylko po osobnym TAK |
| S3 export | opcjonalne archiwum dlugoterminowe / audyt | NIE, tylko po osobnym TAK |

## Tabela historii

Tabela: `notification-signals`.

Klucze:

- `pk`: zwykle `SIGNAL`,
- `sk`: `created_at#dedup_key`.

Pola cyklu zycia:

- `created_at` - kiedy sygnal powstal w systemie zrodlowym albo w publisherze,
- `ingested_at` / `processed_at` - kiedy `notification-ingest-signal` zapisal sygnal do DynamoDB,
- `reviewed_at` - kiedy czlowiek faktycznie uruchomil przeglad i oznaczyl sygnal jako przejrzany,
- `status` - `NEW`, `REVIEWED`, `DONE`, `DISMISSED`, `SNOOZED`,
- `category` - `URGENT`, `ACTION`, `INFO`, `NOISE`,
- `expires_at` - epoch seconds dla TTL,
- `test` - `true` dla testow i syntetycznych prob.

Pola informacyjne:

- `source_system`,
- `source_type`,
- `title`,
- `summary`,
- `raw_payload_ref`,
- `priority`,
- `suggested_action`,
- `owner`,
- `dedup_key`.

## Polityka retencji startowej

Retencja jest liczona przez `expires_at`. DynamoDB TTL usuwa rekordy asynchronicznie, wiec usuniecie moze nastapic z opoznieniem po terminie.

| Typ | Retencja | Powod |
|---|---:|---|
| `URGENT` | 180 dni | Awarie, ryzyka, terminy i sytuacje decyzyjne musza miec slad. |
| `ACTION` | 180 dni | Decyzje i follow-upy sa najwazniejsze dla wlasciciela. |
| `INFO` | 90 dni | Kontekst operacyjny jest przydatny krocej. |
| `NOISE` | 30 dni | Szum sluzy tylko do strojenia filtrow. |
| `test=true` | 14 dni | Testy nie moga zapychac historii. |

Jesli sygnal jest jednoczesnie `test=true`, wygrywa krotsza retencja testowa.

## Czego nie trzymamy

Historia nie trzyma:

- sekretow,
- tokenow,
- hasel,
- pelnych maili,
- pelnych danych klientow,
- zalacznikow,
- linkow z tokenami,
- surowych payloadow CloudWatch,
- pelnych odpowiedzi Gemini/Grok,
- pelnych outputow AWS CLI.

Zamiast tego zapisujemy `raw_payload_ref`, hash albo bezpieczna referencje do systemu zrodlowego.

## TTL

TTL jest juz wlaczony na `notification-signals` po wczesniejszym deployu MVP.

Obecnie nie zmieniono TTL ani retencji. Kazde skrocenie historii, wylaczenie TTL albo zmiana reguly `expires_at` wymaga osobnego `TAK`, bo moze usunac dane decyzyjne.

## EventBridge Archive

Stan: brak archiwum EventBridge dla `autofirma-notification-hub-prod`.

Rekomendacja startowa: nie wlaczac teraz. DynamoDB wystarcza jako historia wlascicielska. EventBridge Archive ma sens dopiero wtedy, gdy:

- chcemy replay eventow po awarii,
- chcemy testowac nowa Lambde na starych eventach,
- liczba integracji wzrosnie i potrzebujemy technicznej historii transportu.

Wlaczenie EventBridge Archive wymaga osobnego `TAK`, nazwy archiwum, retencji i kosztu.

## Eksport do S3

Stan: brak stalego eksportu historii Notification Hub do S3.

Rekomendacja startowa: nie wlaczac teraz. S3 export ma sens dopiero przy:

- audycie dlugoterminowym,
- potrzebie raportow kwartalnych/rocznych,
- wiekszym wolumenie sygnalow,
- potrzebie taniego cold storage.

Eksport do S3 wymaga osobnego `TAK`, nazwy bucketu, retencji, lifecycle i zasad PII.

## Regula braku przegladu

Problem: hub moze zbierac sygnaly, ale nikt ich nie przeglada.

Proponowany sygnal:

- `source_system`: `NOTIFICATION`,
- `source_type`: `review_missed`,
- `detail-type`: `notification.signal.received`,
- `title`: `Notification Hub nie byl przegladany`,
- `category`: `ACTION` albo `URGENT` przy bardzo dlugiej przerwie,
- `dedup_key`: `NOTIFICATION#review_missed#<YYYY-MM-DD>`,
- `raw_payload_ref`: `ddb://notification-signals/status/NEW`.

Zasada:

- jesli `sprawdz notyfikacje` nie zostanie uruchomione przez ustalony czas, powstaje sygnal `notification.review.missed`,
- sygnal trafia przez EventBridge do DynamoDB,
- COSTSEC albo Notification Hub moze pokazac, ze hub zbiera dane, ale nikt ich nie przeglada,
- checker uruchamia sie co godzine, ale `dedup_key` ogranicza zapis do maksymalnie 1 sygnalu dziennie.

Wdrozone po `TAK` wlasciciela:

- 24h bez przegladu: `ACTION`,
- 72h bez przegladu i istnieja `URGENT`/`ACTION`: `URGENT`,
- maksymalnie 1 sygnal dziennie, z deduplikacja.

Zasoby:

- Lambda `notification-review-missed-checker`,
- IAM role `notification-review-missed-checker-role`,
- EventBridge Scheduler `notification-review-missed-daily`,
- IAM role `notification-review-missed-scheduler-role`,
- log group `/aws/lambda/notification-review-missed-checker`.

Test 2026-05-18:

- Lambda invoke `StatusCode=200`,
- wynik: `published=false`, bo okno 24h nie zostalo jeszcze przekroczone,
- scheduler: `ENABLED`, `cron(5 * * * ? *)`, timezone `Europe/Warsaw`,
- EventBridge Archive: nadal brak,
- S3 export: nadal brak.

## Koszt historii

Przy obecnym wolumenie koszt historii jest niski:

- DynamoDB `PAY_PER_REQUEST`: centy miesiecznie przy dziesiatkach/setkach sygnalow,
- PITR 35 dni: niski koszt przy malej tabeli,
- TTL: bez dodatkowej oplaty,
- CloudWatch Logs 14 dni: blisko 0 USD przy obecnym wolumenie,
- review missed checker: koszt Lambda + Scheduler bliski 0 USD przy 1 checku/h,
- EventBridge Archive: 0 USD, bo nie istnieje,
- S3 export: 0 USD, bo nie istnieje.

Koszt moze wzrosnac, gdy:

- wlaczymy EventBridge Archive,
- wlaczymy S3 export,
- zaczniemy trzymac duzy wolumen sygnalow,
- zaczniemy logowac zbyt duzo danych technicznych.

## Decyzje wymagajace TAK

Wymagaja osobnego `TAK`:

- zmiana retencji kategorii,
- skrocenie historii,
- wylaczenie TTL,
- wlaczenie EventBridge Archive,
- wlaczenie eksportu do S3,
- zmiana czestotliwosci schedulera `review_missed`,
- nowy alarm braku przegladu,
- automatyczne oznaczanie `reviewed_at`,
- kasowanie tabeli albo reczne czyszczenie rekordow.
