# PENDING ACTIONS — po sesji warsztatowej 2026-05-04

**Data utworzenia:** 2026-05-04 (na koniec sesji COSTSEC v0.1 → v1.2)
**Ostatnia aktualizacja:** 2026-05-11 (yolo session @cto — R1 follow-up po deadline +4 dni)
**Cel:** jeden plik z **wszystkim co czeka** po zbudowaniu COSTSEC. Następna sesja CTO (nowe okno) ma to w kontekście — wystarczy zacząć od tego pliku.

Format pozycji: **Nr • Kategoria • Co • Dlaczego • Kto robi • Trigger / termin**

---

## 🚨 STAN R1 FOLLOW-UP NA 2026-05-11 (+4 DNI PO DEADLINE)

Deadline z `2026-05-05_A1_A2_walkthrough.md` § Deadlines: **2026-05-07 22:00**. Dziś **2026-05-11 = +4 dni** opóźnienia.

| Pozycja | Status | Konsekwencja opóźnienia |
|---|---|---|
| A1 (audyt FTP CF) | ⏳ pending — brak pliku `2026-05-05_A1_audyt_ftp_cf.md` | Jeśli logi CF mają retention <30d, mogą zniknąć z panelu — wtedy support ticket |
| A2 (audyt OAuth GH) | ⏳ pending — brak pliku `2026-05-05_A2_audyt_oauth_gh.md` | GitHub nie ma retencji, OAuth audit zawsze możliwy |
| RODO Art. 33 | ⏳ pending — brak wpisu w `decyzje.md` | Jeśli A1 lub A2 wykażą problem → zgłaszamy z opóźnieniem + wyjaśnieniem (Art. 33 ust. 1 "bez zbędnej zwłoki") |
| D1 (backup recovery codes MFA) | ⏳ pending — niewerifikowalne przez API | **WAŻNE:** Root MFA fizycznie ON (sekcja H2 PASS 2026-05-11). D1 dotyczy WYŁĄCZNIE backupu recovery codes |

**Werdykt CTO 2026-05-11:** ryzyko realne **nie wzrosło** (CloudTrail clean, S3 audit clean 7/7 buckets encrypted+versioned, brak anomalii billing, baseline J1-J10 = 10/10 PASS). A1+A2 zostają jako due diligence — wykonaj DZIŚ ~10 min.

---

## 🔴 PILNE — TWOJA AKCJA FIZYCZNA

| # | Co | Dlaczego | Czas | Termin |
|---|-----|----------|------|--------|
| **D1** | Sprawdź czy MFA seed root AWS jest w bezpiecznym backupie (sejf / menadżer haseł / pendrive zaszyfrowany) | Utrata urządzenia MFA = utrata dostępu do root = utrata całego konta AWS. **Root MFA jest WŁĄCZONE** (potwierdzone przez API 2026-05-11), brakuje TYLKO offline backup recovery codes. | 5 min | **Zaległe od 2026-05-11** |

---

## 🟡 STRUKTURALNE — wszystkie wykonane 2026-05-05 jako część R1 incident response

| # | Co | Status | Wynik |
|---|-----|--------|-------|
| ~~**G4**~~ | ~~Commit lokalny dzisiejszych zmian~~ | ✅ **WYKONANE 2026-05-05 04:30** | commit `dd8d287` (14 plików, 4830 insertions) |
| ~~**G5**~~ | ~~Push do GitHub PRIVATE~~ | ✅ **WYKONANE 2026-05-05 04:30** | `+ 2084412...dd8d287 main -> main (forced update)` |
| ~~**A4+A5**~~ | ~~`git filter-repo --replace-text` (Telegram token) + force push~~ | ✅ **WYKONANE 2026-05-05 04:25** | Phase 2 replace-text, 5 wystąpień zastąpione `<REDACTED_TELEGRAM_TOKEN_INCIDENT_2026-05-04>` |
| ~~**B3+B4**~~ | ~~`git filter-repo --invert-paths inbox_test.json` (oryginalna z 21 PII) + force push~~ | ✅ **WYKONANE 2026-05-05 04:20** | Phase 1 invert-paths, plik usunięty z całej historii |
| **NEW: A1** | Audyt logów CyberFolks: FTP login attempts w okresie 2026-05-04 → 05-05 — czy w ekspozycji 18h ktoś nieautoryzowany próbował FTP | ⏳ TAK Daniela (~5 min, panel CF lub support) — **walkthrough gotowy:** `audits/2026-05-05_A1_A2_walkthrough.md` § A1 (deadline 2026-05-07 22:00) | R1 incident follow-up |
| **NEW: A2** | github.com/settings/applications: czy są nieoczekiwane OAuth tokens z scope `repo` | ⏳ TAK Daniela (~3 min, manual) — **walkthrough gotowy:** `audits/2026-05-05_A1_A2_walkthrough.md` § A2 (deadline 2026-05-07 22:00) | R1 incident follow-up |
| ~~**NEW: A4**~~ | ~~Skan `beauty/.claude/settings.local.json`~~ | ✅ **WYKONANE 2026-05-05** (yolo session) — plik 7 linii, 1 allowlist `Bash(aws sts *)`, ZERO bash history, ZERO sekretów. CLEAN. **Follow-up R15 2026-05-11:** plik zdjęty z indeksu Git (`git rm --cached`), zostaje lokalnie i jest ignorowany przez `.gitignore`; ponowny skan sekretów: 0 trafień. |
| ~~**NEW: A6**~~ | ~~Procedura GITHUB.md — rozszerzenie sekcji "Procedura kryzysowa" o pre-flight checklist filter-repo (10-krokowa, R17 kandydat)~~ | ✅ **WYKONANE 2026-05-05** (yolo session) — `GITHUB.md` § Krok 4.0 + 4.1 + 4.2 + 4.3 dopisane, 10 kroków pre-flight checklist + audit raport sections. |
| ~~**NEW: A7**~~ | ~~Pre-commit hook (TruffleHog/git-secrets)~~ | ✅ **v1.0 WDROŻONE 2026-05-05** (yolo session) — bash script `costsec/scripts/git-hooks/pre-commit` (filename blacklist + 12 secret patterns + R1 incident patterns + PII PL telefon), aktywowany przez `git config core.hooksPath`. Dług R6 do v1.1 TruffleHog: trigger = pierwszy false negative który v1.0 puścił. |
| ~~**NEW: A8**~~ | ~~Skan `deploy.zip.bak`~~ | ✅ **WYKONANE 2026-05-05** (yolo session) — plik już usunięty (rm -f w settings.local.json allowlist). Brak. |
| ~~**NEW: A9**~~ | ~~`mail/docs/CHANGELOG.md` sanitize PII zewnętrznych~~ | ✅ **WYKONANE 2026-05-05** (yolo session) — sanitize w workdir: `Tutu-Nexnovo` → `<dostawca-led-cn-1>` (5×), `Mds Display` → `<dostawca-led-cn-2>` (4×), `Peter` standalone → `<klient-zagraniczny-engo>` (4×). Łącznie ~13 wystąpień. **Wewnętrzne (Wiesław Klimczak, jego osobiste maile, "tata Daniela") zostawione** — wymagają osobnej decyzji Daniela (publiczna funkcja PFU writer GAMAK vs prywatność rodzinna). Filter-repo NIE wykonane — wymaga osobnego TAK Daniela (R17 destrukcyjny, ekspozycja PRIVATE niska). |
| ~~**NEW: RODO Art. 33**~~ | ~~Decyzja czy notyfikacja UODO 72h~~ | ⏳ Daniel decyzja (deadline 2026-05-07 22:00) — **decision support memo gotowy:** `audits/2026-05-05_RODO_decision.md`. Rekomendacja CTO: NIE zgłaszać (warunek: A2 czyste). Template formularza UODO + szablon `decyzje.md` w memo. |
| ~~**NEW: R15-R18**~~ | ~~Zatwierdzenie kandydatów R15+R16+R17+R18 do twardych zasad~~ | ✅ **ZATWIERDZONE 2026-05-05** (yolo session, trigger Daniela `/yolo r15-r18`) — status w `ZASADY.md` § Część 4 § Kandydaci zmieniony na "TWARDA ZASADA — obowiązuje". Pre-commit hook v1.0 już egzekwuje R15+R16+R18. R17 udokumentowany w `GITHUB.md` § Krok 4. Fizyczne przesunięcie do Część 1 ZASADY.md = osobna sesja (refactor numeracji). |

---

## 🟡 DECYZJE WŁAŚCICIELA — OKNO CZASOWE

| # | Decyzja | Co znaczy po ludzku | Bezpieczna odpowiedź | Termin |
|---|---------|----------------------|------------------------|--------|
| **D2** | RODO retencja `mail-contacts` (1816 PII): 24 czy 36 mies? Usuwać czy anonimizować? | Po jakim czasie kontakt nieaktywny → archive lub purge. RODO art. 5e. | 24 mies → S3 Glacier (NIE purge) + anonimizacja przy "right to be forgotten" | Koniec maja 2026 |
| **D3** | DR test (Disaster Recovery) — kiedy 2h okno? | Restore z PITR DDB do staging + test integralności. Quarterly. | Wybierz piątek wieczór, np. 23.05 lub 30.05 | Koniec maja 2026 |
| **D4** | Instalacja `gcloud` CLI lokalnie + autoryzacja Service Account viewer na `mail-mcp-488118` | Bez tego GCP audit niepełny (4 obszary nieznane: budget, IAM, Secret Manager, public buckets). | TAK — instalacja narzędzia read-only, niskie ryzyko | Ten tydzień |

---

## 🟢 NIEPILNE — CZEKAJĄ NA TRIGGER

| # | Co | Trigger włączenia |
|---|-----|--------------------|
| **D5** | AWS Budget Actions (auto-IAM-deny przy przekroczeniu budgetu) | Niepilne — Twoja jawna instrukcja: brak hard stop bez OK |
| **D6** | Obniżenie service quotas (Lambda concurrency, EC2 instance count, Bedrock) | Niepilne — zostaw defaults |
| **D8** | Etap 1 multicloud — cross-cloud backup PII do GCS Coldline | Trigger: 10+ płacących klientów GAMAK / incydent / compliance JST |
| **D9** | Etap 2 multicloud — DR runbook (`maile/docs/DISASTER_RECOVERY.md`) + quarterly DR test | Trigger: drugi operator infrastruktury / kontrakt JST z wymogiem DR |
| **Poziom 3 raportu** | AWS Lambda `costsec-weekly-report` + EventBridge cron piątek 18:00 → Gmail OAuth send_email | Trigger: format Tryb B sprawdzony 2-3 tygodnie + osobny TAK właściciela. Koszt szacunkowy ~$0.10/mies |

---

## 🟢 DŁUG TECHNICZNY (niski priorytet, ale do nadrobienia)

| # | Co | Z czego wyniki | Akcja |
|---|-----|------------------|-------|
| ~~**Y6**~~ | ~~Throttling API Gateway `mail-notify-api` (3 routes) — 100 RPS / burst 200~~ | ✅ **ZAMKNIĘTE 2026-05-11** — stage `$default` API `jb69vusexb`: `ThrottlingRateLimit=100`, `ThrottlingBurstLimit=200`, `DetailedMetricsEnabled=true`. `mail-agent-api` ma Bearer token auth z AWS Secrets Manager (`mail-agent-api-token`). Test prod: bez tokena `401`, z tokenem `200`. | D-MAILE-3 wdrożone. API GW route nadal `AuthorizationType: NONE`, ale auth jest egzekwowany w kodzie Lambdy. |
| **Y7** | Skan CVE w paczkach Python (`pip-audit` lub `safety check`) na Lambdy | Audyt 2026-05-04 — V14 supply chain nieaudytowany | Dodać do CI lub manualnie raz na kwartał |
| **Y9** | Sanityzacja prompt injection w `mail-processor` + `mail-drafter` (XML tags wokół body) | Audyt 2026-05-04 — V1 mityguje DRAFT protocol, ale brak structural defense | Zmiana w kodzie Lambdy + deploy + osobny TAK |
| ~~**Y10 NEW**~~ | ~~EC2 trading-scanner EBS root volume nie zaszyfrowany (`vol-080ad0415870361f5`, 8GB gp3)~~ | ✅ **ZAMKNIĘTE 2026-05-11** — root zmigrowany na szyfrowany EBS `vol-055fca8d090d34a38` (`Encrypted=true`, `/dev/xvda`, `DeleteOnTermination=true`). Instancja `i-077c2802ffdf4b818` działa, status checks `ok`, SSM health OK. | Stary wolumen `vol-080ad0415870361f5` odłączony, otagowany jako rollback `DeleteAfterReview=2026-05-18`. Usunąć po review, jeśli przez 7 dni brak problemów. |
| **AWS-INV** | ~~Sync `aws-inventory.md` (root) — drift od 28.04~~ | ~~Audyt 2026-05-04~~ | ✅ **ZAMKNIĘTE 2026-05-04 wieczorem** (sesja YOLO). Sekcja "USLUGI UZYWANE" zaktualizowana — 9 Lambd, 4 DDB, 8 S3, 3 Secrets, 1 API GW (3 routes), 5 cron, 19 alarmów, 1 EC2, 1 SNS, 1 dashboard, 6 Bedrock models, X-Ray 9/9. |
| **R6 #7** | Review 14+ historycznych TODO w `maile/docs/CHANGELOG.md` (linie 233, 285, 594, +inne) | R6 baseline scan 2026-05-04 — pre-R6 wpisy bez daty końca | Decyzja per pozycja: zamknąć / data końca / oznaczyć jako stałe |
| **TEST-PAYLOAD** | ~~Sprawdzić 4 untracked pliki: `mail-drafter/test_payload.json`, `test_payload2.json`, `test_resp.json`, `test_resp2.json`~~ | ~~Wykryte w `git status` 2026-05-04~~ | ✅ **ZAMKNIĘTE 2026-05-04 wieczorem** (sesja YOLO). Skan: 0 sekretów, 0 PII zewn., 3/4 plików CZYSTE, 1/4 (`test_resp2.json`) DANE WRAŻLIWE BIZNESOWE. `.gitignore` rozszerzony o patterny `**/lambda/*/test_payload*.json` + `**/lambda/*/test_resp*.json`. Pełny raport: `audits/2026-05-04_test_payload_skan.md`. **Pozostała decyzja N1/N2/N3** (sanitize/delete/zostaw) dla `test_resp2.json` — czeka na Daniela. |
| **N5/N6/N7 close** | Zamknięcie pozycji NIEUSTALONE z audytu | Sesja YOLO 2026-05-04 wieczorem | ✅ N5 (throttling) + N6 (EBS) + N7 (VPC) zamknięte. Pełny raport: `audits/2026-05-04_yolo_p1_session.md`. |

---

## 🟢 RYTM (zaplanowane daty — bez Twojej akcji w międzyczasie)

| Data | Co | Plik output |
|------|-----|-------------|
| ~~**2026-05-08 piątek**~~ | ~~Weekly secure check (rytuał #2)~~ | ✅ **WYKONANE 2026-05-11 RETRO** — `2026-05-08_secure_aws_weekly.md` (J1-J10 PASS, baseline 10/10) |
| ~~**2026-05-11 poniedziałek**~~ | ~~Weekly cost check (rytuał #1)~~ | ✅ **WYKONANE 2026-05-11** — `2026-05-11_cost_aws_weekly.md` (ZIELONE, 0 drift, MTD ~$0 net) |
| **2026-05-15 piątek** | Drugi weekly secure check | `2026-05-15_secure_aws_weekly.md` |
| **2026-05-18 poniedziałek** | Drugi weekly cost check | `2026-05-18_cost_aws_weekly.md` |
| **2026-06-05 piątek** | Monthly cloud_safety sync (rytuał #4) + monthly secrets rotation review (rytuał #3) | `costsec/audits/2026-06-05_sync_cloud_safety.md` + `2026-06-05_secrets_rotation.md` |
| **2026-08-05** | Re-evaluacja decyzji Q3 (kierunek przepływu cloud_safety — czy zostajemy przy Opcji D czy odwracamy na pełny pointer Opcja B) | Decyzja w `decyzje.md` (root) |

---

## 🟢 KARTY SYSTEMÓW (rytuał DNA #5 gdy powstaną)

Gdy uruchomisz nowy folder w `gamak/projekty/autofirma/`, CTO automatycznie uruchamia rytuał #5 i dopisuje kartę do `costsec/docs/SYSTEMY.md`:

- `social/` — auto-publikacja FB/IG dla marek (Gamak, Pure Tech, Padel Raze, Venze)
- `przetargi/` — skanowanie biznes-polska.pl + oferty-biznesowe.pl, alerty JST
- `reklamy/` — codzienny raport Meta/Google → Telegram
- `finanse/` — auto-fakturowanie iFirma/Fakturownia
- `leady/` — pipeline formularz → CRM → mail powitalny
- `raporty/` — poniedziałkowy brief biznesowy 6:00 → Telegram

---

## Status na koniec sesji 2026-05-04

| Co | Status |
|----|--------|
| Konstytucja COSTSEC v1.0 + ZASADY (R1-R6 + V1-V16 + P1-P7 + multicloud) | ✅ ZATWIERDZONA |
| SYSTEMY.md v2.0 — rejestr kart (karta MAILE wzorcowa) | ✅ |
| RYTUALY.md — 4 cykliczne + Rytuał DNA + Raport Tryb B | ✅ |
| GITHUB.md v1.0 — procedura CTO G1-G5 + procedura właściciela + 7-step kryzysowa | ✅ |
| Audyt baseline 2026-05-04 (20 ZIELONYCH / 9 ŻÓŁTYCH / 1 CZERWONY) | ✅ |
| 2 incydenty wyczyszczone (Telegram trading token + inbox_test PII) | ✅ |
| Pierwszy raport COSTSEC wysłany przez system MAILE (autonomia) | ✅ |
| Stała opcja [7] COSTSEC w menu @cto | ✅ |
| Commit lokalny + push GitHub | ❌ Czeka na TAK |
| `git filter-repo` + force push (czyszczenie historii) | ❌ Czeka na TAK |

---

## Dla następnej sesji CTO (cheat sheet)

1. **Czytaj ten plik PIERWSZY** po PROTOKÓŁ ZERO. Tutaj zaległości.
2. **D1 (MFA root)** — pytaj na samym początku, czy zrobione. Jedyne CZERWONE.
3. **G4 + G5** — domyślnie zaproponuj, jeśli sesja jest >30 min produktywnej pracy.
4. **A4+A5 / B3+B4** — destrukcyjne, czekają. Nie naciskaj — Daniel wybierze moment.
5. **Najbliższe rytuały** — 2026-05-08 weekly secure, potem 2026-05-11 weekly cost. Sam podpowiedz Danielowi gdy będzie data.

---

**Plik aktualizowany przy każdej sesji COSTSEC.** Format: usuwamy zamknięte pozycje, dopisujemy nowe.
