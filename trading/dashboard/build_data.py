# -*- coding: utf-8 -*-
"""
TRADING OPS Dashboard — builder danych.

Zbiera dane z:
  1. data/audit/*/trades.jsonl  (audit stream GATE-TRADER z S3 — sync komendą poniżej)
  2. ../dane/dziennik.md        (ręczny dziennik tradera)
  3. ../dane/lekcje.md          (lekcje strategiczne)

i zapisuje data/dashboard_data.js + .json (dashboard czyta .js, działa z file://).

Użycie:
  python build_data.py            # tylko przebudowa z lokalnych danych
  python build_data.py --sync     # najpierw aws s3 sync (read-only download), potem przebudowa

Sync (read-only, zgodny z COSTSEC R2 — tylko odczyt):
  aws s3 sync s3://trading-scanner-state-098456445101/v6_1_weex_real/audit/ data/audit/ --region eu-central-1
"""
import json
import re
import sys
import glob
import os
import random
import subprocess
import time
from collections import Counter, defaultdict
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
TRADING = os.path.dirname(HERE)
AUDIT_DIR = os.path.join(HERE, "data", "audit")
DZIENNIK = os.path.join(TRADING, "dane", "dziennik.md")
LEKCJE = os.path.join(TRADING, "dane", "lekcje.md")
OUT_JSON = os.path.join(HERE, "data", "dashboard_data.json")
OUT_JS = os.path.join(HERE, "data", "dashboard_data.js")

S3_SYNC = [
    "aws", "s3", "sync",
    "s3://trading-scanner-state-098456445101/v6_1_weex_real/audit/",
    AUDIT_DIR + "/",
    "--region", "eu-central-1",
]

RISK_USD = 3.0  # risk na trade wg konfiguracji gate-trader

SKIP_LABELS = {
    "skip_of_gate": "Order Flow gate (brak triggera OF)",
    "skip_context_gate": "Context gate (bias/trend przeciwko)",
    "skip_quality_gate": "Quality gate (score/konfluencje za słabe)",
    "skip_playbook_router": "Playbook router (brak dopasowanego playbooka)",
    "skip_auction_gate": "Auction gate (lokalizacja/value przeciwko)",
    "skip_v63_filter": "Filtr v6.3 (trend-align / below-value)",
    "skip_trade_plan": "Trade plan (RR/SL/target nie spina się)",
    "candidate_deferred_guard": "Risk guard / limit pozycji",
}


def write_atomic(path, content):
    """Avoid exposing a partially written dashboard file to the local server."""
    temporary = path + ".tmp"
    with open(temporary, "w", encoding="utf-8") as f:
        f.write(content)
    # Windows can briefly hold a static file open while a browser fetches it.
    for attempt in range(5):
        try:
            os.replace(temporary, path)
            return
        except PermissionError:
            if attempt == 4:
                raise
            time.sleep(0.1)


def read_audit():
    execs, candidates, decisions = [], [], []
    paper_outcomes, paper_signals = [], []
    daily = defaultdict(Counter)
    skip_counter = Counter()

    files = sorted(glob.glob(os.path.join(AUDIT_DIR, "*", "trades.jsonl")))
    for f in files:
        day = os.path.basename(os.path.dirname(f))
        with open(f, encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                except json.JSONDecodeError:
                    continue
                action = r.get("action") or "unknown"
                daily[day][action] += 1
                if action.startswith("skip_") or action == "candidate_deferred_guard":
                    skip_counter[action] += 1

                is_real = r.get("execution_mode") == "real"
                if action == "executed" and is_real:
                    res = r.get("result") or {}
                    of = r.get("of_state_summary") or {}
                    execs.append({
                        "ts": r.get("ts"),
                        "symbol": r.get("symbol"),
                        "direction": r.get("direction"),
                        "playbook": r.get("playbook"),
                        "score": r.get("score"),
                        "n_tools": r.get("n_tools"),
                        "sources": r.get("sources"),
                        "rr_planned": r.get("rr"),
                        "entry": res.get("entry_price"),
                        "sl": res.get("sl_price"),
                        "tp": res.get("tp_price"),
                        "contracts": res.get("contracts"),
                        "notional": res.get("notional"),
                        "rr_actual": res.get("actual_rr"),
                        "risk_usd": res.get("actual_risk_usd"),
                        "order_id": res.get("entry_order_id"),
                        "of": {
                            "cvd_5m": of.get("cvd_5m"),
                            "taker_buy_5m": of.get("taker_buy_5m"),
                            "whale_net_5m": of.get("whale_net_5m"),
                            "absorption_5m": of.get("absorption_5m"),
                            "aggressive_60s": of.get("aggressive_60s"),
                        },
                        "bias_reason": (r.get("market_bias") or {}).get("reason"),
                        "route_reason": (r.get("route") or {}).get("reason"),
                        "of_reason": r.get("of_reason"),
                    })
                if action in ("candidate_ranked", "candidate_deferred_guard") and is_real:
                    candidates.append(r)
                if action == "paper_outcome":
                    paper_outcomes.append(r)
                if action == "paper_signal":
                    paper_signals.append(r)
                if action in ("executed", "candidate_ranked", "candidate_deferred_guard",
                              "skip_trade_plan", "paper_signal", "paper_outcome",
                              "same_idea_update"):
                    reason = ((r.get("route") or {}).get("reason")
                              or r.get("of_reason")
                              or (r.get("market_bias") or {}).get("reason") or "")
                    decisions.append({
                        "ts": r.get("ts"),
                        "action": action,
                        "mode": r.get("execution_mode") or r.get("mode"),
                        "symbol": r.get("symbol"),
                        "direction": r.get("direction"),
                        "playbook": r.get("playbook"),
                        "score": r.get("score"),
                        "rr": r.get("rr"),
                        "outcome": r.get("outcome"),
                        "reason": reason[:260],
                    })
    decisions = sorted(decisions, key=lambda x: x.get("ts") or "")[-150:]
    return execs, candidates, decisions, paper_outcomes, paper_signals, daily, skip_counter


def paper_stats(outcomes):
    """Statystyki shadow/paper z paper_outcome (TP=+rr, SL=-1R)."""
    rows = []
    for o in outcomes:
        out = (o.get("outcome") or "").upper()
        rr = o.get("rr") or 0
        if out == "TP":
            r_val = rr
        elif out == "SL":
            r_val = -1.0
        else:  # TIMEOUT itp. — przybliżenie: 0R
            r_val = 0.0
        rows.append({
            "ts": o.get("closed_ts") or o.get("ts"),
            "symbol": o.get("symbol"),
            "direction": o.get("direction"),
            "playbook": o.get("playbook") or "?",
            "outcome": out,
            "r": round(r_val, 3),
            "mfe_r": o.get("mfe_r"),
            "mae_r": o.get("mae_r"),
        })
    rows.sort(key=lambda x: x["ts"] or "")
    cum, curve = 0.0, []
    for row in rows:
        cum += row["r"]
        curve.append({"ts": row["ts"], "cum_r": round(cum, 2)})
    by_pb = defaultdict(lambda: {"n": 0, "wins": 0, "sum_r": 0.0})
    by_out = Counter()
    for row in rows:
        pb = by_pb[row["playbook"]]
        pb["n"] += 1
        pb["sum_r"] += row["r"]
        if row["outcome"] == "TP":
            pb["wins"] += 1
        by_out[row["outcome"]] += 1
    playbooks = [
        {"playbook": k, "n": v["n"], "wr": round(100.0 * v["wins"] / v["n"], 1),
         "avg_r": round(v["sum_r"] / v["n"], 3), "total_r": round(v["sum_r"], 1)}
        for k, v in sorted(by_pb.items(), key=lambda kv: -kv[1]["n"])
    ]
    n = len(rows)
    wins = sum(1 for r in rows if r["outcome"] == "TP")
    r_list = [r["r"] for r in rows]
    return {
        "n": n,
        "wins": wins,
        "wr": round(100.0 * wins / n, 1) if n else None,
        "avg_r": round(sum(r_list) / n, 3) if n else None,
        "total_r": round(sum(r_list), 1) if n else None,
        "outcomes": dict(by_out),
        "playbooks": playbooks,
        "curve": curve,
        "r_list": r_list,
        "trades_recent": rows[-40:],
    }


def bootstrap_ci(r_list, iters=10000, lo=5, hi=95, seed=42):
    if len(r_list) < 3:
        return None
    rng = random.Random(seed)
    n = len(r_list)
    means = sorted(
        sum(rng.choice(r_list) for _ in range(n)) / n
        for _ in range(iters)
    )
    return {
        "lo": round(means[int(iters * lo / 100)], 3),
        "hi": round(means[int(iters * hi / 100)], 3),
        "mean": round(sum(r_list) / n, 3),
        "n": n,
    }


def parse_dziennik():
    """Parsuje bloki '### TRADE ...' z dziennik.md na strukturę pól."""
    if not os.path.exists(DZIENNIK):
        return []
    text = open(DZIENNIK, encoding="utf-8").read()
    # tylko sekcja z realnymi wpisami (za '## TRADY')
    m = re.search(r"## TRADY.*?\n(.*?)(?:\n## |\Z)", text, re.S)
    body = m.group(1) if m else text
    blocks = re.split(r"\n### ", body)
    trades = []
    for b in blocks:
        if not b.strip().upper().startswith(("TRADE", "SKIP")):
            continue
        lines = b.strip().splitlines()
        header = lines[0].strip()
        fields, current = [], None
        for line in lines[1:]:
            line = line.strip()
            if not line or line == "---":
                continue
            fm = re.match(r"\*\*([^*]+):\*\*\s*(.*)", line)
            if fm:
                current = {"label": fm.group(1).strip(), "text": fm.group(2).strip()}
                fields.append(current)
            elif current is not None:
                current["text"] = (current["text"] + " " + line.lstrip("- ")).strip()
        # netto PnL do estymacji R
        netto = None
        nm = (re.search(r"(?:netto pozycji|wynik pozycji)\s*`?(-?\d+[,.]\d+)\s*USDT`?", b)
              or re.search(r"(?:netto|Łącznie).*?`?(-?\d+[,.]\d+)\s*USDT`?", b))
        if nm:
            netto = float(nm.group(1).replace(",", "."))
        trades.append({"header": header, "fields": fields, "netto_usdt": netto})
    return trades


def parse_lekcje():
    if not os.path.exists(LEKCJE):
        return []
    text = open(LEKCJE, encoding="utf-8").read()
    out = []
    for m in re.split(r"\n## ", text)[1:]:
        lines = m.strip().splitlines()
        title = lines[0].strip()
        body = "\n".join(lines[1:]).strip()
        out.append({"title": title, "body": body[:900] + ("…" if len(body) > 900 else "")})
    return out[:20]


def main():
    if "--sync" in sys.argv:
        print("S3 sync (read-only download)...")
        subprocess.run(S3_SYNC, check=True)

    execs, candidates, decisions, p_out, p_sig, daily, skips = read_audit()
    pstats = paper_stats(p_out)
    journal = parse_dziennik()
    lessons = parse_lekcje()

    # realne R z dziennika (netto/risk $3); ujemne = strata
    real_r = [round(t["netto_usdt"] / RISK_USD, 2) for t in journal
              if t["netto_usdt"] is not None]
    real_pnl = round(sum(t["netto_usdt"] or 0 for t in journal), 2)

    # funnel: ostatnie 14 dni
    days = sorted(daily.keys())[-14:]
    funnel_daily = []
    for d in days:
        c = daily[d]
        blocked = sum(v for k, v in c.items() if k.startswith("skip_"))
        funnel_daily.append({
            "day": d,
            "watch": c.get("watch", 0) + c.get("context_warning", 0),
            "blocked": blocked,
            "paper_signals": c.get("paper_signal", 0),
            "executed": c.get("executed", 0),
        })

    skip_breakdown = [
        {"key": k, "label": SKIP_LABELS.get(k, k), "n": v}
        for k, v in skips.most_common()
    ]

    data = {
        "meta": {
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "audit_days": len(daily),
            "audit_range": [min(daily), max(daily)] if daily else None,
            "risk_usd": RISK_USD,
            "sources": {
                "audit": "S3 trading-scanner-state-098456445101/v6_1_weex_real/audit/",
                "journal": "trading/dane/dziennik.md",
                "lessons": "trading/dane/lekcje.md",
            },
            "caveat": "Audit S3 miesza rekordy paper i real (runbook). Rozliczenia realne: dziennik.md + konto Gate.",
        },
        "real": {
            "executions": execs,
            "closed_n": len(real_r),
            "closed_pnl_usdt": real_pnl,
            "r_list": real_r,
            "bootstrap": bootstrap_ci(real_r),
        },
        "paper": pstats,
        "paper_bootstrap": bootstrap_ci(pstats["r_list"]),
        "decisions": decisions,
        "funnel_daily": funnel_daily,
        "skip_breakdown": skip_breakdown,
        "journal": journal,
        "lessons": lessons,
    }
    # r_list w paper zbędne w outpucie po policzeniu bootstrap
    data["paper"] = {k: v for k, v in pstats.items() if k != "r_list"}

    os.makedirs(os.path.dirname(OUT_JSON), exist_ok=True)
    write_atomic(OUT_JSON, json.dumps(data, ensure_ascii=False, indent=1))
    write_atomic(OUT_JS, "window.DASHBOARD_DATA = " + json.dumps(data, ensure_ascii=False) + ";")
    print(f"OK: {OUT_JS}")
    print(f"  audit: {sum(sum(c.values()) for c in daily.values())} rekordów, {len(daily)} dni")
    print(f"  real executions (audit): {len(execs)} | dziennik: {len(journal)} wpisów")
    print(f"  paper outcomes: {pstats['n']} (WR {pstats['wr']}%)")


if __name__ == "__main__":
    main()
