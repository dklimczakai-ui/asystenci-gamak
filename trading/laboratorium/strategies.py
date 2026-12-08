"""Existing five hypotheses; exact BTC timestamp alignment."""
from typing import Callable
import pandas as pd

def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    close = out["close"]
    high = out["high"]
    low = out["low"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [
            high - low,
            (high - prev_close).abs(),
            (low - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    out["atr14"] = tr.rolling(14).mean()
    for n in (20, 50, 100, 200):
        out[f"ema{n}"] = close.ewm(span=n, adjust=False).mean()
    out["vol20"] = out["volume"].rolling(20).mean()
    out["hi20"] = high.shift(1).rolling(20).max()
    out["lo20"] = low.shift(1).rolling(20).min()
    out["hi50"] = high.shift(1).rolling(50).max()
    out["lo50"] = low.shift(1).rolling(50).min()
    out["ret20"] = close / close.shift(20) - 1
    out["range_pct"] = (high - low) / close
    out["range20"] = out["range_pct"].rolling(20).mean()
    out["range20_q25_120"] = out["range20"].rolling(120).quantile(0.25)
    return out


def align_btc_regime(df: pd.DataFrame, btc: pd.DataFrame) -> pd.DataFrame:
    regime = btc[["ts", "close", "ema200", "ema50", "ret20"]].rename(
        columns={
            "close": "btc_close",
            "ema200": "btc_ema200",
            "ema50": "btc_ema50",
            "ret20": "btc_ret20",
        }
    )
    merged = pd.merge_asof(df.sort_values("ts"), regime.sort_values("ts"), on="ts", direction="backward", tolerance=pd.Timedelta(0))
    merged["btc_bull"] = (merged["btc_close"] > merged["btc_ema200"]) & (merged["btc_ret20"] > 0)
    merged["btc_bear"] = (merged["btc_close"] < merged["btc_ema200"]) & (merged["btc_ret20"] < 0)
    return merged


def signal_trend_pullback(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    if row["close"] > row["ema200"] and row["ema50"] > row["ema200"] and row["low"] <= row["ema20"] < row["close"]:
        if bool(row.get("btc_bull", True)):
            return "LONG"
    if row["close"] < row["ema200"] and row["ema50"] < row["ema200"] and row["high"] >= row["ema20"] > row["close"]:
        if bool(row.get("btc_bear", True)):
            return "SHORT"
    return None


def signal_breakout(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    vol_ok = row["volume"] > row["vol20"] * 1.2
    if vol_ok and row["close"] > row["hi20"] and row["close"] > row["ema50"]:
        if bool(row.get("btc_bull", True)):
            return "LONG"
    if vol_ok and row["close"] < row["lo20"] and row["close"] < row["ema50"]:
        if bool(row.get("btc_bear", True)):
            return "SHORT"
    return None


def signal_squeeze_breakout(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    prev = df.iloc[i - 1]
    squeeze = prev["range20"] < prev["range20_q25_120"]
    expansion = row["range_pct"] > row["range20"] * 1.4 and row["volume"] > row["vol20"] * 1.1
    if squeeze and expansion and row["close"] > row["hi20"] and bool(row.get("btc_bull", True)):
        return "LONG"
    if squeeze and expansion and row["close"] < row["lo20"] and bool(row.get("btc_bear", True)):
        return "SHORT"
    return None


def signal_liquidity_sweep(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    body_up = row["close"] > row["open"]
    body_down = row["close"] < row["open"]
    if row["low"] < row["lo20"] and row["close"] > row["lo20"] and body_up:
        if row["close"] > row["ema200"] or bool(row.get("btc_bull", True)):
            return "LONG"
    if row["high"] > row["hi20"] and row["close"] < row["hi20"] and body_down:
        if row["close"] < row["ema200"] or bool(row.get("btc_bear", True)):
            return "SHORT"
    return None


def signal_mean_reversion_extreme(df: pd.DataFrame, i: int) -> str | None:
    row = df.iloc[i]
    z = (row["close"] - row["ema50"]) / row["atr14"]
    if z < -2.5 and row["close"] > row["ema200"] and bool(row.get("btc_bull", True)):
        return "LONG"
    if z > 2.5 and row["close"] < row["ema200"] and bool(row.get("btc_bear", True)):
        return "SHORT"
    return None


STRATEGIES: dict[str, Callable[[pd.DataFrame, int], str | None]] = {
    "trend_pullback": signal_trend_pullback,
    "breakout_volume": signal_breakout,
    "squeeze_breakout": signal_squeeze_breakout,
    "liquidity_sweep": signal_liquidity_sweep,
    "mean_reversion_extreme": signal_mean_reversion_extreme,
}


