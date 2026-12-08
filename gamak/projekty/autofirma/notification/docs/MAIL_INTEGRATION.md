# MAIL_INTEGRATION

## Safe sample 20 maili - wykonane 2026-05-20

Status: **TEST W HUBIE, bez zmian w Gmail**.

Wykonano bezpieczny test 20 syntetycznych przypadkow maili-systemowych. Test nie czytal Gmail, nie pobieral realnych tematow, nadawcow ani tresci maili, nie zmienial etykiet i nie archiwizowal zadnej wiadomosci.

Artefakty:

- skrypt: `projekty/autofirma/notification/scripts/mail_system_notifications_safe_sample.py`,
- raport probki: `projekty/autofirma/notification/events/mail-system-notifications-safe-sample.json`,
- paczki EventBridge: `mail-system-notifications-safe-sample-put-events-1.json`, `mail-system-notifications-safe-sample-put-events-2.json`.

Wynik klasyfikacji probki:

| Metryka | Wynik |
|---|---:|
| Liczba przypadkow | 20 |
| `NOTIFICATION` | 10 |
| `TRANSACTIONAL` | 3 |
| `NOISE` | 2 |
| `UNKNOWN` | 2 |
| `HUMAN_MESSAGE` | 3 |
| `URGENT` | 2 |
| `ACTION` | 12 |
| `INFO` | 4 |
| `NOISE` | 2 |

Wynik EventBridge:

- paczka 1: `FailedEntryCount=0`,
- paczka 2: `FailedEntryCount=0`,
- DynamoDB `notification-signals`: 20 rekordow `MAIL safe sample:*`,
- tabela `notification-signals` po tescie: 98 rekordow.

Typy sygnalow przetestowane w hubie:

- `MAIL/system_notification`,
- `MAIL/system_notification_review`,
- `MAIL/classifier_unknown`,
- `MAIL/transactional_notice`,
- `MAIL/noise_digest`,
- `MAIL/human_message_guard`.

Wnioski:

- format kontraktu dziala dla maili-systemowych,
- `UNKNOWN` trafia jako `ACTION` do poprawy regul,
- `NOISE` jest widoczny jako szum, ale nie jest usuwany,
- `HUMAN_MESSAGE` jest jawnie chroniony przez `human_message_guard`,
- kandydaci `LABEL_AND_ARCHIVE` pozostaja tylko kandydatami; archive wymaga osobnego `TAK`.

Granice:

- brak zmian IAM,
- brak nowych sekretow,
- brak odczytu sekretow,
- brak odczytu realnych maili,
- brak zmian labeli Gmail,
- brak automatycznej archiwizacji,
- brak deployu nowego kodu do `mail-processor`.

Nastepny krok:

1. Przeniesc reguly z safe sample do kontrolowanego modulu klasyfikatora w `mail-processor` albo osobnej Lambdy.
2. Uruchomic tryb `dry_run` na realnych metadanych bez body i bez label/archive.
3. Dopiero po wyniku dry-run zdecydowac, czy wlaczamy etykiety Gmail.

## Status 2026-05-18

MAIL jest juz realnym zrodlem Notification Hub, ale automatyczna zamiana zwyklych maili-systemowych na notyfikacje wymaga jeszcze osobnego adaptera/warstwy klasyfikacji. Obecny `mail-processor` publikuje do huba bezpieczne sygnaly `high_amount_guard`, `vip_message` i `draft_candidate`.

Sprawdzone bez odczytu sekretow i bez tresci maili:

- Gmail OAuth jest w AWS Secrets Manager: `gmail-oauth-d-klimczak-gamak`, `gmail-oauth-klimczak-daniel86`, `gmail-oauth-biuro-gamak`.
- `mail-processor` dziala jako Lambda Python 3.12 w `eu-central-1`.
- `mail-emails` jest aktywna tabela DynamoDB z ok. 49,5 tys. rekordow.
- `mail-processor` ma klasyfikacje rules + Bedrock Haiku 4.5.
- `mail-processor` ma auto-archive dla `INFO`, `NEWSLETTER`, `TRANSACTIONAL` przy wysokiej pewnosci i guardy `VIP` oraz `HIGH_AMOUNT`.
- Notification Hub `autofirma-notification-hub-prod` i tabela `notification-signals` sa aktywne.

Nie zmieniono sekretow, IAM, etykiet Gmail ani reguly archiwizacji.

## Cel

MAIL ma byc pierwszym realnym zrodlem sygnalow dla Notification Hub.

## Sygnaly startowe

- `pending_drafts` - drafty czekaja na decyzje Daniela.
- `high_amount_guard` - wykryto kwote powyzej progu, nie archiwizowac automatycznie.
- `vip_message` - VIP wymaga review.
- `auto_archive_quality` - kontrola jakosci auto-archive.
- `feedback_pattern` - duzo odrzuconych albo poprawianych draftow.

## Dane wrazliwe

MAIL zawiera PII: email, telefon, NIP, imiona, tresc maili, zalaczniki, tematy i dane firm.

Hub nie kopiuje body maila. Uzywa `raw_payload_ref`, np. `ddb://mail-emails/<id>` albo `ddb://mail-drafts/<id>`.

## Pierwszy test

Trzy eventy testowe:
1. pending draft,
2. high amount guard,
3. auto-archive quality check.

Wszystkie bez PII, z `test: true`.

## Realna integracja LIVE od 2026-05-18

Po decyzji `TAK` Lambda `mail-processor` publikuje bezpieczne metadane do EventBridge bus `autofirma-notification-hub-prod`.

Publikowane typy:

- `high_amount_guard` -> `URGENT`, gdy mail zawiera kwote powyzej progu bezpieczenstwa.
- `vip_message` -> `ACTION`, gdy nadawca jest na VIP whitelist.
- `draft_candidate` -> `ACTION`, gdy MAILE wygenerowaly draft do review.

Zakres danych:

- `raw_payload_ref`: `ddb://mail-emails/<message_id_prefix>`.
- Brak tematu maila.
- Brak nadawcy.
- Brak body maila.
- Brak zalacznikow.

Uprawnienie IAM:

- `mail-processor-role` ma `events:PutEvents` tylko do `arn:aws:events:eu-central-1:098456445101:event-bus/autofirma-notification-hub-prod`.

Rollback:

1. Ustawic env `NOTIFICATION_EVENTS_ENABLED=off` w Lambda `mail-processor`.
2. Albo cofnac kod z backupu `backup/notification_mail_processor_20260518_104024`.
3. Usunac statement `PublishNotificationHubSignals` z inline policy po osobnej decyzji.

## Projekt: automatyczny mail jako notyfikacja systemowa

Cel: gdy do skrzynki przychodzi mail, ktory jest faktycznie powiadomieniem z systemu, portalu, faktury, alertu, analityki, klienta albo narzedzia, MAIL ma zamienic go w sygnal Notification Hub bez pytania wlasciciela o kazda wiadomosc.

Docelowy przeplyw:

```text
Gmail / Pub/Sub / SQS
        -> Lambda mail-processor
        -> Lambda mail_notification_classifier albo modul w mail-processor
        -> Bedrock Haiku 4.5 klasyfikuje bezpieczny skrot maila
        -> EventBridge bus autofirma-notification-hub-prod
        -> Lambda notification-ingest-signal
        -> DynamoDB notification-signals
        -> opcjonalna etykieta Gmail notification/processed
        -> opcjonalne archive tylko przy wysokim confidence i dozwolonej regule
```

### Klasyfikacja maili

Warstwa MAIL zwraca:

- `mail_signal_class`: `NOTIFICATION`, `HUMAN_MESSAGE`, `TRANSACTIONAL`, `NOISE`, `UNKNOWN`.
- `confidence`: 0.0-1.0.
- `reason`: krotki powod bez PII.
- `notification_category`: `URGENT`, `ACTION`, `INFO`, `NOISE`.
- `mailbox_action`: `KEEP_IN_INBOX`, `LABEL_ONLY`, `LABEL_AND_ARCHIVE`, `LABEL_NOISE`.
- `dedup_key`: stabilny hash mailbox + message id + source type.

Mapowanie do Notification Hub:

| Wynik MAIL | Hub | Akcja na skrzynce |
|---|---|---|
| `NOTIFICATION`, confidence >= 0.92 | sygnal `MAIL/system_notification`, kategoria wg wyniku | etykieta `notification/processed`, archive tylko gdy reguly pozwalaja |
| `NOTIFICATION`, confidence 0.75-0.91 | sygnal `MAIL/system_notification_review` | etykieta, mail zostaje w INBOX |
| `HUMAN_MESSAGE` | brak sygnalu systemowego | mail zostaje w INBOX |
| `TRANSACTIONAL` | sygnal tylko gdy ma kwote, termin, fakture albo decyzje | zgodnie z obecnym guardem auto-archive |
| `UNKNOWN` | sygnal `MAIL/classifier_unknown`, `ACTION` | etykieta `notification/unknown`, mail zostaje w INBOX |
| `NOISE` | sygnal zbiorczy albo licznik `NOISE` | etykieta `notification/noise`, bez usuwania |

### Co jest notyfikacja systemowa

Do `NOTIFICATION` powinny trafic alerty AWS/GCP/GSC/GA4, portale przetargowe, faktury, proformy, formularze, CRM, marketplace, narzedzia SaaS i automatyczne wiadomosci niosace termin, koszt, status albo decyzje.

Do `HUMAN_MESSAGE` powinny zostac normalna korespondencja z klientem, partnerem, rodzina albo wspolpracownikiem, odpowiedzi w watkach handlowych, VIP i maile z kwota powyzej progu.

### Dane wrazliwe

Do Notification Hub nie wolno kopiowac pelnego tematu, nadawcy, body, zalacznikow, NIP, telefonu, adresu, numerow faktur, linkow z tokenami ani wartosci sekretow OAuth/API.

Hub dostaje tylko bezpieczny opis i `raw_payload_ref`, np. `ddb://mail-emails/<message_id_prefix>` albo `sample://mail-system-notification/<id>`.

### Safe sample test przed auto-archive

Przed wlaczeniem automatycznej archiwizacji dla nowych typow maili trzeba uruchomic test na minimum 20 rekordach bez PII. Test nie usuwa i nie archiwizuje maili.

| # | Typ maila | Klasa oczekiwana | Hub | Akcja oczekiwana |
|---:|---|---|---|---|
| 1 | AWS Budget forecast | NOTIFICATION | ACTION | label only |
| 2 | CloudWatch alarm | NOTIFICATION | URGENT | label only |
| 3 | Cost Anomaly alert | NOTIFICATION | ACTION | label only |
| 4 | GSC indexing issue | NOTIFICATION | ACTION | label only |
| 5 | GA4 weekly anomaly | NOTIFICATION | INFO | label only |
| 6 | Platforma zakupowa: zmiana terminu | NOTIFICATION | ACTION | label only |
| 7 | eZamowienia: nowe ogloszenie | NOTIFICATION | ACTION | label only |
| 8 | Faktura z kwota powyzej progu | NOTIFICATION | URGENT | label only, never archive |
| 9 | Proforma bez terminu | TRANSACTIONAL | INFO | label and archive only if high confidence |
| 10 | Awizo paczki | TRANSACTIONAL | INFO | archive allowed |
| 11 | Newsletter narzedzia AI | NOISE albo INFO | NOISE/INFO | no delete |
| 12 | LinkedIn digest | NOISE | NOISE | no delete |
| 13 | Formularz kontaktowy lead | NOTIFICATION | ACTION | label only |
| 14 | Automatyczna odpowiedz klienta z portalu | UNKNOWN | ACTION | keep inbox |
| 15 | Mail od VIP | HUMAN_MESSAGE | brak systemowego | keep inbox |
| 16 | Odpowiedz klienta w watku | HUMAN_MESSAGE | brak systemowego | keep inbox |
| 17 | Zapytanie ofertowe JST | HUMAN_MESSAGE albo NOTIFICATION lead | ACTION | keep inbox |
| 18 | Potwierdzenie platnosci | TRANSACTIONAL | INFO | archive allowed |
| 19 | Alert logowania do SaaS | NOTIFICATION | ACTION | label only |
| 20 | Mail niejednoznaczny | UNKNOWN | ACTION | keep inbox |

Oczekiwany wynik testu: 10-12 `NOTIFICATION`, 5-7 `HUMAN_MESSAGE` albo `UNKNOWN`, 1-3 `NOISE`. Auto-archive tylko dla `TRANSACTIONAL/INFO` z confidence >= 0.92 i bez VIP/HIGH_AMOUNT.

Regula deduplikacji:

```text
MAIL#system_notification#<mailbox_hash>#<message_id_prefix>#<source_kind>
```

Rollback:

1. `NOTIFICATION_EVENTS_ENABLED=off` zatrzymuje publikacje do huba.
2. Flaga `MAIL_NOTIFICATION_CLASSIFIER_ENABLED=off` zatrzymuje nowy klasyfikator.
3. Flaga `MAIL_NOTIFICATION_AUTO_ARCHIVE_ENABLED=off` zatrzymuje archiwizacje bez wycofywania labeli.
4. Etykiety Gmail mozna zdjac batchowo po `notification/processed`, ale usuwanie maili jest zabronione.

Ryzyko blednej archiwizacji: portal lub klient moze wyslac wazna decyzje z adresu automatycznego. Dlatego srednie confidence daje tylko label, VIP i `HIGH_AMOUNT` zawsze zostaja poza auto-archive, a `UNKNOWN` trafia do huba jako `ACTION` do poprawy regul.

### Czego brakuje do wdrozenia automatycznego adaptera

- osobnej decyzji technicznej na nowa Lambde albo zmiane `mail-processor`;
- IAM tylko do `events:PutEvents`, Bedrock invoke i ewentualnie Gmail label/modify w juz istniejacym zakresie;
- potwierdzenia nazw etykiet Gmail: `notification/processed`, `notification/review`, `notification/noise`, `notification/unknown`;
- testu 20 maili na bezpiecznej probce bez PII;
- osobnego `TAK` na jakakolwiek nowa automatyczna archiwizacje.
