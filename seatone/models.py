"""核心数据模型：全部为不可变或显式结构，便于留痕与回放。"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class Bar:
    """一根 M1 K 线。source 必须显式标注来源，合成数据不得冒充真实行情。"""
    ts: int            # Unix 秒
    open: float
    high: float
    low: float
    close: float
    source: str = "SYNTHETIC"

    @property
    def range(self) -> float:
        return self.high - self.low


@dataclass(frozen=True)
class FeatureSnapshot:
    """给决策层的结构化结论，不含原始 K 线。"""
    er: float
    close_pos: float
    streak: int
    atr_mult: float
    bar_shape: str
    ma28: float
    amplitude: float
    atr: float
    bar_count: int

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Regime:
    name: str  # "range" | "trend" | "mixed"
    allow_wait_anchor: bool

    @property
    def tp_threshold(self) -> float:
        return 3.25 if self.name == "range" else 7.00

    @property
    def max_hold_sec(self) -> int:
        return 3600 if self.name == "range" else 10800


@dataclass(frozen=True)
class Decision:
    act: bool
    p_up: float
    agree: bool
    reason: str
    provider: str = "offline-rule"


@dataclass(frozen=True)
class RiskConfig:
    hard_stop_usd: float = 3.00
    entry_sl_distance: float = 3.00
    breakeven_peak: float = 3.25
    impulse_lock_atr: float = 5.0
    impulse_trail_atr: float = 1.5
    min_lot: float = 0.01
    max_lot: float = 0.50
    weak_signal_band: float = 0.06
    cooldown_same_sec: int = 180
    cooldown_reverse_sec: int = 60
    spread_cap_usd: float = 3.00
    decision_interval_sec: int = 60
    fast_check_sec: int = 5

    def validate(self) -> None:
        if self.hard_stop_usd <= 0 or self.entry_sl_distance <= 0:
            raise ValueError("止损参数必须为正")
        if self.min_lot <= 0 or self.max_lot < self.min_lot:
            raise ValueError("手数区间无效")
        if not (0 < self.weak_signal_band < 0.5):
            raise ValueError("弱信号带宽无效")


@dataclass(frozen=True)
class EntryAdvice:
    direction: int   # 1=多, -1=空, 0=不动
    lot: float
    reason: str


@dataclass
class Position:
    ticket: int
    symbol: str
    direction: int
    lot: float
    entry_price: float
    entry_ts: int
    sl: Optional[float]
    tp: Optional[float]
    regime: str
    peak_pnl: float = 0.0
    atr: float = 0.0
    entry_advice: int = 0
    would_veto: bool = False
    close_price: Optional[float] = None
    close_ts: Optional[int] = None
    close_reason: str = ""
    pnl: float = 0.0

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RoundRecord:
    ts: int
    symbol: str
    features: Dict[str, Any]
    regime: str
    decision: Dict[str, Any]
    advice: Dict[str, Any]
    action: str
    position: Optional[Dict[str, Any]] = None
    skip_reason: str = ""

    def as_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SessionSummary:
    session_id: str
    count: int
    median_hold_sec: float = 0.0
    max_risk_pct: float = 0.0
    stop_width_usd: float = 0.0
    manual_close_ratio: float = 0.0
    flags: List[str] = field(default_factory=list)
    score: float = 0.0
    sample_sufficient: bool = False
