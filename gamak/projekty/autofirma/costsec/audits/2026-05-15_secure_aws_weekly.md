# Weekly Secure Check - AWS

**Data:** 2026-05-15  
**Rytual:** COSTSEC #2 - weekly secure check  
**Wykonal:** @cto  
**Region:** `eu-central-1`  
**Konto:** `098456445101`  
**Zakres:** read-only H1-H9 + drift report + R6 scan

## Werdykt

**ZOLTE / operacyjnie OK.**

H1, H2, H4, H5, H6, H8 i H9 sa OK. H7 nie pokazal wartosci sekretow w env vars, ale wykryl nazwy zmiennych zwiazane z sekretami, ktore sa wskaznikami do AWS Secrets Manager albo kluczami S3. H3 wymaga osobnego pelnego skanu inline policies/managed AWS policies, bo ten rytual sprawdzil tylko brak lokalnych customer-managed policies.

Najwiekszy dlug nie jest w AWS runtime, tylko w R6: 32 historyczne wpisy `TODO` / `tymczasowe` / `placeholder` w CHANGELOG-ach, glownie MAILE.

## H1-H9

| Kontrola | Wynik | Dowod |
|---|---:|---|
| H1 IAM caller, nie root | PASS | `arn:aws:iam::098456445101:user/daniel-admin` |
| H2 Root MFA + brak root access keys | PASS | `AccountMFAEnabled=1`, `AccountAccessKeysPresent=0`; credential report: root MFA true, AK1 false, AK2 false |
| H3 IAM wildcard policies | WARN | Brak local customer-managed policies (`Policies=0`), ale pelny skan AWS managed/inline do dopisania |
| H4 Nieuzywani IAM users | PASS | 1 user: `daniel-admin`, aktywny w ostatnich 90 dniach |
| H5 S3 encryption + versioning | PASS | 8/8 bucketow: encryption enabled + versioning enabled |
| H6 Wiek access keys | PASS | `daniel-admin` access key age: 24 dni |
| H7 Lambda hardcoded secrets | WARN | 6 nazw env vars do review, bez wypisywania wartosci; lokalny kod wskazuje na Secrets Manager/S3 key, nie hardcoded secret |
| H8 CloudTrail enabled | PASS | `management-trail` IsLogging = true |
| H9 CloudWatch Logs retention | PASS | 0 log groups bez retention |

### H5 - S3

| Bucket | Encryption | Versioning |
|---|---|---|
| `aws-config-logs-098456445101-eu-central-1` | ENABLED | Enabled |
| `cloudtrail-logs-098456445101-eu-central-1` | ENABLED | Enabled |
| `gamak-mail-archive-098456445101-eu-central-1` | ENABLED | Enabled |
| `gamak-mail-context-098456445101-eu-central-1` | ENABLED | Enabled |
| `gamak-mail-pwa-098456445101-eu-central-1` | ENABLED | Enabled |
| `serverless-framework-deployments-eu-central-1-ad9d9903-0052` | ENABLED | Enabled |
| `trading-scanner-code-098456445101` | ENABLED | Enabled |
| `trading-scanner-state-098456445101` | ENABLED | Enabled |

### H7 - Lambda env vars

Wypisano tylko nazwy zmiennych, bez wartosci.

| Lambda | Env var | Ocena |
|---|---|---|
| `mail-processor` | `GMAIL_SECRET_ID` | OK jako wskaznik do Secrets Manager |
| `mail-gmail-watch-renew` | `SECRET_PREFIX` | OK jako prefix wyszukiwania sekretow |
| `mail-drafter` | `SENT_SAMPLES_KEY` | OK jako klucz obiektu S3, nie sekret |
| `mail-drafter` | `GMAIL_SECRET_ID` | OK jako wskaznik do Secrets Manager |
| `mail-agent-api` | `AGENT_API_SECRET_ID` | OK jako wskaznik do Secrets Manager |
| `mail-agent-api` | `GMAIL_SECRET_ID` | OK jako wskaznik do Secrets Manager |

Lokalny kod potwierdza uzycie:
- `mail-processor`: `os.environ["GMAIL_SECRET_ID"]`
- `mail-drafter`: `os.environ["GMAIL_SECRET_ID"]`, `SENT_SAMPLES_KEY`
- `mail-agent-api`: `GMAIL_SECRET_ID`, `AGENT_API_SECRET_ID`, potem `get_secret(...)`
- `mail-gmail-watch-renew`: `SECRET_PREFIX`, potem `secretsmanager.list_secrets(...)`

## Drift report

Live AWS:

| Zasob | Live |
|---|---:|
| Lambda | 10 |
| EventBridge rules | 6 |
| S3 buckets | 8 |
| CloudWatch metric alarms | 19 |

Porownanie z `costsec/docs/SYSTEMY.md`:
- MAILE dokumentuje 9/9 Lambd, a live AWS ma 10 Lambd lacznie.
- Roznica jest oczekiwana: dodatkowa Lambda `cloudcso-sales-radar` nalezy do CLOUDCSO.
- CloudWatch alarms: `SYSTEMY.md` dokumentuje 19 aktywnych alarmow, zgodne z live.
- EventBridge: `SYSTEMY.md` opisuje cron-y MAILE i `cloudcso-sales-radar-30min`; live count 6 wymaga dopisania pelnej listy regulek w nastepnej iteracji.
- S3: live 8 bucketow; `SYSTEMY.md` opisuje mail/context/archive/pwa i trading buckets, ale warto dopisac tabelke calosciowa 8/8.

## R6 scan - tymczasowe bez daty konca

Skan:

```text
Select-String projekty/autofirma/*/docs/CHANGELOG.md
Pattern: tymczas|temporary|TODO|na chwile|na razie|placeholder
```

Wynik: **32 trafienia**.

Najwazniejsze aktywne dlugi do review:

| Plik | Linie | Temat |
|---|---:|---|
| `maile/docs/CHANGELOG.md` | 290-292 | HIGH_AMOUNT alert / PWA VIP-KWOTA / apply_proposed_actions nadal opisane jako "na razie" |
| `maile/docs/CHANGELOG.md` | 430-436 | TODO/nice-to-have PWA: skeleton, history endpoint, maskable icons |
| `maile/docs/CHANGELOG.md` | 681, 733 | auth/JWT validation historycznie oznaczone jako TODO/NA RAZIE |
| `maile/docs/CHANGELOG.md` | 1042 | CRM lookup moze toksycznie klasyfikowac mass mailery; TODO block/exclude rule |
| `maile/docs/CHANGELOG.md` | 1586+ | GCP/PubSub TODO historyczne |

Nie zmieniam tresci historycznych CHANGELOG-ow w tym audycie. Decyzja na kolejna runde: wybrac 3 nadal aktualne wpisy R6 i nadac im status: `zamkniete`, `deadline`, albo `usuniete z backlogu`.

## Decyzje / nastepne akcje

1. Dopisac do `costsec/docs/SYSTEMY.md` snapshot live AWS: 10 Lambda, 6 EventBridge, 8 S3, 19 alarms.
2. Rozszerzyc H3 w kolejnym rytuale o AWS managed policies i inline role policies, nie tylko local customer-managed policies.
3. DONE 2026-05-15: R6 triage dla MAILE zapisany w `maile/docs/ROADMAP.md`. `apply_proposed_actions` zostaje manualny do review 2026-06-05, JWT validation ma deadline 2026-05-22, CRM mass-mailer exclude zamkniete.
4. H7 zostaje jako WARN, nie FAIL: nazwy env vars sa wskaznikami do sekretow, nie wartosciami sekretow.

## Status

Rytual wykonany bez zmian produkcyjnych. Nie bylo deploya, tworzenia zasobow, kasowania zasobow ani modyfikacji IAM.
