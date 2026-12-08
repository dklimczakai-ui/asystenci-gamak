import hashlib
import json
import os
import time
from datetime import datetime, timezone

import boto3


TABLE_NAME = os.environ["TABLE_NAME"]
RETENTION_DAYS = {
    "URGENT": 180,
    "ACTION": 180,
    "INFO": 90,
    "NOISE": 30,
}
TEST_RETENTION_DAYS = 14
VALID_CATEGORIES = set(RETENTION_DAYS)
VALID_STATUSES = {"NEW", "REVIEWED", "DONE", "DISMISSED", "SNOOZED"}
REQUIRED_FIELDS = {
    "source_system",
    "source_type",
    "title",
    "summary",
    "raw_payload_ref",
    "priority",
    "category",
    "suggested_action",
    "owner",
    "status",
    "created_at",
    "dedup_key",
    "test",
}

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)


def _now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _safe_text(value, max_len):
    if value is None:
        return ""
    text = str(value).strip()
    return text[:max_len]


def _parse_priority(value):
    try:
        priority = int(value)
    except (TypeError, ValueError):
        return 50
    return max(0, min(priority, 100))


def _event_detail(event):
    if "detail" in event and isinstance(event["detail"], dict):
        return event["detail"]
    return event


def _ttl(category, is_test):
    days = TEST_RETENTION_DAYS if is_test else RETENTION_DAYS.get(category, 30)
    return int(time.time()) + days * 24 * 60 * 60


def _fallback_dedup(detail):
    base = "|".join(
        [
            _safe_text(detail.get("source_system"), 80),
            _safe_text(detail.get("source_type"), 80),
            _safe_text(detail.get("title"), 160),
            _safe_text(detail.get("raw_payload_ref"), 260),
        ]
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:32]


def _normalize(detail):
    missing = sorted(REQUIRED_FIELDS - set(detail))
    if missing:
        raise ValueError(f"missing required fields: {', '.join(missing)}")

    category = _safe_text(detail.get("category"), 20).upper()
    if category not in VALID_CATEGORIES:
        category = "INFO"

    status = _safe_text(detail.get("status"), 20).upper()
    if status not in VALID_STATUSES:
        status = "NEW"

    is_test = bool(detail.get("test"))
    created_at = _safe_text(detail.get("created_at"), 40) or _now_iso()
    dedup_key = _safe_text(detail.get("dedup_key"), 220) or _fallback_dedup(detail)

    item = {
        "pk": "SIGNAL",
        "sk": f"{created_at}#{dedup_key}",
        "source_system": _safe_text(detail.get("source_system"), 80).upper(),
        "source_type": _safe_text(detail.get("source_type"), 120),
        "title": _safe_text(detail.get("title"), 180),
        "summary": _safe_text(detail.get("summary"), 1000),
        "raw_payload_ref": _safe_text(detail.get("raw_payload_ref"), 500),
        "priority": _parse_priority(detail.get("priority")),
        "category": category,
        "suggested_action": _safe_text(detail.get("suggested_action"), 600),
        "owner": _safe_text(detail.get("owner"), 80) or "Daniel",
        "status": status,
        "created_at": created_at,
        "reviewed_at": _safe_text(detail.get("reviewed_at"), 40),
        "dedup_key": dedup_key,
        "test": is_test,
        "expires_at": _ttl(category, is_test),
        "ingested_at": _now_iso(),
    }
    return item


def handler(event, context):
    detail = _event_detail(event)
    try:
        item = _normalize(detail)
    except ValueError as exc:
        print(json.dumps({"level": "WARN", "result": "rejected", "reason": str(exc)}))
        raise

    table.put_item(
        Item=item,
        ConditionExpression="attribute_not_exists(pk) AND attribute_not_exists(sk)",
    )
    print(
        json.dumps(
            {
                "level": "INFO",
                "result": "stored",
                "source_system": item["source_system"],
                "source_type": item["source_type"],
                "category": item["category"],
                "test": item["test"],
            }
        )
    )
    return {"ok": True, "stored": 1, "dedup_key": item["dedup_key"]}
