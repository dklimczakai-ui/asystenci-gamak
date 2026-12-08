# Meta Social MCP — GAMAK

Jeden lokalny konektor do własnych stron Facebook i profesjonalnych kont Instagram. Korzysta bezpośrednio z Meta Graph API `v25.0`.

## Bezpieczeństwo

- Tokeny nie trafiają do repo, `.mcp.json`, chatu ani argumentów poleceń.
- Sekrety są w `%USERPROFILE%\.meta-social-mcp\credentials.json` z ograniczonym ACL.
- App Secret i wejściowy Access Token są używane tylko podczas konfiguracji i nie są zapisywane.
- Każda marka ma osobny Page Access Token; nie współdzielimy tokenów między profilem Daniela i przyszłymi profilami GAMAK.
- Kolejne marki można dodawać etapami. Kreator scala profile i nie nadpisuje wcześniejszych dostępów bez potwierdzenia.
- Narzędzia publikujące wykonują domyślnie tylko `dry_run`. Realna publikacja wymaga `dry_run=false` i frazy `PUBLIKUJ:<profil>`.
- Konektor nie udostępnia kasowania postów, komentarzy ani wiadomości prywatnych.

## Instalacja

```powershell
powershell -ExecutionPolicy Bypass -File .\narzedzia\meta-social-mcp\install.ps1
```

## Konfiguracja Meta

1. Otwórz dashboard aplikacji i Graph API Explorer:

```powershell
powershell -ExecutionPolicy Bypass -File .\narzedzia\meta-social-mcp\open_meta_setup.ps1 [APP_ID]
```

2. Wygeneruj User Access Token z minimalnymi uprawnieniami:

   - `pages_show_list`
   - `pages_read_engagement`
   - `pages_read_user_content`
   - `pages_manage_posts`
   - `business_management`
   - `instagram_basic`
   - `instagram_content_publish`
   - `instagram_manage_insights`

3. Dla aplikacji Daniel Klimczak AI uruchom lokalne okno z maskowanymi polami. Kreator sam rozpoznaje token typu `USER` lub `PAGE`:

```powershell
.\narzedzia\meta-social-mcp\.venv\Scripts\python.exe .\narzedzia\meta-social-mcp\bootstrap_gui.py
```

Dla kolejnej aplikacji podaj jej App ID i etykietę okna, np.:

```powershell
.\narzedzia\meta-social-mcp\.venv\Scripts\python.exe .\narzedzia\meta-social-mcp\bootstrap_gui.py --app-id 1692309505338820 --label GAMAK
```

Ogólny wariant tekstowy dla kolejnych aplikacji:

```powershell
.\narzedzia\meta-social-mcp\.venv\Scripts\python.exe .\narzedzia\meta-social-mcp\bootstrap_credentials.py --app-id [APP_ID] --token-kind auto
```

4. Test read-only:

```powershell
.\narzedzia\meta-social-mcp\.venv\Scripts\python.exe .\narzedzia\meta-social-mcp\doctor.py
```

## Narzędzia MCP

- `meta_list_profiles`
- `meta_validate_profile`
- `facebook_get_page_info`
- `facebook_get_posts`
- `facebook_publish_post` — chronione dry-run + potwierdzenie
- `instagram_get_profile`
- `instagram_get_media`
- `instagram_get_media_insights`
- `instagram_publish_image` — chronione dry-run + potwierdzenie

## App Review

Dla aplikacji używanej wyłącznie do stron i kont własnej firmy Meta dokumentuje Standard Access bez obowiązkowego App Review. Advanced Access i App Review są potrzebne, gdy aplikacja ma obsługiwać firmy, których właściciel aplikacji nie posiada lub nimi nie zarządza, albo funkcje wymagające Advanced Access.
