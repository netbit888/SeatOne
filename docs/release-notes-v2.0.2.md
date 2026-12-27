# SeatOne 2.0.2 发布说明（修复版）

**发布日期**：2026-12-27 · **Tag**：`v2.0.2` · **许可**：MIT

2.0.2 是 2.0.1 的运行时缺陷修复版本，不新增功能，不改变任何交易规则、参数、数据结构或离线边界。

## 修复内容

### 账户六维评级崩溃与综合评级取反

- **现象**：对 ≥ 5 笔已平仓交易调用 `account_grades` 时抛出 `AttributeError: 'float' object has no attribute 'pnl'`；即使修掉该异常，综合评级仍会取到六维中的最好项而非设计规格中的最差项。
- **原因**：`seatone/review.py` 的 `account_grades` 中 `pnls` 为 float 列表，风险分计算却写成 `abs(min(0.0, p.pnl))`；综合评级用 `min(grades.values(), key=lambda g: order[g])`，而 `order` 为 A=0…F=5，按该键取最小值得到的是最好等级。
- **修复**：风险分改为按元素值 `abs(min(0.0, x)) for x in pnls`；综合评级改为 `max(grades.values(), key=lambda g: order[g])`，按「六维取最差项」规格输出。
- **回归测试**：`tests/test_core.py` 新增 `test_account_grades_six_dimensions_worst`，覆盖高波动组（稳定性 F、综合 F）与稳定小样本组（样本 E、综合 E）两组断言，同时验证六维键完整。单测总数 11 → 12。

## 影响版本

仅 2.0.1 及更早版本的 `account_grades` 受影响。仪表盘 `/api/state` 使用的是 `session_summary` 与 `score_trade`，不受该崩溃影响；决策、风控、沙盘执行、留痕与交易规则均无问题。

## 验证记录

| 检查 | 结果 |
|---|---|
| 单元测试（`python -m unittest discover -s tests -v`） | 12 项全部通过 |
| `python run.py --selftest` | 通过（version 2.0.2） |
| 30 分钟合成回放（`--demo --steps 30`） | 30 轮、11 开 11 平、合成合计盈亏 +9.481 USD；程序输出六维 B / D / F / A / A / C，综合 F |
| 打包 exe | `--selftest` 与 `--demo --steps 30` 通过；仪表盘 `/` 与 `/api/state` 均返回 200，状态版本 2.0.2 |
| 安装器 | Inno Setup 6 编译通过，覆盖 2.0.1 安装目录 |

## 分发资产

| 资产 | 大小 | 说明 |
|---|---|---|
| `SeatOne-Setup-2.0.2.exe` | 10,003,766 字节 | 安装器，简体中文、免管理员、默认装到 `%LOCALAPPDATA%\Programs\SeatOne` |
| `SeatOne.exe` | 8,186,588 字节 | 单文件 exe，免 Python 环境 |
| `SeatOne-Portable-2.0.2.zip` | 8,006,330 字节 | 便携包（exe + README + LICENSE） |

SHA256：

```text
c80df773d4c4393c9ff83549ed49d2d826a5517f44281c1dd0dfdb742585ae76 *SeatOne-Setup-2.0.2.exe
bd6202d20b0f4b40676b5a7624e52f587929ba7dc3d4291392c43b5fdeb00f68 *SeatOne.exe
36254a84e9ad2baf0654b6bc43539e63f887a27ef3b962e04a2f561754185855 *SeatOne-Portable-2.0.2.zip
```

## 升级说明

- 2.0.1 用户直接运行 `SeatOne-Setup-2.0.2.exe` 覆盖安装即可，无需卸载，无数据迁移。
- 若正在运行旧版，先从控制台关闭或退出，再覆盖安装。
- 本版本仍严格离线：零付费 API、零 MT5/券商连接、行情全部为 `SYNTHETIC` 合成数据，仅用于架构与规则验证，不构成投资建议。
