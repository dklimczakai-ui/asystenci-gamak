# Plan syncu kontekstu Cloud CSO do chmury

Status: wykonane, sync jednorazowy v0.
Data: 2026-05-11
Zakres: tylko zaakceptowane pliki kontekstu Cloud CSO.

Ten dokument domyka Krok 8. Nie utworzono bucketa, nie zmieniono MAILE, nie dodano sekretow i nie uruchomiono automatyzacji.

## Zrodla sprawdzone

- `projekty/autofirma/maile/docs/ROADMAP.md`
- `projekty/autofirma/maile/docs/SYSTEM_MAP.md`
- `projekty/autofirma/costsec/docs/ZASADY.md`
- `dane/api-inventory.md`
- `.claude/rules/cloud_safety.md`
- `.claude/rules/credential-protection.md`
- `projekty/autofirma/cloudcso/docs/ROADMAP.md`
- `projekty/autofirma/cloudcso/docs/SECURITY.md`

## Rekomendacja na dzis

Najlepszy wariant dla obecnego systemu: uzyc istniejacego prywatnego zasobu S3 od MAILE jako oddzielnego prefiksu Cloud CSO, bez zmiany dzialania MAILE.

Proponowany prefiks:

`s3://gamak-mail-context-098456445101-eu-central-1/cloudcso/context/`

Sync wykonany 2026-05-11 po zielonym swietle Daniela w czacie.

Dlaczego:

- MAILE juz ma model Local Context -> S3 Context.
- Cloud CSO jest downstream od MAILE, wiec nie potrzebuje osobnego mechanizmu na start.
- Nie tworzymy nowego bucketa, nie zwiekszamy liczby zasobow i nie komplikujemy COSTSEC.
- Nadal rozdzielamy kontekst przez prefiks `cloudcso/`, tagi i manifest.

Alternatywa pozniejsza, jesli Daniel chce twardsza izolacje:

`gamak-cloudcso-context-prod-[account]-eu-central-1`

Ta alternatywa wymaga osobnego bucketa, osobnych polityk IAM i osobnego wpisu w inventory.

## Parametry planu

| Obszar | Plan |
|---|---|
| Region | `eu-central-1` |
| Zasob S3 | Istniejacy bucket kontekstu MAILE `gamak-mail-context-098456445101-eu-central-1`, osobny prefiks `cloudcso/context/` |
| Publiczny dostep | BlockPublicAccess 4/4 musi byc wlaczone |
| Versioning | Wymagany, bo kontekst moze byc nadpisywany kolejnymi wersjami |
| Szyfrowanie | SSE-KMS albo szyfrowanie zgodne z istniejacym standardem MAILE |
| Lifecycle | Stare wersje kontekstu po 90 dniach do usuniecia albo cold storage, zgodnie z COSTSEC |
| Tagi | `Project=CLOUDCSO`, `System=AUTOFIRMA`, `Env=prod`, `Owner=Daniel`, `DataClass=context-no-pii` |
| Logi | Sync v0 nie wymaga nowych logow CloudWatch; jesli powstanie Lambda, retention 14 dni |
| IAM minimum | Dostep tylko do prefiksu `cloudcso/context/` i manifestu, bez wildcardow globalnych |
| Sekrety | Brak nowych sekretow na sync v0; produkcyjne sekrety tylko Secrets Manager, nigdy git/env/changelog |
| Koszt | Przy 4 plikach markdown koszt praktycznie pomijalny; bez nowego compute i bez schedulera |
| Rollback | S3 Versioning + lokalny backup + manifest poprzedniej wersji |
| Inventory | Kazdy nowy prefiks, bucket, IAM policy albo KMS musi wejsc do spisu zasobow |
| COSTSEC | Dopisac zasade, ze Cloud CSO synchronizuje tylko zaakceptowany kontekst bez danych klientow i sekretow |

## Pliki objete syncem

W pierwszym syncu wolno uwzglednic tylko:

| Plik lokalny | Status w manifescie | Uwagi |
|---|---|---|
| `projekty/autofirma/cloudcso/context/oferta.md` | wymagany | Zrodlo prawdy oferty Cloud CSO |
| `projekty/autofirma/cloudcso/context/persona.md` | wymagany | Istnieje, bez danych osobowych realnych klientow |
| `projekty/autofirma/cloudcso/context/ghost.md` | wymagany | Styl pisania, bez sekretow |
| `projekty/autofirma/cloudcso/context/cso.md` | wymagany | Reguly sprzedazy i klasyfikacji |

Nie syncujemy:

- calego repo,
- backupow `*.bak_*`,
- maili klientow,
- rekordow z DynamoDB,
- CRM,
- logow,
- sekretow,
- plikow konfiguracyjnych MAILE,
- `config.local.yaml`,
- danych OAuth,
- magic linkow,
- tokenow,
- komend technicznych do tresci maili.

## Manifest wersji

Przy pierwszym uploadzie powinien powstac manifest, np.:

`s3://gamak-mail-context-098456445101-eu-central-1/cloudcso/context/manifest.json`

Minimalne pola manifestu:

- `system`: `CLOUDCSO`
- `environment`: `prod`
- `approved_by`: `Daniel`
- `approved_at`: data zatwierdzenia
- `source_commit`: jesli dostepny
- `files`: lista plikow
- `local_path`
- `s3_key`
- `status`: `required`, `optional` albo `accepted_missing`
- `sha256`
- `size_bytes`
- `source`: plik lokalny
- `contains_customer_data`: `false`
- `contains_secrets`: `false`

Brak `persona.md` w przyszlosci nie blokuje syncu, ale musi byc opisany jako `accepted_missing`. Aktualnie `persona.md` istnieje, wiec ma status `required`.

## Walidacja przed uploadem

Przed pierwszym uploadem Cloud CSO ma pokazac Danielowi:

1. liste dokladnych plikow,
2. hash SHA256 kazdego pliku,
3. rozmiar kazdego pliku,
4. docelowy bucket i prefiks,
5. koszt i ryzyko,
6. informacje, ze nie ma sekretow ani danych klientow,
7. wpis do CHANGELOG planowany po syncu.

## Walidacja po uploadzie

Po zatwierdzonym syncu trzeba sprawdzic:

1. liste obiektow w prefiksie S3,
2. metadane albo manifest z SHA256,
3. zgodnosc hash local kontra manifest,
4. brak publicznego dostepu,
5. versioning,
6. szyfrowanie,
7. wpis w CHANGELOG,
8. wpis w inventory, jesli doszedl nowy prefiks, policy albo zasob.

### Wynik walidacji 2026-05-11

- Lista obiektow w prefiksie S3: PASS, 5 obiektow.
- Metadane SHA256: PASS, zapisane na obiektach.
- Rozmiary local kontra S3: PASS.
- Public access block: PASS, 4/4 wlaczone.
- Versioning: PASS, `Enabled`.
- Szyfrowanie: PASS, `aws:kms`.
- MAILE config: bez zmian.
- IAM: bez zmian.
- Secrets Manager: bez zmian.

## Rollback

Rollback ma wygladac tak:

1. wskazac poprzedni manifest,
2. przywrocic poprzednie wersje obiektow S3 przez versioning,
3. ponownie zweryfikowac hash,
4. dopisac wpis do CHANGELOG,
5. jesli blad dotyczyl danych klienta albo sekretu, traktowac to jako incydent COSTSEC.

## Wymagane decyzje Daniela przed syncem

1. Czy uzywamy istniejacego bucketa kontekstu MAILE `gamak-mail-context-098456445101-eu-central-1` z prefiksem `cloudcso/context/`.
2. Czy Daniel akceptuje liste 4 plikow do uploadu.
3. Czy wpisujemy nowy prefiks Cloud CSO do inventory i COSTSEC.
4. Czy sync jest jednorazowy reczny, czy pozniej ma powstac skrypt.
5. Czy po syncu Cloud CSO moze uzywac tego kontekstu w AWS pipeline Fazy 1.

## STOP przed wdrozeniem

Bez osobnego OK Daniela nie wolno:

- tworzyc nowego bucketa,
- wykonywac uploadu,
- uruchamiac `aws s3 sync`,
- dodawac polityk IAM,
- zmieniac MAILE,
- zmieniac konfiguracji Secrets Manager,
- uruchamiac schedulera,
- zapisywac danych klientow do S3.
