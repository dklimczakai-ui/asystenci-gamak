# SIGNAL_CONTRACT

Wspolny format sygnalu dla Notification Hub.

## Format v0.1

```json
{
  "source_system": "MAIL",
  "source_type": "draft_pending",
  "title": "Nowy draft wymaga decyzji",
  "summary": "Krotki opis bez PII i bez pelnej tresci maila.",
  "raw_payload_ref": "ddb://mail-drafts/<hash-lub-id>",
  "priority": 80,
  "category": "ACTION",
  "suggested_action": "Sprawdz draft w MAILE PWA.",
  "owner": "Daniel",
  "status": "NEW",
  "created_at": "2026-05-18T00:00:00Z",
  "dedup_key": "MAIL#draft_pending#<hash>",
  "test": true
}
```

## Pola

| Pole | Wymagane | Opis |
|---|---|---|
| `source_system` | tak | System zrodlowy, np. `MAIL`, `CLOUDCSO`, `COSTSEC`, `CLOUDWATCH`. |
| `source_type` | tak | Typ sygnalu w ramach systemu. |
| `title` | tak | Krotki tytul dla czlowieka. Bez sekretow i PII. |
| `summary` | tak | Streszczenie. Bez pelnej tresci maila, bez danych klienta, bez sekretow. |
| `raw_payload_ref` | tak | Referencja do zrodla albo bezpieczny hash. Nie pelny payload. |
| `priority` | tak | Liczba 0-100. 100 = najpilniejsze. |
| `category` | tak | Jedna z: `URGENT`, `ACTION`, `INFO`, `NOISE`. |
| `suggested_action` | tak | Co wlasciciel albo CTO ma zrobic dalej. |
| `owner` | tak | Domyslnie `Daniel`, `CTO`, `CSO`, `COSTSEC` albo nazwa roli. |
| `status` | tak | `NEW`, `REVIEWED`, `DONE`, `DISMISSED`, `SNOOZED`. |
| `created_at` | tak | ISO-8601 UTC. |
| `dedup_key` | tak | Stabilny klucz deduplikacji. |
| `test` | tak | `true` albo `false`. Testy maja krotsza retencje. |

## Zasady danych wrazliwych

- Pelna tresc maila zostaje w MAILE, nie w Hubie.
- Dane klienta zapisujemy jako hash albo referencje do istniejacego rekordu.
- Sekrety nigdy nie wchodza do eventu, DDB, CloudWatch ani dokumentacji.
- Jesli payload jest wrazliwy, `raw_payload_ref` ma wskazywac miejsce zrodlowe, np. `ddb://mail-emails/<id>` albo `s3://bucket/prefix/<key>`, bez kopiowania tresci.

## Normalizacja kategorii

- `URGENT` - wymaga reakcji tego samego dnia albo chroni przed szkoda.
- `ACTION` - wymaga decyzji albo pracy, ale nie jest krytyczne natychmiast.
- `INFO` - warto wiedziec, bez akcji teraz.
- `NOISE` - szum, false positive, dane do strojenia filtrow.

## Rozszerzenie dla MAIL system notifications

MAIL moze wysylac zwykle notyfikacje systemowe jako:

- `source_system`: `MAIL`,
- `source_type`: `system_notification`, `system_notification_review`, `classifier_unknown`, `transactional_notice`, `noise_digest`, `human_message_guard`,
- `raw_payload_ref`: `ddb://mail-emails/<message_id_prefix>` albo `sample://mail-system-notification/<id>`,
- `dedup_key`: `MAIL#<source_type>#<mailbox_hash>#<message_id_prefix>#<source_kind>`.

Dodatkowe pola, jesli beda potrzebne w `detail`, nie moga zawierac PII:

- `mail_signal_class`: `NOTIFICATION`, `HUMAN_MESSAGE`, `TRANSACTIONAL`, `NOISE`, `UNKNOWN`,
- `confidence`: liczba 0.0-1.0,
- `mailbox_action`: `KEEP_IN_INBOX`, `LABEL_ONLY`, `LABEL_AND_ARCHIVE`, `LABEL_NOISE`,
- `classifier_version`: np. `mail_system_signal_v0.1`.

Pelny temat, nadawca, body, zalaczniki i linki z tokenami zostaja poza Notification Hub.

`human_message_guard` sluzy do testow i kontroli regul: pokazuje, ze klasyfikator rozpoznal normalna wiadomosc czlowiek-do-czlowieka i nie powinien archiwizowac jej automatycznie. W produkcyjnym trybie moze zostac ograniczony do statystyki albo audytu, zeby nie zwiekszac szumu.

## Rozszerzenie dla COSTSEC

COSTSEC wysyla do huba tylko streszczenia ryzyk, kosztow i dryfu dokumentacji. Surowe outputy AWS, pelne logi, dane klientow i wartosci sekretow nie trafiaja do eventu.

Dozwolone typy startowe:

- `costsec_registry_drift`,
- `costsec_cost_anomaly`,
- `costsec_missing_tags`,
- `costsec_lambda_error_alarm`,
- `costsec_high_invocation_rate`,
- `costsec_secret_access_issue`,
- `costsec_no_signal_stale`,
- `costsec_retention_risk`,
- `costsec_r6_debt`.

Rekomendowany `dedup_key`:

```text
COSTSEC#<source_type>#<system>#<YYYY-MM-DD>
```

Dodatkowe pola w `detail`, jesli potrzebne:

- `affected_resource`: nazwa lub ARN zasobu bez sekretow,
- `risk_level`: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`,
- `estimated_monthly_cost_usd`: liczba albo `unknown`,
- `cost_window`: np. `last_7_days`,
- `costsec_ref`: referencja do karty albo audytu, np. `costsec://SYSTEMY.md#KARTA-4-NOTIFICATION`.

Jesli sygnal dotyczy sekretu, wolno zapisac nazwe i ARN sekretu, ale nigdy jego wartosc.
