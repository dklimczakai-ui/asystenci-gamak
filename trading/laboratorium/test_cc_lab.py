"""Testy hipotez CC w laboratorium. python -B -m unittest -v test_cc_lab"""
import random
import unittest

import numpy as np
import pandas as pd

import cc_strategies as CS
import lab

BAR = 14400


def frame(n=600, seed=4):
    random.seed(seed)
    p, rows = 100.0, []
    t0 = 1_780_000_000 // BAR * BAR
    for i in range(n):
        o = p
        p *= 1 + random.gauss(0, 0.012)
        rows.append(dict(t=t0 + i * BAR, open=o, high=max(o, p) * 1.004, low=min(o, p) * 0.996,
                         close=p, volume=random.random() * 100))
    df = pd.DataFrame(rows)
    df["ts"] = pd.to_datetime(df.t, unit="s", utc=True)
    from strategies import add_indicators
    return add_indicators(df)


class TestCC(unittest.TestCase):
    def test_sygnaly_bez_lookahead(self):
        df = CS.prepare(frame())
        n_sig = 0
        for k in (250, 400, 520):
            pre = CS.prepare(df.iloc[:k].copy())
            for name in CS.CC_STRATEGIES:
                a = pre[name + "_dir"].tolist()
                b = df[name + "_dir"].iloc[:k].tolist()
                self.assertEqual(a, b, (name, k))
                n_sig += sum(x in ("LONG", "SHORT") for x in b)
        self.assertGreater(n_sig, 10)

    def test_stop_po_wlasciwej_stronie(self):
        df = CS.prepare(frame(seed=8))
        for name in CS.CC_STRATEGIES:
            for i in range(len(df)):
                d = df[name + "_dir"].iat[i]
                if d not in ("LONG", "SHORT"):
                    self.assertTrue(np.isnan(df[name + "_stop"].iat[i]))
                    continue
                st, c = df[name + "_stop"].iat[i], df["close"].iat[i]
                if d == "LONG":
                    self.assertLess(st, c)
                else:
                    self.assertGreater(st, c)

    def test_loc_podzbior_seq9(self):
        df = CS.prepare(frame(seed=2))
        loc = {i for i, x in enumerate(df["cc_seq9_loc_dir"]) if x}
        base = {i for i, x in enumerate(df["cc_seq9_dir"]) if x}
        self.assertTrue(loc <= base)

    def test_simulate_stop_strukturalny(self):
        df = frame(400)
        k = 300
        stop = float(df["low"].iat[k]) * 0.98
        fn = lambda d, i: ("LONG", stop) if i == k else None
        tr = lab.simulate(df, [], "X", "t", lab.Params(0, 2.0, 12), lab.Costs(), int(df.t.iat[250]),
                          int(df.t.iat[-1]) + BAR, signal_fn=fn)
        self.assertEqual(len(tr), 1)
        t = tr[0]
        self.assertAlmostEqual(t["sl"], stop)
        self.assertAlmostEqual(t["risk"], t["entry"] - stop)
        self.assertAlmostEqual(t["tp"], t["entry"] + 2 * t["risk"])

    def test_simulate_pomija_wejscie_za_stopem(self):
        df = frame(400)
        k = 300
        stop = float(df["open"].iat[k + 1]) * 1.01   # stop LONG nad ceną wejścia
        fn = lambda d, i: ("LONG", stop) if i == k else None
        tr = lab.simulate(df, [], "X", "t", lab.Params(0, 2.0, 12), lab.Costs(), int(df.t.iat[250]),
                          int(df.t.iat[-1]) + BAR, signal_fn=fn)
        self.assertEqual(tr, [])


class TestSFP(unittest.TestCase):
    def test_bez_lookahead(self):
        df = CS.prepare_sfp(frame(900, seed=6))
        total = 0
        for k in (300, 555, 801):
            pre = CS.prepare_sfp(df.iloc[:k].copy())
            for name in CS.SFP_STRATEGIES:
                self.assertEqual(pre[name + "_dir"].tolist(), df[name + "_dir"].iloc[:k].tolist(), (name, k))
                total += sum(x in ("LONG", "SHORT") for x in df[name + "_dir"].iloc[:k])
        self.assertGreater(total, 20)

    def test_sfp_to_knot_i_powrot(self):
        df = CS.prepare_sfp(frame(900, seed=6))
        cand = [(int(t) * 1000, o, h, l, c, v) for t, o, h, l, c, v in
                df[["t", "open", "high", "low", "close", "volume"]].itertuples(index=False)]
        d1 = CS._daily_from_4h(cand)
        prev = {d1[k][0] + CS.C.DAY: d1[k] for k in range(len(d1))}
        n = 0
        for i in range(len(df)):
            d = df["cc_sfp_pd_dir"].iat[i]
            if not d:
                continue
            n += 1
            c = cand[i]
            pdc = prev[CS.C.day_start(c[0])]
            if d == "SHORT":
                self.assertTrue(c[2] > pdc[2] > c[4])           # knot nad pdH, close pod
                self.assertEqual(df["cc_sfp_pd_stop"].iat[i], c[2])
            else:
                self.assertTrue(c[3] < pdc[3] < c[4])
                self.assertEqual(df["cc_sfp_pd_stop"].iat[i], c[3])
        self.assertGreater(n, 5)

    def test_akceptacja_to_brak_sygnalu_i_zuzycie_poziomu(self):
        t0 = 1_780_012_800  # pon. 00:00 UTC
        rows = []
        # dzień 1: 6 świec w zakresie 100–110
        for k in range(6):
            rows.append(dict(t=t0 + k * BAR, open=105, high=110, low=100, close=105, volume=1))
        # dzień 2: świeca 1 zamyka NAD pdH (akceptacja), świeca 2 SFP nad pdH — ma być zignorowana
        rows.append(dict(t=t0 + 6 * BAR, open=105, high=113, low=104, close=112, volume=1))
        rows.append(dict(t=t0 + 7 * BAR, open=112, high=115, low=108, close=109, volume=1))
        for k in range(8, 12):
            rows.append(dict(t=t0 + k * BAR, open=109, high=109.5, low=108.5, close=109, volume=1))
        df = pd.DataFrame(rows)
        df["atr14"] = 1.0
        r = CS.prepare_sfp(df)
        self.assertEqual([x for x in r["cc_sfp_pd_dir"] if x], [])


class TestSFPHTF(unittest.TestCase):
    def test_podzbior_zgodny_z_trendem_i_bez_lookahead(self):
        df = frame(900, seed=6)
        a, b = CS.prepare_sfp(df), CS.prepare_sfp_htf(df)
        cand = CS._candles(df)
        d1 = CS._daily_from_4h(cand)
        tr = CS.C.structure(d1)["trend_seria"]
        by_day = {c[0]: tr[k] for k, c in enumerate(d1)}
        for base in ("cc_sfp_pd", "cc_sfp_pw", "cc_sfp_swing"):
            for i in range(len(df)):
                d = b[base + "_htf_dir"].iat[i]
                if d:
                    self.assertEqual(a[base + "_dir"].iat[i], d)
                    t = by_day[CS.C.day_start(cand[i][0]) - CS.C.DAY]
                    self.assertEqual(t, "wzrostowy" if d == "LONG" else "spadkowy")
        for k in (400, 777):
            pre = CS.prepare_sfp_htf(df.iloc[:k].copy())
            for name in CS.SFP_HTF_STRATEGIES:
                self.assertEqual(pre[name + "_dir"].tolist(), b[name + "_dir"].iloc[:k].tolist())

    def test_trend_seria_rowna_prefiksom(self):
        d1 = CS._daily_from_4h(CS._candles(frame(900, seed=3)))
        seria = CS.C.structure(d1)["trend_seria"]
        for j in (20, 60, 100, len(d1) - 1):
            t = CS.C.structure(d1[:j + 1])["trend"]
            self.assertEqual(seria[j] or "brak (za mało swingów)", t)


if __name__ == "__main__":
    unittest.main()
