# COSTSEC_INTEGRATION

## Status 2026-05-18

Notification Hub jest juz widoczny w COSTSEC jako karta #4 `NOTIFICATION` w:

```text
projekty/autofirma/costsec/docs/SYSTEMY.md
```

Wpis istnieje, ale wymaga aktualizacji po kolejnych zmianach Notification Hub:

- Deep Research `deep-research-runner`,
- EventBridge Scheduler `deep-research-daily-sales`,
- sekret Gemini w AWS Secrets Manager,
- CloudWatch adapter `cloudwatch-notification-adapter`,
- reguly CloudWatch -> Notification Hub,
- MAIL jako planowane zrodlo zwyklych notyfikacji systemowych.

Po `TAK` Daniela zaktualizowano karte COSTSEC i dodano minimalne alarmy CloudWatch. Nie zmieniono IAM, sekretow, budzetow ani schedulerow.

## Aktualne zasoby AWS Notification Hub

Region: `eu-central-1`.
Konto AWS: `098456445101`.

| Zasob | Nazwa | Status | Tagi / uwagi |
|---|---|---|---|
| EventBridge bus | `autofirma-notification-hub-prod` | LIVE | centralny bus huba |
| EventBridge rule | `notification-signal-received` | ENABLED | lapie `detail-type=notification.signal.received` |
| Lambda | `notification-ingest-signal` | Active | `Project=AUTOFIRMA`, `System=NOTIFICATION`, `Env=prod`, `Owner=Daniel` |
| DynamoDB | `notification-signals` | ACTIVE | `PAY_PER_REQUEST`, `DataClass=notification-metadata-no-pii` |
| CloudWatch Logs | `/aws/lambda/notification-ingest-signal` | LIVE | retencja 14 dni |
| CloudWatch alarm | `notification-ingest-signal-errors` | OK | alarm bledow Lambdy ingest |
| CloudWatch alarm | `notification-ingest-signal-high-invocations` | OK | alarm nietypowej liczby wywolan ingest |
| CloudWatch alarm | `deep-research-runner-errors` | OK | alarm bledow runnera Gemini |
| CloudWatch alarm | `notification-dynamodb-throttles` | OK | alarm throttlingu tabeli DynamoDB |
| CloudWatch alarm | `notification-eventbridge-failed-invocations` | OK | alarm failed invocations EventBridge |
| Lambda | `deep-research-runner` | Active | runner Gemini, bez publicznego endpointu |
| EventBridge Scheduler | `deep-research-daily-sales` | ENABLED | codziennie 07:15 Europe/Warsaw |
| Lambda | `notification-review-missed-checker` | Active | checker braku przegladu huba |
| EventBridge Scheduler | `notification-review-missed-daily` | ENABLED | co godzine, Europe/Warsaw |
| Secrets Manager | `autofirma-deep-research-gemini-api-key` | LIVE | metadane tylko, bez wartosci sekretu |
| Lambda | `cloudwatch-notification-adapter` | Active | adapter CloudWatch -> Hub |
| EventBridge rule default bus | `notification-cloudwatch-alarm-state-change` | ENABLED | tylko alarm `notification-ingest-signal-errors` |

## Koszt miesieczny - szacunek

Przy obecnym wolumenie koszt samego Notification Hub jest niski:

| Element | Szacunek | Uwagi |
|---|---:|---|
| EventBridge bus i reguly | centy / mies. | niski wolumen eventow |
| Lambda ingest / adaptery | centy / mies. | 256 MB, krotkie wywolania |
| DynamoDB `PAY_PER_REQUEST` | centy / mies. | 33 sygnaly w tescie read-only |
| CloudWatch Logs | blisko 0 USD | retencja 14 dni, malo danych |
| CloudWatch alarms | ok. 0.50 USD / mies. | 5 standardowych alarmow metryk |
| EventBridge Scheduler | blisko 0 USD | 1 harmonogram dzienny |
| Secrets Manager Gemini | ok. 0.40 USD / mies. | jeden sekret |
| COSTSEC read-only cost checks | wg COSTSEC ok. 0.06-0.26 USD / mies. | zalezy od liczby zapytan Cost Explorer |

Szacunek nie obejmuje kosztu zewnetrznego API Gemini, bo zalezy od liczby i dlugosci researchy.

## Tagi wymagane

Minimalny standard:

- `Project=AUTOFIRMA`,
- `System=NOTIFICATION`,
- `Env=prod`,
- `Owner=Daniel`.

Dodatkowe rekomendowane:

- `DataClass=notification-metadata-no-pii` dla tabeli i storage metadanych,
- `Source=CLOUDWATCH` dla adapterow zrodlowych,
- `CostCenter=AUTOFIRMA` po decyzji wlasciciela.

Dodanie albo zmiana tagow na AWS wymaga osobnego `TAK`.

## Minimalna integracja COSTSEC -> Notification Hub

Pierwszy etap bez automatycznego schedulera COSTSEC:

1. COSTSEC aktualizuje karte `NOTIFICATION` w `SYSTEMY.md`.
2. COSTSEC zapisuje liste zasobow, tagow, kosztow i ryzyk.
3. COSTSEC publikuje reczne sygnaly jako `notification.signal.received`.
4. `notification-ingest-signal` normalizuje event.
5. DynamoDB `notification-signals` zapisuje sygnal.
6. `sprawdz notyfikacje` pokazuje wynik w kategoriach `URGENT`, `ACTION`, `INFO`, `NOISE`.

Automatyczny monitoring COSTSEC, scheduler COSTSEC, per-system budget i zmiany IAM zostaja osobnym etapem po kolejnym `TAK`.

## Sygnaly COSTSEC

| Source type | Kategoria | Wlasciciel | Kiedy wyslac |
|---|---|---|---|
| `costsec_registry_drift` | ACTION | CTO | AWS ma zasob, ktorego nie ma w karcie COSTSEC |
| `costsec_cost_anomaly` | ACTION / URGENT | CEO / CTO | koszt uslugi rosnie nietypowo |
| `costsec_missing_tags` | ACTION | CTO | zasob nie ma wymaganych tagow |
| `costsec_lambda_error_alarm` | URGENT | CTO | Lambda huba ma bledy |
| `costsec_high_invocation_rate` | ACTION | CTO | liczba wywolan roslaby nietypowo |
| `costsec_secret_access_issue` | URGENT | CTO | problem z odczytem sekretu przez runner |
| `costsec_no_signal_stale` | ACTION | CTO / CEO | hub nie dostaje sygnalow przez ustalony czas |
| `notification.review.missed` | ACTION / URGENT | CTO / CEO | hub zbiera sygnaly, ale nikt ich nie przeglada |
| `costsec_retention_risk` | ACTION | CTO | retencja logow albo historii jest niezgodna |
| `costsec_r6_debt` | ACTION | CTO | tymczasowe rozwiazanie bez daty konca |

## EventBridge payload

Kazdy sygnal COSTSEC ma wejsc jako:

```json
{
  "Source": "autofirma.costsec",
  "DetailType": "notification.signal.received",
  "EventBusName": "autofirma-notification-hub-prod",
  "Detail": {
    "source_system": "COSTSEC",
    "source_type": "costsec_registry_drift",
    "title": "COSTSEC wykryl drift rejestru Notification Hub",
    "summary": "Karta COSTSEC istnieje, ale nie obejmuje Deep Research, CloudWatch adaptera i sekretu Gemini.",
    "raw_payload_ref": "costsec://SYSTEMY.md#KARTA-4-NOTIFICATION",
    "priority": 70,
    "category": "ACTION",
    "suggested_action": "Zaktualizuj karte COSTSEC po osobnym TAK wlasciciela.",
    "owner": "CTO",
    "status": "NEW",
    "created_at": "2026-05-18T00:00:00Z",
    "dedup_key": "COSTSEC#costsec_registry_drift#NOTIFICATION#2026-05-18",
    "test": true
  }
}
```

Do eventu nie trafiaja wartosci sekretow, pelne logi, prywatne payloady ani surowe outputy AWS zawierajace dane wrazliwe.

## Alarmy

Utworzone po `TAK` Daniela:

| Alarm | Cel | Koszt | Status |
|---|---|---:|---|
| `notification-ingest-signal-errors` | bledy Lambdy ingest | ok. 0.10 USD / mies. | istnieje, OK |
| `notification-ingest-signal-high-invocations` | nietypowa liczba wywolan | ok. 0.10 USD / mies. | LIVE, OK |
| `notification-dynamodb-throttles` | throttling DDB | ok. 0.10 USD / mies. | LIVE, OK |
| `notification-eventbridge-failed-invocations` | problemy EventBridge target | ok. 0.10 USD / mies. | LIVE, OK |
| `deep-research-runner-errors` | blad runnera Gemini | ok. 0.10 USD / mies. | LIVE, OK |

Nie utworzono jeszcze:

| Alarm | Cel | Koszt | Status |
|---|---|---:|---|
| `deep-research-secret-access-errors` | blad odczytu sekretu Gemini | moze wymagac metric filter | plan, wymaga osobnego review |
| `notification-no-signal-24h` | brak sygnalow przez 24h | wymaga custom metric albo audytu COSTSEC | plan |
| `notification-review-missed` | brak przegladu huba przez ustalony czas | Lambda + Scheduler | LIVE, bez osobnego alarmu |

## Historia i rotacja

COSTSEC traktuje DynamoDB `notification-signals` jako glowna historie wlascicielska Notification Hub.

Read-only check 2026-05-18:

- `notification-signals`: `34` sygnaly,
- TTL: `ENABLED` na `expires_at`,
- PITR: `ENABLED`, 35 dni,
- EventBridge Archive: brak,
- S3 export historii: brak,
- CloudWatch Logs: 14 dni dla Lambd Notification Hub / Deep Research.

Polityka startowa:

- `URGENT` i `ACTION`: 180 dni,
- `INFO`: 90 dni,
- `NOISE`: 30 dni,
- `test=true`: 14 dni.

Wlaczono `notification-review-missed` po osobnym `TAK`: Lambda `notification-review-missed-checker` + Scheduler `notification-review-missed-daily`. Nie wlaczono EventBridge Archive ani S3 exportu.

## Uprawnienia IAM potrzebne w przyszlosci

Tylko jesli wlaczymy automatyczne publikowanie z COSTSEC:

- `events:PutEvents` tylko do `arn:aws:events:eu-central-1:098456445101:event-bus/autofirma-notification-hub-prod`,
- read-only do Cost Explorer / CloudWatch / Lambda / EventBridge / DynamoDB / Secrets Manager metadata,
- brak `secretsmanager:GetSecretValue`, jesli COSTSEC ma sprawdzac tylko metadane sekretow,
- brak uprawnien delete/update dla zasobow Notification Hub.

Zmiana IAM wymaga osobnego `TAK`.

## Ryzyka monitorowane

- skok kosztow przez petle eventow albo zbyt czeste research runner calls,
- brak tagow i utrata widocznosci kosztow,
- bledy Lambdy ingest, przez ktore sygnaly nie trafiaja do DynamoDB,
- brak sygnalow przez dlugi czas, czyli hub milczy mimo aktywnych systemow,
- sekret Gemini istnieje, ale runner nie potrafi go odczytac,
- drift miedzy AWS a dokumentacja COSTSEC,
- R6 debt: tymczasowe integracje bez daty konca.

## Rollback

Rollback integracji COSTSEC jest bezpieczny:

1. Nie usuwac tabeli ani historii sygnalow.
2. Wylaczyc publisher COSTSEC -> EventBridge, jesli zostanie wdrozony.
3. Wylaczyc przyszly scheduler COSTSEC, jesli zostanie wdrozony.
4. Usunac target/rule tylko po osobnym `TAK`.
5. Zostawic dokumentacje i wpis CHANGELOG jako slad audytowy.

## Test koncowy po zgodzie

Wykonano 2026-05-18 po `TAK`:

1. Zaktualizowano karte `NOTIFICATION` w `costsec/docs/SYSTEMY.md`.
2. Utworzono 4 nowe alarmy CloudWatch i potwierdzono 5 alarmow w stanie `OK`.
3. Rozszerzono rule `notification-cloudwatch-alarm-state-change` o nowe alarmy.
4. Wyslano jeden testowy event `COSTSEC/costsec_registry_drift` do EventBridge.
5. `PutEvents`: `FailedEntryCount=0`.
6. DynamoDB `notification-signals`: wzrost z `33` do `34`.
7. Sygnał ma `test=true`, `category=ACTION`, `owner=CTO`.
