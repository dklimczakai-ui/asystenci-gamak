"""Testy agregacji order flow (bez sieci). python -B -m unittest -v test_of"""
import unittest

import numpy as np
import pandas as pd

import of_archiwum as A

D = 1_794_268_800  # 10.11.2026 00:00 UTC


def trades(rows):
    return pd.DataFrame(rows, columns=["timestamp", "side", "size", "price", "foreignNotional"])


class TestOF(unittest.TestCase):
    def test_swieca_i_delta(self):
        tr = trades([(D + 1.0, "Buy", 2, 100, 200), (D + 2.0, "Sell", 1, 99, 99),
                     (D + 59.9, "Buy", 1, 101, 101), (D + 61.0, "Sell", 3, 98, 294)])
        b = A.aggregate(tr).set_index("t")
        m0 = b.loc[D]
        self.assertEqual((m0.open, m0.high, m0.low, m0.close), (100, 101, 99, 101))
        self.assertEqual(m0.delta, 2)          # 3 kupione − 1 sprzedane
        self.assertEqual(m0.delta_usd, 202)
        self.assertEqual(b.loc[D + 60].delta, -3)

    def test_zlecenie_agresora_z_wielu_transakcji(self):
        # jedno zlecenie rynkowe 120k rozbite na 3 transakcje o tym samym znaczniku czasu
        tr = trades([(D + 5.5, "Buy", 1, 40000, 40000), (D + 5.5, "Buy", 1, 40000, 40000),
                     (D + 5.5, "Buy", 1, 40001, 40001), (D + 7.0, "Buy", 1, 40000, 40000)])
        b = A.aggregate(tr).set_index("t").loc[D]
        self.assertAlmostEqual(b.big100k_buy_usd, 120001)
        self.assertAlmostEqual(b.max_buy_order_usd, 120001)
        self.assertEqual(b.big1m_buy_usd, 0)
        self.assertEqual(b.big100k_sell_usd, 0)

    def test_pelny_dzien_bez_wymyslania(self):
        tr = trades([(D + 1, "Buy", 1, 100, 100), (D + 600, "Sell", 1, 102, 102)])
        f = A.full_day(A.aggregate(tr), D)
        self.assertEqual(len(f), 1440)
        gap = f.set_index("t").loc[D + 60]
        self.assertTrue(gap.bez_transakcji)
        self.assertEqual((gap.open, gap.close, gap.volume, gap.delta), (100, 100, 0, 0))
        self.assertEqual(int(f.bez_transakcji.sum()), 1438)

    def test_buy_plus_sell(self):
        rng = np.random.default_rng(1)
        n = 5000
        tr = trades(list(zip(np.sort(D + rng.random(n) * 86399), rng.choice(["Buy", "Sell"], n),
                             rng.random(n), 100 + rng.random(n), rng.random(n) * 100)))
        b = A.aggregate(tr)
        self.assertTrue(np.allclose(b.buy_vol + b.sell_vol, b.volume))
        self.assertAlmostEqual(b.volume.sum(), tr["size"].sum())

    def test_dni(self):
        self.assertEqual(A.days("2026-02-27", "2026-03-01"), ["2026-02-27", "2026-02-28", "2026-03-01"])


if __name__ == "__main__":
    unittest.main()
