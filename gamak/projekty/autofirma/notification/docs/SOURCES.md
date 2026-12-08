# SOURCES

Mapa zrodel sygnalow znaleziona w srodowisku GAMAK na 2026-05-18.

| Zrodlo | Jakie sygnaly | Kanal | Typ | Dane wrazliwe | Sekrety | Pierwszy test |
|---|---|---|---|---|---|---|
| MAIL | pending draft, rejected draft, high amount, VIP, auto-archive guard, spike maili, zwykle notyfikacje systemowe z maili | Gmail API -> Pub/Sub -> SQS -> `mail-processor` -> Bedrock/EventBridge | ACTION / URGENT / INFO / NOISE | email, temat, body, kontakty, zalaczniki, linki z tokenami | Gmail OAuth w Secrets Manager | realne sygnaly bez PII + testowe `MAIL/system_notification`, auto-archive tylko po osobnym OK |
| CLOUDCSO | waiting owner decision, accepted/rejected draft, POPRAW loop, STOP gate | DynamoDB, EventBridge test | ACTION / INFO | metadane leadow, drafty | korzysta z MAILE tokenu API, bez wlasnego sekretu | 2 testowe eventy z `cloudcso-decisions` |
| COSTSEC | registry drift, cost anomaly, missing tags, Lambda error, high invocations, secret access issue, no-signal stale, R6 debt | raport markdown, read-only AWS check, reczny event | URGENT / ACTION / INFO | nazwy zasobow, ARN-y, ryzyka, koszty; bez wartosci sekretow | brak wlasnych sekretow dla etapu manualnego | karta #4 `NOTIFICATION` juz istnieje w COSTSEC; wymaga aktualizacji po osobnym TAK |
| CloudWatch i alarmy | Lambda errors, DLQ depth, DDB throttling, API 5xx, Bedrock throttling | CloudWatch Alarm -> EventBridge default bus -> `cloudwatch-notification-adapter` -> Notification Hub | URGENT / ACTION / INFO | nazwy zasobow, log refs | brak nowych sekretow | realna reguła dla `notification-ingest-signal-errors`; test adaptera `CLOUDWATCH/alarm_state_change` |
| Google Analytics / GSC | spadek ruchu, drop pozycji, brak indeksacji, wzrost formularzy | GSC API, GA4 po setupie | INFO / ACTION | URL-e, metryki ruchu | GCP SA / GA OAuth lokalnie | 1 testowy event `ANALYTICS`; GA4 jeszcze TODO |
| Deep Research Gemini | nowy insight rynkowy, konkurencja, przetarg, pomysl contentu | Lambda `deep-research-runner` -> EventBridge | INFO / ACTION | zrodla researchu, notatki biznesowe | `autofirma-deep-research-gemini-api-key` w AWS Secrets Manager | realny invoke Gemini + testowe eventy |
| Feedback ze stron | formularz kontaktowy, opinia, blad formularza, lead z landing page | formularz/mail/webhook future | ACTION / URGENT | imie, email, telefon, tresc zapytania | zalezne od formularza | na start testowy webhook bez PII |
| CRM / sprzedaz / formularze / portale | nowy kontakt, zadanie, deal, przetarg z portalu, follow-up overdue | IndexedDB/local export, mail parser | ACTION / INFO | kontakty, firmy, kwoty, NIP | zalezne od portali | test reczny z referencja do lokalnego CRM |
| Inne systemy z API/webhookami | social, reklamy, finanse, przetargi, raporty | pozniej API/webhook/EventBridge | TBD | zalezne od systemu | Secrets Manager per system | dopiero po karcie COSTSEC systemu |

## Priorytet podpinania

1. MAIL.
2. CLOUDCSO.
3. COSTSEC.
4. CloudWatch.
5. Analytics / GSC / GA4.
6. Deep Research.
7. Feedback ze strony.
8. Reczny webhook testowy.

## Regula dla kolejnych systemow

Kazdy kolejny system AUTOFIRMA musi przejsc przez `docs/SYSTEM_SIGNAL_POLICY.md` zanim dostanie integracje z Notification Hub.

Minimalny wpis w tej tabeli musi odpowiedziec:

- jakie sygnaly wysyla,
- co jest `URGENT`, `ACTION`, `INFO`, `NOISE`,
- czy kanal to EventBridge, webhook, cron/scheduler, API pull czy reczny eksport,
- jakie dane sa wrazliwe,
- czy sa sekrety i gdzie sa zapisane,
- jaki jest koszt i limit,
- jaki jest `dedup_key`,
- kiedy potrzebne jest `TAK` wlasciciela.

Nastepne nowe zrodlo rekomendowane do opisania: `CRM` albo `Analytics`, ale bez API/sekretow zaczynamy od testowego eventu z `test=true` i referencja bez PII.

## COSTSEC -> Notification Hub - status 2026-05-18

Status: **czesciowo gotowe w dokumentacji, bez zmian konfiguracji COSTSEC**.

Co juz istnieje:

- COSTSEC ma karte #4 `NOTIFICATION` w `projekty/autofirma/costsec/docs/SYSTEMY.md`.
- Karta obejmuje pierwotny MVP: EventBridge bus, rule, Lambda ingest, DynamoDB i log group.
- Notification Hub ma aktywne zasoby AWS i 33 sygnaly w DynamoDB wedlug read-only scan.
- Zasoby Notification Hub maja podstawowe tagi `Project=AUTOFIRMA`, `System=NOTIFICATION`, `Env=prod`, `Owner=Daniel`.

Co wymaga aktualizacji w COSTSEC po osobnym `TAK`:

- Deep Research `deep-research-runner`,
- scheduler `deep-research-daily-sales`,
- sekret `autofirma-deep-research-gemini-api-key` jako metadane bez wartosci,
- CloudWatch adapter `cloudwatch-notification-adapter`,
- regule `notification-cloudwatch-alarm-state-change`,
- plan MAIL system notifications,
- lista alarmow i limitow dla huba.

Pierwszy bezpieczny sygnal COSTSEC:

- `COSTSEC/costsec_registry_drift`,
- `category=ACTION`,
- `owner=CTO`,
- `test=true`,
- `raw_payload_ref=costsec://SYSTEMY.md#KARTA-4-NOTIFICATION`.

## MAIL jako zwykle notyfikacje systemowe - projekt 2026-05-18

Status 2026-05-20: **safe sample 20/20 wykonany w hubie, bez wlaczenia nowej archiwizacji**.

Co juz istnieje:

- Gmail OAuth dla 3 skrzynek jest w AWS Secrets Manager.
- Gmail Pub/Sub push trafia do AWS pipeline MAIL.
- `mail-processor` klasyfikuje maile przez reguly i Bedrock Haiku 4.5.
- `mail-processor` umie publikowac bezpieczne eventy do Notification Hub.
- Guardy `VIP` i `HIGH_AMOUNT` chronia przed automatycznym archive.

Nowe typy sygnalow planowane dla MAIL:

| Typ | Przyklad | Kategoria |
|---|---|---|
| `system_notification` | alarm, portal, formularz, faktura z akcja | `URGENT` / `ACTION` |
| `system_notification_review` | notyfikacja z confidence srednim | `ACTION` |
| `classifier_unknown` | mail niejednoznaczny | `ACTION` |
| `transactional_notice` | faktura, awizo, potwierdzenie bez ryzyka | `INFO` |
| `noise_digest` | newslettery i masowe digesty | `NOISE` |

Pierwszy bezpieczny test:

- 20 rekordow probki bez PII opisanych w `docs/MAIL_INTEGRATION.md`,
- testowe eventy do huba tylko z `test: true` - wykonane 2026-05-20,
- zero zmian w Gmail labelach i zero archive bez osobnego `TAK`.

Wynik safe sample 2026-05-20:

- 20 syntetycznych przypadkow,
- `NOTIFICATION=10`, `TRANSACTIONAL=3`, `NOISE=2`, `UNKNOWN=2`, `HUMAN_MESSAGE=3`,
- `URGENT=2`, `ACTION=12`, `INFO=4`, `NOISE=2`,
- DynamoDB `notification-signals`: 20 rekordow `MAIL safe sample:*`,
- nastepny krok: dry-run na realnych metadanych MAIL bez body, labeli i archive.

## Konkretni kandydaci znalezieni w projekcie 2026-05-18

Źródła sprawdzone: `dane/plan.md`, `dane/decyzje.md`, `dane/projekty-status.md`, `dane/warsztaty-s3-s6-status.md`, `projekty/autofirma/README.md`, foldery `projekty/autofirma/cloudcso`, `projekty/autofirma/costsec`, `projekty/autofirma/maile`, `projekty/autofirma/notification` oraz `marki/padel-raze/website/blog/co-to-jest-padel.html`.

| # | Notyfikacja | Skąd ma przyjść | Dlaczego ważna | Rola | Kategoria | Jak pobrać technicznie | Adapter | Wejście do EventBridge | Sekret / OK właściciela |
|---:|---|---|---|---|---|---|---|---|---|
| 1 | Padel Raze Chrzanów: termin dokumentów po dacie | `dane/projekty-status.md` | Termin 2026-05-15 jest starszy niż bieżąca data 2026-05-18, więc temat może być ryzykiem biznesowym albo niezamkniętym follow-upem. | PM / CEO | URGENT | parser statusu projektu albo ręczny publisher | tak | `Source=autofirma.project` | bez sekretu; OK przed automatycznym przypominaniem |
| 2 | MAILE: pending drafty do decyzji | DynamoDB MAILE / status projektu | Drafty bez decyzji blokują odpowiedzi i sprzedaż. | Daniel / CSO | ACTION | query po `mail-drafts` albo metryki MAILE PWA | częściowo gotowe | `Source=autofirma.mail` | Gmail token w Secrets Manager |
| 3 | MAILE: niski acceptance rate draftów | `dane/projekty-status.md`, feedback MAILE | Dużo odrzuconych draftów oznacza, że generator wymaga korekty reguł. | CTO / CSO | ACTION | agregacja `mail-feedback` / raport metryk | tak | `Source=autofirma.mail` | bez nowych sekretów |
| 4 | MAILE: VIP nie powinien znikać w szumie | DDB MAILE, flagi VIP | VIP lub ważny nadawca wymaga ręcznego przeglądu. | Daniel / CSO | ACTION | query po `vip_flag=true` i statusach | częściowo gotowe | `Source=autofirma.mail` | dostęp tylko do tabeli MAILE |
| 5 | MAILE: kwota powyżej progu | DDB MAILE, `high_amount_flag` | To sygnał ochronny przed utratą ważnego wątku finansowego. | CTO / CEO | URGENT | query po `high_amount_flag=true` | częściowo gotowe | `Source=autofirma.mail` | bez nowych sekretów |
| 6 | MAILE: anomalia auto-archive | DDB MAILE / status projektu | Auto-archive może ukrywać rzeczy decyzyjne, jeśli guard pęknie. | CTO | URGENT | porównanie `AUTO_ARCHIVED` z flagami VIP/high amount | tak | `Source=autofirma.mail` | bez nowych sekretów |
| 7 | MAILE: proposed-actions czekają na review | S3 / raporty proposed-actions | System może wygenerować dobre usprawnienia, które giną bez decyzji. | CTO / CEO | ACTION | lista obiektów S3 albo lokalny manifest | tak | `Source=autofirma.mail` | dostęp S3/IAM; OK przed automatycznym apply |
| 8 | Cloud CSO: decyzja właściciela czeka | DynamoDB `cloudcso-decisions` | Lead albo draft sprzedażowy wymaga `TAK`, `POPRAW` albo `NIE`. | Daniel / CSO | ACTION | query po `WAITING_OWNER_DECISION` | częściowo gotowe | `Source=autofirma.cloudcso` | bez nowych sekretów |
| 9 | Cloud CSO: support mylony ze sprzedażą | raport uczenia Cloud CSO | Fałszywe leady marnują uwagę i psują scoring. | CTO / CSO | ACTION | `learning_report.py` lub agregacja statusów rejected | tak | `Source=autofirma.cloudcso` | bez nowych sekretów |
| 10 | Cloud CSO: STOP/POPRAW loop | DDB `cloudcso-decisions` | Powtarzające poprawki pokazują, że reguły są niejasne. | CTO / CSO | ACTION | licznik statusów `OWNER_REJECTED`, `POPRAW`, retry | tak | `Source=autofirma.cloudcso` | bez nowych sekretów |
| 11 | COSTSEC: JWT validation do 2026-05-22 | `dane/projekty-status.md` | Endpoint bez walidacji JWT jest ryzykiem bezpieczeństwa. | CTO | ACTION | parser statusu albo ręczny publisher | tak | `Source=autofirma.costsec` | bez sekretu |
| 12 | COSTSEC: Tryb B przed 2026-06-05 | `projekty/autofirma/README.md` | Przed schedulerem trzeba zrobić manualny raport i decyzję właściciela. | CTO / CEO | ACTION | parser README / task tracker | tak | `Source=autofirma.costsec` | OK właściciela przed schedulerem |
| 13 | COSTSEC: drift inwentarza AWS | `costsec/docs/SYSTEMY.md` i audyty | Liczba Lambd, reguł, bucketów i alarmów może się zmieniać bez aktualizacji kart. | CTO | INFO | porównanie AWS inventory z kartami systemów | tak | `Source=autofirma.costsec` | IAM read-only |
| 14 | CloudWatch: błędy Lambd | CloudWatch Alarms | Błąd Lambdy może zatrzymać MAIL, Cloud CSO albo Notification Hub. | CTO | URGENT | alarm `AWS/Lambda Errors` | nie | `Source=aws.cloudwatch` albo `autofirma.cloudwatch` | bez sekretu |
| 15 | CloudWatch: DLQ depth / zaległości | CloudWatch / SQS | Rosnąca kolejka oznacza, że eventy nie są przetwarzane. | CTO | URGENT | alarm metryki DLQ / SQS | nie albo mały mapper | `Source=aws.cloudwatch` | bez sekretu |
| 16 | Koszty Bedrock / AWS spike | Cost Explorer, Budgets, CloudWatch | Skok kosztów AI lub AWS wymaga decyzji przed końcem miesiąca. | CEO / CTO | ACTION | Cost Explorer API / Budgets alert | tak | `Source=autofirma.costsec` | IAM read-only |
| 17 | Analytics: GA4 Measurement ID nadal TODO | `dane/warsztaty-s3-s6-status.md` | Bez GA4 nie widać ruchu i konwersji na domenach. | CMO / CTO | ACTION | parser statusu, potem GA4 Admin API | tak | `Source=autofirma.analytics` | GA/GCP sekret lub OAuth |
| 18 | GSC: indeksacja artykułu `co-to-jest-padel` | `marki/padel-raze/website/blog/co-to-jest-padel.html` | Artykuł ma canonical i schema, więc powinien być sprawdzany w GSC po publikacji. | CMO / PM | ACTION | GSC URL Inspection / sitemap check | tak | `Source=autofirma.analytics` | klucz GSC poza repo; OK przed API |
| 19 | Website: downtime domen i landingów | domeny GAMAK / marki | Awaria strony może zgubić leady i kampanie. | CTO / CMO | URGENT | HTTP check, CloudWatch Synthetics albo cron po OK | tak | `Source=autofirma.website` | OK właściciela przed schedulerem |
| 20 | Formularze i feedback ze stron | formularze, maile, webhooki | Lead albo zgłoszenie błędu strony może dziś ginąć w mailu. | CSO / CMO | ACTION | webhook formularza albo parser maili | tak | `Source=autofirma.feedback` | sekret webhooka/formularza |
| 21 | Oferty Rajcza / Branio do follow-upu | `dane/projekty-status.md` | Otwarte oferty mogą wymagać ruchu sprzedażowego. | CSO / PM | ACTION | parser statusu / CRM po wdrożeniu | tak | `Source=autofirma.crm` | bez sekretu dla parsera pliku; CRM wymaga sekretu |
| 22 | Meta/Facebook Marketing API app review | `dane/warsztaty-s3-s6-status.md` | App Review może trwać 2-6 tygodni i zablokować reklamy. | CMO / CTO | INFO | parser statusu, później Meta API | tak | `Source=autofirma.analytics` | Meta token, OK właściciela |

## Kandydaci dodani jako testowe eventy

Wysłane do EventBridge 2026-05-18:

- `PROJECT_STATUS/deadline_risk` dla Chrzanowa.
- `MAIL/draft_quality` dla niskiego acceptance rate draftów.
- `CLOUDCSO/learning_pattern` dla supportu mylonego ze sprzedażą.
- `ANALYTICS/gsc_indexing_check` dla `marki/padel-raze/website/blog/co-to-jest-padel.html`.
- `COSTSEC/security_deadline` dla JWT validation do 2026-05-22.

## Deep Research Gemini/Grok - status 2026-05-18

Status: **realny runner działa na żądanie**.

Decyzja właściciela po teście:

- wybrany dostawca: **Gemini**,
- Grok/xAI: odłożony,
- realne uruchomienie: działa ręcznie przez Lambdę `deep-research-runner`,
- scheduler: nadal wyłączony, wymaga osobnego OK.

Sprawdzone miejsca:

- AWS Secrets Manager `eu-central-1`: sekret Gemini istnieje,
- `docs/api-inventory.md`: status `SECRET_READY`, Lambda `deep-research-runner` ma status `LIVE`,
- realny invoke Gemini zapisuje sygnały do Notification Hub,
- wartości sekretu nie ma w plikach projektu ani logach.

Rekomendowany pierwszy temat realnego researchu:

- **Nowe szanse sprzedażowe i tematy decyzyjne dla GAMAK/Padel Raze/JST**.

Proponowane sygnały:

| Sygnał | Kategoria | Właściciel | Powód |
|---|---|---|---|
| Nowy przetarg / zapowiedź zakupowa JST pasująca do Padel Raze, nawierzchni albo lodowisk | ACTION | CSO / PM | może przejść do oferty lub obserwacji |
| Zmiana w programach finansowania infrastruktury sportowej | ACTION | CEO / CMO | wpływa na sprzedaż, content i timing ofert |
| Ryzyko technologiczne lub kosztowe dla AUTOFIRMA | ACTION | CTO | może wymagać decyzji zanim system urośnie |
| Pomysł na lead magnet dla JST | INFO | CMO / CSO | zasila marketing i sprzedaż |
| Temat na LinkedIn / blog wynikający z rynku | INFO | CMO | zasila content bez szumu |
| Źródło niskiej jakości albo powtarzalny news bez wpływu na decyzję | NOISE | CTO | zostaje policzony, ale nie dominuje przeglądu |

Proponowana częstotliwość:

- na start: **na żądanie**,
- po 3 ręcznych testach: **raz dziennie rano**,
- scheduler produkcyjny tylko po osobnym `TAK`.

Szacowany koszt:

- EventBridge + Lambda + DynamoDB: groszowy przy kilku wywołaniach dziennie,
- Gemini/Grok API: zależny od modelu i liczby tokenów; przed realnym uruchomieniem trzeba potwierdzić cennik i limit miesięczny,
- proponowany limit bezpieczeństwa: niski budżet startowy i alarm kosztowy.

Sekret potrzebny w AWS Secrets Manager:

- Gemini: `autofirma-deep-research-gemini-api-key`.

Co wdrożono po osobnym `TAK`:

- Lambda `deep-research-runner`,
- IAM role z `secretsmanager:GetSecretValue` tylko do jednego sekretu,
- `events:PutEvents` tylko do `autofirma-notification-hub-prod`,
- log group z retencją 14 dni,
- brak zapisu pełnych odpowiedzi modelu do logów i huba.

Co nadal wymaga osobnego `TAK`:

- EventBridge schedule `deep-research-daily`,
- budżet/limit po stronie Google AI/GCP,
- dopracowanie parsera, żeby usuwał fallback testowy z przeglądu właściciela.

## CloudWatch alarmy - status 2026-05-18

Status: **adapter działa, reguła produkcyjna jest włączona dla jednego alarmu**.

Wybrane źródło:

- CloudWatch alarm `notification-ingest-signal-errors`.

Dlaczego to źródło:

- nie wymaga nowych sekretów,
- daje szybki sygnał operacyjny, gdy ingest Notification Hub zacznie generować błędy,
- pokazuje, że Hub przyjmuje zwykłe notyfikacje operacyjne, nie tylko Deep Research.

Przepływ:

```text
CloudWatch Alarm State Change
        -> EventBridge default bus
        -> rule notification-cloudwatch-alarm-state-change
        -> Lambda cloudwatch-notification-adapter
        -> EventBridge bus autofirma-notification-hub-prod
        -> Lambda notification-ingest-signal
        -> DynamoDB notification-signals
```

Zasoby:

- Lambda `cloudwatch-notification-adapter`,
- IAM role `cloudwatch-notification-adapter-role`,
- CloudWatch log group `/aws/lambda/cloudwatch-notification-adapter`,
- EventBridge rule `notification-cloudwatch-alarm-state-change`.

Uprawnienia:

- adapter ma `events:PutEvents` tylko do `autofirma-notification-hub-prod`,
- adapter ma logi tylko do własnej grupy logów,
- adapter nie ma dostępu do Secrets Manager ani DynamoDB.

Test:

- AWS odrzuca syntetyczne `PutEvents` ze źródłem `aws.cloudwatch`, bo to źródło usługowe,
- nie przestawiano realnego alarmu na `ALARM`, żeby nie wysyłać niepotrzebnego alertu SNS,
- test wykonano bezpiecznie przez bezpośredni invoke adaptera payloadem CloudWatch,
- wynik: `CLOUDWATCH/alarm_state_change`, `URGENT`, `test=true`, zapisany w DynamoDB.
