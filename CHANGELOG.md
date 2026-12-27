# 更新日志（Changelog）

本文件记录 SeatOne 各版本的主要变更。格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本。

## [2.0.2] — 2026-12-27

修复账户六维复盘评级的运行时缺陷。

### 修复

- **六维评级崩溃**（`seatone/review.py`）：`account_grades` 对 float 列表 `pnls` 误用 `p.pnl`，导致 `AttributeError`，六维评级函数不可用。现按元素值 `x` 计算风险分。
- **综合评级取反**（`seatone/review.py`）：`order` 为 A=0…F=5，原用 `min` 实际取到最好维度，与「六维取最差项」规格相反；现改为 `max`。
- **回归测试**（`tests/test_core.py`）：新增 `test_account_grades_six_dimensions_worst`，覆盖高波动组（综合 F）与稳定小样本组（综合 E）两组断言。单测总数 11 → 12。

### 验证记录

- `python -m unittest discover -s tests -v`：12 项全部通过
- `python run.py --selftest`：通过（version 2.0.2）
- 30 分钟合成回放（30 根 M1）：11 开 11 平、+9.481 USD；程序输出六维 `B / D / F / A / A / C`，综合 `F`
- 重新构建单文件 `SeatOne.exe`、便携包与 Inno Setup 安装器，打包产物自检与仪表盘接口通过

### 升级说明

2.0.1 用户直接覆盖安装 2.0.2 即可，无需卸载或迁移数据；交易规则、参数与离线边界均未变化。

## [2.0.1] — 2026-12-26

修复 2.0.0 仪表盘数据接口运行时错误。

### 修复

- **仪表盘 `/api/state` 断连**（`seatone/dashboard.py`）：`Dashboard` 把传入的状态字典当函数调用，触发 `TypeError: 'dict' object is not callable`，请求线程异常退出，页面只能加载静态外壳、数据为空。现同时支持固定快照字典与返回最新状态的回调。
- **回归测试**（`tests/test_core.py`）：新增 2 项仪表盘测试——真实 HTTP 请求 `/api/state` 返回 200 与合法 JSON；回调形式状态可用。单测总数 9 → 11。

### 验证记录

- `python -m unittest discover -s tests -v`：11 项全部通过
- `python run.py --selftest`：通过（version 2.0.1）
- 打包 exe 仪表盘 `/` 与 `/api/state` 实测均返回 200

### 升级说明

2.0.0 用户直接覆盖安装 2.0.1 即可，无需卸载或迁移数据。

## [2.0.0] — 2026-12-26

首个独立仓库版本，按「约束驱动交付范式」全新架构重写：只保留功能规格，不复用旧项目代码。纯 Python 标准库、严格离线、零付费 API、零实盘连接。

### 新增

- **核心数据模型**（`seatone/models.py`）：`Bar`、`FeatureSnapshot`、`Regime`、`Decision`、`RiskConfig`、`EntryAdvice`、`Position`、`RoundRecord`、`SessionSummary`；`Bar.source` 默认且固定为 `SYNTHETIC`。
- **确定性合成行情**（`seatone/market.py`）：`MarketDataProvider` 协议与 `SyntheticMarket`，固定种子可复现，支持 `range` / `trend` / `mixed` 三种波动形态。
- **结构特征**（`seatone/features.py`）：14 根 M1 窗口计算 ER、收盘位置、连阳/连阴、ATR 倍数、K 线形态（`strong_bull` / `strong_bear` / `pin_top` / `pin_bottom` / `neutral`）与 MA28；行情分桶为震荡（ER < 0.30）、趋势（ER > 0.50）、混合。
- **决策层协议与离线规则引擎**（`seatone/decision.py`）：`DecisionProvider` 协议；`OfflineRuleDecisionProvider` 只消费特征快照与分桶结论，不接触原始 K 线；程序独立建议 `entry_advice` 与 `would_veto` 留痕。
- **风控纯函数**（`seatone/risk.py`）：
  - 入场闸门：决策触发、弱信号带 0.06、点差上限 3.00、同向冷却 180 秒 / 反向 60 秒
  - 手数换算边界 0.01–0.50
  - 出场判定顺序：硬止损 3.00 → 持仓上限（震荡 3600 秒 / 趋势 10800 秒）→ 趋势保本（峰值 ≥ 3.25）→ 脉冲锁利（5.0 ATR 触发、回撤 1.5 ATR）→ 止盈门槛（震荡 3.25 / 趋势 7.00）
- **离线执行层**（`seatone/execution.py`）：`Broker` 协议与纯内存 `PaperBroker`，`real_trading_enabled` 恒为 `False`。
- **留痕**（`seatone/journal.py`）：按轮追加 JSONL，记录特征、分桶、决策、程序建议、`would_veto`、动作、跳过原因与持仓快照。
- **盘后复盘**（`seatone/review.py`）：30 分钟间隔切场、逐笔 0–100 分（结果 40 / 纪律 30 / 风险 20 / 时长 10）、小样本（< 5 笔）降级为 F 且不展示胜率与盈亏比、账户六维取最差项评级。
- **闭环编排**（`seatone/orchestrator.py`）：单轮「取数 → 特征 → 分桶 → 决策 → 建议 → 风控 → 沙盘 → 留痕」；构造时拒绝 `real_trading_enabled=True` 的执行器。
- **只读本地仪表盘**（`seatone/dashboard.py`）：仅绑定 `127.0.0.1` 随机端口，只提供 `GET /` 与 `GET /api/state`，无写接口。
- **CLI 入口**（`run.py`）：`--selftest`、`--demo`、`--steps`、`--journal`、`--dashboard`、`--no-browser`。
- **测试**（`tests/test_core.py`）：9 项 `unittest`，覆盖合成行情确定性、特征与分桶阈值、弱信号与冷却、入场原因、手数边界、五类出场、离线边界拒绝、全链路留痕与小样本护栏。
- **分发物**：多尺寸 `assets/seatone.ico`、PyInstaller 单文件 `SeatOne.exe`、便携包 `SeatOne-Portable-2.0.0.zip`、Inno Setup 6 安装器 `SeatOne-Setup-2.0.0.exe`（简体中文、免管理员、默认装到 `%LOCALAPPDATA%\Programs\SeatOne`）。
- **项目文档**：`README.md`、`LICENSE`（MIT）、本更新日志与 `docs/release-notes-v2.0.0.md`。

### 未包含（有意排除）

- MT5 或任何券商连接、真实下单、真实账户读取
- 真实 LLM / 模型 API 调用与任何网络请求
- 应用内自动更新
- 从旧项目迁移数据或配置；2.0.0 为独立新仓库，与旧版 `ai-quant-agent` 无兼容承诺

### 验证记录

- `python -m unittest discover -s tests`：9 项全部通过
- `python run.py --selftest`：`SELFTEST OK | version 2.0.0 | source=SYNTHETIC | no network, no broker`
- `python run.py --demo --steps 120`：120 条留痕、11 次开仓、11 次平仓、合成合计盈亏 4.204（仅用于规则验证，不代表真实行情）
- 打包产物 `SeatOne.exe --selftest` 与合成回放通过
- 发布前敏感信息扫描 0 命中

### 已知限制

- 仅用于软件架构与规则验证，不具备实盘交易能力
- 沙盘手数与盈亏换算为可配置模拟系数，不是任何券商的真实合约规格
- 合成数据不反映真实点差、滑点、流动性与市场波动
- 由 PyInstaller `--onefile --console` 打包，运行时会出现控制台窗口并自动打开浏览器展示只读仪表盘

## 历史版本

2.0.0 之前的版本位于旧仓库 [`netbit888/ai-quant-agent`](https://github.com/netbit888/ai-quant-agent)（最高版本 1.5.45），不在本仓库的更新日志范围内。

[2.0.2]: https://github.com/netbit888/SeatOne/releases/tag/v2.0.2
[2.0.1]: https://github.com/netbit888/SeatOne/releases/tag/v2.0.1
[2.0.0]: https://github.com/netbit888/SeatOne/releases/tag/v2.0.0
