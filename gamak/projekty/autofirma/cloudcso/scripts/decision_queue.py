#!/usr/bin/env python
"""
Lokalna kolejka decyzji Cloud CSO.

Zasady v0:
- pokazuje tylko bezpieczne metadane,
- nie wysyla maili,
- nie archiwizuje,
- nie zmienia CRM ani MAILE,
- nie zapisuje pelnych maili, sekretow ani danych klienta.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import time
from decimal import Decimal
from typing import Any, Dict, Iterable, List

import boto3
from boto3.dynamodb.conditions import Attr, Key


REGION = "eu-central-1"
TABLE_NAME = "cloudcso-decisions"
ALLOWED_DECISIONS = {"TAK", "POPRAW", "NIE"}
TERMINAL_STATUSES = {
    "AUTO_ROUTED_NOT_SALES",
    "CONTEXT_SYNC_DONE",
    "OWNER_ACCEPTED_DRAFT",
    "OWNER_APPROVED_FOR_NEXT_STEP",
    "OWNER_REQUESTED_REWRITE",
    "OWNER_REJECTED",
    "REVOKED",
    "SUPERSEDED",
}


def now_ms() -> int:
    return int(time.time() * 1000)


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def dynamodb_table():
    return boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)


def json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def scan_decisions(limit: int, include_done: bool) -> List[Dict[str, Any]]:
    table = dynamodb_table()
    items: List[Dict[str, Any]] = []
    scan_kwargs: Dict[str, Any] = {}

    while True:
        response = table.scan(**scan_kwargs)
        for item in response.get("Items", []):
            status = str(item.get("owner_decision_status") or item.get("status") or "")
            requires_owner = str(item.get("requires_owner_decision", "false")).lower() == "true"
            waiting = status not in TERMINAL_STATUSES
            if include_done or requires_owner or waiting:
                items.append(item)

        last_key = response.get("LastEvaluatedKey")
        if not last_key:
            break
        scan_kwargs["ExclusiveStartKey"] = last_key

    return sorted(items, key=lambda x: int(x.get("created_at", 0)), reverse=True)[:limit]


def safe_summary(item: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "decision_id": item.get("decision_id"),
        "created_at": item.get("created_at"),
        "status": item.get("owner_decision_status") or item.get("status"),
        "harness_status": item.get("harness_status"),
        "source": item.get("source"),
        "intent_class": item.get("intent_class"),
        "recommended_next_action": item.get("recommended_next_action"),
        "topic": item.get("topic"),
        "temperature": item.get("temperature"),
        "requires_owner_decision": item.get("requires_owner_decision"),
        "mail_message_hash": item.get("mail_message_hash"),
        "draft_reply_storage": item.get("draft_reply_storage"),
        "draft_reply_length": item.get("draft_reply_length"),
        "owner_question_safe": item.get("owner_question_safe"),
    }


def print_table(items: Iterable[Dict[str, Any]]) -> None:
    rows = [safe_summary(item) for item in items]
    if not rows:
        print("Brak decyzji do pokazania.")
        return

    for row in rows:
        print(f"- {row.get('decision_id')}")
        print(f"  status: {row.get('status')}")
        print(f"  gate: {row.get('harness_status')}")
        print(f"  source: {row.get('source')}")
        print(f"  temat: {row.get('topic')}")
        print(f"  intencja: {row.get('intent_class')}")
        print(f"  akcja: {row.get('recommended_next_action')}")
        print(f"  owner_question: {row.get('owner_question_safe')}")
        print("")


def get_latest_by_decision_id(decision_id: str) -> Dict[str, Any]:
    table = dynamodb_table()
    response = table.query(
        KeyConditionExpression=Key("decision_id").eq(decision_id),
        ScanIndexForward=False,
        Limit=1,
    )
    items = response.get("Items", [])
    if not items:
        raise SystemExit(f"Nie znaleziono decyzji: {decision_id}")
    return items[0]


def show_decision(decision_id: str, as_json: bool) -> None:
    item = get_latest_by_decision_id(decision_id)
    safe = safe_summary(item)
    if as_json:
        print(json.dumps(safe, ensure_ascii=False, indent=2, default=json_default))
        return
    print_table([item])


def decide(decision_id: str, decision: str, comment: str, dry_run: bool) -> None:
    decision = decision.upper().strip()
    if decision not in ALLOWED_DECISIONS:
        raise SystemExit(f"Nieprawidlowa decyzja: {decision}. Dozwolone: TAK, POPRAW, NIE.")

    item = get_latest_by_decision_id(decision_id)
    created_at = item["created_at"]

    if decision == "TAK":
        next_status = "OWNER_APPROVED_FOR_NEXT_STEP"
        safety_note = "TAK oznacza akceptacje draftu jako kolejnego kroku. Skrypt nie wysyla maila."
    elif decision == "POPRAW":
        next_status = "OWNER_REQUESTED_REWRITE"
        safety_note = "POPRAW oznacza prosbe o przepisanie. Skrypt nie generuje i nie wysyla maila."
    else:
        next_status = "OWNER_REJECTED"
        safety_note = "NIE oznacza zostawienie tematu bez wysylki."

    comment = comment.strip()
    comment_hash = sha256_text(comment) if comment else ""
    comment_summary = comment[:240] if comment else ""

    update_expression = (
        "SET owner_decision_status = :status, "
        "owner_decision = :decision, "
        "owner_decision_at = :ts, "
        "owner_decision_source = :source, "
        "owner_comment_summary = :comment_summary, "
        "owner_comment_hash = :comment_hash, "
        "send_performed = :send_performed, "
        "safety_note = :safety_note, "
        "updated_at = :ts"
    )
    values = {
        ":status": next_status,
        ":decision": decision,
        ":ts": now_ms(),
        ":source": "local-terminal-decision-queue-v0",
        ":comment_summary": comment_summary,
        ":comment_hash": comment_hash,
        ":send_performed": False,
        ":safety_note": safety_note,
    }

    if dry_run:
        print("DRY RUN: decyzja nie zostala zapisana.")
        print(json.dumps({"decision_id": decision_id, "status": next_status, "decision": decision}, ensure_ascii=False))
        return

    table = dynamodb_table()
    table.update_item(
        Key={"decision_id": decision_id, "created_at": created_at},
        UpdateExpression=update_expression,
        ExpressionAttributeValues=values,
        ConditionExpression=Attr("decision_id").exists(),
    )
    print(f"Zapisano decyzje {decision} dla {decision_id}.")
    print("Wysylka: NIE wykonano.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud CSO local owner decision queue")
    sub = parser.add_subparsers(dest="command", required=True)

    list_parser = sub.add_parser("list", help="Pokaz bezpieczna liste decyzji")
    list_parser.add_argument("--limit", type=int, default=10)
    list_parser.add_argument("--include-done", action="store_true")

    show_parser = sub.add_parser("show", help="Pokaz bezpieczne szczegoly decyzji")
    show_parser.add_argument("decision_id")
    show_parser.add_argument("--json", action="store_true")

    decide_parser = sub.add_parser("decide", help="Zapisz decyzje wlasciciela bez wysylki")
    decide_parser.add_argument("decision_id")
    decide_parser.add_argument("decision", choices=sorted(ALLOWED_DECISIONS))
    decide_parser.add_argument("--comment", default="")
    decide_parser.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()

    if args.command == "list":
        print_table(scan_decisions(args.limit, args.include_done))
    elif args.command == "show":
        show_decision(args.decision_id, args.json)
    elif args.command == "decide":
        decide(args.decision_id, args.decision, args.comment, args.dry_run)


if __name__ == "__main__":
    main()
