"""
Safe sample test for MAIL system notifications.

This script does not read Gmail, does not modify labels, does not archive mail,
and does not store PII. It classifies 20 synthetic cases and can publish
test=true Notification Hub events to EventBridge.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import boto3


REGION = "eu-central-1"
EVENT_BUS = "autofirma-notification-hub-prod"
DETAIL_TYPE = "notification.signal.received"
SOURCE = "autofirma.mail"
CLASSIFIER_VERSION = "mail_system_signal_safe_sample_v0.1"


SAFE_SAMPLE = [
    ("aws_budget_forecast", "AWS Budget forecast", "NOTIFICATION", "ACTION", "LABEL_ONLY", 0.94),
    ("cloudwatch_alarm", "CloudWatch alarm", "NOTIFICATION", "URGENT", "LABEL_ONLY", 0.96),
    ("cost_anomaly_alert", "Cost Anomaly alert", "NOTIFICATION", "ACTION", "LABEL_ONLY", 0.94),
    ("gsc_indexing_issue", "GSC indexing issue", "NOTIFICATION", "ACTION", "LABEL_ONLY", 0.90),
    ("ga4_weekly_anomaly", "GA4 weekly anomaly", "NOTIFICATION", "INFO", "LABEL_ONLY", 0.86),
    ("platform_deadline_change", "Portal procurement deadline change", "NOTIFICATION", "ACTION", "LABEL_ONLY", 0.93),
    ("ezamowienia_new_notice", "Public procurement notice", "NOTIFICATION", "ACTION", "LABEL_ONLY", 0.89),
    ("invoice_high_amount", "Invoice above safety threshold", "NOTIFICATION", "URGENT", "LABEL_ONLY", 0.97),
    ("proforma_no_deadline", "Proforma without decision date", "TRANSACTIONAL", "INFO", "LABEL_AND_ARCHIVE", 0.93),
    ("parcel_notice", "Parcel notice", "TRANSACTIONAL", "INFO", "LABEL_AND_ARCHIVE", 0.95),
    ("ai_tool_newsletter", "AI tool newsletter", "NOISE", "NOISE", "LABEL_NOISE", 0.88),
    ("linkedin_digest", "LinkedIn digest", "NOISE", "NOISE", "LABEL_NOISE", 0.91),
    ("contact_form_lead", "Contact form lead", "NOTIFICATION", "ACTION", "LABEL_ONLY", 0.92),
    ("portal_auto_reply", "Automatic customer portal reply", "UNKNOWN", "ACTION", "KEEP_IN_INBOX", 0.62),
    ("vip_mail", "VIP sender mail", "HUMAN_MESSAGE", "ACTION", "KEEP_IN_INBOX", 0.99),
    ("customer_thread_reply", "Customer thread reply", "HUMAN_MESSAGE", "ACTION", "KEEP_IN_INBOX", 0.91),
    ("jst_offer_request", "JST offer request", "HUMAN_MESSAGE", "ACTION", "KEEP_IN_INBOX", 0.78),
    ("payment_confirmation", "Payment confirmation", "TRANSACTIONAL", "INFO", "LABEL_AND_ARCHIVE", 0.94),
    ("saas_login_alert", "SaaS login alert", "NOTIFICATION", "ACTION", "LABEL_ONLY", 0.90),
    ("ambiguous_mail", "Ambiguous mail", "UNKNOWN", "ACTION", "KEEP_IN_INBOX", 0.55),
]


def stable_ref(source_kind: str) -> str:
    digest = hashlib.sha256(source_kind.encode("utf-8")).hexdigest()[:16]
    return f"sample://mail-system-notification/{digest}"


def source_type(mail_class: str, category: str, confidence: float) -> str:
    if mail_class == "UNKNOWN":
        return "classifier_unknown"
    if mail_class == "NOISE" or category == "NOISE":
        return "noise_digest"
    if mail_class == "TRANSACTIONAL":
        return "transactional_notice"
    if mail_class == "NOTIFICATION" and confidence >= 0.92:
        return "system_notification"
    if mail_class == "NOTIFICATION":
        return "system_notification_review"
    return "human_message_guard"


def suggested_action(mail_class: str, mailbox_action: str, category: str) -> str:
    if mail_class == "HUMAN_MESSAGE":
        return "Zostaw w inboxie. Nie archiwizuj automatycznie."
    if mail_class == "UNKNOWN":
        return "Zostaw w inboxie i uzyj do poprawy regul klasyfikacji."
    if category == "URGENT":
        return "Sprawdz w MAILE PWA. Tylko etykieta, bez archive."
    if mailbox_action == "LABEL_AND_ARCHIVE":
        return "Kandydat do etykiety i archive dopiero po osobnym OK wlasciciela."
    if category == "NOISE":
        return "Oznacz jako szum, nie usuwaj."
    return "Oznacz etykieta review, mail zostaje w inboxie."


def build_signal(index: int, item: tuple[str, str, str, str, str, float]) -> dict[str, Any]:
    source_kind, label, mail_class, category, mailbox_action, confidence = item
    now = datetime.now(timezone.utc).isoformat()
    stype = source_type(mail_class, category, confidence)
    dedup_key = f"MAIL#{stype}#safe-sample#{source_kind}"
    return {
        "source_system": "MAIL",
        "source_type": stype,
        "title": f"MAIL safe sample: {label}",
        "summary": (
            f"Syntetyczny test klasyfikatora maili-systemowych. "
            f"mail_signal_class={mail_class}, confidence={confidence:.2f}, "
            f"mailbox_action={mailbox_action}. Bez PII i bez tresci maila."
        ),
        "raw_payload_ref": stable_ref(source_kind),
        "priority": 95 if category == "URGENT" else 75 if category == "ACTION" else 45 if category == "INFO" else 15,
        "category": category,
        "suggested_action": suggested_action(mail_class, mailbox_action, category),
        "owner": "CTO" if mail_class in ("UNKNOWN", "NOISE") else "Daniel",
        "status": "NEW",
        "created_at": now,
        "dedup_key": dedup_key,
        "test": True,
        "detail": {
            "mail_signal_class": mail_class,
            "confidence": confidence,
            "mailbox_action": mailbox_action,
            "classifier_version": CLASSIFIER_VERSION,
            "sample_index": index,
            "source_kind": source_kind,
        },
    }


def publish(signals: list[dict[str, Any]]) -> dict[str, Any]:
    client = boto3.client("events", region_name=REGION)
    entries = [
        {
            "EventBusName": EVENT_BUS,
            "Source": SOURCE,
            "DetailType": DETAIL_TYPE,
            "Detail": json.dumps(signal, ensure_ascii=False),
        }
        for signal in signals
    ]
    responses = []
    for start in range(0, len(entries), 10):
        responses.append(client.put_events(Entries=entries[start:start + 10]))
    return {
        "failed_entry_count": sum(r.get("FailedEntryCount", 0) for r in responses),
        "responses": responses,
    }


def summarize(signals: list[dict[str, Any]]) -> dict[str, Any]:
    by_category: dict[str, int] = {}
    by_class: dict[str, int] = {}
    by_action: dict[str, int] = {}
    for signal in signals:
        by_category[signal["category"]] = by_category.get(signal["category"], 0) + 1
        detail = signal["detail"]
        by_class[detail["mail_signal_class"]] = by_class.get(detail["mail_signal_class"], 0) + 1
        by_action[detail["mailbox_action"]] = by_action.get(detail["mailbox_action"], 0) + 1
    return {
        "total": len(signals),
        "by_category": by_category,
        "by_mail_signal_class": by_class,
        "by_mailbox_action": by_action,
        "classifier_version": CLASSIFIER_VERSION,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--send-events", action="store_true")
    parser.add_argument("--out", default="projekty/autofirma/notification/events/mail-system-notifications-safe-sample.json")
    args = parser.parse_args()

    signals = [build_signal(i + 1, item) for i, item in enumerate(SAFE_SAMPLE)]
    report: dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sent_to_eventbridge": False,
        "event_bus": EVENT_BUS,
        "summary": summarize(signals),
        "signals": signals,
    }
    if args.send_events:
        report["put_events"] = publish(signals)
        report["sent_to_eventbridge"] = True

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))
    if args.send_events:
        print(json.dumps(report["put_events"], ensure_ascii=False, indent=2))
    print(str(out_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
