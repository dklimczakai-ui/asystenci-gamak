#!/usr/bin/env python
"""
Lokalny raport uczenia Cloud CSO.

Czyta bezpieczne metadane z cloudcso-decisions i drukuje:
- statusy decyzji,
- powtarzalne klasy intencji,
- tematy wymagajace poprawek albo odrzucenia,
- metaprompt dla @cto.

Nie wysyla maili, nie zmienia DDB, nie zmienia MAILE ani CRM.
"""

from __future__ import annotations

import argparse
import collections
import time
from decimal import Decimal
from typing import Any, Dict, Iterable, List

import boto3


REGION = "eu-central-1"
TABLE_NAME = "cloudcso-decisions"


def dynamodb_table():
    return boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)


def as_int(value: Any, default: int = 0) -> int:
    if isinstance(value, Decimal):
        return int(value)
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def scan_all() -> List[Dict[str, Any]]:
    table = dynamodb_table()
    items: List[Dict[str, Any]] = []
    kwargs: Dict[str, Any] = {}

    while True:
        response = table.scan(**kwargs)
        items.extend(response.get("Items", []))
        last_key = response.get("LastEvaluatedKey")
        if not last_key:
            break
        kwargs["ExclusiveStartKey"] = last_key

    return sorted(items, key=lambda x: as_int(x.get("created_at")), reverse=True)


def filter_days(items: Iterable[Dict[str, Any]], days: int) -> List[Dict[str, Any]]:
    if days <= 0:
        return list(items)
    cutoff_ms = int((time.time() - days * 86400) * 1000)
    return [item for item in items if as_int(item.get("created_at")) >= cutoff_ms]


def counter(items: Iterable[Dict[str, Any]], field: str) -> collections.Counter:
    values = []
    for item in items:
        value = item.get(field)
        if value not in (None, ""):
            values.append(str(value))
    return collections.Counter(values)


def status_counter(items: Iterable[Dict[str, Any]]) -> collections.Counter:
    values = []
    for item in items:
        value = item.get("owner_decision_status") or item.get("status")
        if value not in (None, ""):
            values.append(str(value))
    return collections.Counter(values)


def print_top(title: str, counts: collections.Counter, limit: int = 5) -> None:
    print(title)
    if not counts:
        print("- brak")
        return
    for name, count in counts.most_common(limit):
        print(f"- {name}: {count}")


def build_meta_prompt(items: List[Dict[str, Any]]) -> str:
    rejected = [
        item for item in items
        if str(item.get("owner_decision_status") or item.get("status")) == "OWNER_REJECTED"
    ]
    rewrites = [
        item for item in items
        if str(item.get("owner_decision_status") or item.get("status")) == "OWNER_REQUESTED_REWRITE"
    ]

    themes = counter(rejected + rewrites, "topic").most_common(5)
    intents = counter(rejected + rewrites, "intent_class").most_common(5)

    theme_text = ", ".join(name for name, _ in themes) or "brak powtarzalnych tematow"
    intent_text = ", ".join(name for name, _ in intents) or "brak powtarzalnych intencji"

    return (
        "@cto Przejrzyj Cloud CSO po decyzjach wlasciciela. "
        "Nie edytuj plikow bez pokazania planu. "
        f"Najczestsze tematy do korekty albo odrzucenia: {theme_text}. "
        f"Najczestsze intencje do sprawdzenia: {intent_text}. "
        "Sprawdz, czy trzeba poprawic oferta.md, persona.md, ghost.md, cso.md "
        "albo Agent Harness Quality Gate. Nie kopiuj danych klientow i nie pokazuj sekretow."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud CSO local learning report")
    parser.add_argument("--days", type=int, default=7, help="Zakres dni; 0 = wszystkie rekordy")
    args = parser.parse_args()

    items = filter_days(scan_all(), args.days)

    print("CLOUD CSO LEARNING REPORT")
    print(f"Zakres dni: {args.days}")
    print(f"Liczba rekordow: {len(items)}")
    print("")

    print_top("Statusy", status_counter(items))
    print("")
    print_top("Intencje", counter(items, "intent_class"))
    print("")
    print_top("Rekomendowane akcje", counter(items, "recommended_next_action"))
    print("")
    print_top("Tematy", counter(items, "topic"))
    print("")

    print("METAPROMPT DLA @CTO")
    print(build_meta_prompt(items))


if __name__ == "__main__":
    main()
