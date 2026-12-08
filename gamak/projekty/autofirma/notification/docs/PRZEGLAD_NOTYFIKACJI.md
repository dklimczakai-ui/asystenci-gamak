# PRZEGLAD_NOTYFIKACJI

Ten dokument jest samodzielnym promptem operacyjnym dla komendy `sprawdz notyfikacje`.

## Lista warsztatowa 2026-05-18

Odczyt read-only z DynamoDB `notification-signals`, region `eu-central-1`.

Stan tabeli:

- rekordy lacznie: `34`,
- rekordy realne: `6`,
- rekordy testowe: `28`,
- typy notyfikacji realnych: `5`,
- typy notyfikacji testowych: `26`,
- kategorie: `URGENT=4`, `ACTION=22`, `INFO=8`, `NOISE=0`.

### W systemie teraz

| Nazwa notyfikacji | Zrodlo | Kategoria | Wlasciciel / rola | Status | Nastepny krok |
|---|---|---:|---|---|---|
| `draft_candidate` | MAIL | ACTION | Daniel | dziala | Sprawdzic draft w systemie MAIL i zdecydowac, czy wyslac. |
| `market_analysis, grant_program` | DEEP_RESEARCH | ACTION | CEO | dziala | Oceniac szanse rynkowe i dotacyjne jako decyzje wlascicielskie. |
| `customer_feedback, social_media` | DEEP_RESEARCH | ACTION | CMO | dziala | Zamieniac feedback i sygnaly z sociali na zadania marketingowe. |
| `competitor_analysis, tech_blog` | DEEP_RESEARCH | INFO | CTO | dziala | Monitorowac inspiracje technologiczne i ruchy konkurencji. |
| `research_summary_fallback` | DEEP_RESEARCH | ACTION | CTO/CMO | dziala, ale wymaga poprawy parsera | Dopracowac prompt/parser Gemini, zeby sygnaly byly bardziej strukturalne. |

### W systemie testowo

| Nazwa notyfikacji | Zrodlo | Kategoria | Wlasciciel / rola | Status | Nastepny krok |
|---|---|---:|---|---|---|
| `ga4_missing` | ANALYTICS | ACTION | Daniel | test | Podac realny dostep albo zakres GA4/GSC. |
| `gsc_indexing_check` | ANALYTICS | ACTION | CMO/PM | test | Podpiac realny raport indeksacji po decyzji wlasciciela. |
| `waiting_owner_decision` | CLOUDCSO | ACTION | Daniel | test | Spiac z realnymi decyzjami sprzedazowymi CSO. |
| `learning_pattern` | CLOUDCSO | ACTION | CTO/CSO | test | Uzyc do uczenia regul routingowych. |
| `support_false_positive` | CLOUDCSO | INFO | CSO | test | Doprecyzowac reguly odfiltrowania nie-sprzedazy. |
| `alarm_state_change` | CLOUDWATCH | URGENT | CTO | test | Podlaczyc realne alarmy krytycznych Lambd i kolejek. |
| `lambda_error_alarm_test` | CLOUDWATCH | URGENT | CTO | test | Utrzymac jako wzorzec testu alarmu. |
| `costsec_registry_drift` | COSTSEC | ACTION | CTO | test | Zmienic w realny audyt driftu rejestru COSTSEC. |
| `security_deadline` | COSTSEC | ACTION | CTO | test | Podlaczyc do realnych deadline'ow bezpieczenstwa. |
| `weekly_secure_finding` | COSTSEC | ACTION | CTO | test | Zrobic publisher wynikow audytu COSTSEC. |
| `r6_debt` | COSTSEC | INFO | COSTSEC | test | Przeniesc do realnego raportu dlugu technicznego. |
| `pending_drafts` | MAIL | ACTION | Daniel | test | Spiac z realna liczba draftow w MAIL. |
| `high_amount_guard` | MAIL | URGENT | CTO | test | Przetestowac na bezpiecznej probce bez PII. |
| `auto_archive_quality` | MAIL | INFO | CTO | test | Mierzyc skutecznosc automatycznej archiwizacji przed wlaczeniem. |
| `draft_quality` | MAIL | ACTION | CTO/CSO | test | Dodac scoring jakosci draftow. |
| `system_notification` | MAIL | ACTION | CTO/CEO/PM | test | Zrobic klasyfikator Bedrock dla maili-systemowych. |
| `system_notification_review` | MAIL | ACTION | CSO | test | Uzyc jako kolejka przegladu maili-systemowych. |
| `transactional_notice` | MAIL | INFO | MAIL | test | Wydzielic faktury, portale i potwierdzenia jako bezpieczne sygnaly. |
| `classifier_unknown` | MAIL | ACTION | CTO | test | Zbierac przypadki do poprawy regul. |
| `deadline_risk` | PROJECT_STATUS | URGENT | PM/CEO | test | Podlaczyc realne statusy projektow. |
| `sales_opportunity_test` | DEEP_RESEARCH | ACTION | CSO/PM | test | Zamienic w realne tematy researchu sprzedazowego. |
| `content_idea_test` | DEEP_RESEARCH | INFO | CMO | test | Uzyc do kalendarza contentu. |
| `owner_decision_test` | DEEP_RESEARCH | ACTION | CTO/Daniel | test | Pokazywac decyzje wlascicielskie po researchu. |
| `lead_magnet_test` | DEEP_RESEARCH | INFO | CMO/CSO | test | Wybrac realny lead magnet do testu. |
| `provider_selected` | DEEP_RESEARCH | ACTION | CTO/Daniel | test | Trzymac jako decyzje o providerze AI. |
| `research_signal` | DEEP_RESEARCH | INFO | CTO | test | Utrzymac jako neutralny format testowy. |

### Na road mapie

| Nazwa | Zrodlo | Kategoria | Wlasciciel / rola | Status | Nastepny krok |
|---|---|---:|---|---|---|
| Klasyfikator maili-systemowych | MAIL | ACTION | CTO | plan | Test na bezpiecznej probce minimum 20 maili. |
| Publisher audytow COSTSEC | COSTSEC | ACTION | CTO/COSTSEC | plan | Ustalic format batch i sygnaly do EventBridge. |
| Alarmy z innych systemow | CloudWatch | URGENT | CTO | plan | Wybrac krytyczne Lambdy, schedulery i integracje. |
| GA4/GSC/Analytics | ANALYTICS | ACTION | CMO/PM | brak dostepu | Potwierdzic API, wlasnosc i zakres danych. |
| CRM i formularze sprzedazowe | CRM | ACTION | CSO | brak dostepu | Wskazac system CRM/formularzy i typy leadow. |
| Feedback ze stron | FEEDBACK | ACTION | CMO/PM | brak dostepu | Dodac webhook albo reczny eksport pierwszej probki. |
| `reviewed_at` i statusy | NOTIFICATION | INFO | CTO | plan | Wlaczyc dopiero, gdy user powie, ze oznaczamy przeglad. |
| Raport tygodniowy wlasciciela | NOTIFICATION | INFO | CEO/CTO | plan | Osobne `TAK` na czestotliwosc i kanal. |
| EventBridge Archive albo S3 export | AWS | INFO | CTO/COSTSEC | plan opcjonalny | Tylko po osobnym `TAK`, jesli potrzebny replay albo cold storage. |

### Braki do podlaczenia

- Realne dostepy do Analytics/GA4/GSC nie sa potwierdzone w dokumentacji huba.
- CRM i formularze sprzedazowe nie maja jeszcze wskazanego API, webhooka ani sekretu.
- MAIL ma dzialajace sygnaly, ale nie ma jeszcze wlaczonej pelnej automatycznej klasyfikacji maili-systemowych.
- COSTSEC ma widocznosc huba i testowy sygnal, ale publisher audytow do EventBridge jest jeszcze planem.
- `reviewed_at` nie jest zapisywany automatycznie przy samym odczycie; to wymaga jawnej decyzji operacyjnej.

### Nastepne najlepsze zrodlo do automatyzacji

Najwieksza wartosc operacyjna: MAIL jako pelna automatyczna klasyfikacja maili-systemowych, bo od razu zmniejsza prace w skrzynce i zamienia faktury, alerty, portale oraz powiadomienia narzedzi w sygnaly.

Nastepne nowe zrodlo zewnetrzne: Analytics/GSC/GA4, bo juz istnieja testowe typy `ga4_missing` i `gsc_indexing_check`, ale brakuje realnego dostepu i zakresu danych.

## Cel funkcji

Funkcja `sprawdz notyfikacje` sluzy do szybkiego przegladu chmurowej pamieci Notification Hub. Zrodlem prawdy jest DynamoDB `notification-signals` w projekcie `PROJEKTY/AUTOFIRMA/NOTIFICATION/`.

Nie wolno udawac dzialania systemu. Jesli DynamoDB, EventBridge albo Lambda ingest nie dziala, CTO albo PM ma powiedziec czego brakuje i wrocic do uruchomienia minimalnego huba.

## Jak CTO uruchamia funkcje

User pisze:

```text
@cto sprawdz notyfikacje
```

albo:

```text
sprawdz notyfikacje
```

CTO wykonuje:

1. Czyta `projekty/autofirma/costsec/docs/CLOUD_SAFETY.md`.
2. Czyta `projekty/autofirma/costsec/docs/ZASADY.md`, jesli zadanie dotyka cloud albo danych.
3. Czyta `projekty/autofirma/notification/docs/KLASYFIKACJA.md`.
4. Sprawdza, czy tabela `notification-signals` istnieje w `eu-central-1`.
5. Robi read-only odczyt z DynamoDB.
6. Nie pobiera pelnych payloadow zrodlowych.
7. Nie zapisuje `reviewed_at`, dopoki user nie powie, ze oznaczamy jako sprawdzone.

## Jak product manager uruchamia funkcje

User pisze:

```text
@pm sprawdz notyfikacje
```

albo w rozmowie z PM:

```text
sprawdz notyfikacje
```

PM wykonuje ten sam odczyt Notification Hub, ale interpretuje wyniki produktowo:

- ktore sygnaly dotycza decyzji wlasciciela,
- ktore dotycza roadmapy,
- ktore dotycza ryzyk produktu, dostawcow, przetargow albo metryk,
- ktore trzeba przekazac do CTO, CSO, COSTSEC albo CEO.

PM nie wymysla sygnalow i nie dopisuje danych produktowych, ktorych nie ma w rekordach.

## Minimalna komenda read-only

```powershell
aws dynamodb scan --table-name notification-signals --region eu-central-1 --output json
```

Wersja docelowa moze zostac zastapiona skryptem read-only, ale zasada zostaje ta sama: odczyt metadanych, bez sekretow, bez payloadow prywatnych.

## Co trafia do URGENT

`URGENT` to rzeczy wymagajace reakcji teraz albo tego samego dnia:

- awaria Lambdy, API albo ingestu,
- alert kosztowy albo bezpieczenstwa,
- mail z wysoka kwota albo wysokim ryzykiem automatyzacji,
- termin, ktory moze zaraz zostac przekroczony,
- decyzja wlasciciela blokujaca pilny proces.

W przegladzie `URGENT` pokazujemy jako pierwsze.

## Co trafia do ACTION

`ACTION` to rzeczy do decyzji albo pracy dzis:

- draft maila do review,
- decyzja Cloud CSO `TAK/POPRAW/NIE`,
- zadanie COSTSEC do wykonania,
- brak konfiguracji, ktory blokuje integracje,
- analiza, ktora wymaga jednego ruchu wlasciciela.

## Co trafia do INFO

`INFO` to rzeczy do swiadomosci:

- kontrola jakosci,
- uczenie systemu,
- research bez natychmiastowej akcji,
- dlug techniczny bez dzisiejszego terminu,
- status integracji.

## Co jest NOISE

`NOISE` to:

- false positive,
- dubel,
- test filtra,
- sygnal bez wartosci decyzyjnej,
- powtarzalny spam z jednego zrodla.

## Jak pokazujemy odfiltrowany szum

Domyslnie pokazujemy tylko liczbe:

```text
NOISE: 0 odfiltrowanych
```

Jesli szum istnieje:

```text
NOISE: 7 odfiltrowanych
Najczestszy szum: MAIL/newsletter_digest - 5 sygnalow
```

Szczegoly szumu pokazujemy dopiero po prosbie:

```text
pokaz szum
```

## Jak pokazujemy propozycje ulepszen systemow

Propozycje ulepszen wynikaja tylko z przeczytanych sygnalow.

Format:

```text
Ulepszenia systemow:
- MAIL: [konkretna zmiana wynikajaca z sygnalow]
- CLOUDCSO: [konkretna zmiana wynikajaca z sygnalow]
- COSTSEC: [konkretna zmiana wynikajaca z sygnalow]
```

Nie dodajemy propozycji dla systemu, ktory nie wystapil w odczycie.

## Kiedy warto robic przeglad cykliczny

Rekomendowany rytm bez automatyzacji:

- rano: raz dziennie przed praca operacyjna,
- po wiekszym deployu,
- po odpaleniu nowego zrodla sygnalow,
- przed zamknieciem dnia, jesli w hubie sa `URGENT` albo `ACTION`.

Automatyczny raport poranny albo badge wymaga osobnego OK, bo oznacza scheduler albo cykliczny odczyt.

## reviewed_at

Domyslnie `sprawdz notyfikacje` jest read-only.

`reviewed_at` zapisujemy tylko po jawnym poleceniu:

```text
oznacz jako sprawdzone
```

albo:

```text
oznacz URGENT jako sprawdzone
```

Wtedy aktualizujemy rekord:

- `reviewed_at` = aktualny czas UTC ISO,
- `status` = `REVIEWED`, chyba ze user wskaze inny status.

Nie zapisujemy `reviewed_at` tylko dlatego, ze asystent odczytal DynamoDB.

## Co robimy, jesli nikt nie sprawdza notyfikacji

W MVP hub nie eskaluje biznesowo sam. Jesli nikt nie sprawdza notyfikacji:

1. Rekordy zostaja w DynamoDB do TTL.
2. `URGENT` i `ACTION` moga sie zestarzec.
3. Przy kolejnym przegladzie pokazujemy `stare niesprawdzone`.
4. Jesli stare `URGENT` albo `ACTION` powtarzaja sie, rekomendujemy osobna decyzje: poranny raport, badge albo eskalacja.

Progi starzenia:

- `URGENT`: stare po 4 godzinach jako `NEW`.
- `ACTION`: stare po 24 godzinach jako `NEW`.
- `INFO`: stare po 7 dniach jako `NEW`.

## Format odpowiedzi

```text
Notification Hub - przeglad:
- Przeczytane sygnaly: X
- Realne: X
- Testowe: X
- NEW: X
- URGENT: X
- ACTION: X
- INFO: X
- NOISE: X odfiltrowanych
- Stare niesprawdzone: TAK/NIE

URGENT:
1. [source/type] title - suggested_action

ACTION:
1. [source/type] title - suggested_action

INFO:
1. [source/type] title

Najwazniejszy wzorzec:
- ...

Pytanie do wlasciciela:
- ...

Ulepszenia systemow:
- ...
```

## Pierwszy przeglad 2026-05-18

Odczyt z DynamoDB `notification-signals`, region `eu-central-1`.

Wynik:

- przeczytane sygnaly: `11`,
- realne sygnaly: `1`,
- testowe sygnaly: `10`,
- `NEW`: `11`,
- `URGENT`: `2`,
- `ACTION`: `5`,
- `INFO`: `4`,
- `NOISE`: `0`,
- stare niesprawdzone: `NIE`.

### URGENT

1. `[MAIL/high_amount_guard] Guard kwoty powyzej progu` - zweryfikowac guard MAILE `high_amount_flag -> never auto-archive`. `test=true`.
2. `[CLOUDWATCH/lambda_error_alarm_test] Testowy alarm bledu Lambdy` - po MVP podpiac realne alarmy CloudWatch do EventBridge. `test=true`.

### ACTION

1. `[CLOUDCSO/waiting_owner_decision] Cloud CSO czeka na decyzje` - sprawdz zakladke CSO w MAILE PWA. `test=true`.
2. `[MAIL/pending_drafts] Drafty mailowe czekaja na decyzje` - otworz MAILE PWA i przejrzyj pending drafty. `test=true`.
3. `[MAIL/draft_candidate] MAIL: draft odpowiedzi gotowy do review` - sprawdz draft w MAILE PWA i wyslij dopiero po jawnej zgodzie wlasciciela. `test=false`.
4. `[COSTSEC/weekly_secure_finding] JWT validation dla mail-notify-receiver` - przygotowac lokalny plan JWT validation bez deployu. `test=true`.
5. `[ANALYTICS/ga4_missing] GA4 nadal do podpiecia` - Daniel zaklada GA4 properties, CTO wstawia tagi po otrzymaniu ID. `test=true`.

### INFO

1. `[MAIL/auto_archive_quality] Kontrola jakosci auto-archive`.
2. `[CLOUDCSO/support_false_positive] Support mylony ze sprzedaza`.
3. `[COSTSEC/r6_debt] Kolejny R6 triage`.
4. `[DEEP_RESEARCH/research_signal] Testowy insight z researchu`.

### Najwazniejszy powtarzalny wzorzec

Najwazniejszy wzorzec: MAIL i CLOUDCSO tworza kolejke decyzji wlasciciela. Hub zaczyna dzialac jako miejsce do przegladu decyzji, nie tylko jako techniczny log.

### Jedno pytanie do wlasciciela

Czy najpierw obsluzyc realny sygnal `MAIL/draft_candidate` w MAILE PWA, czy zostawic go jako `NEW` do kolejnego przegladu?

### Propozycje ulepszen systemow

- MAIL: dodac widoczny licznik draftow `ACTION` w PWA albo w porannym przegladzie, ale scheduler wymaga osobnego OK.
- CLOUDCSO: przy decyzjach `WAITING_OWNER_DECISION` publikowac realne sygnaly z nazwa statusu i bez draftu w payloadzie.
- COSTSEC: przygotowac batch publisher dla wynikow audytu, zeby zadania typu JWT/R6 trafialy do huba bez recznego eventu testowego.
- CloudWatch: podpiac realne alarmy systemow do EventBridge, nie tylko alarm techniczny ingestu.
- Analytics: po dostarczeniu GA4 Measurement IDs publikowac sygnal tylko wtedy, gdy integracja jest niekompletna albo przestala zbierac dane.

## Proponowane dopisanie do roli CTO

Zmiana pliku `dane/cto.md` wymaga osobnego OK wlasciciela. Proponowany wpis:

```text
[8] SPRAWDZ NOTYFIKACJE - Read-only przeglad Notification Hub z DynamoDB `notification-signals`: URGENT, ACTION, INFO, NOISE, wzorzec, pytanie do wlasciciela, ulepszenia systemow.
```

Do reaktywnych protokolow:

```text
- "sprawdz notyfikacje" -> uruchom read-only przeglad Notification Hub wg `projekty/autofirma/notification/docs/PRZEGLAD_NOTYFIKACJI.md`; nie pobieraj pelnych payloadow i nie zapisuj `reviewed_at` bez jawnego OK.
```

## Proponowane dopisanie do roli PM

Zmiana pliku `marki/padel-raze/dane/pm.md` wymaga osobnego OK wlasciciela. Proponowany wpis do skrotow:

```text
| "sprawdz notyfikacje" | -> Read-only przeglad Notification Hub; PM interpretuje sygnaly jako decyzje produktowe, ryzyka, blokery i usprawnienia, bez wymyslania danych. |
```
