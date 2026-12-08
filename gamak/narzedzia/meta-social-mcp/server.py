"""Lokalny MCP dla Facebook Pages i Instagram Professional."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from meta_client import MetaAPIError, MetaConfigError, MetaGraphClient


mcp = FastMCP(
    "GAMAK Meta Social",
    instructions=(
        "Odczyt profili Facebook i Instagram jest bezpieczny. "
        "Narzędzia publikujące domyślnie zwracają wyłącznie podgląd. "
        "Publikacja wymaga dry_run=false oraz dokładnej frazy PUBLIKUJ:<profil>, "
        "którą użytkownik musi jawnie podać w bieżącej rozmowie."
    ),
)


def _client() -> MetaGraphClient:
    return MetaGraphClient.from_disk()


def _safe_call(action) -> dict[str, Any]:
    client = _client()
    try:
        return action(client)
    except (MetaAPIError, MetaConfigError) as exc:
        return {"ok": False, "error": str(exc)}
    finally:
        client.close()


def _local_social_image(image_path: str) -> Path:
    """Dopuść wyłącznie przygotowane grafiki z katalogu projektu."""
    allowed_root = (
        Path(__file__).resolve().parents[2] / "materialy" / "grafiki"
    ).resolve()
    candidate = Path(image_path).expanduser().resolve()
    try:
        candidate.relative_to(allowed_root)
    except ValueError as exc:
        raise MetaConfigError("Obraz musi znajdować się w materialy/grafiki.") from exc
    if not candidate.is_file():
        raise MetaConfigError("Lokalny plik obrazu nie istnieje.")
    if candidate.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise MetaConfigError("Obsługiwane są wyłącznie obrazy JPEG i PNG.")
    return candidate


@mcp.tool()
def meta_list_profiles() -> dict[str, Any]:
    """Lista skonfigurowanych profili bez tokenów i sekretów."""
    return _safe_call(lambda client: {"ok": True, **client.list_profiles()})


@mcp.tool()
def meta_validate_profile(profile: str) -> dict[str, Any]:
    """Read-only test połączenia Facebook i Instagram dla profilu."""
    return _safe_call(lambda client: {"ok": True, **client.validate_profile(profile)})


@mcp.tool()
def facebook_get_page_info(profile: str) -> dict[str, Any]:
    """Pobierz podstawowe informacje strony Facebook."""
    return _safe_call(
        lambda client: {
            "ok": True,
            "profile": profile,
            "page": client.facebook_page_info(profile),
        }
    )


@mcp.tool()
def facebook_get_posts(profile: str, limit: int = 10) -> dict[str, Any]:
    """Pobierz ostatnie opublikowane posty Facebook (1-50)."""
    return _safe_call(
        lambda client: {
            "ok": True,
            "profile": profile,
            **client.facebook_posts(profile, limit),
        }
    )


@mcp.tool()
def facebook_publish_post(
    profile: str,
    message: str,
    link: str | None = None,
    image_url: str | None = None,
    dry_run: bool = True,
    confirmation: str = "",
) -> dict[str, Any]:
    """Publikuj post Facebook. Default dry-run; write wymaga PUBLIKUJ:<profil>."""
    preview = {
        "platform": "facebook",
        "profile": profile,
        "message": message,
        "link": link,
        "image_url": image_url,
    }
    required = f"PUBLIKUJ:{profile}"
    if dry_run:
        return {
            "ok": True,
            "published": False,
            "preview": preview,
            "required_confirmation": required,
        }
    if confirmation != required:
        return {
            "ok": False,
            "published": False,
            "error": "Publikacja zablokowana: brak dokładnej frazy potwierdzającej.",
            "required_confirmation": required,
        }
    return _safe_call(
        lambda client: {
            "ok": True,
            "published": True,
            "profile": profile,
            "result": client.facebook_publish(
                profile, message, link=link, image_url=image_url
            ),
        }
    )


@mcp.tool()
def instagram_get_profile(profile: str) -> dict[str, Any]:
    """Pobierz podstawowe informacje konta Instagram Professional."""
    return _safe_call(
        lambda client: {
            "ok": True,
            "profile": profile,
            "instagram": client.instagram_profile(profile),
        }
    )


@mcp.tool()
def instagram_get_media(profile: str, limit: int = 10) -> dict[str, Any]:
    """Pobierz ostatnie media Instagram (1-50)."""
    return _safe_call(
        lambda client: {
            "ok": True,
            "profile": profile,
            **client.instagram_media(profile, limit),
        }
    )


@mcp.tool()
def instagram_get_media_insights(
    profile: str,
    media_id: str,
    metrics: list[str],
) -> dict[str, Any]:
    """Pobierz wybrane statystyki konkretnego medium Instagram."""
    return _safe_call(
        lambda client: {
            "ok": True,
            "profile": profile,
            **client.instagram_media_insights(profile, media_id, metrics),
        }
    )


@mcp.tool()
def instagram_publish_image(
    profile: str,
    image_url: str,
    caption: str,
    dry_run: bool = True,
    confirmation: str = "",
) -> dict[str, Any]:
    """Publikuj obraz na Instagramie. Default dry-run; wymaga PUBLIKUJ:<profil>."""
    preview = {
        "platform": "instagram",
        "profile": profile,
        "image_url": image_url,
        "caption": caption,
    }
    required = f"PUBLIKUJ:{profile}"
    if dry_run:
        return {
            "ok": True,
            "published": False,
            "preview": preview,
            "required_confirmation": required,
        }
    if confirmation != required:
        return {
            "ok": False,
            "published": False,
            "error": "Publikacja zablokowana: brak dokładnej frazy potwierdzającej.",
            "required_confirmation": required,
        }
    return _safe_call(
        lambda client: {
            "ok": True,
            "published": True,
            "profile": profile,
            "result": client.instagram_publish_image(profile, image_url, caption),
        }
    )


@mcp.tool()
def publish_local_image_to_facebook_and_instagram(
    profile: str,
    image_path: str,
    caption: str,
    dry_run: bool = True,
    confirmation: str = "",
) -> dict[str, Any]:
    """Publikuj lokalny obraz na FB i IG. Default dry-run; wymaga PUBLIKUJ:<profil>."""
    try:
        local_image = _local_social_image(image_path)
    except MetaConfigError as exc:
        return {"ok": False, "published": False, "error": str(exc)}
    preview = {
        "platforms": ["facebook", "instagram"],
        "profile": profile,
        "image_path": str(local_image),
        "caption": caption,
    }
    required = f"PUBLIKUJ:{profile}"
    if dry_run:
        return {
            "ok": True,
            "published": False,
            "preview": preview,
            "required_confirmation": required,
        }
    if confirmation != required:
        return {
            "ok": False,
            "published": False,
            "error": "Publikacja zablokowana: brak dokładnej frazy potwierdzającej.",
            "required_confirmation": required,
        }
    return _safe_call(
        lambda client: {
            "profile": profile,
            **client.publish_local_image_to_both(profile, local_image, caption),
        }
    )


if __name__ == "__main__":
    mcp.run(transport="stdio")
