"""行情源协议与确定性合成行情（严格离线，不接入任何真实券商或网络）。"""
from __future__ import annotations

import math
import random
from typing import Iterable, List, Protocol

from .models import Bar


class MarketDataProvider(Protocol):
    def bars(self, count: int) -> List[Bar]:
        ...


class SyntheticMarket:
    """用固定种子生成的合成 M1 序列，仅用于离线验证。

    所有 Bar.source 固定为 'SYNTHETIC'，不得用于实盘判断或对外呈现为真实行情。
    """

    def __init__(self, seed: int = 20261022, start_ts: int = 1761000000,
                 base_price: float = 2400.0, volatility: float = 0.9,
                 regime_mode: str = "mixed"):
        if volatility <= 0 or base_price <= 0:
            raise ValueError("合成行情参数必须为正")
        self.seed = seed
        self.start_ts = start_ts
        self.base_price = base_price
        self.volatility = volatility
        self.regime_mode = regime_mode

    def bars(self, count: int) -> List[Bar]:
        if count <= 0:
            return []
        rng = random.Random(self.seed)
        out: List[Bar] = []
        price = self.base_price
        for i in range(count):
            drift = 0.0
            if self.regime_mode == "trend":
                drift = 0.35 * self.volatility
            elif self.regime_mode == "range":
                drift = (self.base_price - price) * 0.06
            delta = rng.gauss(drift, self.volatility)
            op = price
            cl = op + delta
            wick_up = abs(rng.gauss(0, self.volatility * 0.45))
            wick_dn = abs(rng.gauss(0, self.volatility * 0.45))
            hi = max(op, cl) + wick_up
            lo = min(op, cl) - wick_dn
            out.append(Bar(ts=self.start_ts + i * 60, open=round(op, 3),
                           high=round(hi, 3), low=round(lo, 3),
                           close=round(cl, 3), source="SYNTHETIC"))
            price = cl
        return out


def window(bars: List[Bar], n: int) -> List[Bar]:
    return bars[-n:] if n > 0 else []
