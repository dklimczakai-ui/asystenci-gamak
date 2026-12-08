import json
import os
from datetime import datetime, timezone, timedelta

import boto3


TABLE_NAME = os.environ["TABLE_NAME"]
EVENT_BUS_NAME = os.environ["EVENT_BUS_NAME"]
REVIEW_MISSED_AFTER_HOURS = int(os.environ.get("REVIEW_MISSED_AFTER_HOURS", "24"))
URGENT_AFTER_HOURS = int(os.environ.get("URGENT_AFTER_HOURS", "72"))

dynamodb = boto3.resource("dynamodb")
events = boto3.client("events")
table = dynamodb.Table(TABLE_NAME)


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def _parse_iso(value):
    if not value:
        return None
    text = str(value).replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _scan_signals():
    items = []
    kwargs = {
        "ProjectionExpression": "created_at, reviewed_at, #status, category, source_system, source_type, test",
        "ExpressionAttributeNames": {"#status": "status"},
    }
    while True:
        response = table.scan(**kwargs)
        items.extend(response.get("Items", []))
        last_key = response.get("LastEvaluatedKey")
        if not last_key:
            return items
        kwargs["ExclusiveStartKey"] = last_key


def _summary(items, now):
    last_reviewed = None
    newest_signal = None
    oldest_signal = None
    unreviewed_decision = 0
    stale_decision = 0

    urgent_after = now - timedelta(hours=URGENT_AFTER_HOURS)
    for item in items:
        reviewed_at = _parse_iso(item.get("reviewed_at"))
        if reviewed_at and (last_reviewed is None or reviewed_at > last_reviewed):
            last_reviewed = reviewed_at

        created_at = _parse_iso(item.get("created_at"))
        if created_at and (newest_signal is None or created_at > newest_signal):
            newest_signal = created_at
        if created_at and (oldest_signal is None or created_at < oldest_signal):
            oldest_signal = created_at

        category = str(item.get("category", "")).upper()
        status = str(item.get("status", "")).upper()
        if category in {"URGENT", "ACTION"} and status == "NEW":
            unreviewed_decision += 1
            if created_at and created_at <= urgent_after:
                stale_decision += 1

    if last_reviewed:
        hours_since_review = (now - last_reviewed).total_seconds() / 3600
    else:
        baseline = oldest_signal or now
        hours_since_review = (now - baseline).total_seconds() / 3600

    return {
        "last_reviewed": last_reviewed,
        "newest_signal": newest_signal,
        "oldest_signal": oldest_signal,
        "hours_since_review": max(0, hours_since_review),
        "unreviewed_decision": unreviewed_decision,
        "stale_decision": stale_decision,
    }


def _put_review_missed(summary, now):
    today = now.strftime("%Y-%m-%d")
    urgent = summary["stale_decision"] > 0 and summary["hours_since_review"] >= URGENT_AFTER_HOURS
    category = "URGENT" if urgent else "ACTION"
    priority = 92 if urgent else 74

    last_reviewed = summary["last_reviewed"].isoformat().replace("+00:00", "Z") if summary["last_reviewed"] else "brak"
    newest_signal = summary["newest_signal"].isoformat().replace("+00:00", "Z") if summary["newest_signal"] else "brak"

    detail = {
        "source_system": "NOTIFICATION",
        "source_type": "review_missed",
        "title": "Notification Hub nie byl przegladany",
        "summary": (
            f"Brak swiezego przegladu huba. Ostatni reviewed_at: {last_reviewed}. "
            f"Najnowszy sygnal: {newest_signal}. "
            f"Nieprzejrzane URGENT/ACTION: {summary['unreviewed_decision']}, "
            f"starsze niz {URGENT_AFTER_HOURS}h: {summary['stale_decision']}."
        ),
        "raw_payload_ref": "ddb://notification-signals/status/NEW",
        "priority": priority,
        "category": category,
        "suggested_action": "Uruchom komende: sprawdz notyfikacje.",
        "owner": "CTO/Daniel",
        "status": "NEW",
        "created_at": now.isoformat().replace("+00:00", "Z"),
        "reviewed_at": "",
        "dedup_key": f"NOTIFICATION#review_missed#{today}",
        "test": False,
    }

    response = events.put_events(
        Entries=[
            {
                "Source": "autofirma.notification",
                "DetailType": "notification.signal.received",
                "EventBusName": EVENT_BUS_NAME,
                "Detail": json.dumps(detail, ensure_ascii=False),
            }
        ]
    )
    return response, detail


def handler(event, context):
    now = _now()
    items = _scan_signals()
    summary = _summary(items, now)

    if summary["hours_since_review"] < REVIEW_MISSED_AFTER_HOURS:
        result = {
            "ok": True,
            "published": False,
            "reason": "review window still fresh",
            "hours_since_review": round(summary["hours_since_review"], 2),
        }
        print(json.dumps(result, ensure_ascii=False))
        return result

    response, detail = _put_review_missed(summary, now)
    result = {
        "ok": response.get("FailedEntryCount", 0) == 0,
        "published": True,
        "failed_entry_count": response.get("FailedEntryCount", 0),
        "source_type": detail["source_type"],
        "category": detail["category"],
        "dedup_key": detail["dedup_key"],
    }
    print(json.dumps(result, ensure_ascii=False))
    return result
