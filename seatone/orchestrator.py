"""一轮决策闭环：取数 → 特征 → 分桶 → 决策 → 建议 → 风控 → 沙盘 → 留痕。"""
from __future__ import annotations

from typing import Dict, List, Optional

from .decision import DecisionProvider, OfflineRuleDecisionProvider, direction_of, entry_advice
from .execution import Broker, PaperBroker
from .features import calc_features, classify_regime
from .journal import Journal
from .market import MarketDataProvider, SyntheticMarket
from .models import Bar, RiskConfig, RoundRecord
from .risk import entry_gate, evaluate_exit, position_lot


class OfflineOrchestrator:
    def __init__(self, provider: MarketDataProvider,
                 decision_provider: Optional[DecisionProvider] = None,
                 broker: Optional[Broker] = None,
                 journal: Optional[Journal] = None,
                 cfg: Optional[RiskConfig] = None,
                 symbol: str = "XAUUSDm"):
        cfg = cfg or RiskConfig()
        cfg.validate()
        self.market = provider
        self.decision_provider = decision_provider or OfflineRuleDecisionProvider()
        self.broker = broker or PaperBroker()
        self.journal = journal
        self.cfg = cfg
        self.symbol = symbol
        if getattr(self.broker, "real_trading_enabled", False):
            raise RuntimeError("离线编排器拒绝接入真实交易执行器")
        self.last_close_ts: Optional[int] = None
        self.last_direction: int = 0
        self.records: List[RoundRecord] = []

    def step(self, bars: List[Bar]) -> RoundRecord:
        f = calc_features(bars)
        regime = classify_regime(f)
        cur = bars[-1]
        decision = self.decision_provider.decide(f, regime)
        advice = entry_advice(f, regime)
        advice_dir = direction_of(decision)
        would_veto = (advice.direction != 0 and advice.direction != advice_dir)

        # 先检查已有持仓出场（纯规则，不看模型）
        exits = []
        for pos in list(self.broker.positions):
            reason = evaluate_exit(pos, cur.close, cur.ts, self.cfg)
            if reason:
                self.broker.close_market(pos, cur.close, cur.ts, reason)
                self.last_close_ts = cur.ts
                self.last_direction = pos.direction
                exits.append(pos)

        action = "skip"
        position_dict = None
        skip_reason = ""
        if not exits:
            spread = cur.range
            skip_reason = entry_gate(decision, cur.ts, self.last_close_ts,
                                     self.last_direction, spread, self.cfg)
            if not skip_reason:
                direction = advice_dir
                lot = position_lot(risk_usd=1.0, stop_distance=self.cfg.entry_sl_distance, cfg=self.cfg)
                pos = self.broker.open_market(
                    self.symbol, direction, lot, cur.close, cur.ts,
                    regime.name, f.atr, advice.direction, would_veto,
                )
                position_dict = pos.as_dict()
                action = "open"

        rec = RoundRecord(
            ts=cur.ts, symbol=self.symbol, features=f.as_dict(), regime=regime.name,
            decision={"act": decision.act, "p_up": decision.p_up,
                      "agree": decision.agree, "reason": decision.reason,
                      "provider": decision.provider},
            advice={"direction": advice.direction, "lot": advice.lot, "reason": advice.reason,
                    "would_veto": would_veto},
            action=action, position=position_dict, skip_reason=skip_reason,
        )
        self.records.append(rec)
        if self.journal:
            self.journal.append(rec)
        return rec

    def run_synthetic(self, steps: int = 120, seed: int = 20261022) -> Dict:
        self.market = SyntheticMarket(seed=seed)
        all_bars = self.market.bars(28 + steps)
        for i in range(steps):
            self.step(all_bars[:28 + i])
        closed = [p for p in self.broker.positions if p.close_ts is not None]
        return {
            "source": "SYNTHETIC",
            "steps": steps,
            "records": len(self.records),
            "opens": sum(1 for r in self.records if r.action == "open"),
            "closed": len(closed),
            "total_pnl": round(sum(p.pnl for p in closed), 4),
            "records_detail": [r.as_dict() for r in self.records],
            "positions": [p.as_dict() for p in self.broker.positions],
        }
