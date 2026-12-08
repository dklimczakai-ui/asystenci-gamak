# Preview manifestu syncu kontekstu Cloud CSO

Status: sync wykonany, manifest lokalny i S3 zgodne.
Data: 2026-05-11
Cel: pokazac liste plikow, rozmiary i SHA256 przed jakimkolwiek syncem do S3.

## Docelowy prefiks wedlug planu

`s3://gamak-mail-context-098456445101-eu-central-1/cloudcso/context/`

## Pliki do pierwszego syncu

| Plik | Status | Rozmiar bajty | SHA256 |
|---|---|---:|---|
| `projekty/autofirma/cloudcso/context/oferta.md` | required | 11493 | `CEA2F9253767C998AC06E3858CE71DBBA6A1C9F80662DDC035EFEEAB2E69676B` |
| `projekty/autofirma/cloudcso/context/persona.md` | required | 7471 | `70E448E6F018E42FE237765EBEAB69AD3F1AD0FE2CF65F31B7CC5D716889EECE` |
| `projekty/autofirma/cloudcso/context/ghost.md` | required | 13241 | `4995CA21C0F44266030026C868BBFBBB113F85DD4F024BF84818A7645B78F093` |
| `projekty/autofirma/cloudcso/context/cso.md` | required | 13450 | `BD2CACE64E2743CAC51890B8F3B4578F5E41B709876FABB90E415E262BB5C511` |

## Kontrole przed uploadem

- Sync obejmuje tylko 4 zaakceptowane pliki kontekstu.
- Backupy `*.bak_*` nie ida do chmury.
- Nie idzie cale repo.
- Nie ida maile klientow.
- Nie ida rekordy CRM ani DynamoDB.
- Nie ida sekrety, tokeny, OAuth, magic linki, hasla ani konfiguracja lokalna.
- Upload wymaga osobnego OK Daniela.

## Status

Upload wykonano 2026-05-11 po zielonym swietle Daniela.
Nie utworzono bucketa.
Nie zmieniono MAILE.
Nie zmieniono IAM.
Nie zmieniono Secrets Manager.

Obiekty w S3:

- `cloudcso/context/oferta.md`
- `cloudcso/context/persona.md`
- `cloudcso/context/ghost.md`
- `cloudcso/context/cso.md`
- `cloudcso/context/manifest.json`
