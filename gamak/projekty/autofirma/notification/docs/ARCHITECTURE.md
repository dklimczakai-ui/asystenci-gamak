# ARCHITECTURE

## MVP

```text
System zrodlowy, np. MAIL / CLOUDCSO / test AWS CLI
        |
        | PutEvents: detail-type notification.signal.received
        v
EventBridge bus: autofirma-notification-hub-prod
        |
        | rule: notification-signal-received
        v
Lambda: notification-ingest-signal
        |
        | normalizacja + walidacja + deduplikacja
        v
DynamoDB: notification-signals
        |
        | read-only query
        v
@cto sprawdz notyfikacje
```

## Zasada architektury

Hub nie sciaga sam danych z systemow zrodlowych w MVP. Zrodla wysylaja event albo CTO wysyla testowy event. To ogranicza koszt, IAM i ryzyko sekretow.

## Brak panelu

Pierwszy interfejs to komenda operacyjna `@cto sprawdz notyfikacje`, czyli read-only odczyt z DynamoDB. Panel/PWA/API publiczne sa poza MVP.

## Stan wdrozony 2026-05-18

Architektura MVP jest aktywna w AWS `eu-central-1`:

- `autofirma-notification-hub-prod` przyjmuje eventy.
- `notification-signal-received` lapie `detail-type=notification.signal.received`.
- `notification-ingest-signal` zapisuje metadane do `notification-signals`.
- Odczyt jest read-only przez DynamoDB, bez publicznego endpointu.
- `mail-processor` publikuje realne metadane MAIL.
- `cloudcso-sales-radar` publikuje realne metadane decyzji CLOUDCSO.
- `notification-ingest-signal-errors` alarmuje technicznie, gdy ingest zacznie blad.

## Granice danych

- Hub trzyma metadane i referencje.
- Pelne maile zostaja w MAILE.
- Drafty Cloud CSO zostaja w prywatnym S3 albo DDB zrodlowym.
- Surowe logi CloudWatch zostaja w CloudWatch.
- Raporty COSTSEC zostaja w `costsec/audits/`.

## Historia eventow

Glowna historia wlascicielska Notification Hub jest w DynamoDB:

```text
DynamoDB: notification-signals
  pk = SIGNAL
  sk = created_at#dedup_key
  expires_at = TTL
```

EventBridge nie jest pamiecia wlascicielska. Przenosi event `notification.signal.received` do Lambdy ingestujacej. CloudWatch Logs sluza tylko do diagnostyki Lambd.

Retencja startowa:

- `URGENT`: 180 dni,
- `ACTION`: 180 dni,
- `INFO`: 90 dni,
- `NOISE`: 30 dni,
- `test=true`: 14 dni.

EventBridge Archive i eksport do S3 sa opcjonalna historia techniczna. Nie sa wlaczone i wymagaja osobnego `TAK`.

## Brak przegladu huba

Jesli nikt nie uruchomi `sprawdz notyfikacje` przez ustalony czas, system generuje sygnal `notification.review.missed` przez EventBridge do DynamoDB.

```text
EventBridge Scheduler: notification-review-missed-daily
        |
        | co godzine, Europe/Warsaw
        v
Lambda: notification-review-missed-checker
        |
        | Scan tylko notification-signals
        | PutEvents tylko do autofirma-notification-hub-prod
        v
EventBridge bus: autofirma-notification-hub-prod
        |
        v
Lambda: notification-ingest-signal
        |
        v
DynamoDB: notification-signals
```

Progi:

- 24h bez przegladu: `ACTION`,
- 72h bez przegladu i zalegle `URGENT/ACTION`: `URGENT`,
- maksymalnie 1 sygnal dziennie przez `dedup_key`.

Nie wlaczono EventBridge Archive ani eksportu S3.

## Nastepne rozszerzenie architektury

MAIL i CLOUDCSO publikuja realne eventy po osobnym `TAK`. Nastepnie: COSTSEC batch, potem CloudWatch alarms z innych systemow. Raporty/badge wymagaja osobnego OK, jesli maja dzialac cyklicznie.

## Cykliczny Deep Research

Od 2026-05-18 Deep Research ma osobny cykliczny przepływ tylko dla tematu sprzedażowego.

```text
EventBridge Scheduler: deep-research-daily-sales
        |
        | codziennie 07:15 Europe/Warsaw
        v
Lambda: deep-research-runner
        |
        | GetSecretValue tylko: autofirma-deep-research-gemini-api-key
        | Gemini generateContent + google_search
        v
EventBridge bus: autofirma-notification-hub-prod
        |
        | detail-type notification.signal.received
        v
Lambda: notification-ingest-signal
        |
        v
DynamoDB: notification-signals
```

Granice:

- dotyczy tylko Deep Research,
- temat: sprzedaż dla GAMAK / Padel Raze / JST,
- scheduler nie ma dostępu do sekretu Gemini,
- scheduler może tylko wywołać `deep-research-runner`,
- brak publicznego endpointu,
- brak automatycznych akcji poza zapisaniem sygnału w Hubie.
