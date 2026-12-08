# TEST_LOG

## 2026-05-20 - MAIL system notifications safe sample

Cel: wykonac pierwszy bezpieczny test 20 maili-systemowych dla Notification Hub.

Zakres:

- test na syntetycznych przypadkach bez PII,
- brak odczytu Gmail,
- brak odczytu sekretow,
- brak zmian IAM,
- brak labeli Gmail,
- brak archive,
- brak deployu produkcyjnego `mail-processor`.

Artefakty:

- `scripts/mail_system_notifications_safe_sample.py`,
- `events/mail-system-notifications-safe-sample.json`,
- `events/mail-system-notifications-safe-sample-put-events-1.json`,
- `events/mail-system-notifications-safe-sample-put-events-2.json`.

Test lokalny:

- `python -m py_compile`: OK,
- klasyfikacja 20 przypadkow: OK.

Wynik klasyfikacji:

- `NOTIFICATION`: 10,
- `TRANSACTIONAL`: 3,
- `NOISE`: 2,
- `UNKNOWN`: 2,
- `HUMAN_MESSAGE`: 3.

Wynik kategorii:

- `URGENT`: 2,
- `ACTION`: 12,
- `INFO`: 4,
- `NOISE`: 2.

Wynik EventBridge i DynamoDB:

- paczka 1 `put-events`: `FailedEntryCount=0`,
- paczka 2 `put-events`: `FailedEntryCount=0`,
- DynamoDB `notification-signals`: 20 rekordow `MAIL safe sample:*`,
- tabela `notification-signals` po tescie: 98 rekordow.

Wniosek:

- kontrakt Notification Hub obsluguje zwykle notyfikacje mailowe,
- `UNKNOWN` i `NOISE` sa widoczne w huba bez usuwania maili,
- nastepny etap to dry-run na realnych metadanych MAIL bez body, labeli i archive.

## 2026-05-18 - Zadanie 11 lista notyfikacji

Cel: pokazac prosta liste notyfikacji w Notification Hub bez budowy panelu.

Zakres testu:

- odczyt read-only DynamoDB `notification-signals` w `eu-central-1`,
- odczyt `SOURCES.md`, `SIGNAL_BATCH.md`, `PRZEGLAD_NOTYFIKACJI.md`, `ROADMAP.md`, `EVENT_HISTORY.md`,
- brak zmian AWS, IAM, sekretow, schedulerow i retencji.

Wynik odczytu DynamoDB:

- rekordy lacznie: `34`,
- rekordy realne: `6`,
- rekordy testowe: `28`,
- typy notyfikacji realnych: `5`,
- typy notyfikacji testowych: `26`,
- kategorie: `URGENT=4`, `ACTION=22`, `INFO=8`, `NOISE=0`,
- zrodla: `MAIL=11`, `DEEP_RESEARCH=11`, `COSTSEC=4`, `CLOUDCSO=3`, `ANALYTICS=2`, `CLOUDWATCH=2`, `PROJECT_STATUS=1`.

Wniosek:

- wlasciciel moze uzywac `sprawdz notyfikacje` jako read-only przegladu huba,
- pelne oznaczanie `reviewed_at` nadal wymaga jawnej decyzji,
- najwieksza nastepna automatyzacja to MAIL system notifications na probce minimum 20 maili,
- nastepne nowe zrodlo zewnetrzne to Analytics/GSC/GA4 po potwierdzeniu dostepu.

## 2026-05-18 - notification.review.missed LIVE

Zakres:

- wdrozenie Lambdy `notification-review-missed-checker`,
- wdrozenie schedulera `notification-review-missed-daily`,
- brak EventBridge Archive,
- brak S3 exportu.

Wynik:

- `python -m py_compile`: OK,
- Lambda: `Active`, `LastUpdateStatus=Successful`,
- Scheduler: `ENABLED`, `cron(5 * * * ? *)`, timezone `Europe/Warsaw`,
- Log group: `/aws/lambda/notification-review-missed-checker`, retencja 14 dni,
- manual invoke: `StatusCode=200`,
- manual invoke result: `published=false`, `reason=review window still fresh`, bo prog 24h nie zostal jeszcze przekroczony,
- DynamoDB `notification-signals`: 34 sygnaly po tescie.

Granice:

- nie wlaczono EventBridge Archive,
- nie wlaczono S3 exportu,
- nie dodano sekretow,
- nie zmieniono `reviewed_at`,
- checker ma tylko `dynamodb:Scan` na `notification-signals` i `events:PutEvents` do busa huba.

## 2026-05-18 - Zadanie 8 COSTSEC visibility

Zakres:

- aktualizacja karty COSTSEC `NOTIFICATION`,
- utworzenie alarmow CloudWatch dla Notification Hub,
- rozszerzenie rule `notification-cloudwatch-alarm-state-change`,
- wyslanie testowego eventu `COSTSEC/costsec_registry_drift`.

Wynik:

- CloudWatch alarms: 5/5 w stanie `OK`,
- EventBridge `PutEvents`: `FailedEntryCount=0`,
- DynamoDB `notification-signals`: wzrost z `33` do `34`,
- testowy sygnal: `COSTSEC widzi Notification Hub`, `ACTION`, `test=true`, `owner=CTO`.

Granice:

- nie odczytano wartosci sekretow,
- nie zmieniono IAM,
- nie zmieniono budzetow,
- nie dodano publicznego dostepu,
- `notification-no-signal-24h` i per-system budget zostaja do osobnego etapu.

## 2026-05-18 - Zadanie 7 MAIL system notifications

Zakres:

- odczytano dokumentacje MAIL i Notification Hub,
- sprawdzono zasady COSTSEC `CLOUD_SAFETY.md` i `docs/ZASADY.md`,
- potwierdzono read-only AWS: `mail-processor` aktywny, `mail-emails` aktywne, EventBridge bus huba aktywny,
- sprawdzono metadane sekretow Gmail OAuth w Secrets Manager bez odczytu wartosci.

Wynik sprawdzenia:

- Gmail OAuth: 3 sekrety LIVE,
- `mail-processor`: `Active`, `LastUpdateStatus=Successful`,
- `mail-emails`: `ACTIVE`, `PAY_PER_REQUEST`, SSE enabled,
- Notification Hub przed testem: 27 sygnalow.

Test:

- plik: `projekty/autofirma/notification/events/task7-mail-system-notification-test.json`,
- EventBridge `PutEvents`: `FailedEntryCount=0`,
- wyslano 6 testowych sygnalow `MAIL/*`,
- brak zmian w Gmail, brak labeli, brak archive, brak IAM, brak sekretow.

Notification Hub po tescie:

- `notification-signals`: 33 sygnaly,
- sygnaly MAIL lacznie: 11,
- testowe sygnaly MAIL: 10,
- klasyfikacja globalna: `URGENT=4`, `ACTION=21`, `INFO=8`, `NOISE=0`.

## 2026-05-18 - pre-deploy read-only

Wykonano:
- odczyt tozsamosci AWS przez `aws sts get-caller-identity`,
- odczyt EventBridge buses,
- odczyt listy tabel DynamoDB,
- odczyt listy Lambd.

Wynik:
- konto `098456445101`,
- IAM user `daniel-admin`,
- region docelowy `eu-central-1`,
- istnieje tylko bus `default`,
- brak konfliktu nazw dla `notification-signals` i `notification-ingest-signal`.

Nie wykonano:
- brak tworzenia zasobow AWS,
- brak `PutEvents`,
- brak deployu Lambdy,
- brak zapisu do DynamoDB.

## Test po deployu

Wykonane 2026-05-18:

- 10 eventow testowych wyslanych przez EventBridge.
- EventBridge `FailedEntryCount=0`.
- DynamoDB `notification-signals`: `Count=10`.
- Odczyt metadanych: 10 rekordow, wszystkie `test=true`.
- CloudWatch Logs: brak wpisow `ERROR`.
- Log retention: 14 dni.

Uwaga techniczna:
- Pierwsza proba `put-events` nie poszla przez BOM w pliku JSON wygenerowanym przez Windows PowerShell. Plik wygenerowano ponownie jako ASCII/bez BOM i wtedy EventBridge przyjal 10/10 eventow.
- Pierwsza proba `create-function` nie poszla przez parsowanie `--environment` w PowerShell. Naprawa: `environment.json` i `--environment file://...`.

## Test integracji realnych zrodel 2026-05-18

MAIL:

- `python -m py_compile` dla `mail-processor/lambda_function.py`: OK.
- `mail-processor` zaktualizowany w AWS z paczki `deploy.notification.zip`.
- Rola `mail-processor-role` dostala `events:PutEvents` tylko do busa Notification Hub.
- Nie wykonano recznego invoke na skrzynce, zeby nie wymuszac produkcyjnego przetwarzania maili poza naturalnym triggerem.
- Po wdrozeniu doszedl 1 realny sygnal `MAIL/draft_candidate`, `test=false`, bez PII, z referencja `ddb://mail-emails/...`.

CLOUDCSO:

- `python -m py_compile` dla `cloudcso-sales-radar/lambda_function.py`: OK.
- `cloudcso-sales-radar` zaktualizowany w AWS z paczki `deploy.notification.zip`.
- Rola `cloudcso-sales-radar-role` dostala `events:PutEvents` tylko do busa Notification Hub.
- Nie wykonano recznego invoke Bedrock, zeby nie tworzyc nowej decyzji kosztowej bez potrzeby.

CloudWatch:

- Utworzono alarm `notification-ingest-signal-errors`.
- Metryka: `AWS/Lambda Errors`, funkcja `notification-ingest-signal`.
- Prog: `Errors >= 1` w 5 minut.
- Akcja: SNS `gamak-mail-alerts`.
- Stan poczatkowy po utworzeniu: `INSUFFICIENT_DATA`, `treatMissingData=notBreaching`.
- Weryfikacja koncowa: alarm przeszedl w `OK`.

Notification Hub:

- Liczba rekordow po kroku realnych zrodel: `11`.
- Rekordy testowe: `10`.
- Rekordy realne: `1` z `MAIL`.

## Test funkcji `sprawdz notyfikacje` 2026-05-18

Zakres:

- odczyt read-only z DynamoDB `notification-signals`,
- brak pobierania payloadow zrodlowych,
- brak zapisu `reviewed_at`,
- brak zmiany statusow.

Wynik:

- przeczytane sygnaly: `11`,
- realne sygnaly: `1`,
- testowe sygnaly: `10`,
- `NEW`: `11`,
- `URGENT`: `2`,
- `ACTION`: `5`,
- `INFO`: `4`,
- `NOISE`: `0`,
- stare niesprawdzone: `NIE` wedlug progow `URGENT>4h`, `ACTION>24h`, `INFO>7d`.

Najwazniejszy wzorzec:

- MAIL i CLOUDCSO tworza kolejke decyzji wlasciciela.

Najwazniejsza decyzja:

- czy obsluzyc realny sygnal `MAIL/draft_candidate` w MAILE PWA, czy zostawic go jako `NEW`.

Uwagi:

- Pliki ról `dane/cto.md` i `marki/padel-raze/dane/pm.md` istnieja.
- Po osobnym `TAK` wlasciciela dopisano komendy do obu plikow ról.
- Backup przed edycja: `backup/notification_roles_20260518_105844`.

## Test ukrytych sygnałów z projektu 2026-05-18

Zakres:

- sprawdzono aktywność EventBridge busa `autofirma-notification-hub-prod`,
- sprawdzono Lambdę `notification-ingest-signal`,
- sprawdzono DynamoDB `notification-signals`,
- odczytano bieżącą liczbę sygnałów przed wysyłką,
- wysłano 5 nowych eventów testowych przez EventBridge,
- ponownie odczytano DynamoDB.

Wynik precheck:

- EventBridge bus: istnieje.
- Lambda `notification-ingest-signal`: `Active`, `LastUpdateStatus=Successful`.
- DynamoDB `notification-signals`: `ACTIVE`, `PAY_PER_REQUEST`, SSE-KMS.
- Liczba sygnałów przed wysyłką: `11`.

Wynik wysyłki:

- plik: `projekty/autofirma/notification/events/task3-hidden-signals-put-events.json`,
- EventBridge `FailedEntryCount=0`,
- liczba nowych eventów: `5`,
- liczba sygnałów po zapisie w DynamoDB: `16`.

Nowe eventy:

- `PROJECT_STATUS/deadline_risk`, `URGENT`, `test=true`,
- `MAIL/draft_quality`, `ACTION`, `test=true`,
- `CLOUDCSO/learning_pattern`, `ACTION`, `test=true`,
- `ANALYTICS/gsc_indexing_check`, `ACTION`, `test=true`,
- `COSTSEC/security_deadline`, `ACTION`, `test=true`.

Wynik funkcji `sprawdz notyfikacje` po paczce:

- przeczytane sygnały: `16`,
- realne sygnały: `1`,
- testowe sygnały: `15`,
- `NEW`: `16`,
- `URGENT`: `3`,
- `ACTION`: `9`,
- `INFO`: `4`,
- `NOISE`: `0`,
- stare niesprawdzone: `NIE` według progów z `KLASYFIKACJA.md`.

Najważniejszy wzorzec:

- hub pokazuje kolejkę decyzji właściciela oraz ryzyka ukryte w dokumentach projektu, nie tylko w mailu.

## Test Deep Research Gemini/Grok 2026-05-18

Zakres:

- sprawdzono `docs/api-inventory.md`,
- sprawdzono nazwy zmiennych środowiskowych bez wypisywania wartości,
- sprawdzono AWS Secrets Manager w `eu-central-1` bez odczytu wartości sekretów,
- wysłano testowe eventy Deep Research do EventBridge,
- odczytano DynamoDB po zapisie.

Wynik kontroli dostępu:

- Gemini/Grok API nie działa realnie w chmurze.
- Brak sekretu Gemini/Grok/Deep Research w AWS Secrets Manager.
- Brak lokalnej zmiennej środowiskowej o nazwie wskazującej na Gemini/Grok.
- Nie przenoszono ani nie tworzono żadnych sekretów.

Wynik wysyłki testowej:

- plik: `projekty/autofirma/notification/events/task4-deep-research-test-put-events.json`,
- EventBridge `FailedEntryCount=0`,
- liczba nowych eventów: `4`,
- liczba sygnałów po zapisie w DynamoDB: `20`.

Nowe eventy:

- `DEEP_RESEARCH/sales_opportunity_test`, `ACTION`, `test=true`,
- `DEEP_RESEARCH/content_idea_test`, `INFO`, `test=true`,
- `DEEP_RESEARCH/owner_decision_test`, `ACTION`, `test=true`,
- `DEEP_RESEARCH/lead_magnet_test`, `INFO`, `test=true`.

Wynik funkcji `sprawdz notyfikacje` po paczce:

- przeczytane sygnały: `20`,
- realne sygnały: `1`,
- testowe sygnały: `19`,
- `NEW`: `20`,
- `URGENT`: `3`,
- `ACTION`: `11`,
- `INFO`: `6`,
- `NOISE`: `0`,
- stare niesprawdzone: `NIE` według progów z `KLASYFIKACJA.md`.

Koszt:

- koszt EventBridge/Lambda/DynamoDB dla tej paczki: praktycznie pomijalny,
- koszt Gemini/Grok: nie naliczony, bo nie wykonano realnego wywołania API.

## Decyzja provider Gemini 2026-05-18

Daniel odpowiedział: `tak gemini`.

Weryfikacja po decyzji:

- AWS Secrets Manager `eu-central-1`: sekret `autofirma-deep-research-gemini-api-key` nadal nie istnieje,
- nie tworzono pustego sekretu,
- nie zapisywano wartości klucza w plikach ani logach,
- realny research nadal nie został uruchomiony.

Wysłano dodatkowy sygnał testowy:

- plik: `projekty/autofirma/notification/events/task4-gemini-provider-selected-put-events.json`,
- `DEEP_RESEARCH/provider_selected`,
- `ACTION`,
- `test=true`.

## Sekret Gemini zapisany 2026-05-18

Daniel potwierdził: `sekret zapisany`.

Weryfikacja:

- wykonano tylko `describe-secret`,
- nie wykonano `get-secret-value`,
- nie odczytano wartości klucza,
- sekret istnieje w AWS Secrets Manager.

Metadane sekretu:

- nazwa: `autofirma-deep-research-gemini-api-key`,
- ARN: `arn:aws:secretsmanager:eu-central-1:098456445101:secret:autofirma-deep-research-gemini-api-key-wIwPzf`,
- region: `eu-central-1`,
- status inventory: `SECRET_READY`.

Nadal niewykonane:

- Lambda `deep-research-runner`,
- IAM role dla runnera,
- realne wywołanie Gemini,
- scheduler cykliczny.

## Deploy Deep Research runner 2026-05-18

Zgoda Daniela: `TAK wdroż Deep Research runner`.

Wdrożone zasoby AWS:

- IAM role `deep-research-runner-role`,
- inline policy `deep-research-runner-policy`,
- CloudWatch log group `/aws/lambda/deep-research-runner`,
- retencja logów: 14 dni,
- Lambda `deep-research-runner`, Python 3.11, 256 MB, timeout 45s.

Uprawnienia:

- `secretsmanager:GetSecretValue` tylko do `autofirma-deep-research-gemini-api-key`,
- `events:PutEvents` tylko do `autofirma-notification-hub-prod`,
- logi tylko do `/aws/lambda/deep-research-runner`.

Weryfikacja techniczna:

- `python -m py_compile`: OK,
- `create-function`: OK,
- `get-function-configuration`: `State=Active`, `LastUpdateStatus=Successful`,
- log group ma `retentionInDays=14`.

Test realnego Gemini:

- payload: `events/task4-deep-research-real-invoke.json`,
- pierwsze 2 invoke: Gemini odpowiedział, ale parser odrzucił niepoprawny JSON,
- poprawka: parser tolerancyjny + krok naprawy bez wyszukiwarki + fallback,
- końcowy invoke: `StatusCode=200`, `signals=3`, `fallback_used=false`,
- DynamoDB `notification-signals`: `Count=25`.

Końcowe realne sygnały z Gemini:

- `Dynamiczny rozwój rynku padla w Polsce i dotacje MSiT na korty`, `ACTION`, `test=false`,
- `Nowe technologie w zarządzaniu obiektami sportowymi u konkurencji`, `INFO`, `test=false`,
- `Wzrost zainteresowania zajęciami grupowymi i eventami sportowymi`, `ACTION`, `test=false`.

Wynik funkcji `sprawdz notyfikacje` po realnym researchu:

- przeczytane sygnały: `25`,
- realne sygnały: `5`,
- testowe sygnały: `20`,
- `NEW`: `25`,
- `URGENT`: `3`,
- `ACTION`: `15`,
- `INFO`: `7`,
- `NOISE`: `0`.

Uwaga:

- jeden realny sygnał `DEEP_RESEARCH/research_summary_fallback` powstał podczas testu parsera i wymaga ręcznego review albo odfiltrowania w kolejnym kroku.
- scheduler `deep-research-daily` nie został utworzony.

## Cykliczny Deep Research 2026-05-18

Zgoda Daniela: `TAK uruchom cykliczny Deep Research`.

Zakres:

- tylko Deep Research,
- temat: sprzedaż dla GAMAK / Padel Raze / JST,
- bez zmian w MAIL, Cloud CSO, COSTSEC, Analytics, feedbacku i CloudWatch.

Precheck:

- `deep-research-runner`: `State=Active`, `LastUpdateStatus=Successful`,
- `deep-research-daily-sales`: nie istniał przed wdrożeniem,
- DynamoDB przed wdrożeniem: `Count=25`.

Wdrożone:

- IAM role `deep-research-scheduler-role`,
- inline policy `deep-research-scheduler-policy`,
- EventBridge Scheduler `deep-research-daily-sales`.

Parametry schedulera:

- ARN: `arn:aws:scheduler:eu-central-1:098456445101:schedule/default/deep-research-daily-sales`,
- state: `ENABLED`,
- expression: `cron(15 7 * * ? *)`,
- timezone: `Europe/Warsaw`,
- target: `arn:aws:lambda:eu-central-1:098456445101:function:deep-research-runner`,
- flexible window: `OFF`.

Uprawnienia:

- scheduler role ma tylko `lambda:InvokeFunction` do `deep-research-runner`,
- scheduler nie ma dostępu do sekretu Gemini,
- sekret nadal czyta tylko `deep-research-runner`.

Test końcowy:

- ręczny invoke `deep-research-runner`: `StatusCode=200`,
- wynik: `signals=1`, `fallback_used=true`,
- DynamoDB po teście: `Count=26`.

Sygnał z testu:

- `DEEP_RESEARCH/research_summary_fallback`,
- title: `Deep Research: wynik Gemini wymaga ręcznego review`,
- category: `ACTION`,
- `test=false`.

Wynik funkcji `sprawdz notyfikacje` po wdrożeniu cykliczności:

- przeczytane sygnały: `26`,
- realne sygnały: `6`,
- testowe sygnały: `20`,
- `NEW`: `26`,
- `URGENT`: `3`,
- `ACTION`: `16`,
- `INFO`: `7`,
- `NOISE`: `0`.

Ocena:

- test techniczny przeszedł,
- jakość sygnału z testu jest fallbackowa; następny krok to dopracowanie promptu/parsera Gemini albo filtracja fallbacków.

Rollback:

- miękki: `aws scheduler update-schedule --name deep-research-daily-sales --group-name default --state DISABLED --region eu-central-1`,
- pełny po osobnym OK: `delete-schedule`, `delete-role-policy`, `delete-role`.

## CloudWatch adapter 2026-05-18

Zgoda Daniela: `TAK wdroż CloudWatch adapter`.

Zakres:

- tylko źródło CloudWatch,
- alarm: `notification-ingest-signal-errors`,
- bez zmian w Deep Research, MAIL, Cloud CSO, COSTSEC, Analytics, feedbacku i CRM.

Sprawdzenie dostępu:

- CloudWatch alarm `notification-ingest-signal-errors`: istnieje,
- stan alarmu przed testem: `OK`,
- DynamoDB przed wdrożeniem: `Count=26`,
- adapter i reguła EventBridge nie istniały przed wdrożeniem.

Wdrożone:

- IAM role `cloudwatch-notification-adapter-role`,
- inline policy `cloudwatch-notification-adapter-policy`,
- CloudWatch log group `/aws/lambda/cloudwatch-notification-adapter`,
- Lambda `cloudwatch-notification-adapter`,
- EventBridge rule `notification-cloudwatch-alarm-state-change`,
- target reguły: `cloudwatch-notification-adapter`,
- permission dla EventBridge do invoke adaptera.

Uprawnienia:

- `events:PutEvents` tylko do `autofirma-notification-hub-prod`,
- logi tylko do `/aws/lambda/cloudwatch-notification-adapter`,
- brak Secrets Manager,
- brak DynamoDB.

Test:

- syntetyczny `PutEvents` ze źródłem `aws.cloudwatch` został odrzucony przez AWS: `NotAuthorizedForSourceException`,
- nie wymuszono realnego `set-alarm-state`, żeby nie wysyłać niepotrzebnego alertu SNS,
- wykonano bezpieczny bezpośredni invoke adaptera payloadem CloudWatch,
- invoke adaptera: `StatusCode=200`,
- adapter response: `CloudWatch: notification-ingest-signal-errors -> ALARM`, `test=true`,
- DynamoDB po teście: `Count=27`.

Nowy sygnał:

- `CLOUDWATCH/alarm_state_change`,
- `URGENT`,
- `priority=90`,
- `test=true`,
- tytuł: `CloudWatch: notification-ingest-signal-errors -> ALARM`.

Wynik funkcji `sprawdz notyfikacje` po CloudWatch:

- przeczytane sygnały: `27`,
- realne sygnały: `6`,
- testowe sygnały: `21`,
- `NEW`: `27`,
- `URGENT`: `4`,
- `ACTION`: `16`,
- `INFO`: `7`,
- `NOISE`: `0`.

Następny najlepszy krok:

- rozszerzyć CloudWatch adapter na kolejne krytyczne alarmy Lambd albo podpiąć feedback/formularze stron, jeśli właściciel chce szybciej widzieć leady i błędy z www.
