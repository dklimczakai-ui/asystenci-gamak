# SYSTEM_SIGNAL_POLICY

Polityka dla wszystkich systemow AUTOFIRMA, ktore wysylaja sygnaly do Notification Hub.

## Regula glowna

Kazdy nowy system musi miec wlasna odpowiedz na pytanie: **co ma powiedziec wlascicielowi i kiedy jest to wazniejsze niz szum**.

Zanim system zostanie podpiety do Notification Hub, musi opisac:

1. jakie sygnaly wysyla,
2. ktore sygnaly sa `URGENT`,
3. ktore sygnaly sa `ACTION`,
4. ktore sygnaly sa `INFO`,
5. co jest `NOISE`,
6. czy wymaga EventBridge, webhooka, cron/schedulera albo recznego eksportu,
7. jakie dane sa wrazliwe,
8. jaki jest koszt i limit,
9. jak unikamy duplikatow,
10. kiedy wlasciciel musi powiedziec `TAK`.

Bez tych odpowiedzi system nie jest gotowy do integracji z hubem.

## Obowiazkowe pytania przed dodaniem systemu

| Pytanie | Wymagane minimum |
|---|---|
| Jaki jest `source_system`? | Stala nazwa, np. `MAIL`, `CLOUDCSO`, `COSTSEC`, `CRM`. |
| Jakie sa `source_type`? | Lista typow sygnalow, bez ogolnikow. |
| Co jest `URGENT`? | Awaria, ryzyko kosztowe, termin, utrata leada, bezpieczenstwo. |
| Co jest `ACTION`? | Decyzja albo praca wlasciciela/roli dzis albo w tym tygodniu. |
| Co jest `INFO`? | Kontekst do swiadomosci, bez natychmiastowej akcji. |
| Co jest `NOISE`? | Powtarzalny szum, false positive, newsletter, niski confidence. |
| Jaki kanal techniczny? | EventBridge, webhook, cron/scheduler, API pull, reczny eksport. |
| Jakie dane sa wrazliwe? | PII, tresc maili, tokeny, kwoty, leady, dane klientow, logi. |
| Czy sa sekrety? | Nazwa sekretu w Secrets Manager, bez wartosci. |
| Jaki koszt i limit? | Szacunek miesieczny + warunek stop/review. |
| Jak deduplikujemy? | Stabilny `dedup_key`. |
| Kiedy potrzebne `TAK`? | Sekret, IAM, scheduler, archive, public endpoint, auto-akcja. |

## Minimalny checklist przed integracja

- [ ] `source_system` i `source_type` sa zapisane w `SIGNAL_CONTRACT.md`.
- [ ] Zrodlo jest dopisane w `SOURCES.md`.
- [ ] Zasoby, sekrety i IAM sa dopisane w `api-inventory.md`.
- [ ] Koszt, limit i rollback sa opisane.
- [ ] Dane wrazliwe nie trafiaja do `title`, `summary`, `raw_payload_ref` ani logow.
- [ ] `dedup_key` jest stabilny.
- [ ] Testowy event ma `test=true`.
- [ ] Produkcyjny scheduler, webhook, sekret, IAM albo alarm ma osobne `TAK`.
- [ ] COSTSEC wie o nowym systemie, jesli powstaja zasoby cloud.

## Klasyfikacja wspolna

| Kategoria | Znaczenie | Przyklady |
|---|---|---|
| `URGENT` | Reakcja teraz albo dzisiaj, bo grozi szkoda. | awaria Lambdy, koszt spike, termin po dacie, VIP/high amount guard, sekret problem |
| `ACTION` | Decyzja albo praca do wykonania. | lead do decyzji, draft do review, brak konfiguracji, follow-up, review missed |
| `INFO` | Warto wiedziec, bez akcji teraz. | trend, raport, nowy insight, status OK, content idea |
| `NOISE` | Szum do filtrowania. | newsletter, false positive, powtarzalny digest, niski confidence |

## Deduplikacja

Kazdy system musi miec `dedup_key`.

Wzor:

```text
<SOURCE_SYSTEM>#<source_type>#<stable_scope>#<date-or-object-id>
```

Przyklady:

- `MAIL#system_notification#<mailbox_hash>#<message_id_prefix>#<source_kind>`
- `CLOUDCSO#waiting_owner_decision#<decision_id>`
- `COSTSEC#costsec_registry_drift#NOTIFICATION#2026-05-18`
- `CLOUDWATCH#alarm_state_change#notification-ingest-signal-errors#ALARM`
- `NOTIFICATION#review_missed#2026-05-18`

Duplikat nie powinien tworzyc nowego sygnalu, chyba ze zmienia sie status, kategoria albo realna sytuacja.

## Co zawsze wymaga OK wlasciciela

Bez osobnego `TAK` nie wolno:

- tworzyc nowego sekretu,
- odczytywac lub pokazywac wartosci sekretu,
- zmieniac IAM,
- wlaczac schedulera/cron w produkcji,
- wlaczac webhooka publicznego,
- dodawac publicznego API,
- wlaczac EventBridge Archive,
- wlaczac eksportu S3,
- zmieniac retencji albo kasowac historie,
- wysylac maili/SMS/DM do klientow,
- archiwizowac albo usuwac maili,
- automatycznie zmieniac statusow biznesowych,
- robic auto-remediation zasobow AWS,
- kopiowac prywatnego payloadu do huba.

## Dane wrazliwe

Do huba nie trafiaja:

- wartosci sekretow,
- tokeny,
- pelne maile,
- tematy maili, jesli zawieraja PII,
- zalaczniki,
- linki z tokenami,
- pelne logi,
- pelne dane klientow,
- prywatne drafty,
- pelne odpowiedzi modeli AI,
- surowe outputy AWS CLI.

Zamiast tego system zapisuje:

- bezpieczne streszczenie,
- hash,
- `raw_payload_ref`,
- nazwe zasobu bez sekretu,
- wskazanie systemu zrodlowego.

## Systemy AUTOFIRMA

| System | Typowe sygnaly | Kanal | Dane wrazliwe | OK wlasciciela |
|---|---|---|---|---|
| `MAIL` | system notification, unknown, transactional, VIP/high amount, noise digest | Gmail API/PubSub -> MAIL -> EventBridge | maile, kontakty, zalaczniki, linki | etykiety, archive, nowe sekrety, auto-send |
| `CLOUDCSO` | waiting decision, POPRAW loop, rejected pattern, not-sales routed | DynamoDB / Lambda -> EventBridge | leady, drafty, decyzje sprzedazowe | CRM write, wysylka, LinkedIn, nowe automaty |
| `COSTSEC` | cost anomaly, registry drift, missing tags, R6 debt, secret issue | read-only AWS check / EventBridge | nazwy zasobow, ryzyka, czasem PII w audycie | IAM, alarmy, budzety, auto-remediation |
| `CRM` | new lead, overdue follow-up, deal risk, stale pipeline | API/webhook/export | kontakty, NIP, kwoty, historia relacji | nowe API, CRM write, masowe akcje |
| `ANALYTICS` | traffic drop, conversion spike, indexing issue, form anomaly | GSC/GA4/Plausible API | URL-e, metryki, czasem dane formularzy | nowe OAuth/API, scheduler, koszt API |
| `CLOUDWATCH` | Lambda errors, DDB throttles, failed invocations, DLQ depth | CloudWatch Alarm -> EventBridge -> adapter | nazwy zasobow, log refs | nowe alarmy, nowe targety |
| `DEEP_RESEARCH` | sales insight, risk, competitor signal, content idea, parser fallback | Lambda -> model API -> EventBridge | wyniki researchu, zrodla, prompt context | temat, czestotliwosc, koszt, sekret, scheduler |
| `EVENT_HISTORY` | review missed, stale urgent/action, retention risk | Scheduler/Lambda -> EventBridge | metadane historii | zmiana retencji, archive, S3 export |
| Kolejne systemy | zalezne od systemu | API/webhook/EventBridge/cron/export | zalezne od danych | karta zrodel + koszt + rollback |

## Przyklady

### MAIL

`URGENT`:

- VIP albo `HIGH_AMOUNT`, ktory nie moze zostac zarchiwizowany,
- mail-system alertuje o koszcie, awarii albo terminie dzisiaj.

`ACTION`:

- mail-system wymaga decyzji,
- `UNKNOWN` wymaga dopracowania reguly,
- formularz/portal wymaga odpowiedzi.

`INFO`:

- potwierdzenie bez decyzji,
- digest transakcyjny bez ryzyka.

`NOISE`:

- newsletter,
- powtarzalny masowy mailing,
- reklama bez decyzji.

Wymaga `TAK`: Gmail labels, archive, auto-send, nowe sekrety, zmiana progow.

### Cloud CSO

`URGENT`:

- lead wysokiej wartosci blisko terminu,
- STOP gate blokuje wazny draft.

`ACTION`:

- decyzja `TAK`, `POPRAW`, `NIE`,
- powtarzalny POPRAW loop,
- rejected pattern wymagajacy poprawy reguly.

`INFO`:

- learning pattern bez pilnej decyzji,
- statystyka accepted/rejected.

`NOISE`:

- support mylony ze sprzedaza,
- false positive bez wartosci sprzedazowej.

Wymaga `TAK`: wysylka, CRM write, LinkedIn, nowe automaty i nowe schedulery.

### COSTSEC

`URGENT`:

- sekret/log/PII risk,
- koszt przekracza prog,
- blad krytycznej Lambdy.

`ACTION`:

- drift rejestru,
- brak tagow,
- R6 debt,
- brak przegladu huba.

`INFO`:

- weekly secure/cost check bez krytycznych problemow,
- zmiana inventory bez ryzyka.

`NOISE`:

- duplikat audytu,
- historyczny TODO zamkniety w praktyce.

Wymaga `TAK`: IAM, budzety, alarmy, tagi, auto-remediation, nowe schedulery.

## Jak dopisac nowe zrodlo do SOURCES.md

Dodaj wiersz w tabeli `SOURCES.md`:

```text
| SYSTEM | jakie sygnaly | kanal | typ | dane wrazliwe | sekrety | pierwszy test |
```

Wiersz musi podac:

- `source_system`,
- typy sygnalow,
- kanal techniczny,
- klasy `URGENT/ACTION/INFO/NOISE`,
- dane wrazliwe,
- nazwy sekretow bez wartosci,
- pierwszy test z `test=true`.

## Jak dopisac nowy typ sygnalu do SIGNAL_CONTRACT.md

Dodaj sekcje:

```text
## Rozszerzenie dla <SYSTEM>

- source_system:
- source_type:
- raw_payload_ref:
- dedup_key:
- pola dodatkowe bez PII:
```

Kazdy `source_type` musi miec kategorie domyslna i zasade deduplikacji.

## Jak dopisac nowe zasoby do api-inventory.md

Dopisz:

- nazwe zasobu AWS/API,
- ARN, jesli istnieje,
- region,
- status,
- wlasciciela,
- tagi,
- koszt/limit,
- sekret jako nazwe i ARN bez wartosci,
- wymagane IAM,
- rollback.

Jesli system ma zasoby cloud, COSTSEC musi dostac karte albo aktualizacje karty.
