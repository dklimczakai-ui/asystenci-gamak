"""Interaktywny zapis nowych tokenów Meta poza repo i bez echa w terminalu."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from meta_client import DEFAULT_API_VERSION, DEFAULT_CREDENTIALS_PATH


def _slug(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_value = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value.lower()).strip("-")
    if "gamak" in slug:
        return "gamak"
    if "pure-technology" in slug:
        return "puretechnology"
    if "primroses" in slug:
        return "primroses"
    if "daniel" in slug and "ai" in slug:
        return "daniel-ai"
    return slug or "meta-profile"


def _load_existing_profiles(path: Path) -> dict[str, Any]:
    """Wczytaj istniejące profile bez ujawniania sekretów i zachowaj je przy merge."""
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(
            "Istniejący credentials.json jest niepoprawny; przerwano bez nadpisania."
        ) from exc
    profiles = payload.get("profiles")
    if not isinstance(profiles, dict):
        raise RuntimeError(
            "Istniejący credentials.json nie ma poprawnej sekcji profiles."
        )
    return profiles


def _api_error(payload: Any, fallback: str) -> RuntimeError:
    if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
        error = payload["error"]
        message = str(error.get("message") or fallback)
        code = error.get("code")
        return RuntimeError(f"{message} (Meta code: {code})")
    return RuntimeError(fallback)


def _request(
    http: httpx.Client,
    method: str,
    url: str,
    *,
    token: str | None = None,
    params: dict[str, Any] | None = None,
    data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    response = http.request(
        method, url, headers=headers, params=params, data=data, timeout=30.0
    )
    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(f"Meta zwróciła HTTP {response.status_code} bez JSON.") from exc
    if response.is_error or (isinstance(payload, dict) and "error" in payload):
        raise _api_error(payload, "Meta odrzuciła żądanie.")
    if not isinstance(payload, dict):
        raise RuntimeError("Meta zwróciła nieoczekiwany format danych.")
    return payload


def _discover_pages(
    http: httpx.Client, base_url: str, user_token: str
) -> list[dict[str, Any]]:
    fields = "id,name,access_token,instagram_business_account{id,username}"
    pages: dict[str, dict[str, Any]] = {}

    direct = _request(
        http,
        "GET",
        f"{base_url}/me/accounts",
        token=user_token,
        params={"fields": fields, "limit": 100},
    )
    for page in direct.get("data", []):
        if isinstance(page, dict) and page.get("id") and page.get("access_token"):
            pages[str(page["id"])] = page

    try:
        businesses = _request(
            http,
            "GET",
            f"{base_url}/me/businesses",
            token=user_token,
            params={"fields": "id,name", "limit": 100},
        )
    except RuntimeError:
        businesses = {"data": []}

    for business in businesses.get("data", []):
        if not isinstance(business, dict) or not business.get("id"):
            continue
        try:
            owned = _request(
                http,
                "GET",
                f"{base_url}/{business['id']}/owned_pages",
                token=user_token,
                params={"fields": fields, "limit": 100},
            )
        except RuntimeError:
            continue
        for page in owned.get("data", []):
            if isinstance(page, dict) and page.get("id") and page.get("access_token"):
                pages[str(page["id"])] = page

    return sorted(pages.values(), key=lambda item: str(item.get("name", "")))


def _harden_windows(path: Path) -> None:
    if os.name != "nt":
        try:
            path.chmod(0o600)
        except OSError:
            pass
        return

    identity = os.environ.get("USERDOMAIN", "") + "\\" + os.environ.get(
        "USERNAME", ""
    )
    identity = identity.strip("\\")
    commands = [
        [
            "icacls.exe",
            str(path),
            "/grant:r",
            f"{identity}:(F)",
            "*S-1-5-18:(F)",
            "*S-1-5-32-544:(F)",
        ],
        ["icacls.exe", str(path), "/inheritance:r"],
    ]
    for command in commands:
        result = subprocess.run(
            command,
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if result.returncode != 0:
            raise RuntimeError("Nie udało się ograniczyć ACL pliku credentials.json.")


def _debug_access_token(
    http: httpx.Client,
    base_url: str,
    app_id: str,
    app_secret: str,
    access_token: str,
) -> dict[str, Any]:
    debug = _request(
        http,
        "GET",
        f"{base_url}/debug_token",
        token=f"{app_id}|{app_secret}",
        params={"input_token": access_token},
    )
    data = debug.get("data")
    if not isinstance(data, dict) or not data.get("is_valid"):
        raise RuntimeError("Access Token jest nieważny.")
    if str(data.get("app_id") or "") != app_id:
        raise RuntimeError("Token należy do innej aplikacji Meta.")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Pobierz osobne tokeny stron Facebook i kont Instagram."
    )
    parser.add_argument("--app-id", default="", help="Meta App ID (nie jest sekretem)")
    parser.add_argument("--api-version", default=DEFAULT_API_VERSION)
    parser.add_argument(
        "--token-kind",
        choices=("auto", "user", "page"),
        default="user",
        help="Rodzaj tokenu podawanego w interaktywnym oknie.",
    )
    args = parser.parse_args()

    print("META SOCIAL — BEZPIECZNE PODŁĄCZENIE")
    print("Token i App Secret wpisujesz tylko w tym lokalnym oknie; znaki nie będą widoczne.")
    print("Nie zapisujemy User Token ani App Secret — tylko osobne Page Access Tokens.")
    print()

    target = DEFAULT_CREDENTIALS_PATH
    try:
        existing_profiles = _load_existing_profiles(target)
    except RuntimeError as exc:
        print(f"BŁĄD: {exc}")
        return 1
    if existing_profiles:
        print(
            "Istniejące profile zostaną zachowane: "
            + ", ".join(sorted(existing_profiles))
        )
        print()

    app_id = args.app_id.strip() or input("Meta App ID: ").strip()
    if not app_id.isdigit():
        print("BŁĄD: App ID powinno składać się z cyfr.")
        return 2
    app_secret = os.environ.pop("META_APP_SECRET", "").strip()
    if not app_secret:
        app_secret = getpass.getpass("Meta App Secret (ukryty): ").strip()
    token_label = {
        "auto": "Access Token z Graph API Explorer (ukryty): ",
        "page": "Page Access Token z Graph API Explorer (ukryty): ",
        "user": "User Access Token z Graph API Explorer (ukryty): ",
    }[args.token_kind]
    source_token = os.environ.pop("META_ACCESS_TOKEN", "").strip()
    if not source_token:
        source_token = getpass.getpass(token_label).strip()
    if not app_secret or not source_token:
        print("BŁĄD: App Secret i Access Token są wymagane.")
        return 2

    base_url = f"https://graph.facebook.com/{args.api_version}"
    with httpx.Client() as http:
        try:
            resolved_token_kind = args.token_kind
            debug_data: dict[str, Any] | None = None
            if resolved_token_kind == "auto":
                debug_data = _debug_access_token(
                    http, base_url, app_id, app_secret, source_token
                )
                token_type = str(debug_data.get("type") or "").upper()
                if token_type not in {"PAGE", "USER"}:
                    raise RuntimeError(
                        f"Nieobsługiwany typ tokenu: {token_type or 'nieznany'}."
                    )
                resolved_token_kind = token_type.lower()
                print(f"Rozpoznano token typu {token_type}.")

            if resolved_token_kind == "page":
                if debug_data is None:
                    debug_data = _debug_access_token(
                        http, base_url, app_id, app_secret, source_token
                    )
                token_type = str(debug_data.get("type") or "").upper()
                if token_type != "PAGE":
                    raise RuntimeError(
                        f"Oczekiwano Page Access Token, otrzymano typ: {token_type or 'nieznany'}."
                    )

                page = _request(
                    http,
                    "GET",
                    f"{base_url}/me",
                    token=source_token,
                    params={
                        "fields": "id,name,instagram_business_account{id,username}"
                    },
                )
                if not page.get("id") or not page.get("name"):
                    raise RuntimeError("Token nie zwrócił danych strony Facebook.")
                page["access_token"] = source_token
                pages = [page]

                expires_at = int(debug_data.get("expires_at") or 0)
                if expires_at:
                    expiry = datetime.fromtimestamp(expires_at, tz=timezone.utc)
                    print(
                        "Page Access Token wygasa: "
                        + expiry.astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")
                    )
                else:
                    print("Page Access Token nie ma ustawionej daty wygaśnięcia.")
            else:
                exchanged = _request(
                    http,
                    "POST",
                    f"{base_url}/oauth/access_token",
                    data={
                        "grant_type": "fb_exchange_token",
                        "client_id": app_id,
                        "client_secret": app_secret,
                        "fb_exchange_token": source_token,
                    },
                )
                long_user_token = str(exchanged.get("access_token") or "")
                if not long_user_token:
                    raise RuntimeError("Meta nie zwróciła długoterminowego User Token.")
                long_debug = _debug_access_token(
                    http, base_url, app_id, app_secret, long_user_token
                )
                scopes = sorted(str(item) for item in long_debug.get("scopes", []))
                if scopes:
                    print("Uprawnienia tokenu: " + ", ".join(scopes))
                missing_scopes = sorted(REQUIRED_USER_SCOPES.difference(scopes))
                if missing_scopes:
                    raise RuntimeError(
                        "Token nie ma wymaganych uprawnień: "
                        + ", ".join(missing_scopes)
                    )
                pages = _discover_pages(http, base_url, long_user_token)
        except (httpx.HTTPError, RuntimeError) as exc:
            print(f"BŁĄD META: {exc}")
            print("Nie zapisano żadnych sekretów.")
            return 1

    if not pages:
        print("Nie znaleziono stron z tokenem.")
        print(
            "Sprawdź uprawnienia: pages_show_list, pages_read_engagement, "
            "pages_read_user_content, pages_manage_posts, business_management, instagram_basic, "
            "instagram_content_publish, instagram_manage_insights."
        )
        return 1

    print(f"\nZnalezione strony: {len(pages)}")
    new_profiles: dict[str, Any] = {}
    for page in pages:
        page_name = str(page.get("name") or "Bez nazwy")
        ig = page.get("instagram_business_account")
        ig_username = ig.get("username") if isinstance(ig, dict) else None
        suffix = f" + Instagram @{ig_username}" if ig_username else " (bez Instagram)"
        include = input(f"Dodać '{page_name}'{suffix}? [T/n]: ").strip().lower()
        if include in {"n", "nie", "no"}:
            continue
        default_slug = _slug(page_name)
        chosen_slug = input(f"  Nazwa profilu [{default_slug}]: ").strip() or default_slug
        if not re.fullmatch(r"[a-z0-9-]+", chosen_slug):
            print("  Pominięto: nazwa profilu może zawierać tylko a-z, 0-9 i '-'.")
            continue
        if chosen_slug in new_profiles:
            print("  Pominięto: taka nazwa profilu została już wybrana w tej sesji.")
            continue
        if chosen_slug in existing_profiles:
            replace = input(
                f"  Profil '{chosen_slug}' już istnieje. Zastąpić jego token? [t/N]: "
            ).strip().lower()
            if replace not in {"t", "tak", "y", "yes"}:
                print("  Zachowano istniejący profil.")
                continue
        new_profiles[chosen_slug] = {
            "page_id": str(page["id"]),
            "page_name": page_name,
            "page_access_token": str(page["access_token"]),
            "instagram_business_account_id": (
                str(ig.get("id")) if isinstance(ig, dict) and ig.get("id") else None
            ),
            "instagram_username": ig_username,
        }

    if not new_profiles:
        print("Nie wybrano żadnego profilu. Niczego nie zapisano.")
        return 1

    profiles = {**existing_profiles, **new_profiles}
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".json.tmp")
    payload = {"api_version": args.api_version, "profiles": profiles}
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    _harden_windows(temporary)
    temporary.replace(target)
    _harden_windows(target)

    print(
        f"\nDodano lub odświeżono {len(new_profiles)} profili; "
        f"łącznie zapisano {len(profiles)}."
    )
    print("Wszystkie profile: " + ", ".join(sorted(profiles)))
    print("Nie zapisano App Secret ani User Access Token.")
    print("Następny krok: uruchom doctor.py.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
REQUIRED_USER_SCOPES = {
    "business_management",
    "instagram_basic",
    "instagram_content_publish",
    "instagram_manage_insights",
    "pages_manage_posts",
    "pages_read_engagement",
    "pages_read_user_content",
    "pages_show_list",
}
