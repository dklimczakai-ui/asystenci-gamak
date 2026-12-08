# Owner Decision Loop: CLOUDCSO

Status: fallback lokalny. Kanal glowny od 2026-05-11 to zdalne MAILE PWA/API.
Data: 2026-05-11

## Kanal glowny

Cloud CSO ma zdalny kanal decyzji w istniejacym panelu MAILE PWA:

```text
https://d1bdg0m4gbjeu1.cloudfront.net/
```

Zakladka `CSO` czyta aktywne decyzje z DynamoDB `cloudcso-decisions` przez:

```text
GET /agent/cloudcso
POST /agent/cloudcso/action
```

API jest wystawione przez istniejacy `mail-agent-api` i chronione tym samym Bearer tokenem co panel MAILE. Token jest w AWS Secrets Manager. Wartosc tokenu nie jest zapisywana w repo, dokumentacji ani logach.

PWA zapisuje tylko decyzje wlasciciela: `TAK`, `POPRAW` albo `NIE`. Sam zapis `TAK` nadal nie wysyla maila.

## Fallback lokalny

Lokalny terminal zostaje jako awaryjny i developerski fallback, gdy PWA albo API nie dziala.

## Cel

Owner Decision Loop daje Danielowi prosty terminalowy kanał decyzji dla Cloud CSO:

1. `TAK` - draft jest zaakceptowany jako kolejny krok, ale skrypt niczego nie wysyła.
2. `POPRAW` - draft wymaga poprawki i wraca do pętli Cloud CSO.
3. `NIE` - temat zostaje bez wysyłki.

To jest warstwa decyzji, nie system wysyłki.

## Plik

```text
scripts/decision_queue.py
```

## Komendy

Lista decyzji:

```powershell
python projekty\autofirma\cloudcso\scripts\decision_queue.py list --limit 10
```

Bezpieczny podgląd jednej decyzji:

```powershell
python projekty\autofirma\cloudcso\scripts\decision_queue.py show CLOUDCSO-DEC-002
```

Test decyzji bez zapisu:

```powershell
python projekty\autofirma\cloudcso\scripts\decision_queue.py decide CLOUDCSO-DEC-002 NIE --dry-run
```

Zapis decyzji:

```powershell
python projekty\autofirma\cloudcso\scripts\decision_queue.py decide CLOUDCSO-DEC-002 NIE --comment "po terminie ofert"
```

## Zasady bezpieczeństwa

Skrypt:

- nie wysyła maili,
- nie archiwizuje wiadomości,
- nie zmienia CRM,
- nie zmienia MAILE,
- nie czyta sekretów,
- nie pokazuje pełnych maili,
- nie zapisuje pełnych draftów,
- zapisuje tylko bezpieczny skrót komentarza i hash komentarza.

## Co zapisuje do DynamoDB

Tabela: `cloudcso-decisions`

Dozwolone pola:

- `owner_decision_status`,
- `owner_decision`,
- `owner_decision_at`,
- `owner_decision_source`,
- `owner_comment_summary`,
- `owner_comment_hash`,
- `send_performed = false`,
- `safety_note`,
- `updated_at`.

## Statusy

| Decyzja | Status w bazie | Znaczenie |
|---|---|---|
| `TAK` | `OWNER_APPROVED_FOR_NEXT_STEP` | Daniel zaakceptował treść jako kolejny krok. Wysyłka nadal wymaga osobnego kanału. |
| `POPRAW` | `OWNER_REQUESTED_REWRITE` | Cloud CSO ma przepisać draft według instrukcji i ponownie przejść Agent Harness Quality Gate. |
| `NIE` | `OWNER_REJECTED` | Temat zostaje bez wysyłki. |

## Granica v0

W v0 `TAK` nie jest komendą wysyłki. To tylko decyzja właściciela zapisana jako sygnał uczenia.

Wysyłka po `TAK` będzie osobnym krokiem integracji z MAILE / DRAFT protocol i wymaga osobnego potwierdzenia dla konkretnego maila.
