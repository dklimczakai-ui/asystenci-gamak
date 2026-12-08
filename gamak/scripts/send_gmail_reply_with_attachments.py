from __future__ import annotations

import argparse
import base64
import json
from email.message import EmailMessage
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


ROOT = Path(__file__).resolve().parents[1]
TOKEN = ROOT / "projekty" / "autofirma" / "maile" / ".credentials" / "gmail_token_gamak.json"
CLIENT_KEYS = ROOT / "projekty" / "autofirma" / "maile" / ".credentials" / "gmail_oauth_keys_gamak.json"
EXPECTED_SENDER = "d.klimczak.gamak@gmail.com"


def credentials() -> Credentials:
    token_info = json.loads(TOKEN.read_text(encoding="utf-8"))
    if not {"client_id", "client_secret"}.issubset(token_info):
        client_file = json.loads(CLIENT_KEYS.read_text(encoding="utf-8"))
        client_info = client_file.get("installed") or client_file.get("web") or client_file
        token_info["client_id"] = client_info["client_id"]
        token_info["client_secret"] = client_info["client_secret"]
        token_info.setdefault("token_uri", client_info.get("token_uri", "https://oauth2.googleapis.com/token"))
    return Credentials.from_authorized_user_info(token_info)


def get_header(message: dict, name: str) -> str:
    wanted = name.casefold()
    for item in message.get("payload", {}).get("headers", []):
        if item.get("name", "").casefold() == wanted:
            return item.get("value", "")
    return ""


def attach_pdf(message: EmailMessage, path: Path) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Missing or empty attachment: {path}")
    message.add_attachment(
        path.read_bytes(),
        maintype="application",
        subtype="pdf",
        filename=path.name,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--to", required=True)
    parser.add_argument("--cc", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--body-file", required=True)
    parser.add_argument("--attachment", action="append", required=True)
    parser.add_argument("--reply-query", required=True)
    args = parser.parse_args()

    service = build("gmail", "v1", credentials=credentials(), cache_discovery=False)
    profile = service.users().getProfile(userId="me").execute()
    actual_sender = profile.get("emailAddress", "").casefold()
    if actual_sender != EXPECTED_SENDER:
        raise SystemExit(f"Refusing to send from unexpected Gmail account: {actual_sender}")

    search = service.users().messages().list(
        userId="me", q=args.reply_query, maxResults=1
    ).execute()
    matches = search.get("messages", [])
    if not matches:
        raise SystemExit("Reply target was not found; message was not sent.")
    original = service.users().messages().get(
        userId="me", id=matches[0]["id"], format="metadata",
        metadataHeaders=["Message-ID", "References", "Subject"]
    ).execute()

    body = Path(args.body_file).read_text(encoding="utf-8")
    message = EmailMessage()
    message["From"] = EXPECTED_SENDER
    message["To"] = args.to
    message["Cc"] = args.cc
    message["Subject"] = args.subject
    original_message_id = get_header(original, "Message-ID")
    original_references = get_header(original, "References")
    if original_message_id:
        message["In-Reply-To"] = original_message_id
        message["References"] = (original_references + " " + original_message_id).strip()
    message.set_content(body)

    for value in args.attachment:
        attach_pdf(message, Path(value).resolve())

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    sent = service.users().messages().send(
        userId="me", body={"raw": raw, "threadId": original["threadId"]}
    ).execute()
    print(json.dumps({
        "status": "sent",
        "from": EXPECTED_SENDER,
        "to": args.to,
        "cc": args.cc,
        "subject": args.subject,
        "message_id": sent.get("id"),
        "thread_id": sent.get("threadId"),
        "attachments": [Path(x).name for x in args.attachment],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
