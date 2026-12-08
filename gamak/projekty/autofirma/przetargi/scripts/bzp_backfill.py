#!/usr/bin/env python3
"""Historyczny backfill BZP dla radaru przetargow GAMAK.

Zasady:
- lokalnie, read-only wobec API BZP,
- bez sekretow, bez chmury, bez schedulera,
- dane zapisuje do data/ jako JSONL,
- raport historyczny zapisuje do reports/.
"""

from __future__ import annotations

import argparse
import csv
import html
import json
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import bzp_radar


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
REPORTS_DIR = ROOT / "reports"
DEFAULT_DATASET = DATA_DIR / "notices_2026.jsonl"
DEFAULT_LABELS = DATA_DIR / "labels.csv"


def daterange(start: date, end: date):
    day = start
    while day <= end:
        yield day
        day += timedelta(days=1)


def notice_key(item: dict[str, Any]) -> str:
    return str(item.get("objectId") or item.get("noticeNumber") or item.get("bzpNumber") or item.get("tenderId"))


def surface_status(item: dict[str, Any]) -> str:
    if item.get("surface_status"):
        return str(item["surface_status"])
    flags = (item.get("surface") or {}).get("flags") or []
    if any(flag.get("status") == "excluded" for flag in flags):
        return "excluded"
    if any(flag.get("status") == "preferred" for flag in flags):
        return "preferred"
    if any(flag.get("status") == "caution" for flag in flags):
        return "caution"
    return "unknown"


def enrich_row(item: dict[str, Any]) -> dict[str, Any]:
    tender_id = item.get("tenderId")
    object_id = item.get("objectId")
    if tender_id and not item.get("procedureUrl"):
        item["procedureUrl"] = f"https://ezamowienia.gov.pl/mp-client/search/list/{tender_id}"
    if object_id and not item.get("noticeDetailsUrl"):
        item["noticeDetailsUrl"] = f"https://ezamowienia.gov.pl/mo-client-board/bzp/notice-details/id/{object_id}"
    item["surface_status"] = surface_status(item)
    item["pfuReview"] = item.get("pfuReview") or bzp_radar.pfu_review_status(item)
    item["decision"] = item.get("decision") or bzp_radar.decision_status(item)
    item["urgency"] = item.get("urgency") or bzp_radar.urgency_status(item)
    return item


def load_existing(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        rows[notice_key(item)] = enrich_row(item)
    return rows


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(json.dumps(row, ensure_ascii=False, sort_keys=True) for row in rows)
    path.write_text(text + ("\n" if text else ""), encoding="utf-8")


def init_labels(path: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "objectId",
                "noticeNumber",
                "publicationDate",
                "score",
                "segment",
                "surface_status",
                "label",
                "notes",
            ]
        )


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    by_segment = Counter()
    by_surface = Counter()
    by_month = Counter()
    by_action = Counter()
    by_decision = Counter()
    by_org = Counter()
    for item in rows:
        enrich_row(item)
        pub = item.get("publicationDate") or ""
        if len(pub) >= 7:
            by_month[pub[:7]] += 1
        by_surface[surface_status(item)] += 1
        by_action[item.get("suggested_action") or "brak"] += 1
        by_decision[(item.get("decision") or {}).get("status") or "UNKNOWN"] += 1
        if item.get("organizationName"):
            by_org[item["organizationName"]] += 1
        for segment in item.get("matched_segments", []):
            by_segment[segment.get("label") or "brak"] += 1
    return {
        "by_segment": by_segment,
        "by_surface": by_surface,
        "by_month": by_month,
        "by_action": by_action,
        "by_decision": by_decision,
        "by_org": by_org,
    }


def csv_table(counter: Counter, limit: int = 20) -> list[tuple[str, int]]:
    return [(str(k), int(v)) for k, v in counter.most_common(limit)]


def write_summary_json(rows: list[dict[str, Any]], start: date, end: date, min_score: int) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stats = aggregate(rows)
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "range": {"from": start.isoformat(), "to": end.isoformat()},
        "min_score": min_score,
        "total": len(rows),
        "urgent_80_plus": len([x for x in rows if x.get("score", 0) >= 80]),
        "surface": dict(stats["by_surface"]),
        "decision": dict(stats["by_decision"]),
        "segments": dict(stats["by_segment"]),
        "months": dict(sorted(stats["by_month"].items())),
        "top_organizations": csv_table(stats["by_org"], 30),
    }
    path = REPORTS_DIR / f"historia_{start.isoformat()}_{end.isoformat()}.json"
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def write_summary_md(rows: list[dict[str, Any]], start: date, end: date, min_score: int) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stats = aggregate(rows)
    lines = [
        f"# Historia przetargow GAMAK: {start.isoformat()} - {end.isoformat()}",
        "",
        f"- Minimalny score: {min_score}",
        f"- Liczba trafien: {len(rows)}",
        f"- Pilne 80+: {len([x for x in rows if x.get('score', 0) >= 80])}",
        "",
        "## Segmenty",
        "",
    ]
    lines.extend(f"- {label}: {count}" for label, count in csv_table(stats["by_segment"]))
    lines.extend(["", "## Nawierzchnie", ""])
    lines.extend(f"- {label}: {count}" for label, count in csv_table(stats["by_surface"]))
    lines.extend(["", "## Decyzje", ""])
    lines.extend(f"- {label}: {count}" for label, count in csv_table(stats["by_decision"]))
    lines.extend(["", "## Top trafienia", ""])
    for item in sorted(rows, key=lambda x: (-x.get("score", 0), x.get("publicationDate") or ""))[:50]:
        lines.extend(
            [
                f"### {item.get('score')}/100 - {item.get('orderObject') or 'Bez nazwy'}",
                f"- Zamawiajacy: {item.get('organizationName') or 'brak'}",
                f"- Publikacja: {item.get('publicationDate') or 'brak'}",
                f"- Termin ofert: {item.get('submittingOffersDate') or 'brak'}",
                f"- Nawierzchnia: {(item.get('surface') or {}).get('summary') or 'brak'}",
                f"- Decyzja: {(item.get('decision') or {}).get('label') or 'brak'}",
                f"- PDF: {item.get('pdfUrl') or 'brak'}",
                "",
            ]
        )
    path = REPORTS_DIR / f"historia_{start.isoformat()}_{end.isoformat()}.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def metric(label: str, value: int | str) -> str:
    return f"<div class=\"metric\"><b>{html.escape(str(label))}</b><span>{html.escape(str(value))}</span></div>"


def list_items(items: list[tuple[str, int]]) -> str:
    return "\n".join(f"<li><span>{html.escape(label)}</span><b>{count}</b></li>" for label, count in items)


def row_html(item: dict[str, Any]) -> str:
    enrich_row(item)
    pdf = item.get("pdfUrl")
    link = (
        f"<a class=\"btn\" href=\"{html.escape(pdf)}\" target=\"_blank\" rel=\"noopener\">PDF</a>"
        if pdf
        else "<span class=\"muted\">brak</span>"
    )
    segment = bzp_radar.first_segment_labels(item)
    decision = item.get("decision") or {}
    urgency = item.get("urgency") or {}
    return f"""
      <tr class="{surface_status(item)}">
        <td><strong>{html.escape(str(item.get("score") or 0))}</strong></td>
        <td>{html.escape(item.get("publicationDate") or "brak")[:10]}</td>
        <td>{html.escape(item.get("submittingOffersDate") or "brak")[:10]}<br><span class="muted">{html.escape(urgency.get("label") or "")}</span></td>
        <td><strong>{html.escape(item.get("orderObject") or "Bez nazwy")}</strong><br><span class="decision">{html.escape(decision.get("label") or "brak decyzji")}</span><br><span class="muted">{html.escape(item.get("organizationName") or "brak")}</span></td>
        <td>{html.escape(segment)}</td>
        <td>{bzp_radar.surface_badges(item)}</td>
        <td>{html.escape(item.get("suggested_action") or "brak")}</td>
        <td>{link}</td>
      </tr>
    """


def write_summary_html(rows: list[dict[str, Any]], start: date, end: date, min_score: int) -> Path:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stats = aggregate(rows)
    urgent = len([x for x in rows if x.get("score", 0) >= 80])
    preferred = stats["by_surface"].get("preferred", 0)
    excluded = stats["by_surface"].get("excluded", 0)
    caution = stats["by_surface"].get("caution", 0)
    go = stats["by_decision"].get("GO", 0)
    check = stats["by_decision"].get("CHECK", 0)
    nogo = stats["by_decision"].get("NO-GO", 0)
    top_rows = "\n".join(row_html(item) for item in sorted(rows, key=lambda x: (-x.get("score", 0), x.get("publicationDate") or ""))[:200])
    doc = f"""<!doctype html>
<html lang="pl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Historia przetarg&#243;w GAMAK</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
  <style>
    :root {{ --bg: #05070a; --panel: rgba(20, 20, 20, 0.84); --text: #f7fbff; --muted: #8f9baa; --line: rgba(255,255,255,.09); --primary: #08ACF2; --hot: #ff4d4d; --warm: #f5b84b; --ok: #35d07f; }}
    * {{ box-sizing: border-box; }}
    body {{ margin: 0; font-family: Montserrat, Arial, sans-serif; background: linear-gradient(180deg, rgba(5,7,10,.82), #05070a 370px), url("{bzp_radar.GAMAK_HERO_URL}") center top / cover no-repeat fixed, var(--bg); color: var(--text); }}
    header {{ padding: 22px 32px 18px; background: rgba(10,10,10,.78); border-bottom: 1px solid var(--line); backdrop-filter: blur(22px); position: sticky; top: 0; z-index: 10; }}
    .topbar {{ display: flex; align-items: center; justify-content: space-between; gap: 18px; max-width: 1680px; margin: 0 auto; }}
    .brand {{ display: flex; align-items: center; gap: 16px; min-width: 0; }}
    .brand img {{ width: 118px; height: auto; filter: drop-shadow(0 12px 28px rgba(8,172,242,.24)); }}
    .eyebrow {{ margin: 0 0 5px; color: var(--primary); font-size: 11px; font-weight: 800; letter-spacing: .16em; text-transform: uppercase; }}
    h1 {{ margin: 0; font-size: clamp(24px, 3vw, 42px); line-height: 1; font-weight: 900; }}
    .sub {{ color: var(--muted); font-size: 13px; font-weight: 600; text-align: right; }}
    .pulse {{ display: inline-flex; align-items: center; gap: 8px; margin-bottom: 8px; padding: 8px 12px; border: 1px solid rgba(8,172,242,.32); border-radius: 999px; background: rgba(8,172,242,.08); color: #dff7ff; white-space: nowrap; }}
    .pulse::before {{ content: ""; width: 8px; height: 8px; border-radius: 999px; background: var(--ok); box-shadow: 0 0 18px var(--ok); }}
    main {{ max-width: 1680px; margin: 0 auto; padding: 26px 32px 44px; }}
    .metrics {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 14px; margin-bottom: 18px; }}
    .metric {{ background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 16px; min-height: 94px; box-shadow: 0 20px 60px rgba(0,0,0,.28); backdrop-filter: blur(18px); }}
    .metric b {{ display: block; color: var(--muted); font-size: 11px; margin-bottom: 10px; text-transform: uppercase; letter-spacing: .12em; }}
    .metric span {{ display: block; font-size: 30px; font-weight: 900; color: #fff; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; margin-bottom: 18px; }}
    section {{ background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 16px; box-shadow: 0 20px 60px rgba(0,0,0,.24); backdrop-filter: blur(18px); }}
    h2 {{ margin: 0 0 12px; font-size: 18px; font-weight: 900; }}
    ul {{ list-style: none; margin: 0; padding: 0; }}
    li {{ display: flex; justify-content: space-between; gap: 16px; padding: 8px 0; border-bottom: 1px solid var(--line); color: #dbe7f2; }}
    .table-wrap {{ overflow-x: auto; background: var(--panel); border: 1px solid var(--line); border-radius: 18px; box-shadow: 0 24px 80px rgba(0,0,0,.42); backdrop-filter: blur(18px); }}
    table {{ width: 100%; min-width: 1320px; border-collapse: collapse; }}
    th, td {{ padding: 14px; border-bottom: 1px solid var(--line); vertical-align: top; text-align: left; font-size: 12px; }}
    th {{ background: rgba(255,255,255,.045); color: #c6d0dc; text-transform: uppercase; letter-spacing: .08em; font-size: 10px; }}
    tr.excluded td:first-child {{ border-left: 6px solid var(--hot); }}
    tr.preferred td:first-child {{ border-left: 6px solid var(--ok); }}
    tr.caution td:first-child {{ border-left: 6px solid var(--warm); }}
    tr.unknown td:first-child {{ border-left: 6px solid #667085; }}
    strong {{ color: #fff; font-weight: 800; }}
    .muted {{ color: var(--muted); font-size: 12px; }}
    .btn {{ display: inline-block; padding: 9px 12px; border-radius: 10px; background: var(--primary); color: #041018; text-decoration: none; font-weight: 900; box-shadow: 0 0 24px rgba(8,172,242,.24); }}
    .badge {{ display: block; width: fit-content; max-width: 260px; margin-bottom: 6px; padding: 7px 9px; border-radius: 10px; font-weight: 800; font-size: 12px; border: 1px solid var(--line); background: rgba(255,255,255,.055); color: #dbe7f2; }}
    .badge small {{ display: block; margin-top: 3px; font-weight: 400; color: #aeb8c5; }}
    .badge.excluded {{ background: rgba(255,77,77,.12); color: var(--hot); border-color: rgba(255,77,77,.38); }}
    .badge.preferred {{ background: rgba(53,208,127,.12); color: var(--ok); border-color: rgba(53,208,127,.34); }}
    .badge.caution {{ background: rgba(245,184,75,.13); color: var(--warm); border-color: rgba(245,184,75,.36); }}
    .badge.neutral {{ background: rgba(255,255,255,.045); color: var(--muted); }}
    .decision {{ display: inline-block; margin: 6px 0; padding: 5px 8px; border-radius: 999px; border: 1px solid rgba(8,172,242,.28); background: rgba(8,172,242,.08); color: #dff7ff; font-size: 11px; font-weight: 900; }}
    @media (max-width: 760px) {{ header, main {{ padding-left: 16px; padding-right: 16px; }} .topbar {{ align-items: flex-start; flex-direction: column; }} .sub {{ text-align: left; }} h1 {{ font-size: 22px; }} }}
  </style>
</head>
<body>
  <header>
    <div class="topbar">
      <div class="brand">
        <img src="{bzp_radar.GAMAK_LOGO_URL}" alt="GAMAK">
        <div>
          <p class="eyebrow">historyczne dane BZP</p>
          <h1>Historia przetarg&#243;w</h1>
        </div>
      </div>
      <div class="sub">
        <div class="pulse">Baza treningowa</div><br>
        Zakres: {start.isoformat()} - {end.isoformat()} | pr&#243;g: {min_score}/100 | {datetime.now().strftime("%Y-%m-%d %H:%M")}
      </div>
    </div>
  </header>
  <main>
    <div class="metrics">
      {metric("Trafienia", len(rows))}
      {metric("GO", go)}
      {metric("CHECK", check)}
      {metric("NO-GO", nogo)}
      {metric("Pilne 80+", urgent)}
      {metric("Polipropylen/modulowe", preferred)}
      {metric("Odrzucone materialowo", excluded)}
      {metric("Do sprawdzenia", caution)}
    </div>
    <div class="grid">
      <section><h2>Segmenty</h2><ul>{list_items(csv_table(stats["by_segment"], 12))}</ul></section>
      <section><h2>Miesiace</h2><ul>{list_items(list(sorted(stats["by_month"].items())))}</ul></section>
      <section><h2>Zamawiajacy</h2><ul>{list_items(csv_table(stats["by_org"], 12))}</ul></section>
    </div>
    <div class="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Score</th>
            <th>Publikacja</th>
            <th>Termin</th>
            <th>Przetarg</th>
            <th>Segment</th>
            <th>Nawierzchnia</th>
            <th>Akcja</th>
            <th>Link</th>
          </tr>
        </thead>
        <tbody>{top_rows}</tbody>
      </table>
    </div>
  </main>
</body>
</html>
"""
    path = REPORTS_DIR / "historia_2026.html"
    path.write_text(doc, encoding="utf-8")
    return path


def fetch_history(config: dict[str, Any], start: date, end: date, min_score: int, timeout: int, sleep: float) -> list[dict[str, Any]]:
    today = datetime.now(timezone.utc).date()
    by_key = load_existing(DEFAULT_DATASET)
    for day in daterange(start, end):
        notices = bzp_radar.fetch_notices(config, day, day, timeout)
        for notice in notices:
            match = bzp_radar.score_notice(notice, config, today)
            if match["score"] < min_score:
                continue
            item = bzp_radar.safe_notice(notice, match)
            item["history_range_day"] = day.isoformat()
            by_key[notice_key(item)] = item
        print(f"{day.isoformat()}: pobrano {len(notices)}, baza trafien {len(by_key)}")
        if sleep:
            time.sleep(sleep)
    rows = sorted(by_key.values(), key=lambda x: (x.get("publicationDate") or "", x.get("noticeNumber") or ""))
    write_jsonl(DEFAULT_DATASET, rows)
    init_labels(DEFAULT_LABELS)
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Historyczny backfill BZP dla GAMAK")
    parser.add_argument("--config", type=Path, default=bzp_radar.DEFAULT_CONFIG)
    parser.add_argument("--from", dest="date_from", default="2026-01-01")
    parser.add_argument("--to", dest="date_to", default=datetime.now(timezone.utc).date().isoformat())
    parser.add_argument("--min-score", type=int, default=55)
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--sleep", type=float, default=0.15)
    parser.add_argument("--report-only", action="store_true", help="Nie pobieraj API, tylko odswiez raporty z data/")
    args = parser.parse_args(argv)

    start = bzp_radar.parse_date(args.date_from)
    end = bzp_radar.parse_date(args.date_to)
    config = bzp_radar.load_config(args.config)

    if args.report_only:
        rows = sorted(load_existing(DEFAULT_DATASET).values(), key=lambda x: (x.get("publicationDate") or "", x.get("noticeNumber") or ""))
    else:
        rows = fetch_history(config, start, end, args.min_score, args.timeout, args.sleep)

    json_path = write_summary_json(rows, start, end, args.min_score)
    md_path = write_summary_md(rows, start, end, args.min_score)
    html_path = write_summary_html(rows, start, end, args.min_score)
    print(f"Baza JSONL: {DEFAULT_DATASET}")
    print(f"Etykiety CSV: {DEFAULT_LABELS}")
    print(f"Raport JSON: {json_path}")
    print(f"Raport MD: {md_path}")
    print(f"Raport HTML: {html_path}")
    print(f"Trafienia historyczne: {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
