"""
Auto-update EXCLUDED_SYMBOLS in config.py based on rolling 14-day backtest.

Cron: tygodniowo (np. niedziela 00:00 UTC).
- Run 14-day backtest z aktualnymi filtrami (BTC + HTF + RR≥0.3)
- Sortuj per-symbol total_R
- Symbole z total_R < BLACKLIST_THRESHOLD (-2 R) → blacklist
- Backup starego config.py + atomic update
- Restart scanner.service żeby załadował nowy config

Uruchamianie:
    python update_blacklist.py [--threshold -2.0] [--days 14] [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

CONFIG_PATH = Path("/opt/scanner/config.py")
BACKUP_DIR = Path("/opt/scanner/config_backups")
BACKTEST_OUTPUT = Path("/tmp/backtest-blacklist-refresh.json")


def run_backtest(days: int) -> dict:
    """Run backtest, return parsed JSON."""
    print(f"[blacklist-refresh] running {days}-day backtest...", flush=True)
    result = subprocess.run(
        ["/usr/bin/python3.11", "/opt/scanner/backtest.py", "--days", str(days), "--output", str(BACKTEST_OUTPUT)],
        capture_output=True, text=True, timeout=3600,
    )
    if result.returncode != 0:
        print(f"[ERR] backtest failed: {result.stderr}", file=sys.stderr)
        sys.exit(1)
    print(f"[blacklist-refresh] backtest done", flush=True)
    with open(BACKTEST_OUTPUT) as f:
        return json.load(f)


def compute_blacklist(data: dict, threshold: float = -2.0, min_trades: int = 5) -> tuple[set, dict]:
    """Per-symbol stats z BTC+HTF+RR0.3, blacklist if total_R < threshold + N >= min_trades."""
    trades = [t for t in data["trades"] if t["filter_btc"] and t["filter_htf"] and t["rr1"] >= 0.3]
    by_sym = {}
    for t in trades:
        by_sym.setdefault(t["symbol"], []).append(t)

    stats = {}
    blacklist = set()
    for sym, ts in by_sym.items():
        n = len(ts)
        if n < min_trades:
            stats[sym] = {"n": n, "skip_reason": "too few trades"}
            continue
        total_R = sum(t["pnl_R"] for t in ts)
        wins = sum(1 for t in ts if t["pnl_R"] > 0)
        stats[sym] = {
            "n": n,
            "wr": round(wins / n * 100, 1),
            "total_R": round(total_R, 2),
        }
        if total_R < threshold:
            blacklist.add(sym)
    return blacklist, stats


def update_config(new_blacklist: set, dry_run: bool = False) -> None:
    """Atomic update EXCLUDED_SYMBOLS w config.py."""
    text = CONFIG_PATH.read_text(encoding="utf-8")

    # Build new EXCLUDED_SYMBOLS block
    sym_lines = "\n".join(f'    "{s}",' for s in sorted(new_blacklist))
    new_block = f"EXCLUDED_SYMBOLS = {{\n{sym_lines}\n}}" if new_blacklist else "EXCLUDED_SYMBOLS = set()"

    # Find existing block + replace
    import re
    pattern = re.compile(r"EXCLUDED_SYMBOLS = \{[^}]*\}|EXCLUDED_SYMBOLS = set\(\)", re.DOTALL)
    new_text = pattern.sub(new_block, text)

    if new_text == text:
        print(f"[blacklist-refresh] no change in EXCLUDED_SYMBOLS")
        return

    if dry_run:
        print(f"[DRY-RUN] would write new blacklist: {sorted(new_blacklist)}")
        return

    # Backup
    BACKUP_DIR.mkdir(exist_ok=True, parents=True)
    backup_path = BACKUP_DIR / f"config_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.py"
    shutil.copy(CONFIG_PATH, backup_path)
    print(f"[blacklist-refresh] backup: {backup_path}")

    # Atomic write
    tmp = CONFIG_PATH.with_suffix(".py.tmp")
    tmp.write_text(new_text, encoding="utf-8")
    tmp.replace(CONFIG_PATH)
    print(f"[blacklist-refresh] config updated: {sorted(new_blacklist)}")

    # Restart scanner systemd timer (next scan picks up nowy config)
    print("[blacklist-refresh] restarting scanner.service...")
    subprocess.run(["sudo", "systemctl", "restart", "scanner.service"], check=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--threshold", type=float, default=-2.0, help="Blacklist if total_R < threshold")
    parser.add_argument("--days", type=int, default=14, help="Backtest window")
    parser.add_argument("--min-trades", type=int, default=5, help="Min trades to evaluate symbol")
    parser.add_argument("--dry-run", action="store_true", help="Show what would change, don't write")
    args = parser.parse_args()

    data = run_backtest(args.days)
    blacklist, stats = compute_blacklist(data, args.threshold, args.min_trades)

    print()
    print(f"=== Per-symbol stats (BTC+HTF+RR0.3, last {args.days} days) ===")
    sorted_stats = sorted(stats.items(), key=lambda x: x[1].get("total_R", 0))
    for sym, st in sorted_stats:
        if "skip_reason" in st:
            print(f"  {sym:<25} N={st['n']:>3} ({st['skip_reason']})")
        else:
            flag = " 🚫" if sym in blacklist else (" ✅" if st["total_R"] > 2 else "")
            print(f"  {sym:<25} N={st['n']:>3} WR={st['wr']:>5.1f}% totalR={st['total_R']:+8.2f}{flag}")

    print()
    print(f"=== New blacklist ({len(blacklist)} symbols, threshold {args.threshold} R) ===")
    for s in sorted(blacklist):
        print(f"  - {s}")

    update_config(blacklist, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
