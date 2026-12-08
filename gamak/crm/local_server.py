#!/usr/bin/env python3
"""Lokalny serwer CRM/radaru z przyciskiem odswiezania przetargow.

Serwuje katalog `gamak/` jak zwykly `python -m http.server`, ale dodaje endpointy:
POST /api/tenders/refresh?days=7&min_score=55
POST /api/radar/refresh?days=7&min_score=55&limit=50
POST /api/tenders/pfu-probe?tender_id=ocds-...
POST /api/radar2/task
POST /api/radar2/task-status
POST /api/radar2/decision
POST /api/radar2/meta
POST /api/radar2/daily-report
GET  /api/radar2/stats
GET  /api/radar2/tenders?limit=80&sort=publication_desc&segment=lodowiska&deadline_from=2026-06-01&deadline_to=2026-06-30
GET  /api/radar2/tender?id=...

Endpointy uruchamiaja lokalne skrypty BZP. Bez chmury, bez sekretow,
bez schedulera i bez zapisu do zewnetrznych systemow.
"""

from __future__ import annotations

import json
import hashlib
import os
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


CRM_DIR = Path(__file__).resolve().parent
ROOT = CRM_DIR.parent
PRZETARGI = ROOT / "projekty" / "autofirma" / "przetargi"
BACKFILL = PRZETARGI / "scripts" / "bzp_backfill.py"
RADAR = PRZETARGI / "scripts" / "bzp_radar.py"
PFU_PROBE = PRZETARGI / "scripts" / "pfu_probe.py"
RADAR2_STORE = PRZETARGI / "scripts" / "radar2_store.py"
DATASET = PRZETARGI / "data" / "notices_2026.jsonl"
RADAR2_DB = PRZETARGI / "data" / "radar2.sqlite"
RADAR_HTML = PRZETARGI / "reports" / "radar_przetargow.html"


def latest_report_json() -> Path | None:
    reports = PRZETARGI / "reports"
    files = sorted(reports.glob("bzp_radar_*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def safe_json(value, fallback):
    try:
        return json.loads(value or "")
    except (TypeError, json.JSONDecodeError):
        return fallback


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def stable_hash(*parts: object) -> str:
    raw = "|".join(str(part or "") for part in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:24]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self) -> None:
        if self.path.startswith("/crm/") or "/projekty/autofirma/przetargi/" in self.path:
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Expires", "0")
        super().end_headers()

    def json_response(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or "0")
        if length <= 0:
            return {}
        body = self.rfile.read(length).decode("utf-8")
        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/tenders/refresh":
            self.refresh_tenders(parsed)
            return
        if parsed.path == "/api/radar/refresh":
            self.refresh_radar(parsed)
            return
        if parsed.path == "/api/tenders/pfu-probe":
            self.pfu_probe(parsed)
            return
        if parsed.path == "/api/radar2/task":
            self.radar2_create_task()
            return
        if parsed.path == "/api/radar2/task-status":
            self.radar2_update_task_status()
            return
        if parsed.path == "/api/radar2/decision":
            self.radar2_update_decision()
            return
        if parsed.path == "/api/radar2/meta":
            self.radar2_update_meta()
            return
        if parsed.path == "/api/radar2/daily-report":
            self.radar2_daily_report()
            return
        self.json_response(404, {"ok": False, "error": "Nieznany endpoint"})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/api/radar/latest":
            self.radar_latest()
            return
        if parsed.path == "/api/radar2/stats":
            self.radar2_stats()
            return
        if parsed.path == "/api/radar2/tenders":
            self.radar2_tenders(parsed)
            return
        if parsed.path == "/api/radar2/tender":
            self.radar2_tender(parsed)
            return
        super().do_GET()

    def run_command(self, cmd: list[str], timeout: int) -> dict:
        started = datetime.now().isoformat(timespec="seconds")
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(ROOT),
                text=True,
                encoding="utf-8",
                errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                capture_output=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            return {
                "ok": False,
                "timeout": True,
                "error": "Odswiezanie przekroczylo limit czasu.",
                "started": started,
                "finished": datetime.now().isoformat(timespec="seconds"),
                "stdout": exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else exc.stdout or "",
                "stderr": exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else exc.stderr or "",
            }
        return {
            "ok": proc.returncode == 0,
            "started": started,
            "finished": datetime.now().isoformat(timespec="seconds"),
            "returncode": proc.returncode,
            "stdout": proc.stdout or "",
            "stderr": (proc.stderr or "")[-3000:],
        }

    def refresh_tenders(self, parsed) -> None:
        qs = parse_qs(parsed.query)
        days = int((qs.get("days") or ["7"])[0])
        min_score = int((qs.get("min_score") or ["55"])[0])
        days = max(1, min(days, 31))
        today = datetime.now(timezone.utc).date()
        start = today - timedelta(days=days - 1)

        if not BACKFILL.exists():
            self.json_response(500, {"ok": False, "error": f"Brak skryptu: {BACKFILL}"})
            return

        result = self.run_command(
            [
                sys.executable,
                str(BACKFILL),
                "--from",
                start.isoformat(),
                "--to",
                today.isoformat(),
                "--min-score",
                str(min_score),
                "--sleep",
                "0.05",
            ],
            timeout=420,
        )

        line_count = 0
        if DATASET.exists():
            line_count = len([line for line in DATASET.read_text(encoding="utf-8").splitlines() if line.strip()])

        result.update(
            {
                "range": {"from": start.isoformat(), "to": today.isoformat()},
                "min_score": min_score,
                "dataset_count": line_count,
            }
        )
        self.json_response(200 if result.get("ok") else 504 if result.get("timeout") else 500, result)

    def refresh_radar(self, parsed) -> None:
        qs = parse_qs(parsed.query)
        days = int((qs.get("days") or ["7"])[0])
        min_score = int((qs.get("min_score") or ["55"])[0])
        limit = int((qs.get("limit") or ["50"])[0])
        days = max(1, min(days, 31))
        limit = max(5, min(limit, 200))
        today = datetime.now(timezone.utc).date()
        start = today - timedelta(days=days - 1)

        if not RADAR.exists():
            self.json_response(500, {"ok": False, "error": f"Brak skryptu: {RADAR}"})
            return

        result = self.run_command(
            [
                sys.executable,
                str(RADAR),
                "--from",
                start.isoformat(),
                "--to",
                today.isoformat(),
                "--min-score",
                str(min_score),
                "--limit",
                str(limit),
            ],
            timeout=240,
        )
        latest_json = latest_report_json() if result.get("ok") else None
        result.update(
            {
                "range": {"from": start.isoformat(), "to": today.isoformat()},
                "min_score": min_score,
                "limit": limit,
                "radar_html": str(RADAR_HTML),
                "radar_json": str(latest_json) if latest_json else None,
                "radar_json_url": (
                    "/projekty/autofirma/przetargi/reports/" + latest_json.name
                    if latest_json
                    else None
                ),
            }
        )
        if result.get("ok") and RADAR2_STORE.exists():
            store_result = self.run_command(
                [
                    sys.executable,
                    str(RADAR2_STORE),
                    "import-notices",
                    "--path",
                    str(latest_json or DATASET),
                ],
                timeout=120,
            )
            result["radar2_store"] = store_result
            if not store_result.get("ok"):
                result["ok"] = False
                result["error"] = "BZP pobrane, ale zapis do bazy radaru nie powiódł się. Ponów synchronizację."
        self.json_response(200 if result.get("ok") else 504 if result.get("timeout") else 500, result)

    def pfu_probe(self, parsed) -> None:
        qs = parse_qs(parsed.query)
        tender_id = (qs.get("tender_id") or qs.get("tenderId") or [""])[0].strip()
        max_docs = int((qs.get("max_docs") or ["8"])[0])
        max_docs = max(1, min(max_docs, 20))
        if not tender_id.startswith("ocds-"):
            self.json_response(400, {"ok": False, "error": "Brak poprawnego tender_id"})
            return
        if not PFU_PROBE.exists():
            self.json_response(500, {"ok": False, "error": f"Brak skryptu: {PFU_PROBE}"})
            return

        result = self.run_command(
            [
                sys.executable,
                str(PFU_PROBE),
                tender_id,
                "--max-docs",
                str(max_docs),
            ],
            timeout=180,
        )
        payload = dict(result)
        try:
            parsed_stdout = json.loads(result.get("stdout") or "{}")
            payload.update(parsed_stdout)
            payload.pop("stdout", None)
            if payload.get("ok"):
                payload.pop("stderr", None)
                payload["radar2_saved"] = self.save_pfu_probe_result(tender_id, payload)
        except json.JSONDecodeError:
            payload["error"] = result.get("stderr") or "Nie udało się odczytać wyniku PFU."
        self.json_response(200 if payload.get("ok") else 500, payload)

    def radar_latest(self) -> None:
        """Zwraca najnowszy raport radaru do bezpiecznego importu przez CRM."""
        latest_json = latest_report_json()
        if not latest_json:
            self.json_response(404, {"ok": False, "error": "Brak raportu radaru do importu."})
            return

        try:
            payload = json.loads(latest_json.read_text(encoding="utf-8"))
            count = len(payload) if isinstance(payload, list) else 0
        except (OSError, json.JSONDecodeError) as exc:
            self.json_response(500, {"ok": False, "error": f"Nie można odczytać raportu radaru: {exc}"})
            return

        self.json_response(
            200,
            {
                "ok": True,
                "report_name": latest_json.name,
                "report_url": "/projekty/autofirma/przetargi/reports/" + latest_json.name,
                "updated_at": datetime.fromtimestamp(latest_json.stat().st_mtime).isoformat(timespec="seconds"),
                "count": count,
            },
        )

    def save_pfu_probe_result(self, tender_id: str, payload: dict) -> dict:
        if not RADAR2_DB.exists():
            return {"ok": False, "error": "Brak bazy Radar 2.0."}

        ts = now_iso()
        scan = payload.get("scan") or {}
        documents = payload.get("documents") or []
        checked_files = payload.get("checked_files") or []
        summary = scan.get("label") or scan.get("status") or "PFU/SWZ sprawdzone"

        with self.radar2_connection() as conn:
            row = conn.execute(
                "SELECT id FROM tenders WHERE tender_id = ? OR source_id = ? OR object_id = ? LIMIT 1",
                (tender_id, tender_id, tender_id),
            ).fetchone()
            if not row:
                return {"ok": False, "error": "Nie znaleziono przetargu w lokalnej bazie Radar 2.0."}

            local_id = row["id"]
            saved_documents = 0
            for doc in documents:
                if not isinstance(doc, dict):
                    continue
                object_id = str(doc.get("objectId") or "")
                name = doc.get("name") or doc.get("fileName") or "Dokument"
                file_name = doc.get("fileName") or ""
                url = doc.get("url") or ""
                label = f"{name} {file_name}".lower()
                kind = "pfu" if "pfu" in label else "swz" if "swz" in label else "document"
                doc_id = "doc-" + stable_hash(local_id, object_id, url, name, file_name)
                conn.execute(
                    """
                    INSERT INTO documents(id, tender_id, url, name, file_name, kind, sha256, version,
                                          downloaded_at, text_path, meta_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
                    ON CONFLICT(id) DO UPDATE SET
                        url=excluded.url,
                        name=excluded.name,
                        file_name=excluded.file_name,
                        kind=excluded.kind,
                        downloaded_at=COALESCE(NULLIF(excluded.downloaded_at, ''), documents.downloaded_at),
                        meta_json=excluded.meta_json
                    """,
                    (
                        doc_id,
                        local_id,
                        url,
                        name,
                        file_name,
                        kind,
                        "",
                        doc.get("publishedDate") or ts,
                        "",
                        json.dumps(doc, ensure_ascii=False, sort_keys=True),
                    ),
                )
                saved_documents += 1

            analysis_payload = {
                "scan": scan,
                "documents_total": payload.get("documents_total"),
                "documents_checked": payload.get("documents_checked"),
                "checked_files": checked_files,
                "errors": payload.get("errors") or [],
            }
            analysis_id = "analysis-pfu-" + stable_hash(
                local_id,
                summary,
                json.dumps(analysis_payload, ensure_ascii=False, sort_keys=True),
            )
            conn.execute(
                """
                INSERT OR REPLACE INTO analyses(id, tender_id, analysis_type, summary,
                                                result_json, citations_json, model, created_at)
                VALUES (?, ?, 'pfu_probe', ?, ?, '[]', 'local-rule-pfu-probe', ?)
                """,
                (
                    analysis_id,
                    local_id,
                    summary,
                    json.dumps(analysis_payload, ensure_ascii=False, sort_keys=True),
                    ts,
                ),
            )
            conn.execute(
                "UPDATE tenders SET documents_checked_at = ?, updated_at = ? WHERE id = ?",
                (ts, ts, local_id),
            )
            conn.commit()

        return {
            "ok": True,
            "tender_id": local_id,
            "documents_saved": saved_documents,
            "analysis_id": analysis_id,
            "documents_checked_at": ts,
        }

    def radar2_stats(self) -> None:
        if not RADAR2_STORE.exists():
            self.json_response(500, {"ok": False, "error": f"Brak skryptu: {RADAR2_STORE}"})
            return
        result = self.run_command([sys.executable, str(RADAR2_STORE), "stats"], timeout=60)
        try:
            payload = json.loads(result.get("stdout") or "{}")
            payload["command"] = {
                "ok": result.get("ok"),
                "started": result.get("started"),
                "finished": result.get("finished"),
            }
        except json.JSONDecodeError:
            payload = result | {"error": "Nie udalo sie odczytac statystyk Radar 2.0."}
        self.json_response(200 if payload.get("ok") else 500, payload)

    def radar2_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(RADAR2_DB)
        conn.row_factory = sqlite3.Row
        return conn

    def radar2_row(self, row: sqlite3.Row) -> dict:
        item = dict(row)
        item["summary"] = safe_json(item.pop("summary_json", None), {})
        item["decision_details"] = safe_json(item.pop("decision_json", None), {})
        item["surface"] = safe_json(item.pop("surface_json", None), {})
        item["segments"] = safe_json(item.pop("segments_json", None), [])
        item["reasons"] = safe_json(item.pop("reasons_json", None), [])
        if "raw_json" in item:
            item["raw"] = safe_json(item.pop("raw_json", None), {})
        return item

    def radar2_tenders(self, parsed) -> None:
        if not RADAR2_DB.exists():
            self.json_response(404, {"ok": False, "error": "Brak bazy Radar 2.0. Uruchom import-notices."})
            return

        qs = parse_qs(parsed.query)
        limit = max(10, min(int((qs.get("limit") or ["80"])[0]), 300))
        q = (qs.get("q") or [""])[0].strip().lower()
        decision = (qs.get("decision") or [""])[0].strip()
        surface = (qs.get("surface") or [""])[0].strip()
        segment = (qs.get("segment") or [""])[0].strip()
        active = (qs.get("active") or [""])[0].strip()
        deadline_from = (qs.get("deadline_from") or [""])[0].strip()
        deadline_to = (qs.get("deadline_to") or [""])[0].strip()
        sort = (qs.get("sort") or ["publication_desc"])[0].strip()

        where = []
        params: list[str | int] = []
        if q:
            where.append("(lower(title) LIKE ? OR lower(organization_name) LIKE ? OR lower(organization_city) LIKE ?)")
            like = f"%{q}%"
            params.extend([like, like, like])
        if decision:
            where.append("decision = ?")
            params.append(decision)
        if surface:
            where.append("surface_status = ?")
            params.append(surface)
        if segment:
            where.append("(primary_segment = ? OR segments_json LIKE ?)")
            params.extend([segment, f'%"id": "{segment}"%'])
        if active == "1":
            where.append("submitting_offers_date IS NOT NULL AND date(substr(submitting_offers_date, 1, 10)) >= date('now')")
        if deadline_from:
            where.append("submitting_offers_date IS NOT NULL AND date(substr(submitting_offers_date, 1, 10)) >= date(?)")
            params.append(deadline_from[:10])
        if deadline_to:
            where.append("submitting_offers_date IS NOT NULL AND date(substr(submitting_offers_date, 1, 10)) <= date(?)")
            params.append(deadline_to[:10])

        order_by = {
            "publication_desc": "publication_date DESC",
            "score_desc": "score DESC, publication_date DESC",
            "deadline_asc": "CASE WHEN submitting_offers_date IS NULL THEN 1 ELSE 0 END, submitting_offers_date ASC",
            "deadline_desc": "submitting_offers_date DESC",
        }.get(sort, "publication_date DESC")

        sql = """
            SELECT id, source, source_id, notice_number, bzp_number, tender_id, object_id,
                   title, organization_name, organization_city, organization_province,
                   publication_date, submitting_offers_date, score, decision, urgency,
                   surface_status, primary_segment, crm_status, owner, notes, reported_at,
                   last_seen_at, source_profile_version, scored_at, documents_checked_at,
                   procedure_url, notice_url, pdf_url, summary_json, decision_json,
                   surface_json, segments_json, reasons_json
            FROM tenders
        """
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += f" ORDER BY {order_by} LIMIT ?"
        params.append(limit)

        with self.radar2_connection() as conn:
            rows = [self.radar2_row(row) for row in conn.execute(sql, params)]
            if rows:
                ids = [row["id"] for row in rows]
                placeholders = ",".join("?" for _ in ids)
                task_rows = [
                    dict(item)
                    for item in conn.execute(
                        f"""
                        SELECT *
                        FROM tasks
                        WHERE tender_id IN ({placeholders})
                        ORDER BY due_date ASC, created_at DESC
                        """,
                        ids,
                    )
                ]
                tasks_by_tender: dict[str, list[dict]] = {}
                for task in task_rows:
                    tasks_by_tender.setdefault(str(task.get("tender_id") or ""), []).append(task)
                for item in rows:
                    item["tasks"] = tasks_by_tender.get(item["id"], [])
            total = conn.execute("SELECT COUNT(*) AS c FROM tenders").fetchone()["c"]
        self.json_response(200, {"ok": True, "total": int(total), "count": len(rows), "items": rows})

    def radar2_tender(self, parsed) -> None:
        if not RADAR2_DB.exists():
            self.json_response(404, {"ok": False, "error": "Brak bazy Radar 2.0. Uruchom import-notices."})
            return
        qs = parse_qs(parsed.query)
        tender_id = (qs.get("id") or [""])[0].strip()
        if not tender_id:
            self.json_response(400, {"ok": False, "error": "Brak id przetargu"})
            return
        with self.radar2_connection() as conn:
            row = conn.execute("SELECT * FROM tenders WHERE id = ?", (tender_id,)).fetchone()
            if not row:
                self.json_response(404, {"ok": False, "error": "Nie znaleziono przetargu"})
                return
            documents = [dict(item) for item in conn.execute("SELECT * FROM documents WHERE tender_id = ? ORDER BY downloaded_at DESC", (tender_id,))]
            analyses = [dict(item) for item in conn.execute("SELECT * FROM analyses WHERE tender_id = ? ORDER BY created_at DESC", (tender_id,))]
            tasks = [dict(item) for item in conn.execute("SELECT * FROM tasks WHERE tender_id = ? ORDER BY created_at DESC", (tender_id,))]
        payload = self.radar2_row(row)
        payload["documents"] = documents
        payload["analyses"] = analyses
        payload["tasks"] = tasks
        self.json_response(200, {"ok": True, "item": payload})

    def radar2_create_task(self) -> None:
        if not RADAR2_DB.exists():
            self.json_response(404, {"ok": False, "error": "Brak bazy Radar 2.0. Uruchom import-notices."})
            return

        payload = self.read_json_body()
        tender_id = str(payload.get("tender_id") or "").strip()
        title = str(payload.get("title") or "").strip()
        owner = str(payload.get("owner") or "").strip()
        priority = str(payload.get("priority") or "normal").strip() or "normal"
        due_date = str(payload.get("due_date") or "").strip()
        notes = str(payload.get("notes") or "").strip()

        if not tender_id:
            self.json_response(400, {"ok": False, "error": "Brak id przetargu."})
            return
        if len(title) < 3:
            self.json_response(400, {"ok": False, "error": "Zadanie musi mieć tytuł."})
            return

        ts = now_iso()
        task_id = "task-" + stable_hash(tender_id, title, ts)
        with self.radar2_connection() as conn:
            row = conn.execute("SELECT id FROM tenders WHERE id = ?", (tender_id,)).fetchone()
            if not row:
                self.json_response(404, {"ok": False, "error": "Nie znaleziono przetargu."})
                return
            conn.execute(
                """
                INSERT INTO tasks(id, tender_id, title, owner, status, due_date, priority, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'open', ?, ?, ?, ?, ?)
                """,
                (task_id, tender_id, title, owner, due_date, priority, notes, ts, ts),
            )
            task = dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())
            conn.commit()

        self.json_response(201, {"ok": True, "task": task})

    def radar2_update_task_status(self) -> None:
        if not RADAR2_DB.exists():
            self.json_response(404, {"ok": False, "error": "Brak bazy Radar 2.0. Uruchom import-notices."})
            return

        payload = self.read_json_body()
        task_id = str(payload.get("task_id") or "").strip()
        status = str(payload.get("status") or "").strip().lower()
        allowed = {"open", "done"}

        if not task_id:
            self.json_response(400, {"ok": False, "error": "Brak id zadania."})
            return
        if status not in allowed:
            self.json_response(400, {"ok": False, "error": "Niepoprawny status zadania."})
            return

        ts = now_iso()
        with self.radar2_connection() as conn:
            row = conn.execute("SELECT id FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if not row:
                self.json_response(404, {"ok": False, "error": "Nie znaleziono zadania."})
                return
            conn.execute(
                "UPDATE tasks SET status = ?, updated_at = ? WHERE id = ?",
                (status, ts, task_id),
            )
            task = dict(conn.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone())
            conn.commit()

        self.json_response(200, {"ok": True, "task": task})

    def radar2_update_decision(self) -> None:
        if not RADAR2_DB.exists():
            self.json_response(404, {"ok": False, "error": "Brak bazy Radar 2.0. Uruchom import-notices."})
            return

        payload = self.read_json_body()
        tender_id = str(payload.get("tender_id") or "").strip()
        decision = str(payload.get("decision") or "").strip().upper()
        allowed = {"GO", "CHECK", "WATCH", "NO-GO", "ARCHIVE"}

        if not tender_id:
            self.json_response(400, {"ok": False, "error": "Brak id przetargu."})
            return
        if decision not in allowed:
            self.json_response(400, {"ok": False, "error": "Niepoprawna decyzja."})
            return

        ts = now_iso()
        with self.radar2_connection() as conn:
            row = conn.execute("SELECT id, decision_json FROM tenders WHERE id = ?", (tender_id,)).fetchone()
            if not row:
                self.json_response(404, {"ok": False, "error": "Nie znaleziono przetargu."})
                return
            decision_details = safe_json(row["decision_json"], {})
            decision_details.update(
                {
                    "status": decision,
                    "label": decision,
                    "reason": "Decyzja ustawiona ręcznie w Radarze 2.0.",
                    "updated_by": "local_user",
                    "updated_at": ts,
                }
            )
            conn.execute(
                """
                UPDATE tenders
                SET decision = ?, decision_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (decision, json.dumps(decision_details, ensure_ascii=False, sort_keys=True), ts, tender_id),
            )
            updated = conn.execute("SELECT * FROM tenders WHERE id = ?", (tender_id,)).fetchone()
            conn.commit()

        self.json_response(200, {"ok": True, "item": self.radar2_row(updated)})

    def radar2_update_meta(self) -> None:
        if not RADAR2_DB.exists():
            self.json_response(404, {"ok": False, "error": "Brak bazy Radar 2.0. Uruchom import-notices."})
            return

        payload = self.read_json_body()
        tender_id = str(payload.get("tender_id") or "").strip()
        owner = str(payload.get("owner") or "").strip()[:120]
        notes = str(payload.get("notes") or "").strip()[:4000]
        crm_status = str(payload.get("crm_status") or "new").strip().lower()
        allowed_statuses = {"new", "analysis", "offer", "submitted", "closed"}

        if not tender_id:
            self.json_response(400, {"ok": False, "error": "Brak id przetargu."})
            return
        if crm_status not in allowed_statuses:
            self.json_response(400, {"ok": False, "error": "Niepoprawny status CRM."})
            return

        ts = now_iso()
        with self.radar2_connection() as conn:
            row = conn.execute("SELECT id FROM tenders WHERE id = ?", (tender_id,)).fetchone()
            if not row:
                self.json_response(404, {"ok": False, "error": "Nie znaleziono przetargu."})
                return
            conn.execute(
                """
                UPDATE tenders
                SET owner = ?, notes = ?, crm_status = ?, updated_at = ?
                WHERE id = ?
                """,
                (owner, notes, crm_status, ts, tender_id),
            )
            updated = conn.execute("SELECT * FROM tenders WHERE id = ?", (tender_id,)).fetchone()
            conn.commit()

        self.json_response(200, {"ok": True, "item": self.radar2_row(updated)})

    def radar2_daily_report(self) -> None:
        if not RADAR2_DB.exists():
            self.json_response(404, {"ok": False, "error": "Brak bazy Radar 2.0. Uruchom import-notices."})
            return

        ts = now_iso()
        with self.radar2_connection() as conn:
            priority_rows = [
                self.radar2_row(row)
                for row in conn.execute(
                    """
                    SELECT id, source, source_id, notice_number, bzp_number, tender_id, object_id,
                           title, organization_name, organization_city, organization_province,
                           publication_date, submitting_offers_date, score, decision, urgency,
                           surface_status, primary_segment, crm_status, owner, notes, reported_at,
                           last_seen_at, source_profile_version, scored_at, documents_checked_at,
                           procedure_url, notice_url, pdf_url, summary_json, decision_json,
                           surface_json, segments_json, reasons_json
                    FROM tenders
                    WHERE submitting_offers_date IS NOT NULL
                      AND date(substr(submitting_offers_date, 1, 10)) >= date('now')
                      AND decision IN ('GO', 'CHECK', 'WATCH')
                    ORDER BY submitting_offers_date ASC, score DESC
                    LIMIT 25
                    """
                )
            ]
            open_tasks = [
                dict(row)
                for row in conn.execute(
                    """
                    SELECT tasks.id, tasks.title, tasks.owner, tasks.priority, tasks.due_date,
                           tenders.title AS tender_title, tenders.organization_name,
                           tenders.submitting_offers_date
                    FROM tasks
                    LEFT JOIN tenders ON tenders.id = tasks.tender_id
                    WHERE tasks.status = 'open'
                    ORDER BY
                        CASE tasks.priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END,
                        tasks.due_date ASC,
                        tasks.created_at DESC
                    LIMIT 20
                    """
                )
            ]
            stats_row = conn.execute(
                """
                SELECT
                  COUNT(*) AS total,
                  SUM(CASE WHEN submitting_offers_date IS NOT NULL
                            AND date(substr(submitting_offers_date, 1, 10)) >= date('now')
                           THEN 1 ELSE 0 END) AS active,
                  SUM(CASE WHEN decision = 'GO' THEN 1 ELSE 0 END) AS go_count,
                  SUM(CASE WHEN decision = 'CHECK' THEN 1 ELSE 0 END) AS check_count,
                  SUM(CASE WHEN decision = 'WATCH' THEN 1 ELSE 0 END) AS watch_count
                FROM tenders
                """
            ).fetchone()

            lines = [
                "Radar 2.0 GAMAK - raport dzienny",
                f"Wygenerowano lokalnie: {ts}",
                "",
                "Podsumowanie:",
                f"- Wszystkie rekordy w bazie: {int(stats_row['total'] or 0)}",
                f"- Aktywne terminy ofert: {int(stats_row['active'] or 0)}",
                f"- GO / CHECK / WATCH: {int(stats_row['go_count'] or 0)} / {int(stats_row['check_count'] or 0)} / {int(stats_row['watch_count'] or 0)}",
                f"- Otwarte zadania: {len(open_tasks)}",
                "",
                "Priorytetowe postepowania:",
            ]
            if priority_rows:
                for idx, item in enumerate(priority_rows, 1):
                    summary = item.get("summary") or {}
                    lines.extend(
                        [
                            "",
                            f"{idx}. {item.get('title') or 'Bez tytulu'}",
                            f"   Zamawiajacy: {item.get('organization_name') or 'brak danych'}",
                            f"   Termin ofert: {item.get('submitting_offers_date') or 'brak danych'}",
                            f"   Decyzja / score: {item.get('decision') or 'brak'} / {item.get('score') or 0}",
                            f"   Segment: {item.get('primary_segment') or 'brak'}",
                            f"   Dotyczy: {summary.get('description') or item.get('title') or 'brak opisu'}",
                            f"   Link: {item.get('procedure_url') or item.get('notice_url') or item.get('pdf_url') or 'brak'}",
                        ]
                    )
            else:
                lines.append("- Brak aktywnych postepowan GO/CHECK/WATCH.")

            lines.extend(["", "Otwarte zadania:"])
            if open_tasks:
                for idx, task in enumerate(open_tasks, 1):
                    lines.append(
                        f"{idx}. {task.get('title') or 'Zadanie'}"
                        f" | priorytet: {task.get('priority') or 'normal'}"
                        f" | wlasciciel: {task.get('owner') or 'nieprzypisany'}"
                        f" | przetarg: {task.get('tender_title') or 'brak'}"
                    )
            else:
                lines.append("- Brak otwartych zadan.")

            report_text = "\n".join(lines)
            report_id = "report-" + stable_hash("radar2_daily", ts)
            payload = {
                "generated_at": ts,
                "priority_count": len(priority_rows),
                "open_tasks_count": len(open_tasks),
                "priority_tender_ids": [item.get("id") for item in priority_rows],
                "open_task_ids": [task.get("id") for task in open_tasks],
                "text": report_text,
            }
            conn.execute(
                """
                INSERT INTO reports(id, kind, title, generated_at, item_count, payload_json)
                VALUES (?, 'daily_radar2', ?, ?, ?, ?)
                """,
                (
                    report_id,
                    "Radar 2.0 GAMAK - raport dzienny",
                    ts,
                    len(priority_rows),
                    json.dumps(payload, ensure_ascii=False, sort_keys=True),
                ),
            )
            conn.commit()

        self.json_response(
            200,
            {
                "ok": True,
                "report_id": report_id,
                "generated_at": ts,
                "priority_count": len(priority_rows),
                "open_tasks_count": len(open_tasks),
                "text": report_text,
            },
        )


def main() -> int:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8010
    server = ThreadingHTTPServer(("localhost", port), Handler)
    print(f"GAMAK CRM local server: http://localhost:{port}/crm/")
    print(f"Radar: http://localhost:{port}/projekty/autofirma/przetargi/reports/radar_przetargow.html")
    print("Endpoint: POST /api/tenders/refresh?days=7&min_score=55")
    print("Endpoint: POST /api/radar/refresh?days=7&min_score=55&limit=50")
    print("Endpoint: POST /api/tenders/pfu-probe?tender_id=ocds-...")
    print("Endpoint: POST /api/radar2/daily-report")
    print("Endpoint: GET  /api/radar2/stats")
    print("Endpoint: GET  /api/radar2/tenders?limit=80&sort=publication_desc")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nZamykam serwer.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
