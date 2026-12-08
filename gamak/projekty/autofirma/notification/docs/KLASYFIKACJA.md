# KLASYFIKACJA

Ten dokument jest samodzielna instrukcja dla komendy `sprawdz notyfikacje`.

Zasada nadrzedna: nie wymyslamy sygnalow. CTO albo PM uzywa tylko rekordow z DynamoDB `notification-signals` albo jawnie oznaczonych sygnalow testowych `test=true`.

## Kategorie

`URGENT` - trzeba zareagowac szybko, bo jest ryzyko straty, awarii, kosztu, klienta albo terminu.

`ACTION` - wymaga pracy lub decyzji, ale nie pali sie w tej godzinie.

`INFO` - warto wiedziec, nie wymaga akcji.

`NOISE` - szum, false positive, test filtra, sygnal do strojenia.

## Co trafia do URGENT

Do `URGENT` trafia sygnal, ktory wymaga reakcji teraz albo tego samego dnia, bo brak reakcji moze spowodowac:

- utrate klienta albo waznego maila,
- awarie produkcyjnego systemu,
- niekontrolowany koszt,
- naruszenie bezpieczenstwa,
- przekroczenie terminu,
- automatyczna akcje, ktora trzeba zatrzymac albo sprawdzic.

Przyklady z obecnego huba:

- `MAIL/high_amount_guard` - mail z wysoka kwota nie moze isc do auto-archive.
- `CLOUDWATCH/lambda_error_alarm_test` - alarm bledu Lambdy jako wzorzec dla realnych alarmow.

## Co trafia do ACTION

Do `ACTION` trafia sygnal, ktory wymaga decyzji albo pracy dzisiaj, ale nie jest awaria natychmiastowa.

Typowe przyklady:

- draft maila czeka na review,
- Cloud CSO czeka na decyzje `TAK/POPRAW/NIE`,
- COSTSEC wskazuje zadanie do zaplanowania,
- Analytics wymaga dostarczenia ID albo konfiguracji.

## Co trafia do INFO

Do `INFO` trafia sygnal, ktory buduje swiadomosc i historie, ale nie wymaga natychmiastowej decyzji.

Typowe przyklady:

- kontrola jakosci auto-archive,
- obserwacja uczenia systemu,
- sygnal z researchu bez akcji,
- techniczny dlug do przegladu pozniej.

## Co jest NOISE

Do `NOISE` trafia:

- false positive,
- powtarzalny sygnal bez wartosci decyzyjnej,
- test filtra,
- dubel,
- sygnal zrodla, ktore jest zbyt gadatliwe.

`NOISE` pokazujemy liczbowo. Szczegoly pokazujemy dopiero gdy user poprosi: `pokaz szum`.

## Priorytet

- 90-100: krytyczne dzisiaj.
- 70-89: wazne, do decyzji.
- 40-69: informacyjne albo planowe.
- 0-39: szum, test albo niski ROI.

## Statusy

- `NEW` - nowy sygnal.
- `REVIEWED` - przeczytany.
- `DONE` - zamkniety.
- `DISMISSED` - odrzucony jako nieistotny.
- `SNOOZED` - odlozony.

## Jak liczyc priorytet w przegladzie

Sortowanie:

1. `URGENT` od najwyzszego `priority`.
2. `ACTION` od najwyzszego `priority`.
3. `INFO` od najnowszego albo najwyzszego `priority`.
4. `NOISE` tylko jako liczba i wzorzec.

Jesli dwa sygnaly maja ten sam priorytet, wyzej pokazujemy:

1. `test=false`,
2. starszy `created_at`,
3. zrodlo wlascicielskie `MAIL` albo `CLOUDCSO`,
4. sygnal z jasnym `suggested_action`.

## Najwazniejszy powtarzalny wzorzec

Wzorzec liczymy po parach:

- `source_system/source_type`,
- `source_system/category`,
- podobny `suggested_action`,
- podobny owner.

Wynik ma byc krotki:

```text
Najwazniejszy wzorzec: MAIL generuje decyzje do review. To znaczy, ze hub zaczyna byc kolejka decyzji wlasciciela, nie tylko logiem technicznym.
```

Nie wolno dopisywac wzorca, ktorego nie ma w odczycie.

## Pytanie do wlasciciela

Jesli jest przynajmniej jeden `URGENT` albo `ACTION`, odpowiedz konczy sie jednym pytaniem. Nie trzema.

Format:

```text
Pytanie do wlasciciela: Czy mam najpierw obsluzyc [konkretny sygnal], czy tylko zostawic go jako NEW?
```

## Propozycje ulepszen systemow

Ulepszenia wynikaja tylko z sygnalow. Nie sa ogolna lista zyczen.

Format:

```text
Ulepszenia:
- MAIL: [konkret z sygnalu]
- CLOUDCSO: [konkret z sygnalu]
- COSTSEC: [konkret z sygnalu]
```

Jesli w odczycie nie ma danego zrodla, nie dopisujemy ulepszenia dla tego zrodla.

## reviewed_at

Domyslna komenda `sprawdz notyfikacje` jest read-only i nie zmienia rekordow.

`reviewed_at` zapisujemy dopiero gdy user jawnie potwierdzi jedna z komend:

- `oznacz jako sprawdzone`,
- `oznacz URGENT jako sprawdzone`,
- `oznacz ten sygnal jako sprawdzony`.

Wtedy aktualizujemy:

- `reviewed_at` = aktualny czas UTC ISO,
- `status` = `REVIEWED`, chyba ze user wskaze `DONE`, `DISMISSED` albo `SNOOZED`.

Bez jawnego OK wlasciciela nie oznaczamy niczego jako przeczytane.

## Stare niesprawdzone notyfikacje

Za stare uznajemy:

- `URGENT` starsze niz 4 godziny i nadal `NEW`,
- `ACTION` starsze niz 24 godziny i nadal `NEW`,
- `INFO` starsze niz 7 dni i nadal `NEW`.

Jesli sa stare niesprawdzone notyfikacje, pokazujemy to jasno:

```text
Stare niesprawdzone: TAK - 2 ACTION starsze niz 24h.
```

Jesli nie ma:

```text
Stare niesprawdzone: NIE.
```

## Dedup

`dedup_key` musi byc stabilny dla powtarzalnego sygnalu, np. `MAIL#pending_drafts#2026-05-18` albo `COSTSEC#jwt_validation#2026-05-22`.

MVP nie usuwa duplikatu. Lambda ma nadpisac albo pominac rekord z tym samym `dedup_key` w oknie retencji, zaleznie od prostszej implementacji po deployu.
