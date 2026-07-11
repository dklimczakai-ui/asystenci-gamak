"""crowding_poller.py — warstwa CROWDING (R1) dla strategii Sweep & Reclaim v1.1.

Poller publicznych endpointów Gate v4 (bez auth, bez kluczy, bez R1):
  - contract_stats  → OI (kontrakty) + lsr_taker + likwidacje (szereg 1h)
  - funding_rate    → historia settled funding → percentyl 30d
  - tickers         → funding now / indicative
  - contracts/{c}   → quanto_multiplier (contract_size) + funding_interval

Mirror architektury OF (of_state_writer.py): poller PISZE, silniki A/C tylko CZYTAJĄ snapshot.
Różnica vs OF: crowding wymaga persystencji (OI history 20d) → dodatkowy plik _hist/{SYM}.json.

Uruchomienie (systemd timer oneshot, OnCalendar=*-*-* *:00:00 — co godzinę):
    python3.11 -m v6_zones.crowding_poller            # poll SOL + AVAX
    python3.11 crowding_poller.py SOL                 # pojedynczy symbol

Ścieżki stanu przez env (test lokalny bez EC2):
    CROWDING_STATE_DIR   (default /opt/scanner/state/crowding)

Spec: trading/dane/strategie/2026-07-06_fable5_sweep_reclaim_projekt.md §15.
Nazwy pól Gate zweryfikowane z modeli SDK gateapi-python (ContractStat/FuturesTicker/
FundingRateRecord/Contract) + potwierdzone realnym callem publicznego API 2026-07-06.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = "https://api.gateio.ws/api/v4"
SYMBOLS = {"SOL": "SOL_USDT", "AVAX": "AVAX_USDT"}

STATE_DIR = Path(os.getenv("CROWDING_STATE_DIR", "/opt/scanner/state/crowding"))
HIST_DIR = STATE_DIR / "_hist"

# --- okna / higiena (STRUKTURALNE — nie strojone) ---
OI_KEEP_H = 24 * 25          # ring buffer OI: 25 dni godzinowych (>20d z zapasem)
OI_WINDOW_H = 24 * 20        # okno liczenia mean = 20 dni
FUND_WINDOW_S = 30 * 86400   # okno percentyla funding = 30 dni
FUND_MIN_N = 30              # min. liczność funding do percentyla
OI_MIN_H = 120              # min. godzin OI do "ufnego" oi_vs_mean (5 dni)


def _get(path: str, params: dict | None = None):
    """GET publiczny endpoint Gate v4. urllib (stdlib) — zero zależności."""
    url = f"{BASE}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def _atomic(path: Path, obj: dict):
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(obj, default=str))
    tmp.replace(path)


def _pctile(values, cur) -> float:
    """Udział próbek <= cur, w [0,1]."""
    return sum(1 for x in values if x <= cur) / len(values)


def compute_snapshot(base_sym, latest_stat, hist, funding_now, funding_indic) -> dict:
    now_s = int(time.time())

    # (1) funding_pctile_30d — percentyl bieżącego settled funding w oknie 30d
    fr = [x["r"] for x in hist["funding"]]
    if len(fr) >= FUND_MIN_N:
        cur_f = fr[-1]                        # ostatni settled (nie indicative — spójność z rozkładem)
        funding_pctile_30d = round(_pctile(fr, cur_f), 4)
    else:
        funding_pctile_30d = None            # za mało historii → nie bramkuj, tylko loguj

    # (2) oi_vs_mean_20d — OI w KONTRAKTACH (price-neutral) vs średnia 20d
    oi_series = [x["oi"] for x in hist["oi"] if x["ts"] >= latest_stat["time"] - OI_WINDOW_H * 3600]
    oi_hist_hours = len(oi_series)
    cur_oi = latest_stat["open_interest"]
    if oi_hist_hours >= 2:
        mean_oi = sum(oi_series) / oi_hist_hours
        oi_vs_mean_20d = round(cur_oi / mean_oi - 1.0, 4) if mean_oi > 0 else None
    else:
        oi_vs_mean_20d = None

    # (3) lsr_taker — passthrough (już jest ratio); neutral = 1.0
    lsr_taker = latest_stat["lsr_taker"]

    return {
        "symbol": base_sym,
        "connection_ok": True,
        "freshness_sec": now_s - latest_stat["time"],      # wiek najnowszego punktu contract_stats
        "funding_pctile_30d": funding_pctile_30d,          # None|0..1
        "funding_now": round(funding_now, 8),
        "funding_indic": round(funding_indic, 8),
        "funding_hist_n": len(fr),
        "oi_vs_mean_20d": oi_vs_mean_20d,                  # None|float
        "oi_now_contracts": cur_oi,
        "oi_hist_hours": oi_hist_hours,                    # confidence okna 20d (rośnie do 480)
        "oi_sufficient": oi_hist_hours >= OI_MIN_H,        # bool: czy okno ufne
        "lsr_taker": lsr_taker,
        "lsr_account": latest_stat.get("lsr_account"),
        "top_lsr_account": latest_stat.get("top_lsr_account"),
        "top_lsr_size": latest_stat.get("top_lsr_size"),
        "long_liq_usd": latest_stat.get("long_liq_usd"),
        "short_liq_usd": latest_stat.get("short_liq_usd"),
    }


def poll_symbol(base_sym: str, contract: str) -> dict:
    HIST_DIR.mkdir(parents=True, exist_ok=True)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    hist_path = HIST_DIR / f"{base_sym}.json"
    hist = json.loads(hist_path.read_text()) if hist_path.exists() else {"oi": [], "funding": []}
    try:
        # --- E1 contract_stats (OI, lsr, likwidacje) ---
        seed = len(hist["oi"]) == 0
        stats = _get("/futures/usdt/contract_stats",
                     {"contract": contract, "interval": "1h", "limit": 100 if seed else 2})
        stats.sort(key=lambda x: x["time"])          # CHECK #2: kolejność NIE gwarantowana → sort + [-1]
        latest = stats[-1]
        if seed:                                      # bootstrap OI history jednym callem (~100h)
            hist["oi"] = [{"ts": s["time"], "oi": s["open_interest"]} for s in stats]
        else:                                         # dopisz najnowszy jeśli nowa godzina
            if not hist["oi"] or latest["time"] > hist["oi"][-1]["ts"]:
                hist["oi"].append({"ts": latest["time"], "oi": latest["open_interest"]})
        cutoff_oi = latest["time"] - OI_KEEP_H * 3600
        hist["oi"] = [x for x in hist["oi"] if x["ts"] >= cutoff_oi]

        # --- E2 funding_rate history (settled) ---
        fr = _get("/futures/usdt/funding_rate", {"contract": contract, "limit": 200})
        fr.sort(key=lambda x: x["t"])
        now_s = int(time.time())
        hist["funding"] = [{"ts": x["t"], "r": float(x["r"])}
                           for x in fr if x["t"] >= now_s - FUND_WINDOW_S]

        # --- E3 ticker (funding now / indicative) ---
        tick = _get("/futures/usdt/tickers", {"contract": contract})[0]
        funding_now = float(tick["funding_rate"])
        funding_indic = float(tick["funding_rate_indicative"])

        snap = compute_snapshot(base_sym, latest, hist, funding_now, funding_indic)
    except Exception as e:  # noqa: BLE001 — poller nie może wywalić timera; snapshot degraded
        snap = {"symbol": base_sym, "connection_ok": False, "error": str(e)}

    snap["ts"] = datetime.now(timezone.utc).isoformat()
    snap["ts_ms"] = int(time.time() * 1000)
    hist_path.write_text(json.dumps(hist))
    _atomic(STATE_DIR / f"{base_sym}.json", snap)
    return snap


def read_crowding(base_sym: str, max_age_sec: int = 5400) -> dict | None:
    """Reader dla silników A/C (1:1 jak reader OF). 90 min = 1h poll + bufor.
    W SHADOW crowding NIE bramkuje — stale/None traktuj jak brak, nie blokuj."""
    p = STATE_DIR / f"{base_sym}.json"
    if not p.exists():
        return None
    cr = json.loads(p.read_text())
    if not cr.get("connection_ok"):
        return None
    age = (int(time.time() * 1000) - cr.get("ts_ms", 0)) / 1000
    if age > max_age_sec:
        return None
    return cr


def main(argv):
    syms = {a.upper(): SYMBOLS[a.upper()] for a in argv} if argv else SYMBOLS
    for base_sym, contract in syms.items():
        snap = poll_symbol(base_sym, contract)
        if snap.get("connection_ok"):
            print(f"[{base_sym}] OK  funding_pctile_30d={snap['funding_pctile_30d']} "
                  f"funding_now={snap['funding_now']:.7f} oi_vs_mean_20d={snap['oi_vs_mean_20d']} "
                  f"oi_hist_h={snap['oi_hist_hours']} oi_suff={snap['oi_sufficient']} "
                  f"lsr_taker={snap['lsr_taker']} fresh={snap['freshness_sec']}s")
        else:
            print(f"[{base_sym}] DEGRADED — {snap.get('error')}")


if __name__ == "__main__":
    main(sys.argv[1:])
