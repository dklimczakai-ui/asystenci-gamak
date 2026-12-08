# CHANGELOG: CLOUDCSO

## 2026-05-14 - status operacyjny i codzienny rytm rozwoju

- Utrwalono decyzje, ze Cloud CSO remote v1 jest aktywnym systemem do codziennego rozwoju.
- Dopisano status operacyjny do `gamak/dane/plan.md` i decyzje do `gamak/dane/decyzje.md`.
- Utrzymano granice: bez automatycznej wysylki, bez archiwizacji, bez CRM write, bez LinkedIn automation, bez lead magnetu publicznego i bez nowych sekretow bez osobnego TAK wlasciciela.
- Najblizszy test operacyjny: przy realnym leadzie sprawdzic przeplyw `Draft -> POPRAW -> v2 po Agent Harness Quality Gate`.

## 2026-05-12 - POPRAW loop i prywatne draft artifacts

- Przygotowano kodowo brakujacy element Fazy 1: decyzja `POPRAW` przepisuje draft i ponownie uruchamia Agent Harness Quality Gate.
- Zmieniono storage draftow: pelny draft nie trafia do DynamoDB, tylko do prywatnego S3 pod `cloudcso/drafts/{decision_id}/vN.txt`.
- `cloudcso-decisions` trzyma metadane, hash, dlugosc, wersje i klucz artefaktu S3.
- Dodano endpoint `GET /agent/cloudcso/draft` do bezpiecznego podgladu draftu w kanale wlasciciela.
- Rozszerzono MAILE PWA w zakladce `CSO` o przycisk `Draft` dla nowych rekordow z artefaktem.
- Wdrozono IAM, Lambdy, route API Gateway i PWA:
  - `cloudcso-sales-radar` CodeSha256 `38UGVD19y7hKnovnJPT2sazlGfu4ysggdojAl/E8XSs=`,
  - `mail-agent-api` CodeSha256 `66iYXbGrB8D1R3f+XWkm5E2ISmW/3QpYwfUlFbo7yaY=`,
  - API route `GET /agent/cloudcso/draft`, RouteId `x00fm2h`,
  - CloudFront invalidation `I9OGOP6SBBZ46IP4KJQWAQ42C5`.
- Granice bezpieczenstwa bez zmian: bez wysylki, bez archiwizacji, bez CRM write i bez sekretow w repo/logach.

## 2026-05-11 - remote decision channel

- Skorygowano kierunek systemu: Cloud CSO jest remote-first, a lokalna kolejka zostaje tylko jako fallback developerski.
- Podpięto zdalny kanał decyzji do istniejącego MAILE PWA: zakładka `CSO` na `https://d1bdg0m4gbjeu1.cloudfront.net/`.
- Dodano endpointy w istniejącym `mail-agent-api`: `GET /agent/cloudcso` oraz `POST /agent/cloudcso/action`.
- Endpointy korzystają z DDB `cloudcso-decisions` i zapisują decyzje `TAK`, `POPRAW`, `NIE` bez wysyłki maila.
- Auth: ten sam Bearer token co MAILE PWA, wartość tokenu w AWS Secrets Manager, bez zapisu w repo i dokumentacji.
- Test produkcyjny: `/agent/cloudcso` bez tokenu zwraca `401`, z tokenem zwraca `200` i aktywną kolejkę.
- PWA wdrożone do S3 `gamak-mail-pwa-098456445101-eu-central-1`, CloudFront invalidation `I6HPTH47Z4N8PIGEQT7LJ7J9KX`.
- Zaktualizowano `docs/DECISION_CHANNEL.md`, `docs/OWNER_DECISION_LOOP.md` i `docs/ROADMAP.md`.
- Domknięto cleanup Kroku 14: COSTSEC, mapa AUTOFIRMA i status projektów mówią remote v1, a nie lokalny v0.
- Wykonano Krok 16 Revenue Loop Test na fikcyjnym mailu z `examples/sample_lead_email.md`; wynik: pętla działa, draft przeszedł Agent Harness Quality Gate = `PASS`, bez wysyłki, bez CRM write i bez danych klienta.
- Wykonano Krok 17: dodano `docs/LINKEDIN_ROADMAP.md`, tylko roadmapa przyszłej integracji, z czerwonymi liniami: zero scrapingu, zero automatyzacji LinkedIn i zero automatycznej wysyłki.
- Wykonano Krok 18: dodano `docs/LEAD_MAGNET_ROADMAP.md`, rekomendacja startowa `Checklista gotowości inwestycji sportowej do wyceny i dofinansowania`, bez publicznego formularza i bez nowych zasobów.
- Zaktualizowano `docs/SECURITY.md`: kanał główny decyzji to remote MAILE PWA `CSO`, lokalna kolejka tylko fallback.

## 2026-05-11

- Utworzono lokalny szkielet Cloud CSO.
- Dodano mapę źródeł kontekstu w `docs/SOURCE_MAP.md`.
- Doprecyzowano granice ról: `@mail`, `@cso`, `@ghost`, CRM i Daniel.
- Ustalono, że Cloud CSO nie kopiuje danych klientów ani sekretów do dokumentacji.
- Ustalono, że każda wysyłka wymaga jawnego TAK Daniela.
- Wybrano kanał decyzji v0: lokalna kolejka terminalowa.
- Dodano `docs/DECISION_CHANNEL.md` z porównaniem kanałów i zasadami bezpieczeństwa.
- Dodano `docs/AGENT_HARNESS_QUALITY_GATE.md` jako obowiązkową bramkę jakości przed decyzją Daniela.
- Podpięto Agent Harness Quality Gate w `README.md`, `docs/ROADMAP.md`, `docs/SECURITY.md` i `context/cso.md`.
- Zarejestrowano CLOUDCSO w COSTSEC jako kartę systemu w `../costsec/docs/SYSTEMY.md`.
- Dopisano CLOUDCSO do mapy AUTOFIRMA i `dane/projekty-status.md`.
- Dopisano relację MAILE -> CLOUDCSO w `../maile/docs/SYSTEM_MAP.md`.
- Zaktualizowano `docs/ROADMAP.md`: Faza 1 Sales Radar, Faza 2 Historical Miner, Faza 3 Outbound Research, Faza 4 Decision Learning Loop oraz checklist przed automatyzacją.
- Wykonano pierwszy lokalny test Sales Radar v0 na fikcyjnym mailu z `examples/sample_lead_email.md`: klasyfikacja LEAD, draft, Agent Harness Quality Gate = PASS, bez wysyłki, bez MAILE API, bez CRM.
- Wykonano pierwszy checkpoint realnego źródła MAILE w trybie read only: znaleziono rekord biznesowy `PENDING`, naprawiono odczyt UTF-8 przez `PYTHONUTF8=1`, a Agent Harness Quality Gate oznaczył przypadek jako `STOP_NOT_SALES_RADAR`, bo to dostawca / zakup techniczny, nie lead sprzedażowy.
- Dopisano do `context/cso.md` lekką regułę `DOSTAWCA / ZAKUP TECHNICZNY`, żeby Cloud CSO nie mieszał rozmów z dostawcami z Sales Radar.
- Wykonano pierwszy właściwy Sales Radar na realnym leadzie Padel Raze z MAILE w trybie read only: klasyfikacja `LEAD`, draft angielski bez ceny i bez obietnicy transportu, Agent Harness Quality Gate = `PASS`, decyzja właściciela = `OWNER_ACCEPTED_DRAFT`. Nie wysłano maila.
- Wykonano mały Historical Miner v0 na kategorii `LEAD` z MAILE, read only: wybrano maksymalnie 10 pozycji sprzedażowo istotnych, wskazano najlepsze okazje i fałszywe pozytywy. Bez wysyłki, archiwizacji i CRM write.
- Dopisano do `context/cso.md` filtr `STOP_FALSE_POSITIVE` dla e-commerce, newsletterów, banków, ubezpieczeń, transakcji, testów i dostawców technicznych, jeśli nie są realnym leadem sprzedażowym.
- Dodano lokalną kolejkę decyzji v0 w `docs/DECISION_CHANNEL.md`: 5 rekordów decyzyjnych po Historical Miner, w tym jeden zaakceptowany draft Padel Raze i cztery pozycje wymagające decyzji właściciela albo pełnego kontekstu.
- Zaktualizowano `docs/ROADMAP.md` o checkpointy 2026-05-11: pierwszy realny Sales Radar PASS oraz pierwszy mały Historical Miner read only.
- Domknięto Krok 3: dodano `docs/PROFILE_DIAGNOSIS.md` z profilem głównym `B2B enterprise albo przetarg`, profilem drugim `Firma usługowa B2B`, ryzykami i decyzjami właściciela.
- Domknięto Krok 4: przebudowano `context/oferta.md` do pełnego formatu 18 sekcji dla Cloud CSO, z oznaczonymi źródłami i ograniczeniami AI.
- Domknięto Krok 8 na poziomie planu: dodano `docs/CLOUD_SYNC_PLAN.md` z rekomendacją bezpiecznego syncu zaakceptowanego kontekstu do S3, bez tworzenia zasobów i bez uploadu.
- Dodano `docs/CONTEXT_SYNC_MANIFEST_PREVIEW.md`: lokalny preview 4 plików kontekstu z rozmiarami i SHA256, bez uploadu do chmury.
- Uzupełniono `docs/DECISION_CHANNEL.md` dla `CLOUDCSO-DEC-002`: fakt od właściciela, że termin składania ofert był `02.04.2026`; temat oznaczony jako po terminie i wymagający decyzji właściciela przed jakimkolwiek draftem.
- Wykonano Krok 8 po zielonym świetle właściciela: zsynchronizowano 4 zaakceptowane pliki kontekstu i `manifest.json` do `s3://gamak-mail-context-098456445101-eu-central-1/cloudcso/context/`. Nie utworzono bucketa, nie zmieniono MAILE, IAM ani Secrets Manager.
- Uruchomiono bazę decyzji Fazy 1: tabela DynamoDB `cloudcso-decisions` w `eu-central-1`, PAY_PER_REQUEST, KMS, PITR 35 dni, tagi COSTSEC. Zapisano 3 bezpieczne rekordy bez PII i bez sekretów.
- Przygotowano kod Sales Radar v1 w `lambda/cloudcso-sales-radar/lambda_function.py` oraz dokument `docs/SALES_RADAR_V1.md`. Deploy Lambdy i scheduler nie zostały jeszcze uruchomione.
- Wdrożono Lambdę `cloudcso-sales-radar` z rolą `cloudcso-sales-radar-role`, bez API Gateway i bez EventBridge. Manual invoke `limit=1` zakończony PASS; DDB zapisuje tylko metadane bez pełnego draftu i bez pytania z danymi kontaktowymi.
- Włączono EventBridge `cloudcso-sales-radar-30min` co 30 minut. Target: Lambda `cloudcso-sales-radar`, payload `limit=1`. Deduplikacja po `mail_message_hash` blokuje ponowną analizę tego samego maila.
- Dodano Owner Decision Loop v0: `scripts/decision_queue.py` oraz `docs/OWNER_DECISION_LOOP.md`. Skrypt pokazuje bezpieczne metadane decyzji i zapisuje `TAK`, `POPRAW` albo `NIE` w `cloudcso-decisions`, bez wysyłki, bez CRM write i bez zmian w MAILE.
- Włączono TTL na tabeli `cloudcso-decisions`, atrybut `ttl`, żeby techniczne rekordy radaru mogły wygasać bez ręcznego kasowania.
- Przez Owner Decision Loop zamknięto `CLOUDCSO-DEC-002` jako `OWNER_REJECTED`: Branice nie dostają draftu sprzedażowego z Cloud CSO, bo termin ofert `02.04.2026` jest po terminie względem `11.05.2026`.
- Wyczyściono aktywną kolejkę decyzji sprzedażowych v0: dwa rekordy `SUPPORT / CUSTOMER_SUCCESS` oznaczono jako `OWNER_REJECTED` dla sprzedaży. Nie wykonano wysyłki, archiwizacji ani zmian w MAILE/CRM.
- Dodano lokalny Decision Learning Loop v0: `scripts/learning_report.py` i `docs/LEARNING_LOOP.md`. Raport pokazuje wzorce decyzji i metaprompt dla `@cto`, bez maila tygodniowego, bez schedulera i bez automatycznej edycji plików.
- Poprawiono Sales Radar v1: `status` w nowych rekordach oznacza teraz stan decyzji właściciela, a nie wynik bramki jakości. Support/customer success zapisuje się jako `AUTO_ROUTED_NOT_SALES`, żeby nie zaśmiecać kolejki decyzji sprzedażowych.
