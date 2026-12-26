"""结构特征纯函数：只向决策层输出结论，不输出原始 K 线。"""
from __future__ import annotations

from .models import Bar, FeatureSnapshot, Regime

WIN = 14
MA_WINDOW = 28


def _true_range(b: Bar, prev_close: float) -> float:
    return max(b.high - b.low, abs(b.high - prev_close), abs(b.low - prev_close))


def calc_features(bars: List[Bar]) -> FeatureSnapshot:
    if len(bars) < MA_WINDOW:
        raise ValueError("需要至少 %d 根 K 线计算特征与 MA28" % MA_WINDOW)
    win = bars[-WIN:]
    cur = bars[-1]
    net = abs(cur.close - win[0].open)
    total = sum(b.range for b in win)
    er = net / total if total > 0 else 0.0

    span = cur.range
    close_pos = (cur.close - cur.low) / span if span > 0 else 0.5

    streak = 0
    for b in reversed(bars):
        direction = 1 if b.close > b.open else (-1 if b.close < b.open else 0)
        if direction == 0:
            break
        if streak == 0:
            streak = direction
        elif direction == streak:
            streak += 1 if direction > 0 else -1
        else:
            break

    trs = [_true_range(b, bars[i - 1].close) for i, b in enumerate(bars[-WIN:], start=len(bars) - WIN)]
    atr = sum(trs) / len(trs)
    atr_mult = span / atr if atr > 0 else 0.0

    upper = (cur.high - max(cur.open, cur.close)) / span if span > 0 else 0.0
    lower = (min(cur.open, cur.close) - cur.low) / span if span > 0 else 0.0
    if upper > 0.45 and close_pos < 0.35:
        shape = "pin_top"
    elif lower > 0.45 and close_pos > 0.65:
        shape = "pin_bottom"
    elif close_pos > 0.70:
        shape = "strong_bull"
    elif close_pos < 0.30:
        shape = "strong_bear"
    else:
        shape = "neutral"

    ma28 = sum(b.close for b in bars[-MA_WINDOW:]) / MA_WINDOW
    return FeatureSnapshot(
        er=round(er, 4), close_pos=round(close_pos, 4), streak=streak,
        atr_mult=round(atr_mult, 4), bar_shape=shape, ma28=round(ma28, 4),
        amplitude=round(span, 4), atr=round(atr, 4), bar_count=len(bars),
    )


def classify_regime(features: FeatureSnapshot) -> Regime:
    """开仓时锁定行情分桶；趋势市物理停用等待锚点。"""
    if features.er < 0.30:
        return Regime("range", allow_wait_anchor=True)
    if features.er > 0.50:
        return Regime("trend", allow_wait_anchor=False)
    return Regime("mixed", allow_wait_anchor=False)
