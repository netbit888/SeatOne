# -*- coding: utf-8 -*-
"""SeatOne 离线核心单测：纯标准库 + 合成数据，零网络、零实盘。"""
import os
import sys
import tempfile
import unittest
import urllib.request
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from seatone.decision import Decision, OfflineRuleDecisionProvider, entry_advice
from seatone.execution import PaperBroker
from seatone.features import calc_features, classify_regime
from seatone.journal import Journal
from seatone.market import SyntheticMarket
from seatone.models import Bar, FeatureSnapshot, Position, RiskConfig
from seatone.orchestrator import OfflineOrchestrator
from seatone.review import account_grades, score_trade, session_summary, split_sessions
from seatone.risk import (cooldown_ok, entry_gate, evaluate_exit, position_lot,
                          unrealized_pnl, weak_signal_ok)


def make_bars(n=40, slope=0.0, base=2400.0):
    return [Bar(ts=1761000000 + i * 60, open=base + i * slope,
                high=base + i * slope + 1.0, low=base + i * slope - 1.0,
                close=base + i * slope + 0.2, source="SYNTHETIC")
            for i in range(n)]


class TestMarketAndFeatures(unittest.TestCase):
    def test_synthetic_is_deterministic_and_labeled(self):
        a = SyntheticMarket(seed=7).bars(40)
        b = SyntheticMarket(seed=7).bars(40)
        self.assertEqual(a, b)
        self.assertTrue(all(x.source == "SYNTHETIC" for x in a))

    def test_features_pure_and_regime_thresholds(self):
        bars = make_bars(40, slope=0.0)
        f = calc_features(bars)
        self.assertAlmostEqual(f.close_pos, 0.6, places=3)
        self.assertEqual(f.bar_shape, "neutral")
        bull = Bar(ts=1761009999, open=2400.0, high=2401.0, low=2399.8,
                   close=2400.85, source="SYNTHETIC")
        self.assertEqual(calc_features(bars[:-1] + [bull]).bar_shape, "strong_bull")
        self.assertEqual(classify_regime(f).name, "range")
        self.assertTrue(classify_regime(f).allow_wait_anchor)
        trend = classify_regime(FeatureSnapshot(
            er=0.8, close_pos=0.9, streak=5, atr_mult=1.2, bar_shape="strong_bull",
            ma28=2400.0, amplitude=1.2, atr=1.0, bar_count=40))
        self.assertEqual(trend.name, "trend")
        self.assertFalse(trend.allow_wait_anchor)


class TestRisk(unittest.TestCase):
    def setUp(self):
        self.cfg = RiskConfig()

    def test_weak_signal_and_cooldown(self):
        self.assertFalse(weak_signal_ok(Decision(False, 0.52, True, "x"), self.cfg))
        self.assertTrue(weak_signal_ok(Decision(True, 0.70, True, "x"), self.cfg))
        self.assertFalse(cooldown_ok(1000, 1, 1, 1150, self.cfg))
        self.assertTrue(cooldown_ok(1000, 1, 1, 1180, self.cfg))
        self.assertFalse(cooldown_ok(1000, 1, -1, 1040, self.cfg))
        self.assertTrue(cooldown_ok(1000, 1, -1, 1060, self.cfg))

    def test_entry_gate_reasons(self):
        d = Decision(True, 0.75, True, "x")
        self.assertEqual(entry_gate(d, 2000, None, 0, 0.5, self.cfg), "")
        self.assertIn("弱", entry_gate(Decision(True, 0.52, True, "x"), 2000, None, 0, 0.5, self.cfg))
        self.assertIn("点差", entry_gate(d, 2000, None, 0, 9.0, self.cfg))
        self.assertIn("冷却", entry_gate(d, 2000, 1900, 1, 0.5, self.cfg))

    def test_lot_bounds(self):
        self.assertEqual(position_lot(1.0, 3.0, self.cfg), 0.01)
        self.assertEqual(position_lot(999.0, 0.1, self.cfg), 0.50)

    def test_exit_rules(self):
        p = Position(ticket=1, symbol="XAUUSDm", direction=1, lot=0.01,
                     entry_price=2400.0, entry_ts=1000, sl=2397.0, tp=None,
                     regime="trend", atr=0.8)
        self.assertEqual(evaluate_exit(p, 2396.9, 1010, self.cfg), "hard_stop")
        self.assertEqual(evaluate_exit(p, 2400.0, 1000 + 10800, self.cfg), "time_limit")
        p.peak_pnl = 4.0
        self.assertEqual(evaluate_exit(p, 2400.0, 1010, self.cfg), "breakeven")
        p2 = Position(ticket=2, symbol="XAUUSDm", direction=1, lot=0.01,
                      entry_price=2400.0, entry_ts=1000, sl=None, tp=None,
                      regime="range", atr=0.8)
        self.assertEqual(evaluate_exit(p2, 2404.0, 1010, self.cfg), "take_profit")
        self.assertIsNone(evaluate_exit(p2, 2401.0, 1010, self.cfg))


class TestOrchestratorAndReview(unittest.TestCase):
    def test_offline_boundary(self):
        broker = PaperBroker()
        self.assertFalse(broker.real_trading_enabled)
        with self.assertRaises(RuntimeError):
            class FakeRealBroker(PaperBroker):
                real_trading_enabled = True
            OfflineOrchestrator(SyntheticMarket(), broker=FakeRealBroker())

    def test_full_loop_and_journal(self):
        with tempfile.TemporaryDirectory() as td:
            j = Journal(os.path.join(td, "rounds.jsonl"))
            o = OfflineOrchestrator(SyntheticMarket(), journal=j)
            res = o.run_synthetic(steps=80)
            self.assertEqual(res["source"], "SYNTHETIC")
            self.assertEqual(res["records"], 80)
            self.assertEqual(len(j.read()), 80)
            self.assertEqual(res["opens"], len([p for p in res["positions"]]))

    def test_review_small_sample_guard(self):
        p = Position(ticket=1, symbol="XAUUSDm", direction=1, lot=0.01,
                     entry_price=2400.0, entry_ts=1000, sl=2397.0, tp=None,
                     regime="range", close_price=2404.0, close_ts=1180,
                     close_reason="take_profit", pnl=4.0)
        s = session_summary("s1", [p])
        self.assertFalse(s.sample_sufficient)
        self.assertEqual(account_grades([p])["综合"], "F")
        self.assertGreater(score_trade(p), 0)
        self.assertIn("session-00", split_sessions([p]))

    def test_account_grades_six_dimensions_worst(self):
        """回归：六维评级不得因 pnl 为 float 列表崩溃，且综合须取最差维度。"""
        def pos(ticket, pnl):
            return Position(ticket=ticket, symbol="XAUUSDm", direction=1, lot=0.01,
                            entry_price=2400.0, entry_ts=1000, sl=2397.0, tp=None,
                            regime="range", close_price=2400.0 + pnl,
                            close_ts=1600, close_reason="take_profit", pnl=pnl)

        volatile = [pos(i, v) for i, v in enumerate([20.0, -20.0, 20.0, -20.0, 1.0], 1)]
        g1 = account_grades(volatile)
        self.assertEqual(set(g1), {"期望", "盈亏平衡边际", "稳定性", "风险", "纪律", "样本", "综合"})
        self.assertEqual(g1["稳定性"], "F")
        self.assertEqual(g1["综合"], "F")

        steady = [pos(i, 1.0) for i in range(1, 6)]
        g2 = account_grades(steady)
        self.assertEqual(g2["综合"], "E")  # 样本 5 笔 -> 25 分 -> E，为六维最差


class TestDashboard(unittest.TestCase):
    def test_state_api_serves_json(self):
        """回归：/api/state 不得因 state 为字典被调用而断开连接。"""
        from seatone.dashboard import Dashboard, state_payload
        result = OfflineOrchestrator(SyntheticMarket()).run_synthetic(steps=30)
        port = Dashboard(state_payload(result)).start()
        with urllib.request.urlopen("http://127.0.0.1:%d/api/state" % port, timeout=5) as r:
            self.assertEqual(r.status, 200)
            body = json.loads(r.read().decode("utf-8"))
        self.assertEqual(body["source"], "SYNTHETIC")
        self.assertEqual(body["records"], 30)
        self.assertEqual(body["app_name"], "SeatOne")
        self.assertIn("sessions", body)

    def test_state_accepts_callable(self):
        from seatone.dashboard import Dashboard
        import json as _json
        data = {"source": "SYNTHETIC", "records": 1}
        port = Dashboard(lambda: data).start()
        with urllib.request.urlopen("http://127.0.0.1:%d/api/state" % port, timeout=5) as r:
            self.assertEqual(_json.loads(r.read().decode("utf-8")), data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
