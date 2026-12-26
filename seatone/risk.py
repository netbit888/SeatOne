"""风控纯函数：入场闸门、冷却、仓位、出场规则。不做任何网络或券商调用。"""
from __future__ import annotations

from typing import Optional

from .models import Decision, Position, RiskConfig


def weak_signal_ok(decision: Decision, cfg: RiskConfig) -> bool:
    return abs(decision.p_up - 0.5) >= cfg.weak_signal_band


def cooldown_ok(last_close_ts: Optional[int], last_direction: int,
                new_direction: int, now_ts: int, cfg: RiskConfig) -> bool:
    if last_close_ts is None or last_direction == 0:
        return True
    elapsed = now_ts - last_close_ts
    need = cfg.cooldown_same_sec if last_direction == new_direction else cfg.cooldown_reverse_sec
    return elapsed >= need


def position_lot(risk_usd: float, stop_distance: float, cfg: RiskConfig) -> float:
    """沙盘手数换算：每 0.01 手在 1.00 美元价距上的风险按 1.00 美元计。

    这是可配置的沙盘换算系数，不是任何券商的真实合约规格。
    """
    if stop_distance <= 0 or risk_usd <= 0:
        return cfg.min_lot
    raw = cfg.min_lot * (risk_usd / stop_distance)
    return round(max(cfg.min_lot, min(cfg.max_lot, raw)), 2)


def unrealized_pnl(position: Position, price: float) -> float:
    # 沙盘换算：0.01 手 × 1 美元价距 = 1 美元
    return (price - position.entry_price) * position.direction * (position.lot / 0.01)


def entry_gate(decision: Decision, now_ts: int, last_close_ts: Optional[int],
               last_direction: int, spread: float, cfg: RiskConfig) -> str:
    """返回空串表示允许入场，否则返回跳过原因。"""
    if not decision.act:
        return "决策未触发"
    if not weak_signal_ok(decision, cfg):
        return "信号弱于点差门槛"
    if spread > cfg.spread_cap_usd:
        return "点差超过上限"
    if not cooldown_ok(last_close_ts, last_direction, direction_of(decision), now_ts, cfg):
        return "冷却期内"
    return ""


def direction_of(decision: Decision) -> int:
    return 1 if decision.p_up > 0.5 else -1


def evaluate_exit(position: Position, price: float, now_ts: int, cfg: RiskConfig) -> Optional[str]:
    """按硬规则判定出场，返回出场原因或 None。"""
    pnl = unrealized_pnl(position, price)
    position.peak_pnl = max(position.peak_pnl, pnl)

    # 1. 硬止损（程序无条件执行）
    if pnl <= -cfg.hard_stop_usd:
        return "hard_stop"
    # 2. 持仓上限（到点无条件平）
    if now_ts - position.entry_ts >= (3600 if position.regime == "range" else 10800):
        return "time_limit"
    # 3. 保本止损（趋势单峰值达标后，浮盈回 0 时代平）
    if position.regime == "trend" and position.peak_pnl >= cfg.breakeven_peak and pnl <= 0:
        return "breakeven"
    # 4. 脉冲锁利（趋势单浮盈走满 N ATR 后回撤 trailing 倍 ATR）
    if position.regime == "trend" and position.atr > 0:
        peak_price = position.entry_price + position.direction * (position.peak_pnl / (position.lot / 0.01)) if position.lot else position.entry_price
        trigger = cfg.impulse_lock_atr * position.atr
        trail = cfg.impulse_trail_atr * position.atr
        if position.peak_pnl >= trigger and (peak_price - price) * position.direction >= trail:
            return "impulse_lock"
    # 5. 止盈门槛
    tp_threshold = 3.25 if position.regime == "range" else 7.00
    if pnl >= tp_threshold:
        return "take_profit"
    return None
