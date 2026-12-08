# Sales Radar v1

Status: Lambda wdrożona, manual invoke PASS, scheduler 30 minut włączony.
Data: 2026-05-11

## Cel

Sales Radar v1 ma być pierwszą właściwą pętlą Cloud CSO:

1. czyta wybrane rekordy z `mail-emails` w trybie read only,
2. ładuje zaakceptowany kontekst Cloud CSO z S3,
3. analizuje semantycznie maila przez Bedrock,
4. przygotowuje bezpieczny draft odpowiedzi,
5. przepuszcza wynik przez Agent Harness Quality Gate,
6. zapisuje decyzję do `cloudcso-decisions`,
7. czeka na decyzję właściciela.

## Plik

Kod:

`lambda/cloudcso-sales-radar/lambda_function.py`

Lambda:

`cloudcso-sales-radar`

Rola:

`cloudcso-sales-radar-role`

Scheduler:

`cloudcso-sales-radar-30min`

## Granice

Sales Radar v1 nie robi:

- Gmail API,
- Gmail draft,
- wysyłki,
- archiwizacji,
- zmian w CRM,
- zmian w MAILE,
- zmian w Secrets Manager.

## Dane

Wejście:

- `mail-emails`, tylko kategorie `LEAD` i `KLIENT`,
- metadane maila: temat, snippet, klasyfikacja, powód klasyfikacji,
- kontekst S3: `oferta.md`, `persona.md`, `ghost.md`, `cso.md`.

Wyjście:

- rekord w `cloudcso-decisions`,
- draft jako tekst tylko w bezpiecznym kanale wywołania; pełny draft nie jest zapisywany do DDB v1,
- status `PASS`, `POPRAW` albo `STOP`,
- pytanie do właściciela.

## Wymagane env vars

| Env | Domyślnie |
|---|---|
| `AWS_REGION` | `eu-central-1` |
| `EMAILS_TABLE` | `mail-emails` |
| `DECISIONS_TABLE` | `cloudcso-decisions` |
| `CONTEXT_BUCKET` | `gamak-mail-context-098456445101-eu-central-1` |
| `CONTEXT_PREFIX` | `cloudcso/context` |
| `BEDROCK_MODEL_ID` | `eu.anthropic.claude-sonnet-4-6` |
| `MAX_CONTEXT_BYTES` | `20000` |

## IAM minimum

Lambda potrzebuje:

- `dynamodb:Scan` na `mail-emails`,
- `dynamodb:PutItem` na `cloudcso-decisions`,
- `s3:GetObject` na `gamak-mail-context-098456445101-eu-central-1/cloudcso/context/*`,
- `bedrock:InvokeModel` na wybrany model,
- CloudWatch Logs z retention 14 dni.

Nie potrzebuje:

- `gmail.*`,
- Secrets Manager,
- `dynamodb:UpdateItem` na MAILE,
- `dynamodb:DeleteItem`,
- `s3:PutObject`,
- API Gateway,
- publicznego endpointu.

## Następny krok po kodzie

1. Spakować Lambdę. DONE
2. Utworzyć minimalną IAM role. DONE
3. Utworzyć Lambdę z timeoutem 29s i pamięcią 512 MB. DONE
4. Ustawić retention logów 14 dni. DONE
5. Manual invoke z `limit=1`. DONE
6. Sprawdzić rekord w `cloudcso-decisions`. DONE
7. Dopiero potem rozważyć EventBridge co 30 minut. DONE

Scheduler jest włączony jako EventBridge `rate(30 minutes)` z payloadem `{"limit":1,"write_decision":true}`.

## Test 2026-05-11

Manual invoke:

- processed: 1,
- result: `PASS`,
- intent: `SUPPORT`,
- action: `CUSTOMER_SUCCESS`,
- DDB: zapisano tylko metadane,
- pełny draft: nie zapisany do DDB,
- Gmail: bez zmian,
- MAILE: bez zmian,
- CRM: bez zmian.

Po pierwszym invoke zaostrzono sanitizację DDB: usunięto `draft_reply` i `owner_question` z rekordu testowego oraz zmieniono kod tak, aby kolejne rekordy zapisywały tylko bezpieczne metadane.

Po teście Owner Decision Loop doprecyzowano zapis statusu:

- leady i tematy sprzedażowe dostają `WAITING_OWNER_DECISION`,
- support, spam, info i customer success dostają `AUTO_ROUTED_NOT_SALES`,
- `harness_status` pozostaje osobnym polem jakości,
- `requires_owner_decision` jest jawnie zapisane jako boolean.

## Deduplikacja

Lambda sprawdza `cloudcso-decisions` po `mail_message_hash`.

Jeśli mail był już analizowany:

- nie wywołuje Bedrock,
- nie zapisuje nowego rekordu,
- zwraca `already_analyzed`.

## Rollback / stop scheduler

Żeby zatrzymać radar bez usuwania zasobów:

`aws events disable-rule --name cloudcso-sales-radar-30min --region eu-central-1`

Żeby odpiąć target:

`aws events remove-targets --rule cloudcso-sales-radar-30min --ids cloudcso-sales-radar --region eu-central-1`

## Aktualizacja 2026-05-12 - draft artifacts i POPRAW loop

Cloud CSO przechodzi z modelu "draft tylko w manualnym invoke" na bezpieczny model artefaktow:

- pelny draft nie trafia do DynamoDB,
- `cloudcso-sales-radar` zapisuje draft do prywatnego S3 jako `cloudcso/drafts/{decision_id}/v1.txt`,
- `cloudcso-decisions` trzyma tylko metadane, hash, dlugosc, wersje i klucz S3 draftu,
- MAILE PWA pobiera draft po autoryzacji przez `GET /agent/cloudcso/draft`,
- decyzja `POPRAW` przepisuje aktualny draft, uruchamia Agent Harness Quality Gate i zapisuje kolejna wersje `v2.txt`, `v3.txt` itd.,
- po `POPRAW` status wraca do `WAITING_OWNER_DECISION`,
- zadna wersja tej petli nie wysyla maila, nie archiwizuje skrzynki i nie zmienia CRM.

Nowe uprawnienia minimalne:

- `cloudcso-sales-radar-role`: `s3:PutObject` tylko na prefix draftow `cloudcso/drafts/*`,
- `mail-agent-api-role`: `s3:GetObject` i `s3:PutObject` tylko na prefix draftow, `s3:GetObject` na kontekst Cloud CSO oraz `bedrock:InvokeModel` dla rewrite + Agent Harness Quality Gate.
