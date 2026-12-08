"""Smart Money Lab.

Research-only radar for a different edge source:
- public Hyperliquid wallet positions/fills,
- Binance futures open interest and funding context,
- consensus scoring by symbol and side.

No execution. No secrets. Wallet addresses are public inputs.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import requests


HYPERLIQUID_INFO_URL = "https://api.hyperliquid.xyz/info"
BINANCE_FAPI_URL = "https://fapi.binance.com"


@dataclass
class WatchedWallet:
    name: str
    address: str
    weight: float = 1.0
    min_account_value: float = 0.0


@dataclass
class WalletPosition:
    wallet: str
    address: str
    weight: float
    account_value: float
    coin: str
    side: str
    size: float
    entry_px: float | None
    position_value: float
    unrealized_pnl: float | None
    return_on_equity: float | None
    liquidation_px: float | None


def _post_json(url: str, payload: dict[str, Any], timeout: int = 15) -> Any:
    response = requests.post(url, json=payload, timeout=timeout)
    response.raise_for_status()
    return response.json()


def _get_json(url: str, params: dict[str, Any], timeout: int = 15) -> Any:
    response = requests.get(url, params=params, timeout=timeout)
    response.raise_for_status()
    return response.json()


def load_wallets(path: Path) -> list[WatchedWallet]:
    data = json.loads(path.read_text(encoding="utf-8"))
    wallets = data.get("wallets", data if isinstance(data, list) else [])
    out: list[WatchedWallet] = []
    for item in wallets:
        out.append(
            WatchedWallet(
                name=str(item.get("name") or item.get("address")),
                address=str(item["address"]),
                weight=float(item.get("weight", 1.0)),
                min_account_value=float(item.get("min_account_value", 0.0)),
            )
        )
    return out


def fetch_hyperliquid_state(wallet: WatchedWallet) -> dict[str, Any]:
    return _post_json(
        HYPERLIQUID_INFO_URL,
        {"type": "clearinghouseState", "user": wallet.address},
    )


def parse_positions(wallet: WatchedWallet, state: dict[str, Any]) -> list[WalletPosition]:
    margin = state.get("marginSummary") or state.get("crossMarginSummary") or {}
    account_value = _float(margin.get("accountValue")) or 0.0
    if account_value < wallet.min_account_value:
        return []

    positions: list[WalletPosition] = []
    for raw in state.get("assetPositions") or []:
        pos = raw.get("position") or raw
        coin = str(pos.get("coin") or "")
        size = _float(pos.get("szi")) or 0.0
        if not coin or size == 0:
            continue
        position_value = abs(_float(pos.get("positionValue")) or 0.0)
        side = "LONG" if size > 0 else "SHORT"
        positions.append(
            WalletPosition(
                wallet=wallet.name,
                address=wallet.address,
                weight=wallet.weight,
                account_value=account_value,
                coin=coin,
                side=side,
                size=size,
                entry_px=_float(pos.get("entryPx")),
                position_value=position_value,
                unrealized_pnl=_float(pos.get("unrealizedPnl")),
                return_on_equity=_float(pos.get("returnOnEquity")),
                liquidation_px=_float(pos.get("liquidationPx")),
            )
        )
    return positions


def fetch_binance_context(symbols: list[str]) -> dict[str, dict[str, Any]]:
    context: dict[str, dict[str, Any]] = {}
    for coin in symbols:
        symbol = f"{coin.upper()}USDT"
        item: dict[str, Any] = {"symbol": symbol}
        try:
            oi = _get_json(f"{BINANCE_FAPI_URL}/fapi/v1/openInterest", {"symbol": symbol})
            item["open_interest"] = _float(oi.get("openInterest"))
            item["open_interest_time"] = oi.get("time")
        except Exception as exc:
            item["open_interest_error"] = str(exc)
        try:
            funding = _get_json(f"{BINANCE_FAPI_URL}/fapi/v1/fundingRate", {"symbol": symbol, "limit": 3})
            if funding:
                last = funding[-1]
                item["funding_rate"] = _float(last.get("fundingRate"))
                item["funding_time"] = last.get("fundingTime")
                item["mark_price"] = _float(last.get("markPrice"))
        except Exception as exc:
            item["funding_error"] = str(exc)
        context[coin.upper()] = item
        time.sleep(0.15)
    return context


def build_consensus(
    positions: list[WalletPosition],
    context: dict[str, dict[str, Any]],
    min_wallets: int,
) -> list[dict[str, Any]]:
    by_coin: dict[str, list[WalletPosition]] = {}
    for pos in positions:
        by_coin.setdefault(pos.coin.upper(), []).append(pos)

    rows: list[dict[str, Any]] = []
    for coin, items in by_coin.items():
        long_items = [p for p in items if p.side == "LONG"]
        short_items = [p for p in items if p.side == "SHORT"]
        long_score = sum(p.weight * _position_weight(p) for p in long_items)
        short_score = sum(p.weight * _position_weight(p) for p in short_items)
        net_score = long_score - short_score
        side = "LONG" if net_score > 0 else "SHORT"
        aligned = long_items if side == "LONG" else short_items
        opposed = short_items if side == "LONG" else long_items
        c = context.get(coin, {})
        funding = _float(c.get("funding_rate"))
        penalty = _funding_penalty(side, funding)
        conviction = abs(net_score) - penalty
        status = "WATCH"
        if len(aligned) >= min_wallets and conviction >= 2.0:
            status = "CANDIDATE"
        if len(opposed) > 0 and len(opposed) / max(1, len(items)) >= 0.4:
            status = "CONFLICT"

        rows.append(
            {
                "coin": coin,
                "side": side,
                "status": status,
                "wallets_total": len(items),
                "wallets_aligned": len(aligned),
                "wallets_opposed": len(opposed),
                "long_score": round(long_score, 4),
                "short_score": round(short_score, 4),
                "net_score": round(net_score, 4),
                "conviction": round(conviction, 4),
                "aligned_notional": round(sum(p.position_value for p in aligned), 2),
                "opposed_notional": round(sum(p.position_value for p in opposed), 2),
                "funding_rate": funding,
                "open_interest": c.get("open_interest"),
                "mark_price": c.get("mark_price"),
            }
        )
    return sorted(rows, key=lambda r: (r["status"] == "CANDIDATE", abs(float(r["conviction"]))), reverse=True)


def _position_weight(pos: WalletPosition) -> float:
    if pos.account_value <= 0:
        return 1.0
    exposure = min(3.0, pos.position_value / pos.account_value)
    pnl_boost = 0.0
    if pos.return_on_equity is not None:
        pnl_boost = max(-0.5, min(0.5, pos.return_on_equity))
    return max(0.25, 1.0 + exposure + pnl_boost)


def _funding_penalty(side: str, funding: float | None) -> float:
    if funding is None:
        return 0.0
    if side == "LONG" and funding > 0.0005:
        return min(1.5, funding * 1000)
    if side == "SHORT" and funding < -0.0005:
        return min(1.5, abs(funding) * 1000)
    return 0.0


def _float(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = sorted({key for row in rows for key in row.keys()})
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Research smart-money consensus without execution.")
    parser.add_argument("--wallets", required=True, help="JSON file with public Hyperliquid wallet addresses")
    parser.add_argument("--symbols", default="BTC,ETH,SOL,HYPE,AVAX,ONDO,SUI", help="Comma-separated coins")
    parser.add_argument("--out-dir", default="materialy/raporty/smart_money_lab", help="Output directory")
    parser.add_argument("--min-wallets", type=int, default=2, help="Minimum aligned wallets for CANDIDATE")
    parser.add_argument("--skip-binance", action="store_true", help="Skip Binance OI/funding context")
    args = parser.parse_args()

    wallets = load_wallets(Path(args.wallets))
    positions: list[WalletPosition] = []
    for wallet in wallets:
        state = fetch_hyperliquid_state(wallet)
        positions.extend(parse_positions(wallet, state))
        time.sleep(0.25)

    symbols = [s.strip().upper() for s in args.symbols.split(",") if s.strip()]
    context = {} if args.skip_binance else fetch_binance_context(symbols)
    rows = build_consensus(positions, context, min_wallets=args.min_wallets)

    out_dir = Path(args.out_dir)
    write_csv(out_dir / "positions.csv", [p.__dict__ for p in positions])
    write_csv(out_dir / "consensus.csv", rows)
    (out_dir / "context.json").write_text(json.dumps(context, indent=2, sort_keys=True), encoding="utf-8")

    print(f"wallets={len(wallets)} positions={len(positions)} consensus_rows={len(rows)}")
    for row in rows[:20]:
        print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
