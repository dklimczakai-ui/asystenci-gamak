# SIGNAL_BATCH

## 2026-05-18 - MAIL system notification test batch

Cel: pokazac, jak zwykle maile-systemowe beda wchodzic do Notification Hub bez kopiowania PII i bez zmiany skrzynki.

Status: wyslano 6 testowych eventow do EventBridge `autofirma-notification-hub-prod`. Wszystkie maja `test: true` i `raw_payload_ref=sample://...`.

Wynik `PutEvents`: `FailedEntryCount=0`.

Sygnały:

| Source type | Kategoria | Tytul |
|---|---|---|
| `system_notification` | `ACTION` | `MAIL: alert kosztowy z maila-systemu` |
| `system_notification` | `ACTION` | `MAIL: portal zakupowy zmienil termin` |
| `system_notification` | `ACTION` | `MAIL: faktura lub proforma do kontroli` |
| `system_notification_review` | `ACTION` | `MAIL: powiadomienie z formularza kontaktowego` |
| `transactional_notice` | `INFO` | `MAIL: awizo lub potwierdzenie bez decyzji` |
| `classifier_unknown` | `ACTION` | `MAIL: niejednoznaczna notyfikacja do poprawy regul` |

Granice testu:

- brak etykiet Gmail,
- brak archiwizacji,
- brak IAM changes,
- brak nowych sekretow,
- brak tresci maili, nadawcow, tematow prywatnych i zalacznikow.

Plan pierwszej paczki sygnalow po deployu.

Status: wyslane 2026-05-18 przez EventBridge po `TAK` Daniela.

## Paczka v0.1

Minimum: 10 sygnalow z minimum 3 zrodel. Wszystkie pierwsze eventy maja `test: true`, jesli realne zrodlo nie jest jeszcze technicznie podpiete.

| # | source_system | source_type | category | priority | test | Opis |
|---|---|---|---|---:|---|---|
| 1 | MAIL | pending_drafts | ACTION | 80 | true | Kolejka draftow wymaga review w PWA. |
| 2 | MAIL | high_amount_guard | URGENT | 95 | true | Sygnal testowy dla guard `KWOTA >50k`. |
| 3 | MAIL | auto_archive_quality | INFO | 55 | true | Kontrola czy auto-archive nie lapie VIP/high amount. |
| 4 | CLOUDCSO | waiting_owner_decision | ACTION | 85 | true | Decyzja `TAK/POPRAW/NIE` czeka w CSO. |
| 5 | CLOUDCSO | rejected_support_as_sales | INFO | 45 | true | Sygnał strojenia: support mylony ze sprzedaza. |
| 6 | COSTSEC | weekly_secure_finding | ACTION | 75 | true | Otwarte zadanie JWT validation do 2026-05-22. |
| 7 | COSTSEC | r6_debt | INFO | 50 | true | R6 triage kolejnej paczki historycznych TODO. |
| 8 | CLOUDWATCH | lambda_error_alarm_test | URGENT | 90 | true | Testowy alarm bledu Lambdy. |
| 9 | ANALYTICS | ga4_missing | ACTION | 65 | true | GA4 niepodpiete dla domen z listy S5. |
| 10 | DEEP_RESEARCH | research_signal | INFO | 40 | true | Testowy insight z researchu, bez pelnych danych. |

## Wynik

- EventBridge `put-events`: `FailedEntryCount=0`.
- DynamoDB `notification-signals`: 10 rekordow.
- Wszystkie rekordy maja `test=true`.
- Minimum 3 zrodla spelnione: faktycznie 6 zrodel.

## Zrodla w paczce

- MAIL: 3 sygnaly.
- CLOUDCSO: 2 sygnaly.
- COSTSEC: 2 sygnaly.
- CLOUDWATCH: 1 sygnal.
- ANALYTICS: 1 sygnal.
- DEEP_RESEARCH: 1 sygnal.

## Dopisek po integracji realnego MAIL 2026-05-18

Po wlaczeniu publishera w `mail-processor` Hub ma `Count=11`.

Nowy rekord:

- `source_system`: `MAIL`
- `source_type`: `draft_candidate`
- `category`: `ACTION`
- `priority`: `75`
- `test`: `false`
- `raw_payload_ref`: `ddb://mail-emails/...`

Hub nie zapisuje tematu, nadawcy, tresci maila ani zalacznikow.

## Paczka v0.2 - ukryte sygnały w projekcie

Wysłane 2026-05-18 po sprawdzeniu aktualnych plików projektu i potwierdzeniu, że AWS MVP działa.

Plik paczki EventBridge:

- `projekty/autofirma/notification/events/task3-hidden-signals-put-events.json`

Wynik wysyłki:

- EventBridge `put-events`: `FailedEntryCount=0`.
- Liczba wysłanych eventów: `5`.
- DynamoDB `notification-signals` po zapisie: `Count=16`.
- Wszystkie nowe eventy mają `test=true`.

| # | source_system | source_type | category | priority | test | Opis |
|---:|---|---|---|---:|---|---|
| 1 | PROJECT_STATUS | deadline_risk | URGENT | 92 | true | Chrzanów ma termin dokumentów zapisany na 2026-05-15, czyli przed datą przeglądu 2026-05-18. |
| 2 | MAIL | draft_quality | ACTION | 78 | true | Metryki MAILE pokazują niski acceptance rate draftów. |
| 3 | CLOUDCSO | learning_pattern | ACTION | 74 | true | Cloud CSO ma wzorzec mylenia supportu ze sprzedażą. |
| 4 | ANALYTICS | gsc_indexing_check | ACTION | 63 | true | Artykuł `co-to-jest-padel.html` powinien trafić do GSC/SEO checku. |
| 5 | COSTSEC | security_deadline | ACTION | 86 | true | JWT validation ma deadline 2026-05-22. |

Źródła w paczce:

- PROJECT_STATUS: 1.
- MAIL: 1.
- CLOUDCSO: 1.
- ANALYTICS: 1.
- COSTSEC: 1.

Granice:

- nie pobrano pełnych payloadów,
- nie zapisano sekretów,
- nie uruchomiono produkcyjnego schedulera,
- nie zapisano `reviewed_at`, bo to wymaga faktycznego przeglądu przez właściciela albo jawnej komendy.

## Paczka v0.3 - Deep Research test

Wysłane 2026-05-18 po sprawdzeniu, że nie ma potwierdzonego sekretu Gemini/Grok w AWS Secrets Manager.

Status: testowo, bez realnego wywołania Gemini/Grok.

Plik paczki EventBridge:

- `projekty/autofirma/notification/events/task4-deep-research-test-put-events.json`

Wynik wysyłki:

- EventBridge `put-events`: `FailedEntryCount=0`.
- Liczba wysłanych eventów: `4`.
- DynamoDB `notification-signals` po zapisie: `Count=20`.
- Wszystkie nowe eventy mają `test=true`.

| # | source_system | source_type | category | priority | test | Opis |
|---:|---|---|---|---:|---|---|
| 1 | DEEP_RESEARCH | sales_opportunity_test | ACTION | 78 | true | Monitoring BZP/UZP pod Padel Raze i infrastrukturę sportową JST. |
| 2 | DEEP_RESEARCH | content_idea_test | INFO | 45 | true | Tematy LinkedIn dla infrastruktury sportowej. |
| 3 | DEEP_RESEARCH | owner_decision_test | ACTION | 82 | true | Brak sekretu Gemini/Grok blokuje realny cloud research. |
| 4 | DEEP_RESEARCH | lead_magnet_test | INFO | 58 | true | Pomysł na lead magnet dla JST. |

Brak realnego API:

- nie znaleziono sekretu Gemini/Grok w AWS Secrets Manager,
- nie znaleziono lokalnej zmiennej środowiskowej o nazwie wskazującej na Gemini/Grok,
- nie przenoszono żadnych credentials,
- nie tworzono sekretu,
- nie wdrażano Lambdy `deep-research-runner`,
- nie włączano schedulera.

## Paczka v0.4 - wybór Gemini

Wysłane 2026-05-18 po decyzji Daniela: `tak gemini`.

Status: testowo, bez realnego wywołania Gemini.

Plik paczki EventBridge:

- `projekty/autofirma/notification/events/task4-gemini-provider-selected-put-events.json`

Event:

- `DEEP_RESEARCH/provider_selected`,
- kategoria: `ACTION`,
- priorytet: `84`,
- `test=true`,
- znaczenie: Gemini wybrany jako provider, ale brakuje sekretu `autofirma-deep-research-gemini-api-key`.

## Paczka v0.5 - realny Deep Research Gemini

Wykonane 2026-05-18 po zgodzie: `TAK wdroż Deep Research runner`.

Status: realne wywołanie Gemini z chmury, bez schedulera.

Pliki:

- Lambda: `projekty/autofirma/notification/lambda/deep-research-runner/lambda_function.py`
- Payload invoke: `projekty/autofirma/notification/events/task4-deep-research-real-invoke.json`

Wynik:

- Lambda `deep-research-runner`: LIVE,
- model: `gemini-2.5-flash`,
- sekret: `autofirma-deep-research-gemini-api-key`,
- EventBridge: sygnały wysłane do `autofirma-notification-hub-prod`,
- DynamoDB `notification-signals` po teście: `Count=25`.

Pierwsze próby:

- pierwsze 2 invoke dotarły do Gemini, ale parser odrzucił odpowiedź przez niepoprawny JSON z modelu,
- poprawiono parser i dodano krok naprawy/fallback,
- jedno realne fallback `DEEP_RESEARCH/research_summary_fallback` zostało zapisane jako `ACTION`, `test=false`,
- końcowy realny invoke zapisał 3 właściwe sygnały `test=false`.

Końcowe realne sygnały:

| # | source_system | source_type | category | test | Tytuł |
|---:|---|---|---|---|---|
| 1 | DEEP_RESEARCH | `market_analysis, grant_program` | ACTION | false | Dynamiczny rozwój rynku padla w Polsce i dotacje MSiT na korty |
| 2 | DEEP_RESEARCH | `competitor_analysis, tech_blog` | INFO | false | Nowe technologie w zarządzaniu obiektami sportowymi u konkurencji |
| 3 | DEEP_RESEARCH | `customer_feedback, social_media` | ACTION | false | Wzrost zainteresowania zajęciami grupowymi i eventami sportowymi |

Koszt:

- AWS Lambda/EventBridge/DynamoDB: niski, pojedyncze invoke i kilka eventów,
- Gemini: naliczone realne wywołania API dla testu; dokładny koszt do sprawdzenia w Google AI/GCP billing.

## Paczka v0.6 - zwykła notyfikacja operacyjna CloudWatch

Wykonane 2026-05-18 po zgodzie: `TAK wdroż CloudWatch adapter`.

Wybrane źródło: CloudWatch alarm `notification-ingest-signal-errors`.

Status: realna integracja produkcyjnej reguły + testowy sygnał adaptera.

Zasoby wdrożone:

- Lambda `cloudwatch-notification-adapter`,
- IAM role `cloudwatch-notification-adapter-role`,
- inline policy `cloudwatch-notification-adapter-policy`,
- CloudWatch log group `/aws/lambda/cloudwatch-notification-adapter`, retencja 14 dni,
- EventBridge rule `notification-cloudwatch-alarm-state-change`,
- target reguły: `cloudwatch-notification-adapter`.

Test:

- realny alarm `notification-ingest-signal-errors` istnieje i ma stan `OK`,
- AWS nie pozwala wysłać custom `PutEvents` ze źródłem `aws.cloudwatch`,
- nie wymuszono stanu `ALARM` na prawdziwym alarmie, żeby nie generować fałszywego alertu,
- adapter przetestowano bezpośrednim invoke payloadem CloudWatch,
- adapter wysłał sygnał do `autofirma-notification-hub-prod`,
- DynamoDB `notification-signals` po teście: `Count=27`.

Sygnał testowy:

| source_system | source_type | category | priority | test | Tytuł |
|---|---|---|---:|---|---|
| CLOUDWATCH | alarm_state_change | URGENT | 90 | true | CloudWatch: notification-ingest-signal-errors -> ALARM |

Granice:

- adapter nie ma sekretów,
- adapter nie czyta DynamoDB,
- reguła obejmuje tylko alarm `notification-ingest-signal-errors`,
- rozszerzenie na kolejne alarmy wymaga osobnej decyzji o zakresie.
# SIGNAL_BATCH

## 2026-05-20 - MAIL system notifications safe sample

Cel: przetestowac zwykle notyfikacje mailowe bez czytania realnej skrzynki, bez PII i bez automatycznej archiwizacji.

Zrodlo: `MAIL`.

Tryb: `test=true`.

Artefakty:

- `projekty/autofirma/notification/scripts/mail_system_notifications_safe_sample.py`,
- `projekty/autofirma/notification/events/mail-system-notifications-safe-sample.json`,
- `projekty/autofirma/notification/events/mail-system-notifications-safe-sample-put-events-1.json`,
- `projekty/autofirma/notification/events/mail-system-notifications-safe-sample-put-events-2.json`.

Wynik:

- wyslano 20 eventow testowych do EventBridge,
- EventBridge: `FailedEntryCount=0` dla obu paczek,
- DynamoDB: 20 rekordow `MAIL safe sample:*`,
- `notification-signals` po tescie: 98 rekordow.

Klasy:

| Klasa MAIL | Liczba |
|---|---:|
| `NOTIFICATION` | 10 |
| `TRANSACTIONAL` | 3 |
| `NOISE` | 2 |
| `UNKNOWN` | 2 |
| `HUMAN_MESSAGE` | 3 |

Kategorie w Hubie:

| Kategoria | Liczba |
|---|---:|
| `URGENT` | 2 |
| `ACTION` | 12 |
| `INFO` | 4 |
| `NOISE` | 2 |

Typy `source_type`:

- `system_notification`,
- `system_notification_review`,
- `classifier_unknown`,
- `transactional_notice`,
- `noise_digest`,
- `human_message_guard`.

Granice:

- brak realnych tematow, nadawcow, body i zalacznikow,
- brak zmian Gmail label,
- brak archive,
- brak nowych sekretow,
- brak zmian IAM,
- brak deployu produkcyjnego `mail-processor`.

Nastepny krok: dry-run na realnych metadanych MAIL bez body i bez akcji na skrzynce.
