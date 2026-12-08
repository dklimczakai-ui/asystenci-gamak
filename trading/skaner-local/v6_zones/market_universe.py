"""Dynamiczny, płynny koszyk kontraktów Gate dla realnego skanera.

Moduł rozdziela dwie niezależne decyzje:
1. które rynki warto skanować,
2. ile pozycji wolno jednocześnie otworzyć (to nadal kontroluje executor).

Universe powstaje wyłącznie z publicznych danych Gate/CCXT. Stan jest zapisywany
atomowo, ponieważ czyta go również persistent order-flow writer.
"""
from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


DEFAULT_STATE_PATH = Path("/opt/scanner/state/v61_gate_universe.json")
DEFAULT_MEME_SYMBOLS = (
    "1000BONK", "1000FLOKI", "1000PEPE", "1000SHIB", "BOME", "BONK",
    "BRETT", "DOGE", "FARTCOIN", "FLOKI", "GOAT", "MEW", "MOG",
    "NEIRO", "PEPE", "PNUT", "POPCAT", "SHIB", "TRUMP", "TURBO", "WIF",
)


def _float(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return result if result == result else default
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _csv_set(value: str) -> set[str]:
    return {item.strip().upper() for item in value.split(",") if item.strip()}


@dataclass(frozen=True)
class UniversePolicy:
    min_quote_volume_usdt: float = 5_000_000.0
    max_spread_bps: float = 5.0
    min_age_days: int = 90
    max_symbols: int = 30
    min_symbols: int = 5
    refresh_seconds: int = 15 * 60
    orderflow_watch_ttl_seconds: int = 30 * 60
    orderflow_max_symbols: int = 12
    excluded_symbols: tuple[str, ...] = ()
    meme_symbols: tuple[str, ...] = DEFAULT_MEME_SYMBOLS
    btc_meme_block_change_pct: float = -5.0


def policy_from_env() -> UniversePolicy:
    excluded = tuple(sorted(_csv_set(os.getenv("V61_UNIVERSE_EXCLUDE", ""))))
    meme_symbols = tuple(sorted(_csv_set(os.getenv("V61_UNIVERSE_MEME_SYMBOLS", ",".join(DEFAULT_MEME_SYMBOLS)))))
    return UniversePolicy(
        min_quote_volume_usdt=float(os.getenv("V61_UNIVERSE_MIN_VOLUME_USDT", "5000000")),
        max_spread_bps=float(os.getenv("V61_UNIVERSE_MAX_SPREAD_BPS", "5")),
        min_age_days=int(os.getenv("V61_UNIVERSE_MIN_AGE_DAYS", "90")),
        max_symbols=int(os.getenv("V61_UNIVERSE_MAX_SYMBOLS", "30")),
        min_symbols=int(os.getenv("V61_UNIVERSE_MIN_SYMBOLS", "5")),
        refresh_seconds=int(os.getenv("V61_UNIVERSE_REFRESH_SEC", "900")),
        orderflow_watch_ttl_seconds=int(os.getenv("V61_OF_WATCH_TTL_SEC", "1800")),
        orderflow_max_symbols=int(os.getenv("V61_OF_MAX_SYMBOLS", "12")),
        excluded_symbols=excluded,
        meme_symbols=meme_symbols,
        btc_meme_block_change_pct=float(os.getenv("V61_BTC_MEME_BLOCK_CHANGE_PCT", "-5")),
    )


def _market_iter(markets: Any) -> Iterable[dict]:
    if isinstance(markets, dict):
        return markets.values()
    return markets or []


def _ticker_for_market(tickers: dict, market: dict) -> dict:
    return (
        tickers.get(market.get("symbol"))
        or tickers.get(market.get("id"))
        or {}
    )


def build_universe(
    markets: Any,
    tickers: dict,
    policy: UniversePolicy,
    *,
    now_ts: int | None = None,
) -> dict:
    """Filtruje i rankuje rynki. Funkcja jest czysta i łatwa do testowania."""
    now_ts = int(now_ts or time.time())
    min_launch_ts = now_ts - policy.min_age_days * 86_400
    excluded = set(policy.excluded_symbols)
    meme_symbols = set(policy.meme_symbols)
    rejected: dict[str, int] = {}
    eligible: list[dict] = []

    btc_change_pct: float | None = None
    for btc_market in _market_iter(markets):
        if str(btc_market.get("base") or "").upper() != "BTC" or btc_market.get("swap") is not True:
            continue
        btc_ticker = _ticker_for_market(tickers, btc_market)
        btc_info = btc_ticker.get("info") or {}
        raw_change = btc_ticker.get("percentage")
        if raw_change is None:
            raw_change = btc_info.get("change_percentage")
        if raw_change is not None:
            btc_change_pct = _float(raw_change)
        break

    def reject(reason: str) -> None:
        rejected[reason] = rejected.get(reason, 0) + 1

    for market in _market_iter(markets):
        info = market.get("info") or {}
        symbol = str(market.get("base") or "").upper()
        contract = str(market.get("id") or info.get("name") or "").upper()
        pair = str(market.get("symbol") or "")

        if not symbol or not contract or not pair:
            reject("missing_identity")
            continue
        if symbol in excluded or contract in excluded:
            reject("excluded")
            continue
        if symbol in meme_symbols and (
            btc_change_pct is None or btc_change_pct <= policy.btc_meme_block_change_pct
        ):
            reject("meme_btc_selloff_or_unknown")
            continue
        if market.get("swap") is not True:
            reject("not_swap")
            continue
        if market.get("linear") is False:
            reject("not_linear")
            continue
        if str(market.get("quote") or "").upper() != "USDT" or str(market.get("settle") or "").upper() != "USDT":
            reject("not_usdt")
            continue
        if market.get("active") is False or str(info.get("status") or "trading").lower() != "trading":
            reject("not_trading")
            continue

        # Gate oznacza akcje/metale/towary w contract_type. Pusty typ to krypto.
        if str(info.get("contract_type") or "").strip():
            reject("non_crypto_contract")
            continue

        launch_ts = _int(info.get("launch_time") or info.get("create_time"))
        if launch_ts <= 0 or launch_ts > min_launch_ts:
            reject("too_new_or_unknown_age")
            continue

        ticker = _ticker_for_market(tickers, market)
        ticker_info = ticker.get("info") or {}
        quote_volume = _float(
            ticker.get("quoteVolume")
            or ticker_info.get("volume_24h_quote")
            or ticker_info.get("volume_24h_usd")
        )
        if quote_volume < policy.min_quote_volume_usdt:
            reject("low_volume")
            continue

        bid = _float(ticker.get("bid") or ticker_info.get("highest_bid"))
        ask = _float(ticker.get("ask") or ticker_info.get("lowest_ask"))
        last = _float(ticker.get("last") or ticker.get("close") or ticker_info.get("last"))
        if bid <= 0 or ask <= 0 or ask < bid or last <= 0:
            reject("bad_ticker")
            continue
        mid = (bid + ask) / 2
        spread_bps = (ask - bid) / mid * 10_000
        if spread_bps > policy.max_spread_bps:
            reject("wide_spread")
            continue

        contract_size = _float(market.get("contractSize") or info.get("quanto_multiplier"), 1.0)
        if contract_size <= 0:
            reject("bad_contract_size")
            continue

        eligible.append({
            "symbol": symbol,
            "pair": pair,
            "contract": contract,
            "contract_size": contract_size,
            "quote_volume_24h": round(quote_volume, 2),
            "spread_bps": round(spread_bps, 4),
            "last": last,
            "launch_time": launch_ts,
            "age_days": int((now_ts - launch_ts) / 86_400),
        })

    eligible.sort(key=lambda row: (-row["quote_volume_24h"], row["spread_bps"], row["symbol"]))
    selected = eligible[: max(policy.max_symbols, 0)]
    for rank, row in enumerate(selected, start=1):
        row["liquidity_rank"] = rank

    return {
        "updated_at": datetime.fromtimestamp(now_ts, timezone.utc).isoformat(),
        "updated_ts": now_ts,
        "source": "gate_public_markets_tickers",
        "market_context": {"btc_change_pct_24h": btc_change_pct},
        "policy": asdict(policy),
        "eligible_count": len(eligible),
        "selected": selected,
        "rejected": rejected,
    }


def load_state(path: Path = DEFAULT_STATE_PATH) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def save_state(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def discover_universe(exchange, policy: UniversePolicy, path: Path = DEFAULT_STATE_PATH, *, now_ts: int | None = None) -> dict:
    now_ts = int(now_ts or time.time())
    exchange.load_markets()
    tickers = exchange.fetch_tickers()
    state = build_universe(exchange.markets, tickers, policy, now_ts=now_ts)
    if len(state["selected"]) < policy.min_symbols:
        raise RuntimeError(f"universe_too_small: {len(state['selected'])} < {policy.min_symbols}")

    previous = load_state(path)
    state["orderflow_watch"] = previous.get("orderflow_watch", [])
    save_state(path, state)
    return state


def _legacy_fallback() -> list[dict]:
    return [
        {"symbol": "SOL", "pair": "SOL/USDT:USDT", "contract": "SOL_USDT", "contract_size": 1.0, "liquidity_rank": 1},
        {"symbol": "AVAX", "pair": "AVAX/USDT:USDT", "contract": "AVAX_USDT", "contract_size": 1.0, "liquidity_rank": 2},
    ]


def resolve_universe(exchange, policy: UniversePolicy, path: Path = DEFAULT_STATE_PATH, *, now_ts: int | None = None) -> tuple[list[dict], dict]:
    """Zwraca świeży koszyk; przy awarii używa ostatniego dobrego stanu lub legacy 2."""
    now_ts = int(now_ts or time.time())
    cached = load_state(path)
    cached_ts = _int(cached.get("updated_ts"))
    cached_selected = cached.get("selected") if isinstance(cached.get("selected"), list) else []
    if cached_selected and now_ts - cached_ts <= policy.refresh_seconds:
        return cached_selected, {"source": "cache", "age_sec": max(0, now_ts - cached_ts), "error": ""}

    try:
        refreshed = discover_universe(exchange, policy, path, now_ts=now_ts)
        return refreshed["selected"], {"source": "gate", "age_sec": 0, "error": ""}
    except Exception as exc:
        if cached_selected:
            return cached_selected, {
                "source": "stale_cache",
                "age_sec": max(0, now_ts - cached_ts),
                "error": str(exc),
            }
        return _legacy_fallback(), {"source": "legacy_fallback", "age_sec": 0, "error": str(exc)}


def update_orderflow_watch(
    path: Path,
    symbols: Iterable[str],
    policy: UniversePolicy,
    *,
    now_ts: int | None = None,
) -> list[dict]:
    """Utrzymuje ciepły Gate OF tylko dla symboli, które są blisko aktywnej strefy."""
    now_ts = int(now_ts or time.time())
    state = load_state(path)
    selected = state.get("selected") if isinstance(state.get("selected"), list) else []
    by_symbol = {str(row.get("symbol") or "").upper(): row for row in selected}
    watch_by_symbol: dict[str, dict] = {}

    for row in state.get("orderflow_watch", []) if isinstance(state.get("orderflow_watch"), list) else []:
        symbol = str(row.get("symbol") or "").upper()
        if symbol in by_symbol and _int(row.get("expires_ts")) > now_ts:
            watch_by_symbol[symbol] = dict(row)

    for raw_symbol in symbols:
        symbol = str(raw_symbol or "").upper()
        market = by_symbol.get(symbol)
        if not market:
            continue
        watch_by_symbol[symbol] = {
            "symbol": symbol,
            "contract": market["contract"],
            "contract_size": market.get("contract_size", 1.0),
            "liquidity_rank": market.get("liquidity_rank", 9999),
            "expires_ts": now_ts + policy.orderflow_watch_ttl_seconds,
        }

    watch = sorted(
        watch_by_symbol.values(),
        key=lambda row: (row.get("liquidity_rank", 9999), row.get("symbol", "")),
    )[: policy.orderflow_max_symbols]
    state["orderflow_watch"] = watch
    state["orderflow_watch_updated_ts"] = now_ts
    if state:
        save_state(path, state)
    return watch


def load_orderflow_watch(path: Path = DEFAULT_STATE_PATH) -> list[dict]:
    state = load_state(path)
    watch = state.get("orderflow_watch")
    if isinstance(watch, list) and watch:
        return watch
    return _legacy_fallback()
