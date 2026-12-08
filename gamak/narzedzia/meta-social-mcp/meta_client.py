"""Bezpieczny klient Meta Graph API dla profili Facebook i Instagram."""

from __future__ import annotations

import json
import mimetypes
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx


DEFAULT_API_VERSION = "v25.0"
DEFAULT_CREDENTIALS_PATH = (
    Path.home() / ".meta-social-mcp" / "credentials.json"
)
SECRET_KEYS = {
    "access_token",
    "page_access_token",
    "user_access_token",
    "app_secret",
    "client_secret",
    "token",
}


class MetaConfigError(RuntimeError):
    """Błąd lokalnej konfiguracji konektora."""


class MetaAPIError(RuntimeError):
    """Bezpieczny błąd API bez ujawniania tokenów i surowego payloadu."""

    def __init__(self, message: str, code: int | None = None):
        self.code = code
        suffix = f" (Meta code: {code})" if code is not None else ""
        super().__init__(f"{message}{suffix}")


@dataclass(frozen=True)
class MetaProfile:
    slug: str
    page_id: str
    page_name: str
    page_access_token: str
    instagram_business_account_id: str | None = None
    instagram_username: str | None = None

    @property
    def has_facebook(self) -> bool:
        return bool(self.page_id and self.page_access_token)

    @property
    def has_instagram(self) -> bool:
        return bool(self.instagram_business_account_id and self.page_access_token)


def credentials_path() -> Path:
    override = os.environ.get("META_SOCIAL_CREDENTIALS_FILE")
    return Path(override).expanduser() if override else DEFAULT_CREDENTIALS_PATH


def _require_text(value: Any, field: str, profile: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise MetaConfigError(f"Profil '{profile}' nie ma poprawnego pola '{field}'.")
    return value.strip()


def load_credentials(path: Path | None = None) -> tuple[str, dict[str, MetaProfile]]:
    source = path or credentials_path()
    if not source.exists():
        raise MetaConfigError(
            "Brak bezpiecznego pliku credentials.json. Uruchom bootstrap_credentials.py."
        )
    try:
        raw = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MetaConfigError("Nie można odczytać poprawnej konfiguracji Meta.") from exc

    api_version = str(raw.get("api_version") or DEFAULT_API_VERSION)
    if not re.fullmatch(r"v\d{2}\.0", api_version):
        raise MetaConfigError("Niepoprawna wersja Meta Graph API w credentials.json.")

    raw_profiles = raw.get("profiles")
    if not isinstance(raw_profiles, dict) or not raw_profiles:
        raise MetaConfigError("Brak profili Meta w credentials.json.")

    profiles: dict[str, MetaProfile] = {}
    for slug, data in raw_profiles.items():
        if not isinstance(slug, str) or not isinstance(data, dict):
            raise MetaConfigError("Niepoprawny wpis profilu Meta.")
        profiles[slug] = MetaProfile(
            slug=slug,
            page_id=_require_text(data.get("page_id"), "page_id", slug),
            page_name=_require_text(data.get("page_name"), "page_name", slug),
            page_access_token=_require_text(
                data.get("page_access_token"), "page_access_token", slug
            ),
            instagram_business_account_id=(
                str(data["instagram_business_account_id"]).strip()
                if data.get("instagram_business_account_id")
                else None
            ),
            instagram_username=(
                str(data["instagram_username"]).strip()
                if data.get("instagram_username")
                else None
            ),
        )
    return api_version, profiles


def sanitize_payload(value: Any, secrets: tuple[str, ...] = ()) -> Any:
    """Usuwa sekrety i tokeny z danych zwracanych do modelu lub logów."""
    if isinstance(value, dict):
        clean: dict[str, Any] = {}
        for key, item in value.items():
            if key.lower() in SECRET_KEYS:
                clean[key] = "<redacted>"
            else:
                clean[key] = sanitize_payload(item, secrets)
        return clean
    if isinstance(value, list):
        return [sanitize_payload(item, secrets) for item in value]
    if isinstance(value, str):
        clean = value
        for secret in secrets:
            if secret:
                clean = clean.replace(secret, "<redacted>")
        clean = re.sub(
            r"(?i)(access_token=)[^&\s\"']+", r"\1<redacted>", clean
        )
        return clean
    return value


class MetaGraphClient:
    """Klient HTTP używający nagłówka Authorization zamiast tokena w URL."""

    def __init__(
        self,
        api_version: str,
        profiles: dict[str, MetaProfile],
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_version = api_version
        self.profiles = profiles
        self.base_url = f"https://graph.facebook.com/{api_version}"
        self.http = httpx.Client(timeout=30.0, transport=transport)

    @classmethod
    def from_disk(cls) -> "MetaGraphClient":
        api_version, profiles = load_credentials()
        return cls(api_version, profiles)

    def close(self) -> None:
        self.http.close()

    def profile(self, slug: str) -> MetaProfile:
        try:
            return self.profiles[slug]
        except KeyError as exc:
            available = ", ".join(sorted(self.profiles))
            raise MetaConfigError(
                f"Nieznany profil '{slug}'. Dostępne: {available}."
            ) from exc

    def _request(
        self,
        profile: MetaProfile,
        method: str,
        endpoint: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        headers = {"Authorization": f"Bearer {profile.page_access_token}"}
        try:
            response = self.http.request(
                method,
                url,
                headers=headers,
                params=params,
                data=data,
                files=files,
            )
        except httpx.RequestError as exc:
            raise MetaAPIError("Brak połączenia z Meta Graph API.") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise MetaAPIError(
                f"Meta Graph API zwróciło niepoprawną odpowiedź HTTP {response.status_code}."
            ) from exc

        if response.is_error or (isinstance(payload, dict) and "error" in payload):
            error = payload.get("error", {}) if isinstance(payload, dict) else {}
            message = str(error.get("message") or "Meta Graph API odrzuciło operację.")
            code = error.get("code")
            if not isinstance(code, int):
                code = None
            message = str(sanitize_payload(message, (profile.page_access_token,)))
            raise MetaAPIError(message, code)

        clean = sanitize_payload(payload, (profile.page_access_token,))
        if not isinstance(clean, dict):
            raise MetaAPIError("Meta Graph API zwróciło nieoczekiwany format danych.")
        return clean

    @staticmethod
    def _compact_paging(payload: dict[str, Any]) -> dict[str, Any]:
        """Zostawia bezpieczny kursor, usuwa URL-e paginacji zawierające token."""
        paging = payload.get("paging")
        if isinstance(paging, dict):
            cursors = paging.get("cursors")
            payload["paging"] = {"cursors": cursors} if cursors else {}
        return payload

    def list_profiles(self) -> dict[str, Any]:
        return {
            "api_version": self.api_version,
            "profiles": [
                {
                    "slug": profile.slug,
                    "page_id": profile.page_id,
                    "page_name": profile.page_name,
                    "facebook_configured": profile.has_facebook,
                    "instagram_business_account_id": profile.instagram_business_account_id,
                    "instagram_username": profile.instagram_username,
                    "instagram_configured": profile.has_instagram,
                }
                for profile in self.profiles.values()
            ],
        }

    def facebook_page_info(self, slug: str) -> dict[str, Any]:
        profile = self.profile(slug)
        return self._request(
            profile,
            "GET",
            profile.page_id,
            params={
                "fields": (
                    "id,name,category,followers_count,fan_count,website,link"
                )
            },
        )

    def facebook_posts(self, slug: str, limit: int = 10) -> dict[str, Any]:
        profile = self.profile(slug)
        limit = max(1, min(limit, 50))
        payload = self._request(
            profile,
            "GET",
            f"{profile.page_id}/published_posts",
            params={
                "limit": limit,
                "fields": (
                    "id,message,created_time,permalink_url,shares,"
                    "reactions.limit(0).summary(true),"
                    "comments.limit(0).summary(true)"
                ),
            },
        )
        return self._compact_paging(payload)

    def facebook_publish(
        self,
        slug: str,
        message: str,
        *,
        link: str | None = None,
        image_url: str | None = None,
    ) -> dict[str, Any]:
        profile = self.profile(slug)
        if image_url:
            endpoint = f"{profile.page_id}/photos"
            data: dict[str, Any] = {
                "url": image_url,
                "caption": message,
                "published": "true",
            }
        else:
            endpoint = f"{profile.page_id}/feed"
            data = {"message": message, "published": "true"}
            if link:
                data["link"] = link
        return self._request(profile, "POST", endpoint, data=data)

    def facebook_upload_unpublished_photo(
        self, slug: str, image_path: str | Path
    ) -> dict[str, Any]:
        """Wyślij lokalny obraz do biblioteki strony bez publicznej publikacji."""
        profile = self.profile(slug)
        path = Path(image_path)
        if not path.is_file():
            raise MetaConfigError("Lokalny plik obrazu nie istnieje.")
        content_type = mimetypes.guess_type(path.name)[0]
        if content_type not in {"image/jpeg", "image/png"}:
            raise MetaConfigError("Obsługiwane są wyłącznie obrazy JPEG i PNG.")
        with path.open("rb") as source:
            return self._request(
                profile,
                "POST",
                f"{profile.page_id}/photos",
                data={"published": "false"},
                files={"source": (path.name, source, content_type)},
            )

    def facebook_photo_source(self, slug: str, photo_id: str) -> str:
        """Pobierz adres CDN największej wersji zdjęcia Meta."""
        profile = self.profile(slug)
        payload = self._request(
            profile,
            "GET",
            photo_id,
            params={"fields": "images"},
        )
        images = payload.get("images")
        if not isinstance(images, list):
            raise MetaAPIError("Meta nie zwróciła adresu przesłanego obrazu.")
        candidates = [
            item
            for item in images
            if isinstance(item, dict)
            and isinstance(item.get("source"), str)
            and item["source"].startswith("https://")
        ]
        if not candidates:
            raise MetaAPIError("Meta nie zwróciła bezpiecznego adresu HTTPS obrazu.")
        largest = max(
            candidates,
            key=lambda item: int(item.get("width") or 0)
            * int(item.get("height") or 0),
        )
        return str(largest["source"])

    def facebook_publish_uploaded_photo(
        self, slug: str, message: str, photo_id: str
    ) -> dict[str, Any]:
        """Opublikuj wpis strony z wcześniej przesłanym niepublicznym zdjęciem."""
        profile = self.profile(slug)
        return self._request(
            profile,
            "POST",
            f"{profile.page_id}/feed",
            data={
                "message": message,
                "attached_media": json.dumps([{"media_fbid": photo_id}]),
                "published": "true",
            },
        )

    def instagram_profile(self, slug: str) -> dict[str, Any]:
        profile = self.profile(slug)
        if not profile.instagram_business_account_id:
            raise MetaConfigError(f"Profil '{slug}' nie ma połączonego konta Instagram.")
        return self._request(
            profile,
            "GET",
            profile.instagram_business_account_id,
            params={
                "fields": (
                    "id,username,name,biography,followers_count,follows_count,"
                    "media_count,profile_picture_url,website"
                )
            },
        )

    def instagram_media(self, slug: str, limit: int = 10) -> dict[str, Any]:
        profile = self.profile(slug)
        if not profile.instagram_business_account_id:
            raise MetaConfigError(f"Profil '{slug}' nie ma połączonego konta Instagram.")
        limit = max(1, min(limit, 50))
        payload = self._request(
            profile,
            "GET",
            f"{profile.instagram_business_account_id}/media",
            params={
                "limit": limit,
                "fields": (
                    "id,caption,media_type,permalink,thumbnail_url,timestamp,"
                    "username,like_count,comments_count"
                ),
            },
        )
        return self._compact_paging(payload)

    def instagram_media_insights(
        self, slug: str, media_id: str, metrics: list[str]
    ) -> dict[str, Any]:
        profile = self.profile(slug)
        allowed = {
            "reach",
            "views",
            "likes",
            "comments",
            "shares",
            "saved",
            "total_interactions",
        }
        chosen = [metric for metric in metrics if metric in allowed]
        if not chosen:
            raise MetaConfigError(
                "Podaj co najmniej jedną wspieraną metrykę: "
                + ", ".join(sorted(allowed))
            )
        return self._request(
            profile,
            "GET",
            f"{media_id}/insights",
            params={"metric": ",".join(chosen)},
        )

    def instagram_publish_image(
        self, slug: str, image_url: str, caption: str
    ) -> dict[str, Any]:
        creation_id = self.instagram_prepare_image(slug, image_url, caption)
        return self.instagram_publish_container(slug, creation_id)

    def instagram_prepare_image(
        self, slug: str, image_url: str, caption: str
    ) -> str:
        """Utwórz i sprawdź kontener obrazu, ale jeszcze go nie publikuj."""
        profile = self.profile(slug)
        ig_id = profile.instagram_business_account_id
        if not ig_id:
            raise MetaConfigError(f"Profil '{slug}' nie ma połączonego konta Instagram.")
        container = self._request(
            profile,
            "POST",
            f"{ig_id}/media",
            data={"image_url": image_url, "caption": caption},
        )
        creation_id = container.get("id")
        if not isinstance(creation_id, str) or not creation_id:
            raise MetaAPIError("Meta nie zwróciła identyfikatora kontenera publikacji.")

        for _ in range(6):
            status = self._request(
                profile,
                "GET",
                creation_id,
                params={"fields": "status_code,status"},
            )
            status_code = status.get("status_code")
            if status_code == "FINISHED":
                break
            if status_code in {"ERROR", "EXPIRED"}:
                raise MetaAPIError("Instagram odrzucił kontener publikacji.")
            time.sleep(2)
        else:
            raise MetaAPIError(
                "Kontener Instagram nie był gotowy w 12 sekund. Nie opublikowano posta."
            )

        return creation_id

    def instagram_publish_container(
        self, slug: str, creation_id: str
    ) -> dict[str, Any]:
        """Opublikuj gotowy kontener Instagram."""
        profile = self.profile(slug)
        ig_id = profile.instagram_business_account_id
        if not ig_id:
            raise MetaConfigError(f"Profil '{slug}' nie ma połączonego konta Instagram.")
        return self._request(
            profile,
            "POST",
            f"{ig_id}/media_publish",
            data={"creation_id": creation_id},
        )

    def publish_local_image_to_both(
        self, slug: str, image_path: str | Path, caption: str
    ) -> dict[str, Any]:
        """Przygotuj jedno zdjęcie i opublikuj je na Facebooku oraz Instagramie."""
        result: dict[str, Any] = {
            "facebook": {"published": False},
            "instagram": {"published": False},
        }
        try:
            uploaded = self.facebook_upload_unpublished_photo(slug, image_path)
            photo_id = uploaded.get("id")
            if not isinstance(photo_id, str) or not photo_id:
                raise MetaAPIError("Meta nie zwróciła identyfikatora przesłanego zdjęcia.")
            result["upload"] = {"ok": True, "photo_id": photo_id}

            image_url = self.facebook_photo_source(slug, photo_id)
            creation_id = self.instagram_prepare_image(slug, image_url, caption)
            result["instagram"]["prepared"] = True

            facebook = self.facebook_publish_uploaded_photo(slug, caption, photo_id)
            result["facebook"] = {"published": True, "result": facebook}

            instagram = self.instagram_publish_container(slug, creation_id)
            result["instagram"] = {"published": True, "result": instagram}
            result["ok"] = True
        except (MetaAPIError, MetaConfigError) as exc:
            result["ok"] = False
            result["error"] = str(exc)
        return result

    def validate_profile(self, slug: str) -> dict[str, Any]:
        profile = self.profile(slug)
        result: dict[str, Any] = {
            "profile": slug,
            "facebook": {"ok": False},
            "instagram": {"ok": False, "configured": profile.has_instagram},
        }
        try:
            page = self.facebook_page_info(slug)
            result["facebook"] = {
                "ok": True,
                "id": page.get("id"),
                "name": page.get("name"),
            }
        except (MetaAPIError, MetaConfigError) as exc:
            result["facebook"] = {"ok": False, "error": str(exc)}

        if profile.has_instagram:
            try:
                ig = self.instagram_profile(slug)
                result["instagram"] = {
                    "ok": True,
                    "id": ig.get("id"),
                    "username": ig.get("username"),
                }
            except (MetaAPIError, MetaConfigError) as exc:
                result["instagram"] = {
                    "ok": False,
                    "configured": True,
                    "error": str(exc),
                }
        return result
