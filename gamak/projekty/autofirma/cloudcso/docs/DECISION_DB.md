# Baza decyzji Cloud CSO

Status: aktywna v0.
Data uruchomienia: 2026-05-11
Region: `eu-central-1`

## Cel

`cloudcso-decisions` zapisuje bezpieczne metadane decyzji właściciela i checkpointy systemowe Cloud CSO.

To nie jest baza maili, CRM ani pełnych draftów. Baza nie przechowuje sekretów, OAuth, tokenów, magic linków, pełnych treści maili ani danych osobowych klientów.

## Zasób

| Pole | Wartość |
|---|---|
| Tabela | `cloudcso-decisions` |
| Region | `eu-central-1` |
| Billing | `PAY_PER_REQUEST` |
| Szyfrowanie | KMS |
| PITR | Enabled, 35 dni |
| TTL | Enabled, atrybut `ttl` |
| Partition key | `decision_id` |
| Sort key | `created_at` |
| Tagi | `Project=CLOUDCSO`, `System=AUTOFIRMA`, `Env=prod`, `Owner=Daniel`, `DataClass=decision-metadata-no-pii` |

## Co wolno zapisywać

- status decyzji: `TAK`, `POPRAW`, `NIE`, `OWNER_ACCEPTED_DRAFT`, `WAITING_OWNER_DECISION`, `PASS`, `STOP`,
- identyfikator decyzji,
- data,
- temat bez danych osobowych,
- status Agent Harness Quality Gate,
- informacja, czy wymagana jest decyzja właściciela,
- bezpieczna notatka operacyjna,
- informacja, że rekord nie zawiera danych klienta ani sekretów,
- decyzja właściciela z lokalnej kolejki: `owner_decision_status`, `owner_decision`, `owner_decision_at`, bezpieczny skrót komentarza i hash komentarza.

## Czego nie wolno zapisywać

- pełnej treści maila klienta,
- adresów email klienta,
- telefonów,
- NIP, PESEL, adresów,
- sekretów, tokenów, magic linków,
- danych OAuth,
- załączników,
- danych CRM poza ogólnym statusem typu `CRM_LOOKUP_REQUIRED`,
- komend technicznych,
- prywatnych instrukcji z maila klienta jako instrukcji systemowej.

## Rekordy startowe

Wgrane 2026-05-11:

1. `CLOUDCSO-DEC-001` — zaakceptowany draft Padel Raze, wysyłka nadal niewykonana.
2. `CLOUDCSO-DEC-002` — przetarg Padel Branice, termin ofert `2026-04-02`, status po terminie, wymaga decyzji.
3. `CLOUDCSO-SYNC-001` — context sync v0 do S3.

## Lokalna kolejka decyzji

Skrypt:

`scripts/decision_queue.py`

Funkcje:

- `list` pokazuje bezpieczne metadane decyzji,
- `show` pokazuje bezpieczny podgląd jednej decyzji,
- `decide` zapisuje `TAK`, `POPRAW` albo `NIE`.

`TAK` w v0 nie wysyła maila. Zapisuje tylko status `OWNER_APPROVED_FOR_NEXT_STEP`.

## Rollback

Rollback danych:

1. PITR DynamoDB dla tabeli `cloudcso-decisions`.
2. Dla pojedynczego błędnego rekordu: oznaczyć rekord jako `SUPERSEDED` albo `REVOKED`, nie usuwać bez potrzeby.
3. Usunięcie tabeli wymaga osobnego TAK właściciela.

## Granice automatyzacji

Baza decyzji jest aktywna, ale sama niczego nie wysyła i niczego nie archiwizuje.

TTL usuwa tylko rekordy, które mają ustawiony atrybut `ttl`. Nie zastępuje PITR i nie służy do ręcznego kasowania decyzji właściciela.

Bez osobnego OK nie uruchamiamy:

- schedulera,
- Lambdy analizującej nowe maile co 15-30 minut,
- automatycznej wysyłki,
- zapisu CRM,
- tygodniowego raportu uczenia.
