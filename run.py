#!/usr/bin/env python3
"""SeatOne 离线交易台入口：纯标准库、严格离线、零实盘。"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import webbrowser

from seatone.dashboard import Dashboard, state_payload
from seatone.features import calc_features, classify_regime
from seatone.journal import Journal
from seatone.market import SyntheticMarket
from seatone.orchestrator import OfflineOrchestrator
from seatone.risk import RiskConfig
from seatone.version import APP_NAME_ZH, APP_VERSION


def selftest() -> int:
    cfg = RiskConfig()
    cfg.validate()
    bars = SyntheticMarket(seed=20261022).bars(60)
    assert all(b.source == "SYNTHETIC" for b in bars)
    f = calc_features(bars[-40:])
    r = classify_regime(f)
    assert r.name in ("range", "trend", "mixed")
    with tempfile.TemporaryDirectory() as td:
        j = Journal(os.path.join(td, "rounds.jsonl"))
        o = OfflineOrchestrator(SyntheticMarket(), journal=j, cfg=cfg)
        res = o.run_synthetic(steps=60)
        assert res["source"] == "SYNTHETIC"
        assert res["records"] == 60
        assert len(j.read()) == 60
    print("SELFTEST OK | version", APP_VERSION, "| source=SYNTHETIC | no network, no broker")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=APP_NAME_ZH)
    ap.add_argument("--selftest", action="store_true", help="离线自检（不写文件、不联网）")
    ap.add_argument("--demo", action="store_true", help="合成数据回放并输出摘要")
    ap.add_argument("--steps", type=int, default=120, help="回放轮次")
    ap.add_argument("--journal", default="", help="留痕 JSONL 路径（默认临时目录）")
    ap.add_argument("--dashboard", action="store_true", help="启动本地只读仪表盘")
    ap.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    args = ap.parse_args()

    if args.selftest:
        return selftest()

    jpath = args.journal or os.path.join(tempfile.gettempdir(), "seatone_rounds.jsonl")
    j = Journal(jpath)
    o = OfflineOrchestrator(SyntheticMarket(), journal=j, cfg=RiskConfig())
    result = o.run_synthetic(steps=args.steps)

    if args.dashboard:
        state = state_payload(result)
        port = Dashboard(state).start()
        url = "http://127.0.0.1:%d/" % port
        print("SeatOne 只读仪表盘:", url, flush=True)
        print("数据来源: SYNTHETIC（合成测试）| 零付费 API | 零实盘", flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            import time
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            return 0

    summary = {k: result[k] for k in ("source", "steps", "records", "opens", "closed", "total_pnl")}
    summary["journal"] = jpath
    summary["version"] = APP_VERSION
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
