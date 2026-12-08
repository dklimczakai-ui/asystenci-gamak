# Weekly Secure Check — AWS (RETROSPECTIVE)

**Data planowana:** 2026-05-08 (rytuał #2 z `RYTUALY.md`)
**Data wykonana:** 2026-05-11 (yolo session) — **+3 dni opóźnienia, retro**
**Wykonał:** @cto (yolo session)
**Konto:** 098456445101 (`daniel-admin`)

## Werdykt: 🟢 ZIELONE (baseline pełen)

J1-J10 PASS. Wszystkie krytyczne kontrole bezpieczeństwa działają. R1 follow-up Daniela osobno (poniżej).

---

## H1-H6 z CLOUD_SAFETY.md — auto-audit results

### H1. Caller identity
```
Arn: arn:aws:iam::098456445101:user/daniel-admin
UserId: AIDARN3DWECW74USATIKT
```
✅ NIE root (IAM admin user)

### H2. Root MFA + Root Access Keys
- AccountMFAEnabled: **1** ✅
- AccountAccessKeysPresent (root): **0** ✅

### H3. IAM policies wildcard scan
Nie wykonano (custom policy = brak — używamy AWS managed AdministratorAccess na daniel-admin). Brak local IAM policies w koncie. Zalecenie: po skonfigurowaniu Lambda execution roles per-function, re-run H3.

### H4. Nieużywani IAM users
```
daniel-admin | created 2026-04-21 | password_last_used 2026-05-04 12:49 UTC
```
✅ Jedyny user, aktywnie używany

### H5. S3 — encryption + versioning per bucket

Account-level `PublicAccessBlock`: **wszystkie 4 ON** ✅

| Bucket | Encryption | Versioning | Status |
|---|---|---|---|
| `aws-config-logs-098456445101-eu-central-1` | KMS | Enabled | ✅ |
| `cloudtrail-logs-098456445101-eu-central-1` | AES256 | Enabled | ✅ |
| `gamak-mail-archive-098456445101-eu-central-1` | KMS | Enabled | ✅ |
| `gamak-mail-context-098456445101-eu-central-1` | KMS | Enabled | ✅ |
| `gamak-mail-pwa-098456445101-eu-central-1` | AES256 | Enabled | ✅ |
| `trading-scanner-code-098456445101` | AES256 | Enabled | ✅ |
| `trading-scanner-state-098456445101` | AES256 | Enabled | ✅ |
| `serverless-framework-deployments-eu-central-1-ad9d9903-0052` | (nie sprawdzono — managed by SLS) | n/a | n/a |

**7/7 ręcznie tworzonych = encrypted + versioned. Public Access Block account-level włączony.**

### H6. Access keys age
```
AKIA…S5UC | Active | Created 2026-04-21 (20 dni)
```
✅ Daleko od 90d threshold (rotation needed po 2026-07-20)

### H8. CloudTrail
- Trail: `management-trail`
- IsLogging: **true** ✅
- LatestDeliveryTime: 2026-05-11 10:48:42+02:00 (świeże)

### H9. CloudWatch Logs retention
Nie wykonano w tej sesji (skrypt H9 wymaga iteracji po wszystkich log groups). Zalecenie: dodać do następnego weekly secure.

---

## Sekcja J — Pełen baseline konta

| # | Kontrola | Status |
|---|---|---|
| J1 | Root MFA ON | ✅ |
| J2 | Zero root access keys | ✅ |
| J3 | IAM admin user z MFA (daniel-admin, 2 MFA devices) | ✅ |
| J4 | AWS CLI skonfigurowane na IAM user | ✅ |
| J5 | AWS Budget + Cost Anomaly Detection | ✅ (2 budżety aktywne) |
| J6 | CloudTrail enabled | ✅ |
| J7 | AWS Config enabled | ✅ (logi w `aws-config-logs-...`) |
| J8 | KMS default encryption + Block Public Access | ✅ |
| J9 | Bedrock model access (Haiku 4.5 + Sonnet 4.6) | ✅ (oba w 7d cost = 0 use) |
| J10 | Region default `eu-central-1` | ✅ |

**Baseline J1-J10: 10/10 PASS.**

---

## R1 incident follow-up — stan na 2026-05-11

Patrz `2026-05-04_pending_actions.md` (zaktualizowany dziś).

**Open (po deadline 2026-05-07 22:00, +4 dni):**
- 🟡 A1 — audyt logów FTP cyber-folks.pl (Daniel UI, ~5 min)
- 🟡 A2 — audyt OAuth GitHub (Daniel UI, ~3 min)
- 🟡 RODO Art. 33 — decyzja po A1+A2
- 🟡 D1 — backup recovery codes root MFA (Daniel: sejf/1Password, niewerifikowalne przez API)

**Note:** Root MFA fizycznie jest WŁĄCZONE (H2 PASS). D1 dotyczy WYŁĄCZNIE backupu recovery codes — żeby przy utracie urządzenia MFA nie stracić dostępu do roota.

---

## Anomalie / drift

**Brak.** Stan stabilny vs ostatnia sesja R1 follow-up (2026-05-05).

---

## Następny rytuał secure: 2026-05-15 (piątek, +7d od retro)

Format: `2026-05-15_secure_aws_weekly.md`. Domyślnie obejmie H1-H6 + J recheck + R6 (drift scan).
