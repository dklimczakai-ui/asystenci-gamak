# Notification Intelligence Hub

Notification Hub to centralny worek sygnalow dla AUTOFIRMA. Ma zbierac wazne informacje z MAILE, CLOUDCSO, COSTSEC, CloudWatch, analityki, Deep Research, feedbacku ze stron, CRM, formularzy i kolejnych systemow.

## Po co istnieje

System ma dac jedno miejsce, w ktorym wlasciciel widzi: co wymaga decyzji, co wymaga akcji, co jest tylko informacja, a co jest szumem. Hub nie zastapi systemow zrodlowych. On porzadkuje sygnaly i pozwala je przegladac bez skakania po pieciu panelach.

## Jak korzysta wlasciciel

Wlasciciel pyta: `@cto sprawdz notyfikacje`.

CTO robi wtedy odczyt read-only z DynamoDB `notification-signals` i pokazuje:
- liczbe nowych sygnalow,
- sygnaly `URGENT` i `ACTION` na gorze,
- trzy najwazniejsze decyzje,
- zrodla, ktore generuja najwiecej szumu.

## Jak korzysta CTO

CTO utrzymuje kontrakt sygnalu, liste zrodel, retencje, IAM, testy i integracje. Kazde nowe zrodlo najpierw wysyla testowy event z `test: true`, potem dopiero realne sygnaly.

## Jak korzysta product manager

Product manager traktuje Hub jako backlog sygnalow z rynku i systemow: leady, przetargi, pytania klientow, feedback ze stron, alerty jakosci, anomalie kosztowe i braki w produkcie.

## Czego system nie robi bez zgody wlasciciela

- Nie wysyla maili.
- Nie archiwizuje maili.
- Nie zapisuje do CRM.
- Nie uruchamia schedulerow zrodel.
- Nie tworzy publicznego API.
- Nie pobiera nowych sekretow.
- Nie wykonuje automatycznych akcji naprawczych.
- Nie kasuje historii sygnalow poza opisana retencja TTL.

## Status

Na 2026-05-18 MVP jest wdrozony w AWS:

- EventBridge bus: `autofirma-notification-hub-prod`.
- Rule: `notification-signal-received`.
- Lambda: `notification-ingest-signal`.
- DynamoDB: `notification-signals`.
- Pierwsza paczka: 10 sygnalow testowych z 6 zrodel.

System nie ma panelu, schedulera ani publicznego API. Odczyt dziala przez read-only query DynamoDB w ramach komendy operacyjnej `@cto sprawdz notyfikacje`.
