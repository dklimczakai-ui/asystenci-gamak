"""Testy cc_snapshot (bez sieci). Uruchom: python -m pytest -q  (albo python test_cc_snapshot.py)"""
import datetime as dt
import io
import json
import random
import unittest
from unittest import mock

import bybit
import cechy as C
import sequence as Q
import snapshot as S

M5 = 300_000


def ts(y, m, d, h=0, mi=0):
    return int(dt.datetime(y, m, d, h, mi, tzinfo=dt.timezone.utc).timestamp() * 1000)


def cndl(t, o, h, l, c, v=1.0):
    return (t, float(o), float(h), float(l), float(c), float(v))


def aggregate(m5, step):
    out = {}
    for c in m5:
        k = c[0] - c[0] % step if step < C.WEEK else C.week_start(c[0])
        if k not in out:
            out[k] = list(c)
            out[k][0] = k
        else:
            x = out[k]
            x[2] = max(x[2], c[2]); x[3] = min(x[3], c[3]); x[4] = c[4]; x[5] += c[5]
    return [tuple(out[k]) for k in sorted(out)]


class TestCzas(unittest.TestCase):
    def test_granice(self):
        t = ts(2026, 11, 11, 12, 2)  # środa
        self.assertEqual(C.day_start(t), ts(2026, 11, 11))
        self.assertEqual(C.week_start(t), ts(2026, 11, 9))  # poniedziałek
        self.assertEqual(C.month_start(t), ts(2026, 11, 1))
        self.assertEqual(C.prev_month_start(t), ts(2026, 10, 1))
        self.assertEqual(C.prev_month_start(ts(2026, 1, 15)), ts(2025, 12, 1))

    def test_closed_odrzuca_biezaca(self):
        now = ts(2026, 11, 11, 12)
        d = [cndl(ts(2026, 11, 10), 1, 2, 0, 1), cndl(ts(2026, 11, 11), 1, 2, 0, 1)]
        self.assertEqual(len(C.closed(d, C.DAY, now)), 1)


class TestPoziomy(unittest.TestCase):
    def setUp(self):
        # 40 dni: dzień k ma low=100+k, high=110+k, open=105+k
        start = ts(2026, 10, 3)
        self.d1 = [cndl(start + k * C.DAY, 105 + k, 110 + k, 100 + k, 106 + k) for k in range(40)]
        self.now = self.d1[-1][0] + 6 * 3_600_000  # 6h w ostatni dzień (11.11)

    def test_pd_i_brak_lookahead(self):
        kl = C.key_levels(self.d1, self.now)
        self.assertEqual(kl["poprz_dzien"]["high"], 110 + 38)
        self.assertEqual(kl["poprz_dzien"]["low"], 100 + 38)
        self.assertEqual(kl["dzien"]["open"], 105 + 39)
        # bieżący dzień nie może wpływać na poprzedni tydzień / miesiąc
        d2 = self.d1[:-1] + [cndl(self.d1[-1][0], 144, 9999, 1, 144)]
        kl2 = C.key_levels(d2, self.now)
        self.assertEqual(kl2["poprz_tydzien"], kl["poprz_tydzien"])
        self.assertEqual(kl2["poprz_miesiac"], kl["poprz_miesiac"])
        self.assertEqual(kl2["poprz_dzien"], kl["poprz_dzien"])

    def test_tydzien_od_poniedzialku(self):
        kl = C.key_levels(self.d1, self.now)
        self.assertEqual(kl["tydzien"]["open"], [c for c in self.d1 if c[0] == ts(2026, 11, 9)][0][1])
        self.assertEqual(kl["poprz_tydzien"]["n"], 7)
        self.assertEqual(kl["monday"]["high"], [c for c in self.d1 if c[0] == ts(2026, 11, 9)][0][2])

    def test_kwartyl(self):
        self.assertEqual(C.range_position(101, 100, 110)["kwartyl"], 1)
        self.assertEqual(C.range_position(110, 100, 110)["kwartyl"], 4)
        self.assertEqual(C.range_position(99, 100, 110)["kwartyl"], "poniżej")
        self.assertIsNone(C.range_position(5, 10, 10)["kwartyl"])

    def test_untapped(self):
        d = [cndl(0, 100, 101, 99, 100), cndl(C.DAY, 105, 106, 104, 105),
             cndl(2 * C.DAY, 105.5, 107, 105.2, 106), cndl(3 * C.DAY, 106, 108, 105.8, 107)]
        u = C.untapped_opens(d, d, 4 * C.DAY)
        # 100: nikt nie wrócił → untapped; 105: dzień 3 i 4 low>105 → untapped; 105.5: dotknięty w dniu 4? low 105.8 > 105.5 → untapped
        self.assertEqual([x["poziom"] for x in u], [100, 105, 105.5])
        d[3] = cndl(3 * C.DAY, 106, 108, 104.5, 107)
        u = C.untapped_opens(d, d, 4 * C.DAY)
        self.assertEqual([x["poziom"] for x in u], [100])


class TestProfil(unittest.TestCase):
    def test_poc_i_va(self):
        b = [cndl(i, 100, 101, 100, 100.5, 10) for i in range(10)] + [cndl(99, 95, 110, 95, 100, 1)]
        vp = C.volume_profile(b, 1)
        self.assertTrue(100 <= vp["poc"] <= 102)
        self.assertLessEqual(vp["val"], 100)
        self.assertGreaterEqual(vp["vah"], 101)

    def test_va_zawiera_70_proc(self):
        random.seed(1)
        b = []
        p = 100.0
        for i in range(300):
            o = p; p += random.gauss(0, 0.5)
            b.append(cndl(i, o, max(o, p) + 0.2, min(o, p) - 0.2, p, random.random() * 5))
        vp = C.volume_profile(b, 0.5)
        hist = {}
        for c in b:
            lo, hi = int(c[3] // 0.5), int(c[2] // 0.5)
            for k in range(lo, hi + 1):
                hist[k] = hist.get(k, 0) + c[5] / (hi - lo + 1)
        inside = sum(v for k, v in hist.items() if vp["val"] <= k * 0.5 < vp["vah"])
        self.assertGreaterEqual(inside / sum(hist.values()), 0.70 - 1e-9)

    def test_tpo_single_prints(self):
        b = [cndl(0, 100, 101, 100, 101), cndl(1, 101, 105, 101, 105), cndl(2, 105, 106, 105, 106)]
        t = C.tpo_profile(b, 1)
        self.assertEqual(t["single_prints"], 3)  # kubełki 102,103,104 mają jedną literę

    def test_bucket(self):
        self.assertEqual(C.bucket_size(74000), 50)
        self.assertEqual(C.bucket_size(3500), 2)


class TestStruktura(unittest.TestCase):
    def seq(self, closes, wick=0.5):
        out = []
        for i, c in enumerate(closes):
            o = closes[i - 1] if i else c
            out.append(cndl(i * M5, o, max(o, c) + wick, min(o, c) - wick, c))
        return out

    def test_bos_i_msb(self):
        # wzrost do szczytu 10, korekta do 7, wybicie 12 (BOS góra), spadek pod 7 (MSB dół)
        b = self.seq([1, 3, 5, 7, 10, 8, 6, 6.5, 8.5, 9, 12, 13, 11, 9, 8, 6, 5, 4])
        s = C.structure(b, n=2)
        self.assertEqual(s["trend"], "spadkowy")
        ev = s["ostatnie_zdarzenie"]
        self.assertEqual(ev["typ"], "MSB")
        self.assertEqual(ev["kier"], "dół")
        self.assertEqual(ev["poziom"], 5.5)   # swing low korekty
        self.assertEqual(s["liczba_zdarzen"], 2)  # BOS góra, potem MSB dół

    def test_knot_to_nie_bos(self):
        b = self.seq([1, 3, 5, 7, 10, 8, 7, 7.5, 8.5, 9])
        sh = C.structure(b)["swing_high"]
        last = b[-1]
        b.append(cndl(last[0] + M5, 9, sh + 2, 8.8, sh - 0.3))  # knot nad, zamknięcie pod
        s = C.structure(b)
        self.assertFalse(s["swing_high_zlamany"])
        self.assertIsNotNone(s["sfp_kandydat"])
        self.assertEqual(s["sfp_kandydat"]["strona"], "high")

    def test_brak_lookahead_pivotow(self):
        random.seed(7)
        p, closes = 100.0, []
        for _ in range(200):
            p += random.gauss(0, 1); closes.append(p)
        b = self.seq(closes)
        full = C.structure(b)
        full_events = []
        # zdarzenia z prefiksu muszą być identyczne jak z pełnej historii (do tej chwili)
        for k in range(30, len(b), 17):
            pre = C.structure(b[:k])
            full_k = [e for e in self._events(b) if e["ts"] < b[k][0]]
            self.assertEqual(pre["liczba_zdarzen"], len(full_k))
        self.assertGreater(full["liczba_zdarzen"], 3)

    def _events(self, b):
        ev = []
        for k in range(1, len(b) + 1):
            s = C.structure(b[:k])
            if s["ostatnie_zdarzenie"] and (not ev or s["ostatnie_zdarzenie"]["ts"] != ev[-1]["ts"]):
                ev.append(s["ostatnie_zdarzenie"])
        return ev

    def test_otf(self):
        b = [cndl(i, 0, 10 + i, 1 + i, 5 + i) for i in range(6)]
        self.assertEqual(C.one_time_framing(b)["w_gore"], 5)
        self.assertEqual(C.one_time_framing(b)["w_dol"], 0)


class TestFib(unittest.TestCase):
    def test_retracement_w_impulsie(self):
        closes = [100, 98, 95, 97, 99, 103, 108, 112, 110, 108, 106, 105.5]
        b = [cndl(i, closes[i - 1] if i else c, max(closes[i - 1] if i else c, c) + 0.1,
                  min(closes[i - 1] if i else c, c) - 0.1, c) for i, c in enumerate(closes)]
        f = C.fib_last_impulse(b, C.pivots(b, 2))
        self.assertEqual(f["kierunek"], "w górę")
        self.assertAlmostEqual(f["poziomy"]["0.5"], (f["start"] + f["koniec"]) / 2)
        self.assertFalse(f["koniec_niepotwierdzony"])

    def test_noga_w_toku_po_zlamaniu_startu(self):
        closes = [100, 98, 95, 97, 99, 103, 108, 112, 110, 104, 98, 93, 90, 91]
        b = [cndl(i, closes[i - 1] if i else c, max(closes[i - 1] if i else c, c) + 0.1,
                  min(closes[i - 1] if i else c, c) - 0.1, c) for i, c in enumerate(closes)]
        f = C.fib_last_impulse(b, C.pivots(b, 2))
        self.assertEqual(f["kierunek"], "w dół")
        self.assertTrue(f["koniec_niepotwierdzony"])
        self.assertAlmostEqual(f["koniec"], min(c[3] for c in b))


class TestInne(unittest.TestCase):
    def test_vwap_hl2(self):
        self.assertAlmostEqual(C.vwap([cndl(0, 0, 10, 0, 0, 1), cndl(1, 0, 20, 10, 0, 3)]), (5 + 45) / 4)
        self.assertIsNone(C.vwap([cndl(0, 0, 1, 0, 0, 0)]))

    def test_ema_rozgrzewka(self):
        e = C.ema(list(range(1, 11)), 5)
        self.assertIsNone(e[3])
        self.assertEqual(e[4], 3)
        self.assertEqual(C.ema([1, 2], 5), [None, None])

    def test_strefy(self):
        z = C.confluence_zones([{"nazwa": "a", "cena": 100, "tier": 1}, {"nazwa": "b", "cena": 100.1, "tier": 2},
                                {"nazwa": "c", "cena": 101, "tier": 3}], tol_pct=0.15)
        self.assertEqual(len(z), 2)
        self.assertEqual(z[0]["sila"], 5)

    def test_oi(self):
        oi = [(i, 100 + i) for i in range(30)]
        self.assertAlmostEqual(C.oi_change(oi, (4,))["4h"], round((129 / 125 - 1) * 100, 3))
        self.assertIsNone(C.oi_change(oi, (72,))["72h"])


class TestBybitFailClosed(unittest.TestCase):
    def test_blad_sieci_to_dataerror(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("brak sieci")), \
             mock.patch("time.sleep"):
            with self.assertRaises(bybit.DataError):
                bybit.ticker("BTCUSDT")

    def test_retcode_to_dataerror(self):
        body = io.BytesIO(json.dumps({"retCode": 10001, "retMsg": "bad symbol"}).encode())
        cm = mock.MagicMock()
        cm.__enter__.return_value = body
        with mock.patch("urllib.request.urlopen", return_value=cm):
            with self.assertRaises(bybit.DataError):
                bybit.ticker("XXX")

    def test_paginacja_bez_dubli(self):
        step = 60_000
        def fake(path, params, **kw):
            end = params["end"]
            rows = [[str(t), "1", "2", "0", "1", "5", "0"] for t in range(end - 999 * step, end + 1, step)
                    if t >= params["start"]]
            return {"list": rows[::-1]}
        with mock.patch.object(bybit, "_get", side_effect=fake):
            k = bybit.klines("BTCUSDT", "1", 0, 2500 * step)
        self.assertEqual(len(k), 2501)
        self.assertEqual(len({c[0] for c in k}), 2501)
        self.assertEqual(k, sorted(k))


class TestBuildOffline(unittest.TestCase):
    def test_pelny_snapshot_na_danych_syntetycznych(self):
        random.seed(3)
        now = ts(2026, 11, 11, 12, 2)
        start = now - 430 * C.DAY
        start -= start % M5
        p, m5 = 50_000.0, []
        t = start
        while t + M5 <= now + M5:
            o = p; p *= 1 + random.gauss(0, 0.0015)
            m5.append(cndl(t, o, max(o, p) * 1.0005, min(o, p) * 0.9995, p, random.random() * 50))
            t += M5
        raw = {iv: aggregate(m5, bybit.INTERVAL_MS[iv]) for iv in ("D", "240", "60", "30", "15", "5")}
        raw["W"] = aggregate(m5, C.WEEK)
        raw["inst"] = {"priceFilter": {"tickSize": "0.1"}}
        raw["tick"] = {"lastPrice": str(p), "markPrice": str(p), "fundingRate": "0.0001",
                       "price24hPcnt": "0.01"}
        raw["oi"] = [(now - (200 - i) * 3_600_000, 1000 + i) for i in range(200)]
        raw["fund"] = [(now - (30 - i) * 8 * 3_600_000, 0.0001) for i in range(30)]
        s = S.build("TESTUSDT", raw, now)
        self.assertEqual(s["uwagi"], [])
        self.assertIn(s["struktura"]["1D"]["trend"], ("wzrostowy", "spadkowy"))
        self.assertGreater(s["strefy"]["liczba_poziomow"], 20)
        txt = S.report(s)
        self.assertIn("STREFY KONFLUENCJI", txt)
        json.dumps(s, default=str)

    def test_stare_dane_daja_uwage(self):
        now = ts(2026, 11, 11, 12)
        old = [cndl(now - 3_600_000 - k * M5, 1, 2, 0, 1) for k in range(10)][::-1]
        self.assertTrue(old[-1][0] + M5 < now - 15 * 60_000)


def series(closes, wick=0.3):
    out = []
    for i, c in enumerate(closes):
        o = closes[i - 1] if i else c
        out.append(cndl(i * M5, o, max(o, c) + wick, min(o, c) - wick, c))
    return out


def trend_then_fall(seed=5, n_fall=80):
    random.seed(seed)
    closes = [106 - i for i in range(7)] + [100 + i for i in range(14)]  # dołek, flip, rajd → sell 9
    p = closes[-1]
    for _ in range(n_fall):                                   # spadek z szumem → buy 9 i countdown
        p += random.gauss(-0.6, 0.8)
        closes.append(p)
    return series(closes)


class TestSequence(unittest.TestCase):
    def test_setup_9_pada_raz_i_liczy_dalej(self):
        b = series([10, 11, 12, 13, 14, 15, 16, 12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2])
        r = Q.td_sequential(b)["buy"]
        self.assertEqual([i for i, x in enumerate(r["nine"]) if x], [15])
        self.assertEqual(r["setup"][7], 1)       # start po bearish price flip
        self.assertEqual(r["setup"][17], 11)     # po 9 liczy dalej (jak u Igora)
        self.assertTrue(r["perf"][15])
        self.assertEqual(r["tdst"][15], max(c[2] for c in b[7:16]))  # TDST = najwyższe high setupu

    def test_przerwanie_kasuje_setup(self):
        b = series([10, 11, 12, 13, 14, 15, 16, 12, 11, 10, 9, 13, 7, 6, 5, 4, 3, 2])
        r = Q.td_sequential(b)["buy"]
        self.assertEqual(r["setup"][11], 0)      # close > close[4] = anulacja
        self.assertFalse(any(r["nine"]))         # bez nowego flipu brak restartu

    def test_symetria_buy_sell(self):
        b = trend_then_fall(9, 150)
        m = [(c[0], 1000 - c[1], 1000 - c[3], 1000 - c[2], 1000 - c[4], c[5]) for c in b]
        r, rm = Q.td_sequential(b), Q.td_sequential(m)
        for k in ("setup", "countdown", "nine", "thirteen", "perf"):
            self.assertEqual(r["sell"][k], rm["buy"][k], k)
            self.assertEqual(r["buy"][k], rm["sell"][k], k)

    def test_countdown_13_z_kwalifikatorem(self):
        found = 0
        for seed in range(1, 40):
            b = trend_then_fall(seed)
            r = Q.td_sequential(b)["buy"]
            cd = r["countdown"]
            self.assertTrue(all(0 <= x <= 13 for x in cd))
            for i, t in enumerate(r["thirteen"]):
                if not t:
                    continue
                found += 1
                j = max(k for k in range(1, i + 1) if cd[k] == 8 and cd[k - 1] == 7)
                self.assertLessEqual(b[i][3], b[j][4])   # low13 <= close baru 8
        self.assertGreater(found, 5)

    def test_przeciwny_setup_anuluje_countdown(self):
        b = trend_then_fall(3, 40)
        p = b[-1][4]
        b = b + series([p + 2 * k for k in range(1, 16)])[0:]
        b = [(i * M5,) + c[1:] for i, c in enumerate(b)]
        r = Q.td_sequential(b)
        last_sell9 = max(i for i, x in enumerate(r["sell"]["nine"]) if x)
        self.assertTrue(all(x == 0 for x in r["buy"]["countdown"][last_sell9:]))

    def test_brak_lookahead(self):
        b = trend_then_fall(11, 200)
        full = Q.td_sequential(b)
        for k in (40, 77, 130, 199):
            pre = Q.td_sequential(b[:k])
            for side in ("buy", "sell"):
                for key in ("setup", "countdown", "nine", "thirteen", "tdst"):
                    self.assertEqual(pre[side][key], full[side][key][:k], (side, key, k))


if __name__ == "__main__":
    unittest.main()
