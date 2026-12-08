#!/usr/bin/env python3
"""Lokalny magazyn danych Radar 2.0.

Etap 1: SQLite obok obecnych plikow JSONL. Bez chmury, bez sekretow,
bez schedulera i bez kasowania danych Radaru 1.x.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DEFAULT_DB = DATA_DIR / "radar2.sqlite"
DEFAULT_NOTICES = DATA_DIR / "notices_2026.jsonl"
DEFAULT_PROFILE = ROOT / "config" / "radar_profile.json"


SCHEMA_VERSION = 1


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def json_dump(value: Any) -> str:
    return json.dumps(value if value is not None else {}, ensure_ascii=False, sort_keys=True)


def load_notices(path: Path, limit: int | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not path.exists():
        return rows
    if path.suffix.lower() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            payload = payload.get("items") or payload.get("notices") or payload.get("rows") or []
        if not isinstance(payload, list):
            raise RuntimeError(f"Nieoczekiwany format JSON: {path}")
        rows = [item for item in payload if isinstance(item, dict)]
        return rows[:limit] if limit else rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rows.append(json.loads(line))
        if limit and len(rows) >= limit:
            break
    return rows


def stable_id(item: dict[str, Any]) -> str:
    for field in ("objectId", "noticeNumber", "bzpNumber", "tenderId", "id"):
        value = item.get(field)
        if value:
            return str(value)
    raw = "|".join(
        str(item.get(field) or "")
        for field in ("orderObject", "organizationName", "publicationDate", "submittingOffersDate")
    )
    return "hash-" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:24]


def first_segment(item: dict[str, Any]) -> str:
    segments = item.get("matched_segments") or []
    if not segments:
        return ""
    return str(segments[0].get("id") or segments[0].get("label") or "")


def surface_status(item: dict[str, Any]) -> str:
    if (item.get("surface") or {}).get("requires_scope_review"):
        return "caution"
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


def decision_status(item: dict[str, Any]) -> str:
    decision = item.get("decision") or {}
    return str(decision.get("status") or item.get("crm_status") or "new")


def normalize_notice(item: dict[str, Any]) -> dict[str, Any]:
    object_id = item.get("objectId")
    tender_id = item.get("tenderId")
    return {
        "id": stable_id(item),
        "source": "ezamowienia_bzp",
        "source_id": str(object_id or item.get("noticeNumber") or item.get("bzpNumber") or tender_id or ""),
        "notice_number": item.get("noticeNumber"),
        "bzp_number": item.get("bzpNumber"),
        "tender_id": tender_id,
        "object_id": object_id,
        "title": item.get("orderObject"),
        "organization_name": item.get("organizationName"),
        "organization_city": item.get("organizationCity"),
        "organization_province": item.get("organizationProvince"),
        "publication_date": item.get("publicationDate"),
        "submitting_offers_date": item.get("submittingOffersDate"),
        "score": int(float(item.get("score") or 0)),
        "decision": decision_status(item),
        "urgency": (item.get("urgency") or {}).get("level") or "",
        "surface_status": surface_status(item),
        "primary_segment": first_segment(item),
        "crm_status": item.get("crm_status") or "new",
        "owner": item.get("owner") or "",
        "notes": item.get("notes") or "",
        "reported_at": item.get("reportedAt") or item.get("reported_at") or "",
        "last_seen_at": now_iso(),
        "source_profile_version": item.get("profile_version") or "radar_profile.json",
        "scored_at": item.get("scored_at") or item.get("publicationDate") or "",
        "documents_checked_at": item.get("documents_checked_at") or "",
        "procedure_url": item.get("procedureUrl"),
        "notice_url": item.get("noticeDetailsUrl"),
        "pdf_url": item.get("pdfUrl"),
        "summary_json": json_dump(item.get("summary") or {}),
        "decision_json": json_dump(item.get("decision") or {}),
        "surface_json": json_dump(item.get("surface") or {}),
        "segments_json": json_dump(item.get("matched_segments") or []),
        "reasons_json": json_dump(item.get("reasons") or []),
        "raw_json": json_dump(item),
    }


def connect(db_path: Path = DEFAULT_DB) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            applied_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS profiles (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            description TEXT,
            config_json TEXT NOT NULL DEFAULT '{}',
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS tenders (
            id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            source_id TEXT,
            notice_number TEXT,
            bzp_number TEXT,
            tender_id TEXT,
            object_id TEXT,
            title TEXT,
            organization_name TEXT,
            organization_city TEXT,
            organization_province TEXT,
            publication_date TEXT,
            submitting_offers_date TEXT,
            score INTEGER NOT NULL DEFAULT 0,
            decision TEXT,
            urgency TEXT,
            surface_status TEXT,
            primary_segment TEXT,
            crm_status TEXT NOT NULL DEFAULT 'new',
            owner TEXT,
            notes TEXT,
            reported_at TEXT,
            last_seen_at TEXT,
            source_profile_version TEXT,
            scored_at TEXT,
            documents_checked_at TEXT,
            procedure_url TEXT,
            notice_url TEXT,
            pdf_url TEXT,
            summary_json TEXT NOT NULL DEFAULT '{}',
            decision_json TEXT NOT NULL DEFAULT '{}',
            surface_json TEXT NOT NULL DEFAULT '{}',
            segments_json TEXT NOT NULL DEFAULT '[]',
            reasons_json TEXT NOT NULL DEFAULT '[]',
            raw_json TEXT NOT NULL,
            imported_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            tender_id TEXT NOT NULL,
            url TEXT,
            name TEXT,
            file_name TEXT,
            kind TEXT,
            sha256 TEXT,
            version INTEGER NOT NULL DEFAULT 1,
            downloaded_at TEXT,
            text_path TEXT,
            meta_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (tender_id) REFERENCES tenders(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS analyses (
            id TEXT PRIMARY KEY,
            tender_id TEXT NOT NULL,
            analysis_type TEXT NOT NULL,
            summary TEXT,
            result_json TEXT NOT NULL,
            citations_json TEXT NOT NULL DEFAULT '[]',
            model TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (tender_id) REFERENCES tenders(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS criteria_results (
            id TEXT PRIMARY KEY,
            tender_id TEXT NOT NULL,
            profile_id TEXT,
            criterion TEXT NOT NULL,
            status TEXT NOT NULL,
            score_delta INTEGER NOT NULL DEFAULT 0,
            reason TEXT,
            evidence_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            FOREIGN KEY (tender_id) REFERENCES tenders(id) ON DELETE CASCADE,
            FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            tender_id TEXT,
            title TEXT NOT NULL,
            owner TEXT,
            status TEXT NOT NULL DEFAULT 'open',
            due_date TEXT,
            priority TEXT,
            notes TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY (tender_id) REFERENCES tenders(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            kind TEXT NOT NULL,
            title TEXT,
            generated_at TEXT NOT NULL,
            item_count INTEGER NOT NULL DEFAULT 0,
            payload_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS source_events (
            id TEXT PRIMARY KEY,
            source TEXT NOT NULL,
            event_type TEXT NOT NULL,
            source_id TEXT,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_tenders_publication_date ON tenders(publication_date);
        CREATE INDEX IF NOT EXISTS idx_tenders_offers_date ON tenders(submitting_offers_date);
        CREATE INDEX IF NOT EXISTS idx_tenders_score ON tenders(score);
        CREATE INDEX IF NOT EXISTS idx_tenders_decision ON tenders(decision);
        CREATE INDEX IF NOT EXISTS idx_tenders_surface ON tenders(surface_status);
        CREATE INDEX IF NOT EXISTS idx_tenders_source_source_id ON tenders(source, source_id);
        CREATE INDEX IF NOT EXISTS idx_tenders_tender_id ON tenders(tender_id);
        CREATE INDEX IF NOT EXISTS idx_documents_tender_id ON documents(tender_id);
        CREATE INDEX IF NOT EXISTS idx_analyses_tender_id ON analyses(tender_id);
        CREATE INDEX IF NOT EXISTS idx_tasks_tender_id ON tasks(tender_id);
        """
    )
    conn.execute(
        "INSERT OR IGNORE INTO schema_migrations(version, applied_at) VALUES (?, ?)",
        (SCHEMA_VERSION, now_iso()),
    )
    conn.commit()


def upsert_profile(conn: sqlite3.Connection, profile_path: Path = DEFAULT_PROFILE) -> None:
    if not profile_path.exists():
        return
    config = json.loads(profile_path.read_text(encoding="utf-8"))
    ts = now_iso()
    conn.execute(
        """
        INSERT INTO profiles(id, name, description, config_json, active, created_at, updated_at)
        VALUES (?, ?, ?, ?, 1, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            name=excluded.name,
            description=excluded.description,
            config_json=excluded.config_json,
            active=1,
            updated_at=excluded.updated_at
        """,
        (
            "gamak_default",
            config.get("profile_name") or "GAMAK radar",
            "Profil bazowy Radaru 1.x przeniesiony do Radar 2.0.",
            json_dump(config),
            ts,
            ts,
        ),
    )
    conn.commit()


def import_notices(conn: sqlite3.Connection, path: Path, limit: int | None = None) -> dict[str, int]:
    init_db(conn)
    rows = load_notices(path, limit=limit)
    ts = now_iso()
    inserted = 0
    updated = 0
    for item in rows:
        row = normalize_notice(item)
        existing = conn.execute(
            "SELECT id, decision, decision_json FROM tenders WHERE id = ?", (row["id"],)
        ).fetchone()
        if existing:
            updated += 1
            try:
                manual = json.loads(existing["decision_json"] or "{}")
            except (TypeError, json.JSONDecodeError):
                manual = {}
            if isinstance(manual, dict) and manual.get("updated_by") == "local_user":
                row["decision"] = existing["decision"]
                row["decision_json"] = existing["decision_json"]
        else:
            inserted += 1
        conn.execute(
            """
            INSERT INTO tenders (
                id, source, source_id, notice_number, bzp_number, tender_id, object_id,
                title, organization_name, organization_city, organization_province,
                publication_date, submitting_offers_date, score, decision, urgency,
            surface_status, primary_segment, crm_status, procedure_url, notice_url,
                owner, notes, reported_at, last_seen_at, source_profile_version,
                scored_at, documents_checked_at, pdf_url, summary_json, decision_json, surface_json, segments_json,
                reasons_json, raw_json, imported_at, updated_at
            )
            VALUES (
                :id, :source, :source_id, :notice_number, :bzp_number, :tender_id, :object_id,
                :title, :organization_name, :organization_city, :organization_province,
                :publication_date, :submitting_offers_date, :score, :decision, :urgency,
                :surface_status, :primary_segment, :crm_status, :procedure_url, :notice_url,
                :owner, :notes, :reported_at, :last_seen_at, :source_profile_version,
                :scored_at, :documents_checked_at, :pdf_url, :summary_json, :decision_json, :surface_json, :segments_json,
                :reasons_json, :raw_json, :imported_at, :updated_at
            )
            ON CONFLICT(id) DO UPDATE SET
                source=excluded.source,
                source_id=excluded.source_id,
                notice_number=excluded.notice_number,
                bzp_number=excluded.bzp_number,
                tender_id=excluded.tender_id,
                object_id=excluded.object_id,
                title=excluded.title,
                organization_name=excluded.organization_name,
                organization_city=excluded.organization_city,
                organization_province=excluded.organization_province,
                publication_date=excluded.publication_date,
                submitting_offers_date=excluded.submitting_offers_date,
                score=excluded.score,
                decision=excluded.decision,
                urgency=excluded.urgency,
                surface_status=excluded.surface_status,
                primary_segment=excluded.primary_segment,
                owner=COALESCE(NULLIF(tenders.owner, ''), excluded.owner),
                notes=COALESCE(NULLIF(tenders.notes, ''), excluded.notes),
                reported_at=COALESCE(NULLIF(tenders.reported_at, ''), excluded.reported_at),
                last_seen_at=excluded.last_seen_at,
                source_profile_version=excluded.source_profile_version,
                scored_at=excluded.scored_at,
                documents_checked_at=COALESCE(NULLIF(tenders.documents_checked_at, ''), excluded.documents_checked_at),
                procedure_url=excluded.procedure_url,
                notice_url=excluded.notice_url,
                pdf_url=excluded.pdf_url,
                summary_json=excluded.summary_json,
                decision_json=excluded.decision_json,
                surface_json=excluded.surface_json,
                segments_json=excluded.segments_json,
                reasons_json=excluded.reasons_json,
                raw_json=excluded.raw_json,
                updated_at=excluded.updated_at
            """,
            row | {"imported_at": ts, "updated_at": ts},
        )
    conn.commit()
    return {"read": len(rows), "inserted": inserted, "updated": updated}


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    total = conn.execute("SELECT COUNT(*) AS c FROM tenders").fetchone()["c"]
    high = conn.execute("SELECT COUNT(*) AS c FROM tenders WHERE score >= 80").fetchone()["c"]
    active = conn.execute(
        """
        SELECT COUNT(*) AS c
        FROM tenders
        WHERE submitting_offers_date IS NOT NULL
          AND date(substr(submitting_offers_date, 1, 10)) >= date('now')
        """
    ).fetchone()["c"]
    by_decision = {
        row["decision"] or "brak": row["c"]
        for row in conn.execute(
            "SELECT decision, COUNT(*) AS c FROM tenders GROUP BY decision ORDER BY c DESC"
        )
    }
    by_surface = {
        row["surface_status"] or "unknown": row["c"]
        for row in conn.execute(
            "SELECT surface_status, COUNT(*) AS c FROM tenders GROUP BY surface_status ORDER BY c DESC"
        )
    }
    newest = [
        dict(row)
        for row in conn.execute(
            """
            SELECT id, score, publication_date, submitting_offers_date, title, organization_name, procedure_url
            FROM tenders
            ORDER BY publication_date DESC
            LIMIT 10
            """
        )
    ]
    last_import = conn.execute("SELECT MAX(last_seen_at) FROM tenders").fetchone()[0]
    age_days = None
    if last_import:
        try:
            imported = datetime.fromisoformat(last_import.replace("Z", "+00:00"))
            age_days = max(0, (datetime.now(timezone.utc) - imported).days)
        except (TypeError, ValueError):
            pass
    freshness = {
        "last_import_at": last_import,
        "age_days": age_days,
        "stale": age_days is None or age_days > 2,
        "message": (
            "Brak daty importu. Pobierz najnowsze ogłoszenia."
            if age_days is None else
            f"Ostatni import trafień: {last_import[:10]} ({age_days} dni temu). "
            "Radar pobiera dane dopiero po kliknięciu."
        ),
    }
    return {
        "ok": True,
        "db": str(DEFAULT_DB),
        "schema_version": SCHEMA_VERSION,
        "total": int(total),
        "active": int(active),
        "score_80_plus": int(high),
        "by_decision": by_decision,
        "by_surface": by_surface,
        "newest": newest,
        "freshness": freshness,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Lokalny magazyn SQLite Radar 2.0")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="Sciezka do pliku SQLite")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    import_parser = sub.add_parser("import-notices")
    import_parser.add_argument("--path", default=str(DEFAULT_NOTICES))
    import_parser.add_argument("--limit", type=int, default=None)
    sub.add_parser("stats")

    args = parser.parse_args()
    db_path = Path(args.db)
    if args.command == "stats":
        with sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True) as conn:
            conn.row_factory = sqlite3.Row
            payload = stats(conn) | {"db": str(db_path)}
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    with connect(db_path) as conn:
        init_db(conn)
        upsert_profile(conn)
        if args.command == "init":
            payload = {"ok": True, "db": str(db_path), "schema_version": SCHEMA_VERSION}
        elif args.command == "import-notices":
            payload = {"ok": True, "db": str(db_path)} | import_notices(
                conn, Path(args.path), limit=args.limit
            )
        elif args.command == "stats":
            payload = stats(conn) | {"db": str(db_path)}
        else:
            raise RuntimeError(f"Nieznana komenda: {args.command}")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
