# AWS_MVP

Ten dokument opisuje MVP po deployu z 2026-05-18.

## Region

`eu-central-1` (Frankfurt).

## Live pre-check 2026-05-18

- Tozsamosc AWS: IAM user `daniel-admin`, konto `098456445101`.
- EventBridge bus live: tylko `default`. Brak centralnego busa AUTOFIRMA, wiec MVP tworzy nowy dedykowany bus.
- DynamoDB live: `cloudcso-decisions`, `mail-contacts`, `mail-drafts`, `mail-emails`, `mail-feedback`.
- Lambda live: 10 funkcji MAILE/CLOUDCSO. Brak konfliktu z nazwa `notification-ingest-signal`.

## Zasoby utworzone po TAK

| Zasob | Nazwa | Cel |
|---|---|---|
| EventBridge bus | `autofirma-notification-hub-prod` | Centralny bus notyfikacji AUTOFIRMA. |
| EventBridge rule | `notification-signal-received` | Lapie event `detail-type=notification.signal.received`. |
| Lambda | `notification-ingest-signal` | Waliduje i normalizuje sygnal, zapisuje do DDB. |
| Log group | `/aws/lambda/notification-ingest-signal` | Retencja 14 dni. |
| DynamoDB | `notification-signals` | Historia sygnalow i statusow. |
| IAM role | `notification-ingest-signal-role` | Minimalny zapis do jednej tabeli i logow jednej Lambdy. |
| CloudWatch alarm | `notification-ingest-signal-errors` | Alert przy bledzie Lambdy ingestujacej. |

## Wynik deployu 2026-05-18

- DynamoDB `notification-signals`: utworzona, `PAY_PER_REQUEST`, SSE-KMS, PITR ON, TTL `expires_at` ON.
- IAM role `notification-ingest-signal-role`: utworzona z trust policy dla Lambda.
- IAM inline policy `notification-ingest-signal-policy`: zapis tylko do tabeli `notification-signals` i logow jednej Lambdy.
- Lambda `notification-ingest-signal`: utworzona, Python 3.11, 256 MB, timeout 10s.
- Log group `/aws/lambda/notification-ingest-signal`: utworzona, retencja 14 dni.
- EventBridge bus `autofirma-notification-hub-prod`: utworzony.
- Rule `notification-signal-received`: utworzona i wlaczona.
- Target reguly: Lambda `notification-ingest-signal`.
- Lambda permission: EventBridge moze invoke tylko z ARN tej reguly.
- CloudWatch alarm `notification-ingest-signal-errors`: alarmuje na `AWS/Lambda Errors >= 1` w 5 minut.

## Integracje produkcyjne wlaczone 2026-05-18

| Zrodlo | Funkcja | Co publikuje | Zakres danych |
|---|---|---|---|
| MAIL | `mail-processor` | `high_amount_guard`, `vip_message`, `draft_candidate` | Tylko metadane i `ddb://mail-emails/...`; bez tematu, nadawcy, body i zalacznikow. |
| CLOUDCSO | `cloudcso-sales-radar` | `waiting_owner_decision`, `auto_routed_not_sales` | Tylko metadane decyzji i `ddb://cloudcso-decisions/...`; bez maila i draftu. |

Uprawnienia dodane do istniejacych ról:

- `mail-processor-role`: `events:PutEvents` tylko do busa `autofirma-notification-hub-prod`.
- `cloudcso-sales-radar-role`: `events:PutEvents` tylko do busa `autofirma-notification-hub-prod`.

## Deep Research Gemini LIVE

Wdrożone po osobnych zgodach 2026-05-18:

| Zasób | Nazwa | Cel |
|---|---|---|
| Secret | `autofirma-deep-research-gemini-api-key` | Klucz Gemini API, bez wartości w repo. |
| Lambda | `deep-research-runner` | Uruchamia Gemini Deep Research i publikuje sygnały do EventBridge. |
| IAM role | `deep-research-runner-role` | Odczyt jednego sekretu Gemini i `PutEvents` do Notification Hub. |
| Log group | `/aws/lambda/deep-research-runner` | Retencja 14 dni. |
| EventBridge Scheduler | `deep-research-daily-sales` | Codzienny research sprzedażowy. |
| IAM role | `deep-research-scheduler-role` | `lambda:InvokeFunction` tylko do `deep-research-runner`. |

## Review missed checker LIVE

Wdrozone po osobnym `TAK` 2026-05-18:

| Zasob | Nazwa | Cel |
|---|---|---|
| Lambda | `notification-review-missed-checker` | Sprawdza, czy hub byl przegladany i publikuje `NOTIFICATION/review_missed`. |
| IAM role | `notification-review-missed-checker-role` | `dynamodb:Scan` tylko na `notification-signals`, `events:PutEvents` tylko do busa huba, wlasne logi. |
| Log group | `/aws/lambda/notification-review-missed-checker` | Retencja 14 dni. |
| EventBridge Scheduler | `notification-review-missed-daily` | Godzinowy check braku przegladu. |
| IAM role | `notification-review-missed-scheduler-role` | `lambda:InvokeFunction` tylko do `notification-review-missed-checker`. |

Parametry:

- schedule: `cron(5 * * * ? *)`,
- timezone: `Europe/Warsaw`,
- state: `ENABLED`,
- `REVIEW_MISSED_AFTER_HOURS=24`,
- `URGENT_AFTER_HOURS=72`,
- deduplikacja: `NOTIFICATION#review_missed#<YYYY-MM-DD>`.

Granice:

- brak EventBridge Archive,
- brak S3 exportu,
- brak sekretow,
- brak zmian statusow i `reviewed_at`,
- checker nie czyta pelnych payloadow zrodlowych.

Cykliczność:

- `deep-research-daily-sales`,
- `cron(15 7 * * ? *)`,
- timezone: `Europe/Warsaw`,
- state: `ENABLED`,
- target: `deep-research-runner`,
- temat: sprzedaż / GAMAK / Padel Raze / JST / przetargi / dotacje / rynek padla.

Koszt:

- AWS Scheduler + Lambda + EventBridge + DynamoDB: niski przy 1 uruchomieniu dziennie,
- Gemini: ok. 30-31 wywołań miesięcznie, dokładny koszt po stronie Google AI/GCP,
- reguła zatrzymania: jeśli sygnały są szumem albo koszt rośnie, wyłączyć schedule.

Rollback cykliczności:

```powershell
aws scheduler update-schedule --name deep-research-daily-sales --group-name default --state DISABLED --region eu-central-1
```

Pełny rollback cykliczności po osobnym OK:

```powershell
aws scheduler delete-schedule --name deep-research-daily-sales --group-name default --region eu-central-1
aws iam delete-role-policy --role-name deep-research-scheduler-role --policy-name deep-research-scheduler-policy
aws iam delete-role --role-name deep-research-scheduler-role
```

## DynamoDB schema

Tabela: `notification-signals`

- Partition key: `pk` string, wartosc `SIGNAL`.
- Sort key: `sk` string, wartosc `created_at#dedup_key`.
- Pola: `source_system`, `source_type`, `title`, `summary`, `raw_payload_ref`, `priority`, `category`, `suggested_action`, `owner`, `status`, `created_at`, `reviewed_at`, `dedup_key`, `test`, `expires_at`.
- Billing: `PAY_PER_REQUEST`.
- PITR: ON.
- Encryption: AWS-managed KMS.
- TTL: `expires_at`, read-only check 2026-05-18: `ENABLED`.
- PITR read-only check 2026-05-18: `ENABLED`, `RecoveryPeriodInDays=35`.

Planowany GSI do wygodnego przegladu:
- `status-created_at-index`: PK `status`, SK `created_at`.

## IAM

Lambda `notification-ingest-signal` dostaje tylko:
- `dynamodb:PutItem`,
- `dynamodb:UpdateItem` dla dedup/status,
- `dynamodb:GetItem` dla dedup,
- `logs:CreateLogStream`,
- `logs:PutLogEvents`.

Resource scoped do:
- ARN tabeli `notification-signals`,
- ARN log group `/aws/lambda/notification-ingest-signal`.

Bez `dynamodb:Scan` dla ingest. Odczyt `sprawdz notyfikacje` robi CTO przez CLI jako czlowiek albo osobna read-only policy pozniej.

## Sekrety

MVP nie wymaga nowych sekretow.

Jesli przyszle zrodlo wymaga API key:
- sekret idzie do AWS Secrets Manager,
- nazwa sekretu trafia do dokumentacji bez wartosci,
- Lambda dostaje `secretsmanager:GetSecretValue` tylko do konkretnego ARN.

## Koszt miesieczny

Szacunek dla MVP przy malym ruchu:

- EventBridge: blisko $0 przy testowym wolumenie.
- Lambda: free tier / grosze.
- DynamoDB PAY_PER_REQUEST: grosze przy setkach sygnalow.
- CloudWatch Logs 14 dni: grosze, bo logujemy tylko metadane.

Szacunek praktyczny: `~$0.05-$0.50/mies`. Account-level budget $25/mies juz istnieje. Jesli wolumen przekroczy 100 tys. eventow/mies, robimy osobny cost check.

Deep Research Gemini dodaje koszt Gemini API po stronie Google. Przy jednym uruchomieniu dziennie koszt AWS pozostaje niski; koszt modelu trzeba monitorować po stronie Google AI/GCP.

## Rollback

1. Disable rule `notification-signal-received`.
2. EventBridge przestaje kierowac eventy do Lambdy.
3. Lambda zostaje bez ruchu.
4. Dane w DDB zostaja do TTL/PITR.
5. Pelny rollback po osobnym TAK: usuniecie rule, bus, Lambda, role, log group i tabeli po eksporcie/backupie.

## Test koncowy po deployu

Wykonane 2026-05-18:

1. Wyslano 10 testowych eventow przez `aws events put-events`.
2. EventBridge przyjal `FailedEntryCount=0`.
3. DynamoDB `notification-signals`: `Count=10`.
4. CloudWatch Logs: brak eventow `ERROR`.
5. Log group ma `retentionInDays=14`.
6. Kategorie: `URGENT`, `ACTION`, `INFO`.
7. Zrodla: `MAIL`, `CLOUDCSO`, `COSTSEC`, `CLOUDWATCH`, `ANALYTICS`, `DEEP_RESEARCH`.

## Retencja

| Kategoria | Retencja |
|---|---|
| `URGENT` | 180 dni |
| `ACTION` | 180 dni |
| `INFO` | 90 dni |
| `NOISE` | 30 dni |
| `test=true` | 14 dni |

Historia wlascicielska jest w DynamoDB `notification-signals`. EventBridge jest transportem eventow, a CloudWatch Logs sa diagnostyka techniczna.

EventBridge Archive:

- status: brak archiwum dla `autofirma-notification-hub-prod`,
- wlaczenie wymaga osobnego `TAK`,
- zastosowanie: replay eventow i techniczne odtworzenie zdarzen.

S3 export:

- status: brak stalego eksportu,
- wlaczenie wymaga osobnego `TAK`,
- zastosowanie: dlugoterminowy audyt / cold storage.

CloudWatch Logs:

- `/aws/lambda/notification-ingest-signal`: 14 dni,
- `/aws/lambda/deep-research-runner`: 14 dni,
- `/aws/lambda/notification-review-missed-checker`: 14 dni,
- logi nie sa miejscem czytania notyfikacji przez wlasciciela.

Regula `notification.review.missed`:

- wdrozona po osobnym `TAK`,
- powstaje, gdy nikt nie uruchomi `sprawdz notyfikacje` przez 24h,
- przy zaleglych `URGENT/ACTION` starszych niz 72h ma kategorie `URGENT`,
- maksymalnie 1 sygnal dziennie dzieki `dedup_key`.

## Jesli nikt nie zaglada do Huba

MVP gromadzi sygnaly i ma techniczne alarmy awarii. Nie wysyla raportow biznesowych i nie eskaluje zaleglych decyzji sam. Ryzyko: zalegle `URGENT` i `ACTION`. Mitigacja po MVP: `notification.review.missed`, tygodniowy raport wlasciciela albo PWA badge, ale to wymaga osobnego TAK, bo jest nowym schedulerem/kanalem alertow.
