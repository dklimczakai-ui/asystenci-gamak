"""Gate zone-based trading package.

Aktywne entrypointy produkcyjne:
  - real_trader_weex: realny Gate trader (nazwa modułu jest historyczna),
  - of_state_writer: dynamiczny publiczny Gate order flow,
  - crowding_poller: publiczne dane funding/OI dla shadow-systemu,
  - shadow_evaluator: ewaluacja bez ścieżki składania zleceń.

Moduły ``backtest_*``, ``analyze_trades``, ``aggtrades_fetcher`` oraz
``orderflow_offline`` służą wyłącznie do badań lokalnych. Produkcyjny koszyk
rynków pochodzi z ``market_universe`` i nie korzysta ze stałej ``SYMBOLS``.
"""

VERSION = "0.1.0-alpha"

# Historyczny domyślny koszyk używany wyłącznie przez stare backtesty.
SYMBOLS = ["BTC", "SOL", "SUI", "TON", "AVAX", "HYPE", "PENDLE", "ONDO"]

# Historyczny zakres lokalnego datasetu Binance aggTrades.
AGGTRADES_SYMBOLS = ["BTC", "SOL", "AVAX", "ONDO"]
