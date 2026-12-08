import hashlib
import json
import os
from datetime import datetime, timezone

import boto3


EVENT_BUS_NAME = os.environ["EVENT_BUS_NAME"]
events = boto3.client("events")


def _now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _safe_text(value, max_len):
    if value is None:
        return ""
    return str(value).strip()[:max_len]


def _category(state_value):
    if state_value == "ALARM":
        return "URGENT"
    if state_value == "INSUFFICIENT_DATA":
        return "ACTION"
    return "INFO"


def _priority(state_value):
    if state_value == "ALARM":
        return 90
    if state_value == "INSUFFICIENT_DATA":
        return 65
    return 35


def _is_test(detail):
    reason = (detail.get("state") or {}).get("reason", "")
    alarm_name = detail.get("alarmName", "")
    marker = f"{reason} {alarm_name}".lower()
    return "[test]" in marker or "synthetic" in marker or alarm_name.startswith("TEST-")


def _dedup_key(alarm_name, state_value, timestamp):
    base = f"CLOUDWATCH|{alarm_name}|{state_value}|{timestamp[:10]}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:24]


def _signal_from_event(event):
    detail = event.get("detail") or {}
    alarm_name = _safe_text(detail.get("alarmName"), 160) or "unknown-cloudwatch-alarm"
    state = detail.get("state") or {}
    previous = detail.get("previousState") or {}
    state_value = _safe_text(state.get("value"), 40).upper() or "UNKNOWN"
    previous_value = _safe_text(previous.get("value"), 40).upper() or "UNKNOWN"
    reason = _safe_text(state.get("reason"), 500)
    created_at = _safe_text(event.get("time"), 40) or _now_iso()

    title = f"CloudWatch: {alarm_name} -> {state_value}"
    summary = f"Alarm CloudWatch zmienil stan z {previous_value} na {state_value}."
    if reason:
        summary = f"{summary} Powod: {reason}"

    return {
        "source_system": "CLOUDWATCH",
        "source_type": "alarm_state_change",
        "title": title,
        "summary": summary,
        "raw_payload_ref": f"cloudwatch://alarm/{alarm_name}",
        "priority": _priority(state_value),
        "category": _category(state_value),
        "suggested_action": "Sprawdz alarm CloudWatch i logi powiazanej Lambdy, jesli stan to ALARM albo INSUFFICIENT_DATA.",
        "owner": "CTO",
        "status": "NEW",
        "created_at": created_at,
        "dedup_key": _dedup_key(alarm_name, state_value, created_at),
        "test": _is_test(detail),
    }


def handler(event, context):
    signal = _signal_from_event(event)
    response = events.put_events(
        Entries=[
            {
                "EventBusName": EVENT_BUS_NAME,
                "Source": "autofirma.cloudwatch",
                "DetailType": "notification.signal.received",
                "Detail": json.dumps(signal, ensure_ascii=False),
            }
        ]
    )
    failed = int(response.get("FailedEntryCount", 0))
    print(
        json.dumps(
            {
                "level": "INFO",
                "result": "cloudwatch_signal_forwarded",
                "failed_put_events": failed,
                "alarm": signal["raw_payload_ref"],
                "category": signal["category"],
                "test": signal["test"],
            }
        )
    )
    if failed:
        raise RuntimeError(f"EventBridge failed entries: {failed}")
    return {"ok": True, "signal": signal["title"], "test": signal["test"]}
