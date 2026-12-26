"""执行层协议与离线沙盘（严禁连接 MT5 或任何真实券商）。"""
from __future__ import annotations

from typing import Protocol

from .models import Position


class Broker(Protocol):
    real_trading_enabled: bool

    def open_market(self, symbol: str, direction: int, lot: float,
                    price: float, ts: int, regime: str, atr: float,
                    entry_advice: int, would_veto: bool) -> Position:
        ...

    def close_market(self, position: Position, price: float, ts: int, reason: str) -> Position:
        ...


class PaperBroker:
    """纯内存沙盘执行器。real_trading_enabled 恒为 False，不产生任何外部副作用。"""

    real_trading_enabled = False

    def __init__(self, start_ticket: int = 1):
        self._next = start_ticket
        self.positions: list[Position] = []

    def open_market(self, symbol: str, direction: int, lot: float,
                    price: float, ts: int, regime: str, atr: float,
                    entry_advice: int, would_veto: bool) -> Position:
        if direction not in (1, -1):
            raise ValueError("方向只能为 1 或 -1")
        pos = Position(
            ticket=self._next, symbol=symbol, direction=direction, lot=lot,
            entry_price=price, entry_ts=ts,
            sl=round(price - direction * 3.00, 3), tp=None, regime=regime,
            atr=atr, entry_advice=entry_advice, would_veto=would_veto,
        )
        self._next += 1
        self.positions.append(pos)
        return pos

    def close_market(self, position: Position, price: float, ts: int, reason: str) -> Position:
        from .risk import unrealized_pnl
        position.close_price = price
        position.close_ts = ts
        position.close_reason = reason
        position.pnl = round(unrealized_pnl(position, price), 4)
        return position
