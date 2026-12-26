"""盘后复盘纯规则：场次切分、逐笔评分、小样本护栏、账户评级。"""
from __future__ import annotations

import statistics
from typing import Dict, List, Optional

from .models import Position, SessionSummary

SESSION_GAP_SEC = 1800  # 30 分钟


def split_sessions(positions: List[Position], gap_sec: int = SESSION_GAP_SEC) -> Dict[str, List[Position]]:
    """按相邻平仓/开仓间隔切场。"""
    events = []
    for p in positions:
        if p.entry_ts is not None:
            events.append((p.entry_ts, p))
        if p.close_ts is not None:
            events.append((p.close_ts, p))
    events.sort(key=lambda x: x[0])
    sessions: Dict[str, List[Position]] = {}
    idx = 0
    last_ts: Optional[int] = None
    seen = set()
    for ts, p in events:
        if last_ts is not None and ts - last_ts > gap_sec:
            idx += 1
        sid = "session-%02d" % idx
        if p.ticket not in seen:
            sessions.setdefault(sid, []).append(p)
            seen.add(p.ticket)
        last_ts = ts
    return sessions


def score_trade(pos: Position, balance: float = 1000.0) -> float:
    """纯规则 0-100：结果 40 / 纪律 30 / 风险 20 / 时长 10。"""
    result = 40.0 if pos.pnl > 0 else (20.0 if pos.pnl == 0 else 0.0)
    discipline = 30.0 if pos.close_reason in ("take_profit", "hard_stop", "breakeven", "impulse_lock", "time_limit") else 10.0
    risk_pct = abs(min(0.0, pos.pnl)) / max(1.0, balance) * 100
    risk = 20.0 if risk_pct <= 1.0 else (10.0 if risk_pct <= 3.0 else 0.0)
    hold = (pos.close_ts or pos.entry_ts) - pos.entry_ts
    duration = 10.0 if 60 <= hold <= 10800 else 5.0
    return round(result + discipline + risk + duration, 1)


def session_summary(session_id: str, positions: List[Position], balance: float = 1000.0) -> SessionSummary:
    n = len(positions)
    if n == 0:
        return SessionSummary(session_id, 0)
    holds = [max(0, (p.close_ts or p.entry_ts) - p.entry_ts) for p in positions]
    flags = []
    ordered = sorted(positions, key=lambda p: p.entry_ts)
    for i, p in enumerate(ordered):
        if i > 0 and p.pnl < 0 and p.entry_ts - (ordered[i - 1].close_ts or ordered[i - 1].entry_ts) <= 300:
            flags.append("报复单")
        if holds[i] < 60:
            flags.append("手痒")
        if p.lot > 0.10:
            flags.append("超仓")
    med_stop = statistics.median([abs(p.entry_price - (p.sl or p.entry_price)) for p in positions])
    for p in positions:
        if abs(p.entry_price - (p.sl or p.entry_price)) > 2 * med_stop and med_stop > 0:
            flags.append("宽止损")
    unique = sorted(set(flags))
    return SessionSummary(
        session_id=session_id, count=n,
        median_hold_sec=round(statistics.median(holds), 1),
        max_risk_pct=round(max(abs(min(0.0, p.pnl)) / max(1.0, balance) * 100 for p in positions), 2),
        stop_width_usd=round(med_stop, 3),
        manual_close_ratio=round(sum(1 for p in positions if p.close_reason == "manual") / n, 3),
        flags=unique,
        score=round(statistics.mean(score_trade(p, balance) for p in positions), 1),
        sample_sufficient=(n >= 5),
    )


def _grade(score: float) -> str:
    if score >= 80:
        return "A"
    if score >= 65:
        return "B"
    if score >= 50:
        return "C"
    if score >= 35:
        return "D"
    if score >= 20:
        return "E"
    return "F"


def account_grades(positions: List[Position], balance: float = 1000.0) -> Dict[str, str]:
    """六维取最差项，不做加权平均。"""
    n = len(positions)
    if n < 5:
        return {"样本": "F", "综合": "F"}
    pnls = [p.pnl for p in positions]
    Avg = statistics.mean(pnls)
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p < 0]
    win_rate = len(wins) / n
    payoff = (statistics.mean(wins) / abs(statistics.mean(losses))) if wins and losses else 0.0
    breakeven = 1.0 / (1.0 + payoff) if payoff > 0 else 1.0
    std = statistics.pstdev(pnls) if n > 1 else 0.0
    stability = max(0.0, 50.0 - std * 10)
    risk = max(0.0, 100.0 - sum(abs(min(0.0, p.pnl)) / max(1.0, balance) * 100 for p in pnls) / n * 20)
    discipline = statistics.mean(score_trade(p, balance) for p in positions)
    sample = min(100.0, n * 5.0)
    grades = {
        "期望": _grade(max(0.0, min(100.0, 50.0 + Avg * 25))),
        "盈亏平衡边际": _grade(max(0.0, min(100.0, (breakeven - win_rate) * 200 + 50))),
        "稳定性": _grade(stability),
        "风险": _grade(risk),
        "纪律": _grade(discipline),
        "样本": _grade(sample),
    }
    order = {"A": 0, "B": 1, "C": 2, "D": 3, "E": 4, "F": 5}
    grades["综合"] = min(grades.values(), key=lambda g: order[g])
    return grades
