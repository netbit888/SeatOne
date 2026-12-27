# SeatOne 离线交易台

> 全新架构重写版 · 纯 Python 标准库 · 严格离线 · 零付费 API · 零实盘连接

SeatOne 2.0 是把原有交易台按「约束驱动交付范式」从零重写的一次架构重构：**只保留功能规格，不复用任何旧代码**。新版本把决策链、风控、执行、留痕与复盘拆成可独立测试的纯函数层，默认且强制运行在离线合成沙盘中。

> **重要边界**：本版本不包含 MT5 连接、真实 LLM API 调用、真实下单或自动更新下载。所有行情来自确定性合成数据源，每条 `Bar.source` 固定为 `SYNTHETIC`，仅用于软件架构与规则验证，不代表真实市场表现。

---

## 架构分层

| 层 | 模块 | 职责 |
|---|---|---|
| 数据模型 | `seatone/models.py` | Bar / FeatureSnapshot / Regime / Decision / RiskConfig / Position / RoundRecord |
| 行情源 | `seatone/market.py` | `MarketDataProvider` 协议 + `SyntheticMarket` 确定性合成源 |
| 特征 | `seatone/features.py` | 纯函数：ER、收盘位置、连阳连阴、ATR 倍数、K 线形态、MA28 |
| 分桶 | `seatone/features.py` | 震荡 `<0.30` / 趋势 `>0.50` / 混合；趋势停用等待锚点 |
| 决策 | `seatone/decision.py` | `DecisionProvider` 协议 + `OfflineRuleDecisionProvider`；只消费特征结论，不消费原始 K 线 |
| 风控 | `seatone/risk.py` | 弱信号过滤、冷却、点差上限、手数边界、硬止损、保本、脉冲锁利、止盈门槛、持仓上限 |
| 执行 | `seatone/execution.py` | `Broker` 协议 + `PaperBroker`；`real_trading_enabled` 恒为 `False` |
| 留痕 | `seatone/journal.py` | JSONL 追加：特征快照、决策、程序建议、`would_veto`、开平仓 |
| 复盘 | `seatone/review.py` | 场次切分（30 分钟）、纯规则评分、小样本护栏、账户六维取最差 |
| 编排 | `seatone/orchestrator.py` | 一轮闭环；拒绝接入 `real_trading_enabled=True` 的执行器 |
| 呈现 | `seatone/dashboard.py` | 只读本地仪表盘，仅绑定 `127.0.0.1`，无写接口 |

## 快速开始

```powershell
python run.py --selftest              # 离线自检，不写文件、不联网
python run.py --demo --steps 120      # 合成数据回放，输出 JSON 摘要
python run.py --dashboard             # 启动只读本地仪表盘
```

单测：`python -m unittest discover -s tests -v`（11 项，纯标准库 + 合成数据）。

桌面版从 Releases 下载 `SeatOne-Setup-2.0.2.exe` 或 `SeatOne.exe`，安装器默认装到 `%LOCALAPPDATA%\Programs\SeatOne`，免管理员权限，卸载保留账本目录。

## 规格来源与离线映射

功能规格参考原项目公开文档（行情分桶、特征结论、弱信号带、冷却时长、止损/止盈门槛、持仓上限、30 分钟切场、评分权重与小样本护栏）。离线映射规则：

- 真实模型 API → `DecisionProvider` 协议，`OfflineRuleDecisionProvider` 实现，零网络
- MT5 终端 → `Broker` 协议，`PaperBroker` 实现，零券商连接
- 真实行情 → `MarketDataProvider` 协议，`SyntheticMarket` 实现，显式标注 `SYNTHETIC`
- 真实下单 / 确认弹窗 / 应用内更新 → 本版本不实现

需要接入真实服务时，必须在独立分支中实现对应 Provider 并单独完成授权、风控与审计，不得绕过费用闸门与实盘确认。

## 数据与隐私

- 不发起任何网络请求；仪表盘仅绑定 `127.0.0.1` 随机端口
- 不读取、不保存任何账号密码、Token 或券商凭据
- 仅当指定 `--journal` 时写入本地 JSONL 留痕

## 已知限制

- 仅用于软件架构与规则验证，不具备实盘交易能力
- 沙盘手数换算为可配置模拟系数，不是任何券商的真实合约规格
- 合成数据不反映真实市场波动、点差、滑点或流动性

## 更新日志与发布说明

- [CHANGELOG.md](CHANGELOG.md)：全部版本变更记录
- [docs/release-notes-v2.0.0.md](docs/release-notes-v2.0.0.md)：2.0.0 发布说明（含参数表、验证结果与已知限制）
- [docs/release-notes-v2.0.1.md](docs/release-notes-v2.0.1.md)：2.0.1 修复说明（仪表盘 `/api/state` 异常）
- [docs/release-notes-v2.0.2.md](docs/release-notes-v2.0.2.md)：2.0.2 修复说明（账户六维复盘评级、资产大小与 SHA256）

## 许可

MIT License，详见 [LICENSE](LICENSE)。

---

> **免责声明**：以上内容基于公开数据和量化分析，仅供参考，不构成投资建议。市场有风险，投资需谨慎。任何投资决策应结合个人风险承受能力、资金状况和投资目标独立判断，必要时咨询持牌专业机构。过往表现不预示未来收益。
