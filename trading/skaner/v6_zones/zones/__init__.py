"""Zone detection modules for v6.0.

Each module produces a DataFrame of zones with columns:
  - ts_formed:  when the zone was created
  - type:       'bull' or 'bear' (LONG support / SHORT resistance)
  - top:        upper price boundary
  - bottom:     lower price boundary
  - source:     'order_block' / 'vwap_d' / 'fibo_618' / etc.
  - strength:   0..1 score
  - mitigated:  bool, True if zone was tested through (invalidated)
"""
