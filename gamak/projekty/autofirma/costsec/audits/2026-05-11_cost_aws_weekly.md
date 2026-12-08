# Weekly Cost Check — AWS

**Data:** 2026-05-11 (rytuał #1 z `RYTUALY.md`, scheduled)
**Wykonał:** @cto (yolo session)
**Konto:** 098456445101 (`daniel-admin`)
**Okres:** 2026-05-04 → 2026-05-11 (7 dni) + MTD 2026-05-01 → 2026-05-11

## Werdykt: 🟢 ZIELONE

Zero drift. Cost ~$0 net (Data Transfer rebate kompensuje storage). Wszystko mieści się w Free Tier.

---

## Snapshot

### Budget vs Actual (kalendarzowy maj 01-11.05)

| Budget | Limit | ActualSpend MTD | Forecasted | Status |
|---|---|---|---|---|
| monthly-25usd-alert | $25 | $14.963 (gross, pre-credit) | n/a | 🟢 60% wykorzystane |
| zero-spend-alert | $1 | $0.00 (net post-credit) | n/a | 🟢 OK |

**Rozbieżność wyjaśniona:** AWS Budgets pokazuje **gross spend** (pre-Free-Tier-credit), Cost Explorer pokazuje **net unblended** (post-credit). Gross $14.96/mies = oczekiwany koszt po wyjściu z Free Tier; net $0 = aktualny realny outlay.

### Cost Explorer 7d (2026-05-04 → 05-11) by service

| Usługa | UnblendedCost (USD) | Komentarz |
|---|---|---|
| EC2 - Other (EBS storage) | +0.0347 | trading-scanner volume `vol-080ad0415870361f5` (8GB gp3) |
| AWS Data Transfer | -0.0347 | Rebate Free Tier — kompensuje EBS |
| S3 | +0.0000239 | minimal storage requests |
| DynamoDB | +0.0000000061 | minimal reads |
| Secrets Manager | +0.0000003 | minimal API calls |
| **NET 7d** | **~$0** | **brak realnego kosztu** |

### Cost Explorer MTD (2026-05-01 → 05-11)

NET: **−$0.0349 USD** (po creditach, czyli net refund minimalny). Brak nowych usług, brak nowych Lambd, brak driftu vs poprzedni miesiąc.

---

## Stan zasobów (snapshot)

- **EC2:** 1 instancja `trading-scanner` (t3.micro, running) — znany z runbooka, oczekiwany
- **Budget alarms:** 2 aktywne (monthly-25usd + zero-spend), oba zielone
- **CloudTrail `management-trail`:** logging aktywne, ostatnia dostawa 2026-05-11T10:48:42+02:00 ✅
- **Root MFA:** włączone ✅ (sekcja H2 CLOUD_SAFETY: PASS)
- **Root Access Keys:** brak ✅ (sekcja H2 CLOUD_SAFETY: PASS)
- **IAM Users:** 1 (`daniel-admin`)

---

## Anomalie / drift

**Brak anomalii.** Wszystkie usługi w stanie steady-state, koszty zgodne z oczekiwaniami:

- Lambda: $0 (free tier mieści 9 funkcji)
- DynamoDB: $0 (4 tabele pay-per-request, minimalne reads/writes)
- S3: $0.000024/7d (8 bucketów, minimalne requests)
- Bedrock (Claude Haiku 4.5 + Sonnet 4.6): $0 (brak użycia w okresie)
- EC2 t3.micro: $0 (free tier 750h/mies, instancja running 24/7 = 168h/tydz mieści się)
- API Gateway: $0 (3 routes, brak ruchu z zewnątrz)

---

## Y10 — EBS encryption (zaległy dług techniczny)

**Status:** OTWARTE od audytu 2026-05-04 (sesja YOLO N6 close).

`trading-scanner` EBS root volume `vol-080ad0415870361f5` (8GB gp3) **NIE jest zaszyfrowany** — narusza V5 z `ZASADY.md`.

Plan rollback (z `2026-05-04_pending_actions.md`):
1. Snapshot
2. Create encrypted volume z snap (KMS)
3. EC2 stop → detach old → attach new → start (~5 min downtime)
4. Test scanner (V5 trading deployed, V6 weex + V6.1 gate)
5. Delete old volume po 7d

**Wymaga osobnego TAK Daniela** (R4 + R2). Niepilne — instancja w VPC z restrykcyjnym SG, ryzyko ekspozycji niskie. Trigger: najbliższe okno serwisowe trading (np. weekend gdy V6.x w pauzie).

---

## Akcje wynikające

**Brak akcji wymaganych dla cost.** Free Tier szczelny, drift ZERO.

**Y10 EBS encryption** — czeka na osobny TAK Daniela (out of scope tego rytuału).

---

## Następny rytuał cost: 2026-05-18 (poniedziałek, +7d)

Format: ten sam plik z datą `2026-05-18_cost_aws_weekly.md` w `costsec/audits/`. Porównanie delta vs ten raport.
