# ROADMAP

## Faza 0 - dokumentacja

Status: zamknieta 2026-05-18.

- [x] Struktura dokumentacji.
- [x] Kontrakt sygnalu.
- [x] Mapa zrodel.
- [x] Plan AWS MVP.
- [x] Deploy po osobnym TAK.

## Faza 1 - AWS MVP

- [x] EventBridge bus `autofirma-notification-hub-prod`.
- [x] Rule `notification-signal-received`.
- [x] Lambda `notification-ingest-signal`.
- [x] DynamoDB `notification-signals`.
- [x] Test 10 sygnalow z minimum 3 zrodel.
- [x] Komenda operacyjna `@cto sprawdz notyfikacje` jako read-only DynamoDB query.
- [x] Prosta lista notyfikacji warsztatowych zapisana w `docs/PRZEGLAD_NOTYFIKACJI.md`.
- [x] Polityka historii eventow i rotacji zapisana w `docs/EVENT_HISTORY.md`.
- [x] Regula dla kolejnych systemow zapisana w `docs/SYSTEM_SIGNAL_POLICY.md`.

## Bramka dla nowych systemow

Kazdy nowy system AUTOFIRMA przed integracja z Notification Hub musi miec:

- wpis w `SOURCES.md`,
- typy sygnalow w `SIGNAL_CONTRACT.md`,
- zasoby/sekrety/IAM/koszt w `api-inventory.md`,
- klasyfikacje `URGENT/ACTION/INFO/NOISE`,
- deduplikacje,
- koszt i limit,
- liste akcji wymagajacych `TAK`.

Bez tej bramki nie wlaczamy produkcyjnego webhooka, schedulera, sekretu, IAM ani automatycznej akcji.

## Faza 2 - realne zrodla

- [x] MAIL publikuje realne sygnaly `high_amount_guard`, `vip_message`, `draft_candidate`.
- [/] MAIL klasyfikuje zwykle notyfikacje systemowe jako `NOTIFICATION`, `HUMAN_MESSAGE`, `TRANSACTIONAL`, `NOISE`, `UNKNOWN` i wysyla bezpieczne sygnaly do huba: safe sample 20/20 wykonany 2026-05-20, realny dry-run jeszcze przed nami.
- [x] CLOUDCSO publikuje `waiting_owner_decision`, `auto_routed_not_sales`.
- [ ] COSTSEC publikuje wyniki audytow recznie albo przez plik batch.
- [x] COSTSEC karta #4 `NOTIFICATION` zostala zaktualizowana o Deep Research, CloudWatch adapter, scheduler, sekret Gemini i limity po osobnym TAK.
- [x] CloudWatch alarm pilnuje bledow `notification-ingest-signal`.
- [ ] CloudWatch alarms z innych systemow kieruja alarmy do busa.

Nastepna najlepsza automatyzacja: MAIL system notifications dry-run na realnych metadanych bez body, labeli i archive. Nastepne nowe zrodlo zewnetrzne: Analytics/GSC/GA4, po potwierdzeniu dostepu i zakresu danych.

## Faza 2B - COSTSEC visibility

- [x] Potwierdzono, ze Notification Hub ma wpis w COSTSEC jako karta #4 `NOTIFICATION`.
- [x] Zapisano projekt integracji COSTSEC -> Notification Hub w `docs/COSTSEC_INTEGRATION.md`.
- [ ] Po osobnym TAK zaktualizowac `costsec/docs/SYSTEMY.md` o aktualne zasoby huba.
- [x] Po osobnym TAK dodac alarmy operacyjne dla Notification Hub: high invocations, Deep Research errors, DynamoDB throttles, EventBridge failed invocations.
- [ ] Po osobnym TAK wdrozyc reczny albo automatyczny publisher COSTSEC -> EventBridge.
- [ ] Po osobnym TAK uruchomic monitor braku sygnalow przez 24/48h.
- [ ] Po osobnym TAK wdrozyc per-system budget albo tag-based cost monitor dla NOTIFICATION.

## Faza 3 - przeglad i uczenie

- [ ] `reviewed_at` i zmiana statusow.
- [x] Sygnał `notification.review.missed`, jesli nikt nie sprawdza huba przez ustalony czas, po osobnym TAK na czestotliwosc.
- [ ] Tygodniowy raport do wlasciciela, ale tylko po osobnym TAK.
- [ ] Statystyki szumu per source.
- [ ] Propozycje nowych filtrow.
- [x] Test 20 maili systemowych bez PII przed wlaczeniem nowych regul auto-archive.
- [ ] Dry-run MAIL system notifications na realnych metadanych bez body, labeli i archive.
- [ ] Etykiety Gmail `notification/processed`, `notification/review`, `notification/noise`, `notification/unknown` po osobnym OK technicznym.
- [ ] Nowa automatyczna archiwizacja maili-systemowych tylko po osobnym OK wlasciciela i po rollback planie.
- [x] Deep Research Gemini dziala na zadanie.
- [x] Cykliczny Deep Research sprzedazowy `deep-research-daily-sales` dziala raz dziennie.
- [ ] Dopracowac parser/prompt Gemini, zeby ograniczyc `research_summary_fallback`.

## Faza 3C - archiwum techniczne

- [ ] EventBridge Archive dla `autofirma-notification-hub-prod`, tylko jesli potrzebujemy replay eventow i po osobnym TAK.
- [ ] Eksport historii do S3, tylko jesli potrzebujemy dlugoterminowego audytu albo cold storage i po osobnym TAK.
- [ ] Lifecycle S3 dla archiwum, jesli eksport zostanie wlaczony.

## Faza 3B - wiecej cyklicznych Deep Researchy

Przyszly etap: wiecej cyklicznych researchy dla osobnych tematow:

- sprzedaz,
- produkt,
- koszty,
- ryzyka,
- content,
- LinkedIn,
- lead magnet,
- konkurencja.

Kazdy nowy cykliczny research wymaga osobnej decyzji wlasciciela:

- temat,
- czestotliwosc,
- koszt / limit,
- sekret i provider,
- typy sygnalow wysylanych do Notification Hub,
- wlasciciel sygnalow,
- rollback i regula zatrzymania.

## Faza 4 - panel

Panel/PWA dopiero gdy CLI/read-only przeplyw ma sens. Nie zaczynamy od panelu.
