#!/usr/bin/env python3
"""Local live server for the Trading Ops dashboard.

The browser never talks to AWS. Every 15 seconds this process checks only the
current UTC audit object in S3. It downloads the object and rebuilds the local
dashboard only when its ETag changes.

Usage:
    python dashboard_server.py
    python dashboard_server.py --port 8090 --poll-seconds 15
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
AUDIT_DIR = DATA_DIR / "audit"
DATA_JSON = DATA_DIR / "dashboard_data.json"
BUCKET = "trading-scanner-state-098456445101"
PREFIX = "v6_1_weex_real/audit"
REGION = "eu-central-1"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def utc_day() -> str:
    # The trader writes its audit files using datetime.now(timezone.utc).
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def safe_error(exc: Exception) -> str:
    """Return a short operational error without credentials or command output."""
    detail = str(exc).replace("\n", " ").strip()
    return f"{type(exc).__name__}: {detail}"[:240]


class LiveAuditRefresher:
    def __init__(self, poll_seconds: int) -> None:
        self.poll_seconds = poll_seconds
        self._lock = threading.Lock()
        self._s3: Any | None = None
        self._day = ""
        self._etag: str | None = None
        self._last_check_monotonic = 0.0
        self.last_sync_at: str | None = None
        self.s3_last_modified: str | None = None
        self.last_error: str | None = None
        self.generated_at = self._read_generated_at()

    @staticmethod
    def _read_generated_at() -> str | None:
        try:
            return json.loads(DATA_JSON.read_text(encoding="utf-8")).get("meta", {}).get("generated_at")
        except (OSError, json.JSONDecodeError):
            return None

    def _client(self) -> Any:
        if self._s3 is None:
            import boto3

            self._s3 = boto3.client("s3", region_name=REGION)
        return self._s3

    def _run_builder(self) -> None:
        result = subprocess.run(
            [sys.executable, str(HERE / "build_data.py")],
            cwd=HERE,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            raise RuntimeError("Local dashboard builder failed")

    def refresh(self, force: bool = False) -> bool:
        """Refresh today's audit if it changed. Returns True only after a rebuild."""
        with self._lock:
            day = utc_day()
            now = time.monotonic()
            if day != self._day:
                self._day = day
                self._etag = None
                force = True
            if not force and now - self._last_check_monotonic < self.poll_seconds:
                return False
            self._last_check_monotonic = now

            key = f"{PREFIX}/{day}/trades.jsonl"
            try:
                head = self._client().head_object(Bucket=BUCKET, Key=key)
                etag = head.get("ETag")
                if etag and etag == self._etag:
                    self.last_error = None
                    return False

                response = self._client().get_object(Bucket=BUCKET, Key=key)
                payload = response["Body"].read()
                destination = AUDIT_DIR / day / "trades.jsonl"
                destination.parent.mkdir(parents=True, exist_ok=True)
                temporary = Path(f"{destination}.tmp")
                temporary.write_bytes(payload)
                os.replace(temporary, destination)

                self._run_builder()
                self._etag = etag
                modified = head.get("LastModified")
                self.s3_last_modified = modified.isoformat() if modified else None
                self.last_sync_at = utc_now()
                self.generated_at = self._read_generated_at()
                self.last_error = None
                return True
            except Exception as exc:
                self.last_error = safe_error(exc)
                return False

    def status(self, changed: bool) -> dict[str, Any]:
        return {
            "generated_at": self.generated_at,
            "audit_day": self._day or utc_day(),
            "last_sync_at": self.last_sync_at,
            "s3_last_modified": self.s3_last_modified,
            "changed": changed,
            "error": self.last_error,
        }


class DashboardHandler(SimpleHTTPRequestHandler):
    """Serve the static dashboard plus a localhost-only live-status endpoint."""

    server: "DashboardHTTPServer"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(HERE), **kwargs)

    def do_GET(self) -> None:  # noqa: N802 - standard library handler API
        path = urlparse(self.path).path
        if path == "/api/version":
            changed = self.server.refresher.refresh()
            body = json.dumps(self.server.refresher.status(changed)).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def end_headers(self) -> None:
        path = urlparse(self.path).path
        if path in {"/", "/index.html"} or path.endswith(("dashboard_data.js", "dashboard_data.json")):
            self.send_header("Cache-Control", "no-store, max-age=0")
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def log_message(self, _format: str, *args: Any) -> None:
        # Polling every 15 seconds should not flood the terminal.
        return


class DashboardHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True

    def __init__(self, address: tuple[str, int], refresher: LiveAuditRefresher) -> None:
        super().__init__(address, DashboardHandler)
        self.refresher = refresher


def main() -> None:
    parser = argparse.ArgumentParser(description="Local live server for Trading Ops dashboard")
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--poll-seconds", type=int, default=15)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    if args.poll_seconds < 5:
        parser.error("--poll-seconds must be at least 5")

    refresher = LiveAuditRefresher(args.poll_seconds)
    refresher.refresh(force=True)
    server = DashboardHTTPServer(("127.0.0.1", args.port), refresher)
    print(f"Trading dashboard: http://127.0.0.1:{args.port}/")
    if refresher.last_error:
        print("Initial S3 refresh failed; serving the last local snapshot.", file=sys.stderr)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
