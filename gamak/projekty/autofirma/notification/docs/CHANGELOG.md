# CHANGELOG

## 2026-05-20 - v1.9 MAIL system notifications safe sample

- Dodano skrypt `scripts/mail_system_notifications_safe_sample.py` do bezpiecznego testu 20 maili-systemowych bez PII.
- Wygenerowano syntetyczna probke `events/mail-system-notifications-safe-sample.json`.
- Wyslano 20 eventow `MAIL/*` do EventBridge jako `test=true`; obie paczki mialy `FailedEntryCount=0`.
- Potwierdzono w DynamoDB 20 rekordow `MAIL safe sample:*`; tabela `notification-signals` ma po tescie `98` rekordow.
- Zaktualizowano `MAIL_INTEGRATION.md`, `SIGNAL_BATCH.md`, `TEST_LOG.md`, `SOURCES.md` i `ROADMAP.md`.
- Nie czytano Gmail, nie odczytywano sekretow, nie zmieniono IAM, nie zmieniono labeli, nie wlaczono archive i nie deployowano nowego `mail-processor`.

## 2026-05-18 - v1.8 lista notyfikacji

- Dodano prosta liste warsztatowa w `docs/PRZEGLAD_NOTYFIKACJI.md`: realne sygnaly, testowe sygnaly, roadmapa, braki i nastepne najlepsze zrodlo.
- Potwierdzono read-only z DynamoDB `notification-signals`: `34` rekordy, w tym `6` realnych i `28` testowych.
- Podsumowano typy notyfikacji: `5` realnych, `26` testowych oraz `9` pozycji roadmapy z dokumentow.
- Zaktualizowano `docs/ROADMAP.md`, zeby pokazac liste warsztatowa jako zamkniety element MVP.
- Zaktualizowano `docs/TEST_LOG.md` o wynik odczytu, zrodla i kategorie.
- Nie zmieniono AWS, IAM, sekretow, schedulerow, retencji ani `reviewed_at`.

## 2026-05-18 - v1.7 regula dla kolejnych systemow

- Przebudowano `docs/SYSTEM_SIGNAL_POLICY.md` jako wspolna polityke dla wszystkich nowych systemow AUTOFIRMA.
- Dodano obowiazkowe pytania przed integracja, checklist, klasyfikacje `URGENT/ACTION/INFO/NOISE`, deduplikacje, dane wrazliwe, koszt/limit i reguly `TAK` wlasciciela.
- Dodano przyklady dla `MAIL`, `CLOUDCSO` i `COSTSEC`.
- Dopisano instrukcje aktualizacji `SOURCES.md`, `SIGNAL_CONTRACT.md` i `api-inventory.md`.
- Zaktualizowano `SOURCES.md` i `ROADMAP.md`, zeby kazdy kolejny system przechodzil przez bramke sygnalow.
- Nie zmieniono AWS, IAM, sekretow, schedulerow ani retencji.

## 2026-05-18 - v1.5 polityka historii eventow i rotacji

- Zapisano polityke historii w `docs/EVENT_HISTORY.md`.
- Potwierdzono read-only AWS: DynamoDB `notification-signals` ma `34` sygnaly, TTL `expires_at` jest `ENABLED`, PITR jest `ENABLED` na 35 dni.
- Potwierdzono retencje CloudWatch Logs: `/aws/lambda/notification-ingest-signal` 14 dni i `/aws/lambda/deep-research-runner` 14 dni.
- Potwierdzono, ze EventBridge Archive dla `autofirma-notification-hub-prod` nie istnieje.
- Zaktualizowano `ARCHITECTURE.md`, `AWS_MVP.md`, `COSTSEC_INTEGRATION.md`, `api-inventory.md` i `ROADMAP.md`.
- Nie wlaczono EventBridge Archive, S3 exportu, nowego schedulera, nowego alarmu ani zmiany retencji bez osobnego `TAK`.

## 2026-05-18 - v1.6 notification.review.missed LIVE

- Po osobnym `TAK` Daniela wlaczono mechanizm `notification.review.missed` bez EventBridge Archive i bez S3 exportu.
- Dodano Lambde `notification-review-missed-checker`, role `notification-review-missed-checker-role`, log group 14 dni oraz EventBridge Scheduler `notification-review-missed-daily`.
- Scheduler dziala co godzine (`cron(5 * * * ? *)`, `Europe/Warsaw`), ale deduplikacja ogranicza sygnal do maksymalnie 1 dziennie.
- Progi: 24h bez przegladu = `ACTION`; 72h bez przegladu i zalegle `URGENT/ACTION` = `URGENT`.
- Test reczny Lambdy: `StatusCode=200`, `published=false`, bo okno 24h nie zostalo jeszcze przekroczone.
- Nie wlaczono EventBridge Archive, S3 exportu, nowych sekretow, publicznego API ani automatycznego `reviewed_at`.

## 2026-05-18 - v1.4 COSTSEC visibility design

- Potwierdzono read-only, ze Notification Hub ma juz wpis w COSTSEC jako karta #4 `NOTIFICATION`.
- Wykryto drift dokumentacji COSTSEC: karta obejmuje pierwotny MVP, ale nie obejmuje jeszcze Deep Research runnera, schedulera, sekretu Gemini, CloudWatch adaptera i planu MAIL system notifications.
- Zapisano projekt integracji COSTSEC -> Notification Hub w `docs/COSTSEC_INTEGRATION.md`.
- Rozszerzono `docs/SOURCES.md`, `docs/SIGNAL_CONTRACT.md`, `docs/SYSTEM_SIGNAL_POLICY.md`, `docs/api-inventory.md` i `docs/ROADMAP.md`.
- Wykonano tylko odczyt AWS: bus, rule, Lambda, DynamoDB, alarm, scheduler, tagi, metadane sekretu Gemini i liczba sygnalow.
- Po `TAK` Daniela zaktualizowano COSTSEC `SYSTEMY.md` i `CHANGELOG.md`.
- Utworzono 4 nowe alarmy CloudWatch: `notification-ingest-signal-high-invocations`, `deep-research-runner-errors`, `notification-dynamodb-throttles`, `notification-eventbridge-failed-invocations`.
- Rozszerzono EventBridge rule `notification-cloudwatch-alarm-state-change` o nowe alarmy; pattern zapisano w `events/costsec-cloudwatch-alarm-pattern.json`.
- Wyslano testowy sygnal `COSTSEC/costsec_registry_drift`; `FailedEntryCount=0`, DynamoDB `notification-signals` wzroslo z 33 do 34.
- Nie zmieniono IAM, wartosci sekretow, budzetow, publicznego dostepu ani schedulerow.

## 2026-05-18 - v1.3 MAIL system notifications design

- Zapisano projekt automatycznej wspolpracy MAIL z Notification Hub.
- Potwierdzono read-only: Gmail OAuth sekrety istnieja w AWS Secrets Manager, `mail-processor` jest aktywny, `mail-emails` jest aktywna tabela DynamoDB, EventBridge bus huba istnieje.
- Dodano `docs/SYSTEM_SIGNAL_POLICY.md`.
- Rozszerzono `docs/MAIL_INTEGRATION.md` o pipeline MAIL -> Bedrock -> EventBridge -> DynamoDB, klasy `NOTIFICATION`, `HUMAN_MESSAGE`, `TRANSACTIONAL`, `NOISE`, `UNKNOWN`, progi confidence, guardy i safe sample 20 maili.
- Rozszerzono `docs/SIGNAL_CONTRACT.md` o pola dla maili-systemowych.
- Zaktualizowano `docs/SOURCES.md`, `docs/api-inventory.md` i `docs/ROADMAP.md`.
- Wyslano 6 testowych sygnalow `MAIL/*` do huba: `FailedEntryCount=0`; `notification-signals` wzroslo z 27 do 33.
- Nie zmieniono IAM, sekretow, etykiet Gmail ani regul auto-archive.

## 2026-05-18 - v0.1 dokumentacja MVP

Dodano dokumentacyjny szkielet Notification Intelligence Hub:

- README,
- SOURCES,
- SIGNAL_CONTRACT,
- ARCHITECTURE,
- AWS_MVP,
- SIGNAL_BATCH,
- KLASYFIKACJA,
- PRZEGLAD_NOTYFIKACJI,
- MAIL_INTEGRATION,
- COSTSEC_INTEGRATION,
- EVENT_HISTORY,
- ROADMAP,
- api-inventory,
- TEST_LOG.

Zasoby AWS nie zostaly utworzone w tym kroku. Deploy wymagal osobnego `TAK` Daniela.

## 2026-05-18 - v0.2 AWS MVP LIVE

Po `TAK` Daniela wdrozono minimalny chmurowy Notification Hub:

- DynamoDB `notification-signals`: `PAY_PER_REQUEST`, SSE-KMS, PITR ON, TTL `expires_at`.
- Lambda `notification-ingest-signal`: Python 3.11, 256 MB, timeout 10s.
- IAM role `notification-ingest-signal-role`: minimalny zapis do jednej tabeli i logow jednej Lambdy.
- CloudWatch Logs `/aws/lambda/notification-ingest-signal`: retencja 14 dni.
- EventBridge bus `autofirma-notification-hub-prod`.
- Rule `notification-signal-received`.
- Target: Lambda `notification-ingest-signal`.
- Permission: EventBridge invoke tylko z ARN reguly.

Test:
- wyslano 10 eventow testowych,
- EventBridge `FailedEntryCount=0`,
- DynamoDB `Count=10`,
- CloudWatch Logs: 0 `ERROR`.

## 2026-05-18 - v0.3 realne zrodla MAIL i CLOUDCSO

Wykonano kolejne kroki po deployu:

- `mail-processor` publikuje do Notification Hub sygnaly `high_amount_guard`, `vip_message`, `draft_candidate`.
- `cloudcso-sales-radar` publikuje do Notification Hub sygnaly `waiting_owner_decision` i `auto_routed_not_sales`.
- Dodano minimalne IAM `events:PutEvents` do `mail-processor-role` i `cloudcso-sales-radar-role`.
- Dodano CloudWatch alarm `notification-ingest-signal-errors` z akcja SNS `gamak-mail-alerts`.
- Przygotowano format badge/raportu decyzyjnego w `PRZEGLAD_NOTYFIKACJI.md`.

Bez zmian:

- brak schedulera produkcyjnego,
- brak kopiowania PII do huba,
- brak auto-send,
- brak automatycznego zamykania decyzji.

## 2026-05-18 - v0.4 funkcja `sprawdz notyfikacje`

Dodano samodzielna procedura pracy dla komendy `sprawdz notyfikacje`:

- `KLASYFIKACJA.md` opisuje reguly `URGENT`, `ACTION`, `INFO`, `NOISE`, wzorce, pytanie do wlasciciela, ulepszenia i `reviewed_at`.
- `PRZEGLAD_NOTYFIKACJI.md` opisuje jak CTO i PM uruchamiaja przeglad, jak wyglada odpowiedz i co robic, gdy nikt nie sprawdza huba.
- Wykonano pierwszy read-only przeglad DynamoDB `notification-signals`.
- Wynik pierwszego przegladu: `11` sygnalow, `2 URGENT`, `5 ACTION`, `4 INFO`, `0 NOISE`.
- Nie zmieniono plikow ról `dane/cto.md` i `marki/padel-raze/dane/pm.md` bez osobnego OK.

Granice:

- `sprawdz notyfikacje` nie pobiera pelnych payloadow.
- `sprawdz notyfikacje` nie zapisuje `reviewed_at` bez jawnej komendy wlasciciela.
- Nie dodano schedulera ani cyklicznego raportu.

## 2026-05-18 - v0.5 komenda dodana do ról CTO i PM

Po osobnym `TAK` wlasciciela:

- dopisano opcje `[8] SPRAWDZ NOTYFIKACJE` do menu `dane/cto.md`,
- dopisano reaktywny protokol `"sprawdz notyfikacje"` do `dane/cto.md`,
- dopisano skrot `"sprawdz notyfikacje"` do `marki/padel-raze/dane/pm.md`,
- wykonano backup przed edycja: `backup/notification_roles_20260518_105844`.

Zmiana jest tylko instrukcyjna. Nie zmienia AWS, nie dodaje schedulera i nie zapisuje `reviewed_at`.

## 2026-05-18 - v0.6 ukryte sygnały z projektu

Wykonano przegląd aktualnego projektu pod kątem miejsc, które powinny wysyłać notyfikacje do Notification Hub.

Dodano:

- listę 22 konkretnych kandydatów na notyfikacje w `SOURCES.md`,
- paczkę EventBridge `events/task3-hidden-signals-put-events.json`,
- 5 nowych testowych eventów w DynamoDB przez EventBridge i Lambdę,
- zapis testu w `TEST_LOG.md`,
- opis paczki w `SIGNAL_BATCH.md`.

Wynik:

- EventBridge `FailedEntryCount=0`,
- DynamoDB `notification-signals`: `Count=16`,
- nowe źródła testowe: `PROJECT_STATUS`, `MAIL`, `CLOUDCSO`, `ANALYTICS`, `COSTSEC`.

Bez zmian:

- brak schedulerów produkcyjnych,
- brak sekretów w plikach,
- brak pełnych prywatnych payloadów w hubie,
- brak automatycznego `reviewed_at`.

## 2026-05-18 - v0.7 Deep Research test

Sprawdzono możliwość podłączenia Deep Research z Gemini albo Grok.

Wynik:

- brak potwierdzonego sekretu Gemini/Grok w AWS Secrets Manager,
- brak zmiennej środowiskowej o nazwie wskazującej na Gemini/Grok,
- nie wykonano realnego researchu API,
- nie tworzono sekretu,
- nie wdrażano nowej Lambdy,
- nie uruchamiano schedulera.

Dodano:

- plan integracji Deep Research w `SOURCES.md`,
- plan sekretów i zasobów AWS w `api-inventory.md`,
- paczkę testową `events/task4-deep-research-test-put-events.json`,
- 4 testowe sygnały `DEEP_RESEARCH` wysłane przez EventBridge,
- wpis testu w `TEST_LOG.md`,
- opis paczki w `SIGNAL_BATCH.md`.

Wynik testu:

- EventBridge `FailedEntryCount=0`,
- DynamoDB `notification-signals`: `Count=20`,
- `sprawdz notyfikacje`: `3 URGENT`, `11 ACTION`, `6 INFO`, `0 NOISE`.

## 2026-05-18 - v0.8 Deep Research: Gemini wybrany

Daniel wybrał Gemini jako dostawcę Deep Research.

Zaktualizowano:

- `SOURCES.md`: Gemini oznaczony jako wybrany provider,
- `api-inventory.md`: sekret Gemini ma status `WYBRANE`, Grok/xAI `ODLOZONE`,
- `SIGNAL_BATCH.md`: dodano paczkę wyboru providera,
- `TEST_LOG.md`: zapisano weryfikację braku sekretu po decyzji.

Nie wykonano:

- brak utworzenia sekretu bez wartości klucza,
- brak realnego wywołania Gemini,
- brak wdrożenia Lambdy `deep-research-runner`,
- brak schedulera.

## 2026-05-18 - v0.9 Deep Research: sekret Gemini gotowy

Daniel utworzył sekret Gemini w AWS Secrets Manager.

Zaktualizowano:

- `api-inventory.md`: ARN sekretu Gemini i status `SECRET_READY`,
- `TEST_LOG.md`: zapis weryfikacji przez `describe-secret`.

Weryfikacja:

- sprawdzono tylko metadane sekretu,
- nie odczytano wartości klucza,
- nie zapisano wartości klucza w plikach ani logach.

Następny krok wymaga osobnego OK:

- wdrożyć Lambdę `deep-research-runner`,
- nadać jej IAM read-only tylko do sekretu Gemini,
- wykonać jedno realne wywołanie Gemini na żądanie,
- wysłać wynikowe sygnały do EventBridge.

## 2026-05-18 - v1.0 Deep Research runner LIVE

Po zgodzie Daniela wdrożono realny runner Deep Research na Gemini.

Dodano:

- Lambda `deep-research-runner`,
- IAM role `deep-research-runner-role`,
- inline policy z odczytem tylko sekretu Gemini i `PutEvents` tylko do Notification Hub,
- CloudWatch log group `/aws/lambda/deep-research-runner` z retencją 14 dni,
- payload ręcznego invoke `events/task4-deep-research-real-invoke.json`.

Test:

- wykonano realne invoke Gemini z chmury,
- poprawiono parser odpowiedzi Gemini po dwóch błędach JSON,
- końcowy invoke zapisał 3 realne sygnały `DEEP_RESEARCH`, `test=false`,
- DynamoDB `notification-signals`: `Count=25`.

Bez zmian:

- brak schedulera,
- brak publicznego endpointu,
- brak auto-akcji,
- brak logowania wartości sekretu i pełnej odpowiedzi Gemini.

## 2026-05-18 - v1.1 cykliczny Deep Research sales LIVE

Po zgodzie Daniela uruchomiono cykliczny Deep Research sprzedażowy.

Dodano:

- IAM role `deep-research-scheduler-role`,
- inline policy `deep-research-scheduler-policy`,
- EventBridge Scheduler `deep-research-daily-sales`,
- pliki polityk i targetu schedulera w `lambda/deep-research-runner/`.

Parametry:

- region `eu-central-1`,
- `cron(15 7 * * ? *)`,
- timezone `Europe/Warsaw`,
- state `ENABLED`,
- target `deep-research-runner`,
- temat: sprzedaż / GAMAK / Padel Raze / JST / przetargi / dotacje / rynek padla.

Test:

- ręczny invoke po wdrożeniu: `StatusCode=200`,
- zapisano 1 realny sygnał fallback `DEEP_RESEARCH/research_summary_fallback`,
- DynamoDB `notification-signals`: `Count=26`.

Bez zmian:

- brak publicznego endpointu,
- brak automatycznych akcji biznesowych,
- brak dostępu schedulera do sekretu Gemini,
- brak zmian w innych źródłach Notification Hub.

## 2026-05-18 - v1.2 CloudWatch adapter LIVE

Po zgodzie Daniela podłączono zwykłe źródło operacyjne CloudWatch do Notification Hub.

Wybrane źródło:

- CloudWatch alarm `notification-ingest-signal-errors`.

Dodano:

- Lambda `cloudwatch-notification-adapter`,
- IAM role `cloudwatch-notification-adapter-role`,
- inline policy `cloudwatch-notification-adapter-policy`,
- CloudWatch log group `/aws/lambda/cloudwatch-notification-adapter`,
- EventBridge rule `notification-cloudwatch-alarm-state-change`,
- target reguły do adaptera,
- test payload `events/task6-cloudwatch-adapter-invoke.json`.

Test:

- adapter invoke `StatusCode=200`,
- zapisano sygnał `CLOUDWATCH/alarm_state_change`, `URGENT`, `test=true`,
- DynamoDB `notification-signals`: `Count=27`.

Uwagi:

- syntetyczne `PutEvents` z `source=aws.cloudwatch` jest blokowane przez AWS,
- reguła produkcyjna jest włączona i zadziała przy realnej zmianie stanu alarmu,
- nie wymuszono fałszywego stanu alarmu, żeby nie generować zbędnego alertu SNS.
