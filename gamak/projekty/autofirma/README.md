# AUTOFIRMA

Autonomiczny szkielet firmy GAMAK — kontener na systemy, które same się rozkręcają.
Cel: każdy podsystem to osobny "pracownik 24/7" robiący nudną, powtarzalną robotę bez Daniela.

## Dlaczego kontener, a nie pojedynczy projekt

Automatyzacja firmy to nie jedna integracja, tylko portfel systemów (mail, social, finanse, reklamy, przetargi).
Każdy ma własną logikę, własne klucze API, własny harmonogram, własne metryki.
Trzymanie ich w jednym folderze = chaos. AUTOFIRMA jest namespace'm: jeden katalog na rodzinę systemów,
każdy podfolder to autonomiczny moduł z własnym README, kodem i deployem.

## Pierwszy system: MAILE (ten tydzień)

Inteligentna obsługa 4 skrzynek Gmail (gamak, biuro, daniel86, ai) — auto-segregacja, drafty odpowiedzi
w stylu Ghosta, ekstrakcja kontaktów do CRM, alerty na pilne wątki. Folder: `maile/`.

## Drugi system: CLOUDCSO

AI Sales Autopilot dla GAMAK. Bierze sygnały sprzedażowe z MAILE, korzysta z oferty, persony, Ghosta i CSO, przygotowuje draft odpowiedzi, przepuszcza go przez Agent Harness Quality Gate i czeka na decyzję Daniela.

Status 2026-05-11: remote v1. Działa w AWS jako Sales Radar z kontekstem w S3, tabelą decyzji `cloudcso-decisions`, schedulerem co 30 minut i zdalną decyzją w istniejącym MAILE PWA, zakładka `CSO`. Nie wysyła maili automatycznie, nie archiwizuje, nie zapisuje CRM i nie zmienia konfiguracji MAILE bez osobnego OK. Folder: `cloudcso/`.

## Trzeci system: NOTIFICATION

Notification Intelligence Hub dla AUTOFIRMA. Centralny worek sygnalow z MAILE, CLOUDCSO, COSTSEC, CloudWatch, analityki, Deep Research, feedbacku ze stron, CRM i przyszlych systemow.

Status 2026-05-18: AWS MVP live. EventBridge bus `autofirma-notification-hub-prod`, Lambda `notification-ingest-signal`, DynamoDB `notification-signals`, pierwsza paczka 10 testowych sygnalow z 6 zrodel. Brak panelu, brak publicznego API, brak schedulera i brak automatycznych akcji. Folder: `notification/`.

## Czwarty system: PRZETARGI

Lokalny radar przetargow GAMAK. Pobiera ogloszenia z publicznego API BZP na e-Zamowieniach i ocenia je pod lodowiska, boiska-lodowiska, nawierzchnie sportowe, padel, PFU i wyposazenie lodowisk.

Status 2026-05-21: v0.1 lokalny, read-only. Dziala bez sekretow, bez schedulera, bez deployu, bez CRM write i bez automatycznych powiadomien. Test 2026-05-20..2026-05-21: 100 ogloszen pobranych, 1 trafienie powyzej progu 45 (`Modernizacja kompleksu sportowego "Moje Boisko - ORLIK 2012" w Dobrzanach`). Folder: `przetargi/`.

## Stałe okno CTO: roadmapa systemów AUTOFIRMA

**Zasada od 2026-05-14:** jedno okno robocze codziennie powoli rozwija AUTOFIRMA. CTO ma codziennie dowieźć mały, konkretny przyrost w jednym z trzech aktywnych systemów: COSTSEC, MAILE albo CLOUDCSO.

Cel nie jest "duża sesja raz na miesiąc". Cel to codzienny przyrost: jeden check, jedna poprawka, jeden raport, jedna walidacja, jeden mały element automatyzacji. Po miesiącu system ma być wyraźnie dojrzalszy bez osobnego wielkiego projektu.

### Codzienny rytm CTO

1. Przeczytaj aktualne roadmapy: `maile/docs/ROADMAP.md`, `cloudcso/docs/ROADMAP.md`, `costsec/docs/RYTUALY.md` i ten plik.
2. Wybierz jeden mały krok o najwyższym zwrocie z czasu.
3. Jeżeli krok dotyka chmury, kosztów, sekretów, danych klientów albo produkcji: najpierw pełny COSTSEC pre-check i osobne TAK Daniela.
4. Jeżeli krok jest lokalny/read-only/dokumentacyjny: wykonaj od razu i zapisz w odpowiednim roadmap/changelog.
5. Na koniec dopisz następny najlepszy krok do backlogu, jeżeli pojawił się w trakcie pracy.

### Backlog codziennych przyrostów

**COSTSEC**
- [x] Wyczyścić `dane/api-inventory.md` z jawnych sekretów: zostawić tylko ścieżki, nazwy sekretów i ostatnie 4 znaki identyfikacyjne. DONE 2026-05-14.
- [ ] Zrobić read-only weekly cost check i zapisać raport w `costsec/audits/`.
- [x] Zrobić read-only weekly secure check: H1-H9 + drift report + skan R6. DONE 2026-05-15: raport `costsec/audits/2026-05-15_secure_aws_weekly.md`; H1/H2/H4/H5/H6/H8/H9 PASS, H3/H7 WARN, R6 = 32 trafienia historyczne.
- [x] Zaktualizować `costsec/docs/SYSTEMY.md` po driftach MAILE/CLOUDCSO: live 2026-05-15 = 10 Lambda, 6 EventBridge, 8 S3, 19 CloudWatch alarms. DONE 2026-05-15: dodano snapshot live AWS + inventory 8 bucketów.
- [x] Zrobić R6 triage dla MAILE: nadać status/deadline dla 3 najważniejszych historycznych TODO. DONE 2026-05-15: `apply_proposed_actions` manual OK / automation review 2026-06-05, JWT validation deadline 2026-05-22, CRM mass-mailer exclude closed.
- [ ] Przygotować manualny raport Tryb B przed decyzją o schedulerze 2026-06-05.

**MAILE**
- [x] Uruchomić `scripts/mail_metrics_report.py --days 7` i dopisać wnioski do roadmapy MAILE. DONE 2026-05-14.
- [ ] Sprawdzić pending drafty w PWA: ile `PENDING`, ile `REJECTED`, ile `AMENDED`, ile `SENT`. Metryki 2026-05-14: PENDING 10, REJECTED 15, SENT 3, CANCELLED_USER_REPLIED 3.
- [x] Sprawdzić skuteczność auto-archive i czy nie łapie maili, które powinny czekać na Daniela. DONE 2026-05-14: kategorie OK, VIP OK, znaleziono 1 HIGH_AMOUNT w auto-archive.
- [ ] Dodać guard MAILE: `high_amount_flag == True -> never auto-archive`, test na payloadzie mock bez PII. Lokalny patch + `py_compile` OK 2026-05-14; deploy produkcyjny wymaga osobnego TAK.
- [/] Przygotować JWT validation dla `mail-notify-receiver`. Lokalny patch + mock-testy OK 2026-05-19; deploy wymaga package z `google-auth`, env `JWT_VALIDATION_MODE`, `JWT_EXPECTED_AUDIENCE` i osobnego TAK.
- [ ] Przejrzeć flagi `VIP` i `KWOTA >50k`; dopisać brakujące reguły do `mail_routing.md`.
- [ ] Przejrzeć proposed-actions i zdecydować, które mają wejść do `plan.md`, `decyzje.md` albo kontekstu.

**CLOUDCSO**
- [ ] Codziennie sprawdzić zakładkę `CSO` w MAILE PWA.
- [ ] Przetestować pełną pętlę `Draft -> POPRAW -> v2 -> Agent Harness Quality Gate`.
- [x] Zmierzyć jakość draftów: ile `TAK`, ile `POPRAW`, ile `NIE`. DONE 2026-05-14: 6 rekordów / 7 dni, OWNER_REJECTED 3, OWNER_ACCEPTED_DRAFT 1, WAITING_OWNER_DECISION 1, CONTEXT_SYNC_DONE 1.
- [x] Doprecyzować filtr Cloud CSO: support, serwis roczny i customer success nie są okazją sprzedażową bez wyraźnego zapytania ofertowego. DONE 2026-05-14.
- [ ] Dopisać powtarzalne braki do `cloudcso/context/oferta.md`, `persona.md`, `ghost.md` albo `cso.md`.
- [ ] Przygotować bezpieczny tygodniowy raport uczenia z `cloudcso-decisions`, bez automatycznej edycji promptów.

### Zasada bezpieczeństwa

Ten tryb nie daje zgody na automatyczne wysyłanie maili, CRM write, LinkedIn automation, nowe schedulery, nowe sekrety, deploye ani zmiany produkcji. Każda taka rzecz dalej wymaga osobnego TAK Daniela i pełnego COSTSEC.

## Roadmapa kolejnych systemów (kandydaci, kolejność zależna od ROI)

- **social/** — auto-publikacja postów na FB/IG dla marek (Gamak, Pure Tech, Padel Raze, Venze)
- **przetargi/** — v0.1 lokalnie: publiczne API BZP e-Zamowienia, scoring pod GAMAK; dalej biznes-polska.pl + oferty-biznesowe.pl z maili i alerty na pasujace ogloszenia JST
- **reklamy/** — HOLD po diagnozie CTO 2026-06-01: nie budujemy kampanii na siłę. Najpierw sprawny formularz/landing bez `mailto` jako głównego mechanizmu, pomiar konwersji, zapis leada do CRM/skrzynki i budżet testowy zaakceptowany jako możliwa strata. Docelowo: codzienny raport z kampanii Meta/Google na Telegram + alerty budżetowe.
- **finanse/** — auto-fakturowanie iFirma/Fakturownia, tracking kosztów subskrypcji, alerty cashflow
- **leady/** — pipeline formularz → CRM → mail powitalny → follow-up po 3 dniach
- **raporty/** — poniedziałkowy brief biznesowy o 6:00 na Telegram (sprzedaż, przetargi, kalendarz)

Każdy system dochodzi gdy poprzedni działa stabilnie ≥2 tygodnie. Build it, run it.
