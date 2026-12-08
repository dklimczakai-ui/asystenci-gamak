#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Lokalny agent serii grafik social media dla GAMAK.

Nie publikuje nigdzie. Telegram może wysłać gotowe PNG wyłącznie do jednego,
uprzednio sparowanego prywatnego czatu właściciela.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import secrets
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from ctypes import wintypes
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[2]
PROFILE_PATH = ROOT / "dane" / "profil.md"
PERSONA_PATH = ROOT / "dane" / "persona.md"
GENERATOR_PATH = Path(__file__).resolve().with_name("generate.py")
OUTDIR = ROOT / "materialy" / "grafiki"
TMPDIR = OUTDIR / ".social-series-tmp"
STOP_FILE = OUTDIR / ".social-series.stop"
LOCK_FILE = OUTDIR / ".social-series.lock"

TOKEN_TARGET = "GAMAK_TELEGRAM_SOCIAL_GRAPHICS_BOT"
CHAT_TARGET = "GAMAK_TELEGRAM_SOCIAL_GRAPHICS_CHAT"
PAIR_TARGET = "GAMAK_TELEGRAM_SOCIAL_GRAPHICS_PAIR"

SIZE = "1024x1024"
SERIES_QUALITY = "medium"
TEST_QUALITY = "low"
PRICES_USD = {("low", SIZE): 0.006, ("medium", SIZE): 0.053}
HARD_SERIES_CAP_USD = 0.28
PAIR_TTL_MINUTES = 30


class SafetyError(RuntimeError):
    pass


class CredentialError(RuntimeError):
    pass


class TelegramError(RuntimeError):
    pass


@dataclass(frozen=True)
class Post:
    number: int
    slug: str
    label: str
    title: str
    bullets: tuple[str, ...]
    visual: str


POSTS: tuple[Post, ...] = (
    Post(
        1, "pytania-przed-inwestycja-sportowa", "CHECKLISTA JST",
        "5 pytań przed inwestycją sportową",
        (
            "Kto i jak będzie korzystał z obiektu?",
            "Jaki zakres naprawdę odpowiada potrzebom?",
            "Co musi znaleźć się w dokumentacji?",
            "Jak zaplanować budżet i harmonogram?",
            "Kto zadba o odbiór i serwis po realizacji?",
        ),
        "A modern municipal multi-sport facility at dawn: football field, running track and sports hall, calm blue and cyan palette.",
    ),
    Post(
        2, "dotacja-zaczyna-sie-przed-wnioskiem", "MINI CHECKLISTA",
        "Dotacja zaczyna się przed wnioskiem",
        (
            "Zbierz potrzeby użytkowników obiektu.",
            "Sprawdź gotowość dokumentacji.",
            "Ustal realistyczny zakres i budżet.",
            "Zaplanuj terminy oraz odpowiedzialności.",
        ),
        "Professional municipal planning desk with a sports-facility site plan, measuring tape, notebook and a subtle stadium model.",
    ),
    Post(
        3, "cena-czy-bezpieczna-realizacja", "PORÓWNANIE",
        "Najniższa cena czy bezpieczna realizacja?",
        (
            "Pełny zakres: czy oferta obejmuje kluczowe elementy?",
            "Termin: czy harmonogram jest realny?",
            "Jakość: jakie są referencje i gwarancje?",
            "Serwis: kto odpowie po odbiorze?",
        ),
        "Durable outdoor sports court beside a municipal sports hall, construction-quality details, trustworthy navy and cyan editorial style.",
    ),
    Post(
        4, "inwestycja-bez-chaosu", "PROCES",
        "Inwestycja sportowa bez chaosu: 4 etapy",
        (
            "1. Potrzeby i cele",
            "2. Zakres oraz dokumentacja",
            "3. Realizacja i kontrola",
            "4. Odbiór, gwarancja, serwis",
        ),
        "Four connected milestones leading to a completed local sports facility, subtle blueprint geometry, premium navy and teal style.",
    ),
    Post(
        5, "wybor-wykonawcy-infrastruktury", "DOBRA PRAKTYKA",
        "Jak wybrać wykonawcę infrastruktury sportowej",
        (
            "Poproś o porównywalne referencje.",
            "Dopytaj o materiały i zakres odpowiedzialności.",
            "Zweryfikuj harmonogram oraz zasady odbioru.",
            "Ustal gwarancję i dostępność serwisu.",
        ),
        "High-quality municipal padel and multi-sport facility in daylight, durable materials and orderly surroundings, professional navy and cyan palette.",
    ),
)


# Windows Credential Manager -------------------------------------------------

CRED_TYPE_GENERIC = 1
CRED_PERSIST_LOCAL_MACHINE = 2
ERROR_NOT_FOUND = 1168
LPBYTE = ctypes.POINTER(ctypes.c_byte)


class CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("CredentialBlobSize", wintypes.DWORD),
        ("CredentialBlob", LPBYTE),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


PCREDENTIALW = ctypes.POINTER(CREDENTIALW)


def _credential_api() -> Any:
    if os.name != "nt":
        raise CredentialError("Ten agent wymaga Windows Credential Manager.")
    api = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
    api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(PCREDENTIALW)]
    api.CredReadW.restype = wintypes.BOOL
    api.CredWriteW.argtypes = [ctypes.POINTER(CREDENTIALW), wintypes.DWORD]
    api.CredWriteW.restype = wintypes.BOOL
    api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
    api.CredDeleteW.restype = wintypes.BOOL
    api.CredFree.argtypes = [ctypes.c_void_p]
    return api


def read_credential(target: str) -> str | None:
    api = _credential_api()
    credential_ptr = PCREDENTIALW()
    if not api.CredReadW(target, CRED_TYPE_GENERIC, 0, ctypes.byref(credential_ptr)):
        error = ctypes.get_last_error()
        if error == ERROR_NOT_FOUND:
            return None
        raise CredentialError(f"Nie można odczytać poświadczenia systemowego (kod {error}).")
    try:
        credential = credential_ptr.contents
        raw = ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize)
        try:
            return raw.decode("utf-16-le").rstrip("\x00")
        except UnicodeDecodeError:
            return raw.decode("utf-8").rstrip("\x00")
    finally:
        api.CredFree(ctypes.cast(credential_ptr, ctypes.c_void_p))


def write_credential(target: str, value: str, username: str) -> None:
    api = _credential_api()
    blob = value.encode("utf-16-le")
    blob_buffer = ctypes.create_string_buffer(blob)
    credential = CREDENTIALW()
    credential.Type = CRED_TYPE_GENERIC
    credential.TargetName = target
    credential.CredentialBlobSize = len(blob)
    credential.CredentialBlob = ctypes.cast(blob_buffer, LPBYTE)
    credential.Persist = CRED_PERSIST_LOCAL_MACHINE
    credential.UserName = username
    if not api.CredWriteW(ctypes.byref(credential), 0):
        raise CredentialError(f"Nie można zapisać poświadczenia systemowego (kod {ctypes.get_last_error()}).")


def delete_credential(target: str) -> None:
    api = _credential_api()
    if not api.CredDeleteW(target, CRED_TYPE_GENERIC, 0):
        error = ctypes.get_last_error()
        if error != ERROR_NOT_FOUND:
            raise CredentialError(f"Nie można usunąć poświadczenia systemowego (kod {error}).")


# Context and local controls -------------------------------------------------


def validate_context() -> None:
    missing = [str(p.relative_to(ROOT)) for p in (PROFILE_PATH, PERSONA_PATH) if not p.exists()]
    if missing:
        raise SafetyError(f"Brakuje wymaganych danych kontekstu: {', '.join(missing)}.")
    profile = PROFILE_PATH.read_text(encoding="utf-8")
    persona = PERSONA_PATH.read_text(encoding="utf-8")
    if "GAMAK" not in profile.upper():
        raise SafetyError("Profil nie identyfikuje GAMAK; agent zatrzymał się przed generowaniem.")
    if "Koordynator" not in persona and "JST" not in persona:
        raise SafetyError("Persona nie opisuje odbiorcy JST; agent zatrzymał się przed generowaniem.")


def series_cost_usd() -> float:
    return round(len(POSTS) * PRICES_USD[(SERIES_QUALITY, SIZE)], 3)


def test_cost_usd() -> float:
    return PRICES_USD[(TEST_QUALITY, SIZE)]


def unique_output(name: str, today: date | None = None) -> Path:
    day = (today or date.today()).isoformat()
    candidate = OUTDIR / f"{day}_{name}.png"
    suffix = 2
    while candidate.exists():
        candidate = OUTDIR / f"{day}_{name}-{suffix}.png"
        suffix += 1
    return candidate


def output_path_for(post: Post, today: date | None = None) -> Path:
    return unique_output(f"{post.number:02d}_{post.slug}", today)


def test_output_path(today: date | None = None) -> Path:
    return unique_output("00_test-polaczenia", today)


def acquire_lock() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(str(LOCK_FILE), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise SafetyError(
            "Seria już działa albo pozostała blokada po przerwanym procesie. "
            "Najpierw upewnij się, że poprzedni proces nie działa."
        ) from exc
    with os.fdopen(fd, "w", encoding="utf-8") as lock:
        lock.write(f"started_at={datetime.now().isoformat(timespec='seconds')}\n")


def release_lock() -> None:
    try:
        LOCK_FILE.unlink()
    except FileNotFoundError:
        pass


def stop_requested() -> bool:
    return STOP_FILE.exists()


def clear_old_stop_signal() -> None:
    try:
        STOP_FILE.unlink()
    except FileNotFoundError:
        pass


def request_stop() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    STOP_FILE.write_text("Zatrzymanie zażądane przez właściciela.\n", encoding="utf-8")


# Telegram -------------------------------------------------------------------


def _telegram_url(token: str, method: str) -> str:
    if not token or ":" not in token:
        raise SafetyError("Brak poprawnego tokenu bota w systemowym magazynie poświadczeń.")
    return f"https://api.telegram.org/bot{token}/{method}"


def _decode_telegram_response(response: Any) -> Any:
    try:
        payload = json.loads(response.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TelegramError("Telegram zwrócił nieprawidłową odpowiedź.") from exc
    if not payload.get("ok"):
        raise TelegramError("Telegram odrzucił żądanie.")
    return payload.get("result")


def telegram_json(token: str, method: str, params: dict[str, str] | None = None) -> Any:
    data = None
    headers: dict[str, str] = {}
    if params:
        data = urllib.parse.urlencode(params).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = urllib.request.Request(_telegram_url(token, method), data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return _decode_telegram_response(response)
    except urllib.error.HTTPError as exc:
        raise TelegramError(f"Telegram odrzucił żądanie (HTTP {exc.code}).") from exc
    except urllib.error.URLError as exc:
        raise TelegramError("Nie można połączyć się z Telegramem.") from exc


def get_bot_token() -> str:
    token = read_credential(TOKEN_TARGET)
    if not token:
        raise SafetyError(
            "Brak tokenu pod nazwą GAMAK_TELEGRAM_SOCIAL_GRAPHICS_BOT w Windows Credential Manager. "
            "Token nie może znajdować się w projekcie."
        )
    return token


def get_paired_chat_id() -> str:
    raw = read_credential(CHAT_TARGET)
    if not raw:
        raise SafetyError("Telegram nie jest sparowany. Uruchom najpierw pair-telegram prepare, potem finish.")
    try:
        chat_id = str(int(json.loads(raw)["chat_id"]))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise SafetyError("Zapisany chat_id jest nieprawidłowy; sparuj Telegram ponownie.") from exc
    if int(chat_id) <= 0:
        raise SafetyError("Agent przyjmuje wyłącznie dodatni identyfikator prywatnego czatu Telegram.")
    return chat_id


def check_no_webhook(token: str) -> None:
    info = telegram_json(token, "getWebhookInfo")
    if isinstance(info, dict) and info.get("url"):
        raise SafetyError(
            "Bot ma aktywny webhook. Agent nie zmienia webhooków; usuń go ręcznie przed parowaniem."
        )


def get_updates_after(token: str, minimum_update_id: int) -> list[dict[str, Any]]:
    result = telegram_json(
        token,
        "getUpdates",
        {
            "offset": str(minimum_update_id),
            "timeout": "0",
            "allowed_updates": json.dumps(["message"]),
        },
    )
    return result if isinstance(result, list) else []


def verify_paired_private_chat(token: str, chat_id: str) -> None:
    chat = telegram_json(token, "getChat", {"chat_id": chat_id})
    if not isinstance(chat, dict) or str(chat.get("id")) != chat_id or chat.get("type") != "private":
        raise SafetyError("Zapisany odbiorca nie jest tym samym prywatnym czatem. Nic nie zostanie wysłane.")


def prepare_pairing() -> None:
    token = get_bot_token()
    check_no_webhook(token)
    updates = get_updates_after(token, 0)
    latest = max((int(u.get("update_id", -1)) for u in updates if isinstance(u, dict)), default=-1)
    code = f"GAMAK-PAIR-{secrets.token_hex(4).upper()}"
    state = {
        "code": code,
        "min_update_id": latest + 1,
        "expires_at": (datetime.now(timezone.utc) + timedelta(minutes=PAIR_TTL_MINUTES)).isoformat(),
    }
    write_credential(PAIR_TARGET, json.dumps(state), "telegram-pairing")
    print("Parowanie przygotowane. Wyślij DO SWOJEGO BOTA dokładnie tę wiadomość:")
    print(code)
    print(
        f"Potem uruchom: python narzedzia/image-gen/social_series.py pair-telegram finish "
        f"(kod ważny {PAIR_TTL_MINUTES} minut)."
    )


def finish_pairing() -> None:
    raw = read_credential(PAIR_TARGET)
    if not raw:
        raise SafetyError("Brak aktywnego kodu parowania. Uruchom najpierw pair-telegram prepare.")
    try:
        state = json.loads(raw)
        code = str(state["code"])
        minimum = int(state["min_update_id"])
        expires = datetime.fromisoformat(str(state["expires_at"]))
    except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise SafetyError("Stan parowania jest nieprawidłowy. Uruchom prepare od nowa.") from exc
    if datetime.now(timezone.utc) > expires:
        delete_credential(PAIR_TARGET)
        raise SafetyError("Kod parowania wygasł. Uruchom prepare od nowa.")

    token = get_bot_token()
    check_no_webhook(token)
    for update in get_updates_after(token, minimum):
        message = update.get("message")
        if not isinstance(message, dict) or message.get("text") != code:
            continue
        chat, sender = message.get("chat"), message.get("from")
        if not isinstance(chat, dict) or not isinstance(sender, dict):
            continue
        if chat.get("type") != "private" or chat.get("id") != sender.get("id"):
            continue
        chat_id = str(int(chat["id"]))
        if int(chat_id) <= 0:
            continue
        write_credential(
            CHAT_TARGET,
            json.dumps({"chat_id": chat_id, "paired_at": datetime.now(timezone.utc).isoformat()}),
            "telegram-owner-private-chat",
        )
        delete_credential(PAIR_TARGET)
        print("Telegram sparowany z jednym prywatnym czatem właściciela. Nie wysłano jeszcze wiadomości.")
        return
    print("Nie znaleziono kodu z prywatnego czatu. Wyślij kod do bota i uruchom finish ponownie.")


def send_photo_to_owner(token: str, chat_id: str, image_path: Path, caption: str) -> None:
    """Jedyny kod wysyłający: tylko do wcześniej zweryfikowanego prywatnego chat_id."""
    verify_paired_private_chat(token, chat_id)
    boundary = f"----Gamak{secrets.token_hex(12)}"
    body = bytearray()

    def field(name: str, value: str) -> None:
        body.extend(f"--{boundary}\r\n".encode("ascii"))
        body.extend(f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8"))
        body.extend(value.encode("utf-8"))
        body.extend(b"\r\n")

    field("chat_id", chat_id)
    field("caption", caption[:1024])
    field("disable_notification", "false")
    body.extend(f"--{boundary}\r\n".encode("ascii"))
    body.extend(
        (
            f'Content-Disposition: form-data; name="photo"; filename="{image_path.name}"\r\n'
            "Content-Type: image/png\r\n\r\n"
        ).encode("utf-8")
    )
    body.extend(image_path.read_bytes())
    body.extend(b"\r\n")
    body.extend(f"--{boundary}--\r\n".encode("ascii"))
    request = urllib.request.Request(
        _telegram_url(token, "sendPhoto"),
        data=bytes(body),
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            result = _decode_telegram_response(response)
    except urllib.error.HTTPError as exc:
        raise TelegramError(f"Telegram nie przyjął grafiki (HTTP {exc.code}).") from exc
    except urllib.error.URLError as exc:
        raise TelegramError("Nie można wysłać grafiki do Telegrama.") from exc
    recipient = result.get("chat") if isinstance(result, dict) else None
    if not isinstance(recipient, dict) or str(recipient.get("id")) != chat_id or recipient.get("type") != "private":
        raise SafetyError("Telegram nie potwierdził wysyłki do sparowanego prywatnego czatu.")


# Images ---------------------------------------------------------------------


def image_prompt(post: Post) -> str:
    return (
        "Create a polished realistic editorial background image for a Polish municipal sports infrastructure "
        f"social-media post. Scene: {post.visual} Square composition with clean space on the left and lower "
        "half for a later text overlay. No words, letters, numbers, logo, watermark, signage, UI or collage. "
        "Trustworthy, practical, premium and calm; avoid futuristic effects."
    )


def generate_source(post: Post, quality: str) -> Path:
    if not GENERATOR_PATH.exists():
        raise SafetyError("Brakuje lokalnego generatora /image: narzedzia/image-gen/generate.py.")
    TMPDIR.mkdir(parents=True, exist_ok=True)
    name = f"raw-{post.number:02d}-{post.slug}-{secrets.token_hex(3)}"
    command = [
        sys.executable, str(GENERATOR_PATH), "--prompt", image_prompt(post), "--name", name,
        "--size", SIZE, "--quality", quality, "--outdir", str(TMPDIR),
    ]
    try:
        completed = subprocess.run(
            command, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=360, check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Generator obrazu przekroczył limit czasu; seria została zatrzymana.") from exc
    if completed.returncode != 0:
        raise RuntimeError(
            "Generator obrazu nie zakończył się poprawnie. Nie wygenerowano kolejnej grafiki ani wysyłki."
        )
    source = next(
        (Path(line.removeprefix("OK: ").strip()) for line in completed.stdout.splitlines() if line.startswith("OK: ")),
        None,
    )
    if source is None or not source.exists():
        raise RuntimeError("Generator nie zwrócił poprawnej ścieżki pliku obrazu.")
    source, tmp = source.resolve(), TMPDIR.resolve()
    if tmp not in source.parents:
        raise SafetyError("Generator zwrócił plik poza dozwolonym katalogiem tymczasowym.")
    return source


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        (Path(r"C:\Windows\Fonts\segoeuib.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf"))
        if bold
        else (Path(r"C:\Windows\Fonts\segoeui.ttf"), Path(r"C:\Windows\Fonts\arial.ttf"))
    )
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = word if not current else f"{current} {word}"
        if draw.textlength(candidate, font=font) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    return lines + ([current] if current else [])


def _badge_right(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> int:
    """Dobiera szerokosc kapsuly do etykiety, z bezpiecznym marginesem po obu stronach."""
    return min(952, max(356, 64 + round(draw.textlength(text, font=font)) + 48))


def compose_card(source_path: Path, output_path: Path, post: Post) -> None:
    """Nakłada polski tekst lokalnie: model obrazu nie musi tworzyć typografii."""
    with Image.open(source_path) as source:
        source = source.convert("RGB")
        scale = max(1024 / source.width, 1024 / source.height)
        resized = source.resize((round(source.width * scale), round(source.height * scale)), Image.Resampling.LANCZOS)
        left, top = max(0, (resized.width - 1024) // 2), max(0, (resized.height - 1024) // 2)
        base = resized.crop((left, top, left + 1024, top + 1024)).convert("RGBA")

    overlay = Image.new("RGBA", base.size, (3, 18, 39, 0))
    overlay_draw = ImageDraw.Draw(overlay)
    for y in range(1024):
        overlay_draw.line((0, y, 1024, y), fill=(3, 18, 39, int(208 - y * 78 / 1023)))
    base = Image.alpha_composite(base, overlay)
    draw = ImageDraw.Draw(base)
    palettes = (
        ((0, 210, 190), (0, 110, 196)), ((79, 183, 255), (0, 137, 123)),
        ((255, 181, 70), (0, 156, 210)), ((187, 105, 255), (0, 191, 184)),
        ((31, 204, 160), (0, 130, 224)),
    )
    accent, secondary = palettes[(post.number - 1) % len(palettes)]
    badge_text = f"{post.label}  ·  {post.number:02d}/05"
    badge_font = _font(22, True)
    draw.rounded_rectangle(
        (64, 64, _badge_right(draw, badge_text, badge_font), 116),
        radius=26,
        fill=(*accent, 235),
    )
    draw.text((88, 78), badge_text, font=badge_font, fill=(5, 24, 43))

    title_y = 172
    for line in _wrap(draw, post.title, _font(54, True), 860):
        draw.text((72, title_y), line, font=_font(54, True), fill="white")
        title_y += 66
    panel_top, panel_bottom = max(402, title_y + 28), 862
    draw.rounded_rectangle((56, panel_top, 968, panel_bottom), radius=30, fill=(4, 25, 50, 188))
    draw.rounded_rectangle((56, panel_top, 66, panel_bottom), radius=5, fill=(*secondary, 255))
    body_font, bullet_y = _font(29), panel_top + 38
    for bullet in post.bullets:
        lines = _wrap(draw, bullet, body_font, 782)
        draw.ellipse((90, bullet_y + 11, 104, bullet_y + 25), fill=(*accent, 255))
        for index, line in enumerate(lines):
            draw.text((122, bullet_y + index * 35), line, font=body_font, fill=(241, 248, 255))
        bullet_y += max(52, len(lines) * 35 + 13)
    draw.text((72, 920), "GAMAK  |  INFRASTRUKTURA SPORTOWA", font=_font(20, True), fill=(218, 233, 244))
    draw.text((72, 954), "praktyczne wskazówki dla JST", font=_font(20), fill=(183, 208, 224))
    draw.rounded_rectangle((830, 916, 952, 960), radius=22, fill=(*accent, 230))
    draw.text((855, 927), "ZAPISZ", font=_font(17, True), fill=(5, 24, 43))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    base.convert("RGB").save(output_path, "PNG", optimize=True)


def remove_temporary_source(path: Path | None) -> None:
    if path is not None:
        try:
            if TMPDIR.resolve() in path.resolve().parents:
                path.unlink(missing_ok=True)
        except OSError:
            pass


def run_one(post: Post, quality: str, output_path: Path) -> Path:
    source: Path | None = None
    try:
        source = generate_source(post, quality)
        if stop_requested():
            raise SafetyError("Odebrano STOP po generowaniu tła; grafika nie została zapisana ani wysłana.")
        compose_card(source, output_path, post)
        return output_path
    finally:
        remove_temporary_source(source)


# Commands -------------------------------------------------------------------


def command_plan(_: argparse.Namespace) -> None:
    validate_context()
    print("Plan serii: odbiorca = koordynator infrastruktury sportowej w JST.")
    print("Źródła kontekstu: dane/profil.md, dane/persona.md.")
    for post in POSTS:
        print(f"{post.number}. {post.title}")
    print(f"Jakość: {SERIES_QUALITY}, format: {SIZE}, kolejno: 1 po 1.")
    print(f"Szacowany koszt 5 grafik: ${series_cost_usd():.3f} (limit: ${HARD_SERIES_CAP_USD:.2f}).")
    print("Publikacja jest wyłączona. Telegram działa tylko po sparowaniu prywatnego czatu właściciela.")


def command_status(_: argparse.Namespace) -> None:
    print(f"Token Telegram: {'skonfigurowany' if read_credential(TOKEN_TARGET) else 'brak'}")
    print(f"Prywatny chat właściciela: {'sparowany' if read_credential(CHAT_TARGET) else 'nie sparowano'}")
    print(f"Parowanie w toku: {'tak' if read_credential(PAIR_TARGET) else 'nie'}")
    print(f"Aktywna blokada serii: {'tak' if LOCK_FILE.exists() else 'nie'}")
    print(f"Sygnał STOP: {'tak' if STOP_FILE.exists() else 'nie'}")
    print(f"Katalog wyników: {OUTDIR}")
    print("Brak kodu publikującego do social mediów i brak kodu wysyłającego do innych odbiorców.")


def command_pair_telegram(args: argparse.Namespace) -> None:
    prepare_pairing() if args.phase == "prepare" else finish_pairing()


def command_test_telegram(_: argparse.Namespace) -> None:
    validate_context()
    acquire_lock()
    try:
        clear_old_stop_signal()
        token, chat_id = get_bot_token(), get_paired_chat_id()
        verify_paired_private_chat(token, chat_id)
        test_post = Post(
            0, "test-polaczenia", "TEST PRYWATNY", "Połączenie Telegram działa",
            (
                "Ta grafika trafiła tylko do sparowanego prywatnego czatu.",
                "Agent zapisuje pliki lokalnie i niczego nie publikuje.",
            ),
            "A calm modern local sports field at sunrise, dark navy and cyan editorial palette.",
        )
        output = test_output_path()
        print(f"Test: 1 grafika low, szacowany koszt ${test_cost_usd():.3f}.")
        result = run_one(test_post, TEST_QUALITY, output)
        send_photo_to_owner(token, chat_id, result, "Test połączenia · GAMAK")
        print(f"OK: test zapisany lokalnie i wysłany wyłącznie do sparowanego czatu: {result}")
    finally:
        release_lock()


def command_run(args: argparse.Namespace) -> None:
    validate_context()
    cost = series_cost_usd()
    if args.max_cost > HARD_SERIES_CAP_USD:
        raise SafetyError(f"Podany limit ${args.max_cost:.3f} przekracza stały limit ${HARD_SERIES_CAP_USD:.2f}.")
    if cost > args.max_cost:
        raise SafetyError(f"Seria kosztuje szacunkowo ${cost:.3f}, więcej niż podany limit ${args.max_cost:.3f}.")
    acquire_lock()
    try:
        clear_old_stop_signal()
        token: str | None = None
        chat_id: str | None = None
        if not args.local_only:
            token, chat_id = get_bot_token(), get_paired_chat_id()
            verify_paired_private_chat(token, chat_id)
        print(f"Start 5 grafik: {SERIES_QUALITY}, {SIZE}, szacowany koszt ${cost:.3f}; kolejno.")
        for post in POSTS:
            if stop_requested():
                print("STOP: seria zatrzymana przed kolejną grafiką.")
                return
            print(f"[{post.number}/5] Generuję: {post.title}")
            result = run_one(post, SERIES_QUALITY, output_path_for(post))
            if stop_requested():
                print("STOP: seria zatrzymana przed wysłaniem kolejnej grafiki.")
                return
            if token and chat_id:
                send_photo_to_owner(token, chat_id, result, f"{post.number}/5 · {post.title}")
                print(f"[{post.number}/5] Zapisano lokalnie i wysłano do sparowanego prywatnego czatu.")
            else:
                print(f"[{post.number}/5] Zapisano lokalnie (tryb local-only).")
        print("Seria zakończona. Nic nie zostało opublikowane.")
    finally:
        release_lock()


def command_stop(_: argparse.Namespace) -> None:
    request_stop()
    print(
        "Sygnał STOP zapisany. Bieżące żądanie obrazu może dokończyć się po stronie API, "
        "ale agent sprawdzi sygnał przed następną grafiką i przed wysłaniem."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Bezpieczna lokalna seria grafik GAMAK.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("plan", help="treści i koszt bez API").set_defaults(func=command_plan)
    commands.add_parser("status", help="konfiguracja bez sekretów").set_defaults(func=command_status)
    pair = commands.add_parser("pair-telegram", help="sparuj jeden prywatny chat")
    pair.add_argument("phase", choices=("prepare", "finish"))
    pair.set_defaults(func=command_pair_telegram)
    commands.add_parser("test-telegram", help="1 grafika low do sparowanego czatu").set_defaults(func=command_test_telegram)
    run = commands.add_parser("run", help="5 grafik medium po kolei")
    run.add_argument("--max-cost", type=float, default=HARD_SERIES_CAP_USD)
    run.add_argument("--local-only", action="store_true", help="bez Telegrama")
    run.set_defaults(func=command_run)
    commands.add_parser("stop", help="zatrzymaj serię").set_defaults(func=command_stop)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        args.func(args)
    except (SafetyError, CredentialError, TelegramError, RuntimeError) as exc:
        print(f"STOP BEZPIECZEŃSTWA: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("Przerwano z klawiatury. Żądanie obrazu w toku mogło zostać rozliczone.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
