#!/usr/bin/env python3
"""Raport metryk MAILE bez PII i bez treści maili.

Skrypt czyta tylko pola statusowe z DynamoDB:
- mail-emails: status, kategoria, flagi VIP/KWOTA, znaczniki czasu
- mail-drafts: status, kategoria, tokeny, znaczniki czasu
- mail-feedback: typ decyzji, kategoria, data decyzji

Nie pobiera tematów, treści, nadawców ani odbiorców.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import boto3


REGION = "eu-central-1"
EMAILS_TABLE = "mail-emails"
DRAFTS_TABLE = "mail-drafts"
FEEDBACK_TABLE = "mail-feedback"


def ddb_value(value: Any) -> Any:
    if isinstance(value, Decimal):
        if value % 1 == 0:
            return int(value)
        return float(value)
    return value


def as_int(value: Any, default: int = 0) -> int:
    value = ddb_value(value)
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def timestamp_ms(item: dict[str, Any], fields: list[str]) -> int | None:
    for field in fields:
        value = ddb_value(item.get(field))
        if isinstance(value, int) and value > 0:
            return value
        if isinstance(value, str) and value:
            try:
                return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp() * 1000)
            except ValueError:
                continue
    return None


def scan_table(table, projection: str, names: dict[str, str] | None = None) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    kwargs: dict[str, Any] = {"ProjectionExpression": projection}
    if names:
        kwargs["ExpressionAttributeNames"] = names
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp.get("Items", []))
        last_key = resp.get("LastEvaluatedKey")
        if not last_key:
            return items
        kwargs["ExclusiveStartKey"] = last_key


def fmt_counter(counter: Counter[str]) -> str:
    if not counter:
        return "brak"
    return ", ".join(f"{key}={counter[key]}" for key in sorted(counter))


def build_report(days: int, region: str) -> dict[str, Any]:
    ddb = boto3.resource("dynamodb", region_name=region)
    threshold_ms = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp() * 1000)

    emails = scan_table(
        ddb.Table(EMAILS_TABLE),
        "message_id,#s,category,classification_confidence,processed_at,created_at,received_at,vip_flag,high_amount_flag,auto_archived",
        {"#s": "status"},
    )
    drafts = scan_table(
        ddb.Table(DRAFTS_TABLE),
        "draft_id,#s,category_source,created_at,sent_at,rejected_at,amended_at,discarded_at,tokens_in,tokens_out,model_used",
        {"#s": "status"},
    )
    feedback = scan_table(
        ddb.Table(FEEDBACK_TABLE),
        "feedback_id,delta_type,decision_at,category",
    )

    email_categories: Counter[str] = Counter()
    email_statuses: Counter[str] = Counter()
    email_categories_window: Counter[str] = Counter()
    email_statuses_window: Counter[str] = Counter()
    auto_archived_total = 0
    auto_archived_window = 0
    vip_total = 0
    high_amount_total = 0
    emails_window = 0

    for item in emails:
        category = str(item.get("category") or "(brak)")
        status = str(item.get("status") or "(brak)")
        email_categories[category] += 1
        email_statuses[status] += 1
        is_auto = bool(item.get("auto_archived")) or status == "AUTO_ARCHIVED"
        if is_auto:
            auto_archived_total += 1
        if item.get("vip_flag") is True:
            vip_total += 1
        if item.get("high_amount_flag") is True:
            high_amount_total += 1

        ts = timestamp_ms(item, ["processed_at", "received_at", "created_at"])
        if ts is not None and ts >= threshold_ms:
            emails_window += 1
            email_categories_window[category] += 1
            email_statuses_window[status] += 1
            if is_auto:
                auto_archived_window += 1

    draft_statuses: Counter[str] = Counter()
    draft_categories: Counter[str] = Counter()
    draft_statuses_window: Counter[str] = Counter()
    draft_categories_window: Counter[str] = Counter()
    drafts_window = 0
    tokens_in_total = 0
    tokens_out_total = 0
    tokens_count = 0

    for item in drafts:
        category = str(item.get("category_source") or item.get("category") or "(brak)")
        status = str(item.get("status") or "(brak)")
        draft_categories[category] += 1
        draft_statuses[status] += 1

        tokens_in = as_int(item.get("tokens_in"))
        tokens_out = as_int(item.get("tokens_out"))
        if tokens_in or tokens_out:
            tokens_in_total += tokens_in
            tokens_out_total += tokens_out
            tokens_count += 1

        ts = timestamp_ms(item, ["created_at", "sent_at", "amended_at", "rejected_at", "discarded_at"])
        if ts is not None and ts >= threshold_ms:
            drafts_window += 1
            draft_categories_window[category] += 1
            draft_statuses_window[status] += 1

    feedback_types: Counter[str] = Counter()
    feedback_categories: Counter[str] = Counter()
    feedback_types_window: Counter[str] = Counter()
    feedback_window = 0

    for item in feedback:
        delta_type = str(item.get("delta_type") or "(brak)")
        category = str(item.get("category") or "(brak)")
        feedback_types[delta_type] += 1
        feedback_categories[category] += 1
        ts = timestamp_ms(item, ["decision_at"])
        if ts is not None and ts >= threshold_ms:
            feedback_window += 1
            feedback_types_window[delta_type] += 1

    accepted = feedback_types.get("DRAFT_ACCEPTED", 0)
    rewrite = feedback_types.get("DRAFT_REWRITE", 0)
    rejected = feedback_types.get("DRAFT_REJECTED", 0)
    decision_total = accepted + rewrite + rejected
    accepted_rate = round(accepted / decision_total * 100, 1) if decision_total else 0

    return {
        "generated_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ"),
        "window_days": days,
        "emails": {
            "total": len(emails),
            "window": emails_window,
            "categories": dict(sorted(email_categories.items())),
            "statuses": dict(sorted(email_statuses.items())),
            "window_categories": dict(sorted(email_categories_window.items())),
            "window_statuses": dict(sorted(email_statuses_window.items())),
            "auto_archived_total": auto_archived_total,
            "auto_archived_window": auto_archived_window,
            "vip_total": vip_total,
            "high_amount_total": high_amount_total,
        },
        "drafts": {
            "total": len(drafts),
            "window": drafts_window,
            "statuses": dict(sorted(draft_statuses.items())),
            "categories": dict(sorted(draft_categories.items())),
            "window_statuses": dict(sorted(draft_statuses_window.items())),
            "window_categories": dict(sorted(draft_categories_window.items())),
            "pending": draft_statuses.get("PENDING", 0),
            "tokens_in_total": tokens_in_total,
            "tokens_out_total": tokens_out_total,
            "tokens_avg_in": round(tokens_in_total / tokens_count) if tokens_count else 0,
            "tokens_avg_out": round(tokens_out_total / tokens_count) if tokens_count else 0,
        },
        "feedback": {
            "total": len(feedback),
            "window": feedback_window,
            "types": dict(sorted(feedback_types.items())),
            "categories": dict(sorted(feedback_categories.items())),
            "window_types": dict(sorted(feedback_types_window.items())),
            "accepted_rate_pct": accepted_rate,
        },
    }


def print_text(report: dict[str, Any]) -> None:
    emails = report["emails"]
    drafts = report["drafts"]
    feedback = report["feedback"]
    days = report["window_days"]
    print(f"MAILE metrics report — {report['generated_utc']} — okno {days} dni")
    print()
    print("MAIL-EMAILS")
    print(f"- łącznie: {emails['total']}, ostatnie {days} dni: {emails['window']}")
    print(f"- kategorie: {fmt_counter(Counter(emails['categories']))}")
    print(f"- statusy: {fmt_counter(Counter(emails['statuses']))}")
    print(f"- kategorie {days}d: {fmt_counter(Counter(emails['window_categories']))}")
    print(f"- statusy {days}d: {fmt_counter(Counter(emails['window_statuses']))}")
    print(f"- auto-archive: {emails['auto_archived_total']} łącznie, {emails['auto_archived_window']} w oknie")
    print(f"- VIP flag: {emails['vip_total']}, HIGH_AMOUNT flag: {emails['high_amount_total']}")
    print()
    print("MAIL-DRAFTS")
    print(f"- łącznie: {drafts['total']}, ostatnie {days} dni: {drafts['window']}, pending: {drafts['pending']}")
    print(f"- statusy: {fmt_counter(Counter(drafts['statuses']))}")
    print(f"- statusy {days}d: {fmt_counter(Counter(drafts['window_statuses']))}")
    print(f"- tokeny: {drafts['tokens_in_total']} input / {drafts['tokens_out_total']} output")
    print(f"- średnio: {drafts['tokens_avg_in']} input / {drafts['tokens_avg_out']} output")
    print()
    print("MAIL-FEEDBACK")
    print(f"- łącznie: {feedback['total']}, ostatnie {days} dni: {feedback['window']}")
    print(f"- typy: {fmt_counter(Counter(feedback['types']))}")
    print(f"- typy {days}d: {fmt_counter(Counter(feedback['window_types']))}")
    print(f"- accepted rate: {feedback['accepted_rate_pct']}%")


def main() -> int:
    parser = argparse.ArgumentParser(description="Raport metryk MAILE bez PII i bez treści.")
    parser.add_argument("--days", type=int, default=7, help="Okno raportu w dniach, default 7")
    parser.add_argument("--region", default=REGION, help=f"Region AWS, default {REGION}")
    parser.add_argument("--json", action="store_true", help="Zwróć JSON zamiast tekstu")
    args = parser.parse_args()

    if args.days < 1:
        print("--days musi być >= 1", file=sys.stderr)
        return 2

    report = build_report(args.days, args.region)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_text(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
