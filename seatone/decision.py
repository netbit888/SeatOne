"""决策层协议与离线规则引擎（零网络、零付费 API、零真实模型调用）。"""
from __future__ import annotations

import math
from typing import Protocol

from .models import Decision, EntryAdvice, FeatureSnapshot, Regime


class DecisionProvider(Protocol):
    def decide(self, features: FeatureSnapshot, regime: Regime) -> Decision:
        ...


class OfflineRuleDecisionProvider:
    """确定性离线规则引擎，用于架构验证与回放，不接入任何外部模型。

    规则只消费 FeatureSnapshot 与 Regime，不接触原始 K 线或网络。
    """

    def __init__(self, provider_name: str = "offline-rule"):
        self.provider_name = provider_name

    def decide(self, features: FeatureSnapshot, regime: Regime) -> Decision:
        f = features
        if regime.name == "trend" and f.bar_shape == "pin_top":
            return Decision(False, 0.50, True, "趋势市插针顶不做", self.provider_name)
        if regime.name == "trend":
            if f.close_pos > 0.55:
                score = 0.5 + (f.close_pos - 0.5) * 0.9
                return Decision(True, min(0.95, score), True, "趋势顺势做多", self.provider_name)
            if f.close_pos < 0.45:
                score = 0.5 - (0.5 - f.close_pos) * 0.9
                return Decision(True, max(0.05, score), False, "趋势顺势做空", self.provider_name)
            return Decision(False, 0.50, True, "趋势位置不明确", self.provider_name)
        if regime.name == "range":
            if f.close_pos < 0.30:
                return Decision(True, min(0.92, 0.65 + (0.30 - f.close_pos)), True, "震荡下沿做多", self.provider_name)
            if f.close_pos > 0.70:
                return Decision(True, max(0.08, 0.35 - (f.close_pos - 0.70)), False, "震荡上沿做空", self.provider_name)
            return Decision(False, 0.50, True, "震荡中部不动手", self.provider_name)
        if f.close_pos < 0.22 or f.close_pos > 0.78:
            direction = 1 if f.close_pos < 0.22 else -1
            p = 0.68 if direction > 0 else 0.32
            return Decision(True, p, direction > 0, "混合行情仅做明显位置单", self.provider_name)
        return Decision(False, 0.50, True, "混合行情位置不明显", self.provider_name)


def entry_advice(features: FeatureSnapshot, regime: Regime) -> EntryAdvice:
    """程序独立建议，与决策不一致时通过 would_veto 留痕，不拦截。"""
    f = features
    if regime.name == "trend" and f.bar_shape == "pin_top":
        return EntryAdvice(0, 0.0, "插针顶建议不做")
    if regime.name == "range":
        if f.close_pos < 0.30:
            return EntryAdvice(1, 0.01, "震荡贴下沿")
        if f.close_pos > 0.70:
            return EntryAdvice(-1, 0.01, "震荡贴上沿")
        return EntryAdvice(0, 0.0, "震荡中部等待")
    if regime.name == "trend":
        if f.close_pos > 0.55:
            return EntryAdvice(1, 0.01, "趋势顺势")
        if f.close_pos < 0.45:
            return EntryAdvice(-1, 0.01, "趋势顺势")
    return EntryAdvice(0, 0.0, "无建议")


def direction_of(decision: Decision) -> int:
    return 1 if decision.p_up > 0.5 else -1


def confidence(decision: Decision) -> float:
    return abs(decision.p_up - 0.5) * 2.0
