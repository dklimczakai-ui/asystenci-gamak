"""Tworzy DRAFT w Gmailu z zalacznikami, opcjonalnie w istniejacym watku.

Nic nie wysyla. Wysylka zawsze recznie przez Daniela albo osobnym skryptem.

Przyklad:
  python gamak/scripts/create_gmail_draft_with_attachments.py \
      --to klient@example.com \
      --subject "Quotation ..." \
      --body-file /sciezka/body.txt \
      --attachment /sciezka/oferta.pdf \
      --reply-query "from:klient@example.com subject:Hy"
"""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
from email.message import EmailMessage
from pathlib import Path

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build


ROOT = Path(__file__).resolve().parents[1]
ACCOUNTS = {
    "gamak": {
        "token": ROOT / "projekty" / "autofirma" / "maile" / ".credentials" / "gmail_token_gamak.json",
        "client_keys": ROOT / "projekty" / "autofirma" / "maile" / ".credentials" / "gmail_oauth_keys_gamak.json",
        "email": "d.klimczak.gamak@gmail.com",
    },
    "biuro": {
        "token": Path.home() / ".gmail-mcp" / "biuro" / "credentials.json",
        "client_keys": Path.home() / ".gmail-mcp" / "biuro" / "gcp-oauth.keys.json",
        "email": "biuro.gamak@gmail.com",
    },
}


def credentials(account: dict) -> Credentials:
    token_info = json.loads(account["token"].read_text(encoding="utf-8"))
    if not {"client_id", "client_secret"}.issubset(token_info):
        client_file = json.loads(account["client_keys"].read_text(encoding="utf-8"))
        client_info = client_file.get("installed") or client_file.get("web") or client_file
        token_info["client_id"] = client_info["client_id"]
        token_info["client_secret"] = client_info["client_secret"]
        token_info.setdefault("token_uri", client_info.get("token_uri", "https://oauth2.googleapis.com/token"))
    if "token" not in token_info and "access_token" in token_info:
        token_info["token"] = token_info["access_token"]
    if isinstance(token_info.get("scope"), str):
        token_info["scopes"] = token_info["scope"].split()
    return Credentials.from_authorized_user_info(token_info)


def get_header(message: dict, name: str) -> str:
    wanted = name.casefold()
    for item in message.get("payload", {}).get("headers", []):
        if item.get("name", "").casefold() == wanted:
            return item.get("value", "")
    return ""


def attach(message: EmailMessage, path: Path) -> None:
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Missing or empty attachment: {path}")
    guessed, _ = mimetypes.guess_type(path.name)
    maintype, _, subtype = (guessed or "application/octet-stream").partition("/")
    message.add_attachment(
        path.read_bytes(),
        maintype=maintype,
        subtype=subtype,
        filename=path.name,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--account", choices=sorted(ACCOUNTS), default="gamak")
    parser.add_argument("--to", required=True)
    parser.add_argument("--cc")
    parser.add_argument("--subject", required=True)
    parser.add_argument("--body-file", required=True)
    parser.add_argument("--attachment", action="append", default=[])
    parser.add_argument("--reply-query", help="Gmail query wskazujacy wiadomosc, na ktora odpowiadamy")
    parser.add_argument("--draft-id", help="ID istniejacego draftu do aktualizacji")
    parser.add_argument("--send", action="store_true", help="Wyslij utworzony lub zaktualizowany draft")
    args = parser.parse_args()

    account = ACCOUNTS[args.account]
    expected_sender = account["email"]
    service = build("gmail", "v1", credentials=credentials(account), cache_discovery=False)
    profile = service.users().getProfile(userId="me").execute()
    actual_sender = profile.get("emailAddress", "").casefold()
    if actual_sender != expected_sender:
        raise SystemExit(f"Refusing to draft from unexpected Gmail account: {actual_sender}")

    thread_id = None
    if args.reply_query:
        search = service.users().messages().list(
            userId="me", q=args.reply_query, maxResults=1
        ).execute()
        matches = search.get("messages", [])
        if not matches:
            raise SystemExit("Reply target was not found; draft was not created.")
        original = service.users().messages().get(
            userId="me", id=matches[0]["id"], format="metadata",
            metadataHeaders=["Message-ID", "References", "Subject"]
        ).execute()
        thread_id = original["threadId"]

    body = Path(args.body_file).read_text(encoding="utf-8")
    message = EmailMessage()
    message["From"] = expected_sender
    message["To"] = args.to
    if args.cc:
        message["Cc"] = args.cc
    message["Subject"] = args.subject
    if thread_id:
        original_message_id = get_header(original, "Message-ID")
        original_references = get_header(original, "References")
        if original_message_id:
            message["In-Reply-To"] = original_message_id
            message["References"] = (original_references + " " + original_message_id).strip()
    message.set_content(body)

    for value in args.attachment:
        attach(message, Path(value).resolve())

    raw = base64.urlsafe_b64encode(message.as_bytes()).decode("ascii")
    draft_body: dict = {"message": {"raw": raw}}
    if thread_id:
        draft_body["message"]["threadId"] = thread_id

    if args.draft_id:
        draft = service.users().drafts().update(
            userId="me", id=args.draft_id, body=draft_body
        ).execute()
        status = "draft_updated_not_sent"
    else:
        draft = service.users().drafts().create(userId="me", body=draft_body).execute()
        status = "draft_created_not_sent"
    sent_message = None
    if args.send:
        sent_message = service.users().drafts().send(
            userId="me", body={"id": draft.get("id")}
        ).execute()
        status = "sent"
    print(json.dumps({
        "status": status,
        "from": expected_sender,
        "to": args.to,
        "cc": args.cc,
        "subject": args.subject,
        "draft_id": draft.get("id"),
        "message_id": sent_message.get("id") if sent_message else None,
        "thread_id": (
            sent_message.get("threadId")
            if sent_message
            else draft.get("message", {}).get("threadId")
        ),
        "attachments": [Path(x).name for x in args.attachment],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
