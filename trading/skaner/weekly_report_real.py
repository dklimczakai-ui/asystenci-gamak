"""weekly_report_real.py — raport tygodniowy z REALNYCH zrodel danych.

2026-08-03: stary `weekly_report.py` czytal stan `risk_guard` (system v3, wylaczony)
i `logs/skipped_alerts.log`. Efekt: raport wysylal sie z trescia "0 tradow" w okresie,
w ktorym systemy zrobily 20 realnych wejsc. Raport formalnie dzialal, ale klamal.

Ten modul liczy wszystko z audytu S3, czyli z tego samego zrodla, ktore faktycznie
zapisuja produkcyjne systemy:
  - gate-trader   -> s3://<bucket>/v6_1_weex_real/audit/YYYY-MM-DD/trades.jsonl
  - shadow-bridge -> s3://<bucket>/shadow_fable5_real/audit/YYYY-MM-DD/trades.jsonl
  - paper shadow  -> /opt/scanner/state/shadow/paper_report.json (edge w paper)

Uzycie:
    python3.11 weekly_report_real.py            # licz i wyslij na Telegram
    python3.11 weekly_report_real.py --dry-run  # tylko wypisz na stdout
    python3.11 weekly_report_real.py --days 30  # inny zakres
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

S3_BUCKET = "trading-scanner-state-098456445101"
REGION = "eu-central-1"
SYSTEMS = {
    "gate-trader": "v6_1_weex_real",
    "shadow-bridge": "shadow_fable5_real",
}
PAPER_REPORT = Path("/opt/scanner/state/shadow/paper_report.json")

CLOSE_ACTIONS = {"position_leg_closed", "leg_closed", "leg_closed_mirror"}
EXEC_ACTIONS = {"executed"}


def _days_back(days: int) -> list[str]:
    today = datetime.now(timezone.utc).date()
    return [(today - timedelta(days=i)).isoformat() for i in range(days - 1, -1, -1)]


def fetch_audit(prefix: str, days: int, local_dir: Path | None = None) -> list[dict]:
    """Zwraca rekordy audytu z ostatnich `days` dni.

    local_dir sluzy do testow offline (pliki <prefix>_<data>.jsonl).
    """
    records: list[dict] = []
    if local_dir is not None:
        for day in _days_back(days):
            f = local_dir / f"{prefix}_{day}.jsonl"
            if f.exists():
                for line in f.read_text(encoding="utf-8").splitlines():
                    try:
                        records.append(json.loads(line))
                    except json.JSONDecodeError:
                        continue
        return records

    import boto3

    s3 = boto3.client("s3", region_name=REGION)
    for day in _days_back(days):
        key = f"{prefix}/audit/{day}/trades.jsonl"
        try:
            body = s3.get_object(Bucket=S3_BUCKET, Key=key)["Body"].read().decode("utf-8")
        except Exception:
            continue
        for line in body.splitlines():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return records


def summarize(records: list[dict]) -> dict:
    execs = [r for r in records if r.get("action") in EXEC_ACTIONS]
    closes = [r for r in records if r.get("action") in CLOSE_ACTIONS]
    realized = [r.get("realized_est_usd") for r in closes]
    realized = [x for x in realized if isinstance(x, (int, float))]
    wins = [x for x in realized if x > 0]
    losses = [x for x in realized if x <= 0]
    skips = Counter()
    for r in records:
        act = str(r.get("action") or "")
        if act.startswith("skip") or act == "entry_skip":
            skips[act] += 1
    return {
        "executed": len(execs),
        "closed": len(closes),
        "wins": len(wins),
        "losses": len(losses),
        "pnl": sum(realized),
        "best": max(realized) if realized else 0.0,
        "worst": min(realized) if realized else 0.0,
        "skips": skips,
        "symbols": Counter(
            str(r.get("symbol") or "").split("/")[0] for r in execs if r.get("symbol")
        ),
    }


def paper_edge() -> str:
    """Sekcja edge z paper trackera shadow (jesli raport istnieje)."""
    try:
        d = json.loads(PAPER_REPORT.read_text(encoding="utf-8"))
    except Exception:
        return "brak paper_report.json"
    lines = []
    by_strat = d.get("by_strategy") or {}
    tot_closed = sum(int(s.get("closed") or 0) for s in by_strat.values())
    tot_r = sum(float(s.get("net_r") or 0.0) for s in by_strat.values())
    if tot_closed:
        lines.append(f"Zamkniete: {tot_closed}  |  Wynik: {tot_r:+.2f}R")
    for name, st in sorted(by_strat.items(), key=lambda kv: -(kv[1].get("avg_r") or 0)):
        n = st.get("closed")
        r = st.get("net_r")
        avg = st.get("avg_r")
        wr = st.get("win_rate_pct")
        flag = "(+)" if isinstance(avg, (int, float)) and avg > 0 else "(-)"
        lines.append(f"{flag} {name}: n={n}, {r:+.1f}R, sr. {avg:+.3f}R, WR {wr}%")
        if isinstance(n, int) and n < 30:
            lines.append(f"    (n<30 - jeszcze nie dowod przewagi)")
    return "\n".join(lines) if lines else "paper_report.json bez by_strategy"


def build_report(days: int, local_dir: Path | None = None) -> str:
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=days - 1)).date().isoformat()
    out = [
        f"RAPORT {days}-DNIOWY  {start} -> {now.date().isoformat()}",
        "zrodlo: audyt S3 systemow produkcyjnych",
        "",
    ]
    grand_pnl = 0.0
    grand_exec = 0
    for label, prefix in SYSTEMS.items():
        recs = fetch_audit(prefix, days, local_dir)
        s = summarize(recs)
        grand_pnl += s["pnl"]
        grand_exec += s["executed"]
        out.append(f"== {label.upper()} ==")
        if not recs:
            out.append("brak danych audytu w tym okresie")
            out.append("")
            continue
        out.append(
            f"Wejscia: {s['executed']}  |  Zamkniete: {s['closed']}  "
            f"(W:{s['wins']} / L:{s['losses']})"
        )
        out.append(f"Wynik: {s['pnl']:+.2f} USD")
        if s["closed"]:
            out.append(f"Najlepszy: {s['best']:+.2f}  |  Najgorszy: {s['worst']:+.2f}")
        if s["symbols"]:
            top = ", ".join(f"{k}x{v}" for k, v in s["symbols"].most_common(5))
            out.append(f"Symbole: {top}")
        if s["skips"]:
            tot = sum(s["skips"].values())
            top = "  ".join(f"{k}={v}" for k, v in s["skips"].most_common(3))
            out.append(f"Odrzucen: {tot}  ({top})")
            if s["executed"] == 0 and tot > 0:
                out.append("!! ZERO WEJSC przy aktywnych bramkach - sprawdz progi")
        out.append("")

    out.append("== PAPER / EDGE (shadow) ==")
    out.append(paper_edge())
    out.append("")
    out.append(f"RAZEM: {grand_exec} wejsc, {grand_pnl:+.2f} USD")
    out.append(f"Wygenerowany: {now.strftime('%Y-%m-%d %H:%M')} UTC")
    return "\n".join(out)


def send_plain(text: str) -> dict:
    """Wysylka na Telegram BEZ parse_mode.

    Swiadomie nie uzywamy `telegram_send` z real_trader_weex — ono wymusza
    parse_mode="Markdown", a raport zawiera nazwy typu `skip_auction_gate`.
    Telegram traktuje "_" jako kursywe i przy nieparzystej liczbie zwraca
    HTTP 400 "can't parse entities", przez co raport cicho nie dochodzi.
    Czysty tekst jest odporny na dowolna tresc.
    """
    import requests

    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat = os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat:
        return {"ok": False, "error": "brak TELEGRAM_BOT_TOKEN/TELEGRAM_CHAT_ID"}
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat, "text": text, "disable_web_page_preview": True},
            timeout=15,
        )
        return {"ok": r.status_code == 200, "status": r.status_code, "body": r.text[:200]}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": str(e)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--local-dir", type=Path, default=None,
                    help="katalog z plikami <prefix>_<data>.jsonl do testow offline")
    args = ap.parse_args()

    text = build_report(args.days, args.local_dir)
    print("=== REPORT ===")
    print(text)
    if args.dry_run:
        return 0

    # .env MUSI byc zaladowany PRZED importem real_trader_weex — ten modul czyta
    # TELEGRAM_BOT_TOKEN/CHAT_ID w momencie importu. EnvironmentFile w unicie systemd
    # nie wstrzykuje ich skutecznie (stary weekly_report.py robil to samo jawnie).
    env_file = Path(__file__).parent / ".env"
    if env_file.exists():
        try:
            from dotenv import load_dotenv

            load_dotenv(env_file)
        except ImportError:
            for raw in env_file.read_text(encoding="utf-8").splitlines():
                raw = raw.strip()
                if not raw or raw.startswith("#") or "=" not in raw:
                    continue
                k, v = raw.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))

    print("=== SENDING ===")
    resp = send_plain(text)
    print(f"Response: {resp}")
    return 0 if resp.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
