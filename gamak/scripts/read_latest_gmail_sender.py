from __future__ import annotations

import argparse
import base64
import json
import re
import sys
from html import unescape
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


ROOT = Path(__file__).resolve().parents[1]
ACCOUNT_FILES = {
    "gamak": (
        ROOT / "projekty" / "autofirma" / "maile" / ".credentials" / "gmail_token_gamak.json",
        ROOT / "projekty" / "autofirma" / "maile" / ".credentials" / "gmail_oauth_keys_gamak.json",
    ),
    "biuro": (
        Path.home() / ".gmail-mcp" / "biuro" / "credentials.json",
        Path.home() / ".gmail-mcp" / "biuro" / "gcp-oauth.keys.json",
    ),
}


def header(message: dict, name: str) -> str:
    wanted = name.lower()
    for item in message.get("payload", {}).get("headers", []):
        if item.get("name", "").lower() == wanted:
            return item.get("value", "")
    return ""


def parts(payload: dict):
    yield payload
    for child in payload.get("parts", []) or []:
        yield from parts(child)


def decode_data(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def html_to_text(value: str) -> str:
    value = re.sub(r"(?is)<(script|style).*?>.*?</\1>", "", value)
    value = re.sub(r"(?i)<br\s*/?>", "\n", value)
    value = re.sub(r"(?i)</p\s*>", "\n\n", value)
    value = re.sub(r"(?s)<[^>]+>", "", value)
    value = unescape(value).replace("\xa0", " ")
    return re.sub(r"\n{3,}", "\n\n", value).strip()


def safe_name(value: str) -> str:
    value = Path(value).name
    value = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", value).strip(" .")
    return value or "attachment.bin"


def extract_text_body(message: dict) -> str:
    plain_bodies: list[str] = []
    html_bodies: list[str] = []
    for part in parts(message.get("payload", {})):
        mime_type = part.get("mimeType", "")
        body = part.get("body", {})
        if body.get("data") and mime_type in {"text/plain", "text/html"}:
            decoded = decode_data(body["data"]).decode("utf-8", errors="replace")
            if mime_type == "text/plain":
                plain_bodies.append(decoded.strip())
            else:
                html_bodies.append(html_to_text(decoded))
    result = "\n\n".join(x for x in plain_bodies if x).strip()
    if not result:
        result = "\n\n".join(x for x in html_bodies if x).strip()
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--account", choices=sorted(ACCOUNT_FILES), default="gamak")
    parser.add_argument("--sender", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--full-thread", action="store_true")
    args = parser.parse_args()

    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    token_path, client_keys_path = ACCOUNT_FILES[args.account]
    token_info = json.loads(token_path.read_text(encoding="utf-8"))
    if not {"client_id", "client_secret"}.issubset(token_info):
        client_file = json.loads(client_keys_path.read_text(encoding="utf-8"))
        client_info = client_file.get("installed") or client_file.get("web") or client_file
        token_info["client_id"] = client_info["client_id"]
        token_info["client_secret"] = client_info["client_secret"]
        token_info.setdefault("token_uri", client_info.get("token_uri", "https://oauth2.googleapis.com/token"))
    if "token" not in token_info and "access_token" in token_info:
        token_info["token"] = token_info["access_token"]
    if isinstance(token_info.get("scope"), str):
        token_info["scopes"] = token_info["scope"].split()
    creds = Credentials.from_authorized_user_info(token_info)
    service = build("gmail", "v1", credentials=creds, cache_discovery=False)
    response = service.users().messages().list(
        userId="me", q=f"from:({args.sender})", maxResults=1
    ).execute()
    items = response.get("messages", [])
    if not items:
        raise SystemExit(f"No messages found for sender query: {args.sender}")

    message = service.users().messages().get(
        userId="me", id=items[0]["id"], format="full"
    ).execute()
    payload = message.get("payload", {})

    plain_bodies: list[str] = []
    html_bodies: list[str] = []
    attachments: list[dict] = []

    for part in parts(payload):
        mime_type = part.get("mimeType", "")
        body = part.get("body", {})
        filename = part.get("filename", "")
        if filename and body.get("attachmentId"):
            attachment = service.users().messages().attachments().get(
                userId="me", messageId=message["id"], id=body["attachmentId"]
            ).execute()
            data = decode_data(attachment.get("data", ""))
            target = out_dir / safe_name(filename)
            target.write_bytes(data)
            attachments.append(
                {"filename": filename, "saved_to": str(target), "size": len(data), "mime_type": mime_type}
            )
        elif body.get("data") and mime_type in {"text/plain", "text/html"}:
            decoded = decode_data(body["data"]).decode("utf-8", errors="replace")
            if mime_type == "text/plain":
                plain_bodies.append(decoded.strip())
            else:
                html_bodies.append(html_to_text(decoded))

    text_body = "\n\n".join(x for x in plain_bodies if x).strip()
    if not text_body:
        text_body = "\n\n".join(x for x in html_bodies if x).strip()

    result = {
        "id": message.get("id"),
        "thread_id": message.get("threadId"),
        "internal_date": message.get("internalDate"),
        "from": header(message, "From"),
        "to": header(message, "To"),
        "date": header(message, "Date"),
        "subject": header(message, "Subject"),
        "body": text_body,
        "attachments": attachments,
    }
    if args.full_thread:
        thread = service.users().threads().get(
            userId="me", id=message["threadId"], format="full"
        ).execute()
        result["thread_messages"] = [
            {
                "id": item.get("id"),
                "internal_date": item.get("internalDate"),
                "from": header(item, "From"),
                "to": header(item, "To"),
                "date": header(item, "Date"),
                "subject": header(item, "Subject"),
                "body": extract_text_body(item),
            }
            for item in thread.get("messages", [])
        ]
    metadata_path = out_dir / "message.json"
    metadata_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
