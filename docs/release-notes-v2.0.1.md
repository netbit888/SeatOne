# SeatOne 2.0.1 发布说明（修复版）

**发布日期**：2026-12-26 · **Tag**：`v2.0.1` · **许可**：MIT

2.0.1 是 2.0.0 的运行时缺陷修复版本，不新增功能，不改变任何交易规则、参数、数据结构或离线边界。

## 修复内容

### 仪表盘 `/api/state` 断开连接，页面无数据

- **现象**：启动 `SeatOne.exe` 或快捷方式后浏览器能打开仪表盘外壳，但回放摘要、决策流、盘后复盘全部空白；`/api/state` 请求无响应（连接被关闭）。
- **原因**：`seatone/dashboard.py` 的 `Dashboard` 把传入的状态字典当作回调函数调用，`outer.state()` 触发 `TypeError: 'dict' object is not callable`，处理线程异常退出。该错误只在发起数据请求时出现，`--selftest` 和 `--demo` 不经过 HTTP 服务，因此发布前未被覆盖。
- **修复**：`Dashboard.__init__` 同时接受固定状态字典与返回最新状态的回调；字典自动包装为取值函数，HTTP 层调用接口保持不变。
- **回归测试**：`tests/test_core.py` 新增 2 项测试——用真实 HTTP 请求 `/api/state` 断言 200、合法 JSON 与关键字段；回调形式状态同样可用。单测总数 9 → 11。

## 影响版本

仅 2.0.0 受影响。`--selftest`、`--demo`、决策、风控、沙盘、留痕与复盘逻辑均无问题。

## 验证记录

| 检查 | 结果 |
|---|---|
| 单元测试（`python -m unittest discover -s tests -v`） | 11 项全部通过 |
| `python run.py --selftest` | 通过（version 2.0.1） |
| 打包 exe | `/` 与 `/api/state` 实测返回 200，页面正常渲染数据 |
| 安装器 | Inno Setup 6 编译通过，覆盖 2.0.0 安装目录 |

## 分发资产

| 资产 | 大小 | 说明 |
|---|---|---|
| `SeatOne-Setup-2.0.1.exe` | 10,004,578 字节 | 安装器，简体中文、免管理员、默认装到 `%LOCALAPPDATA%\Programs\SeatOne` |
| `SeatOne.exe` | 8,186,960 字节 | 单文件 exe，免 Python 环境 |
| `SeatOne-Portable-2.0.1.zip` | 8,007,493 字节 | 便携包（exe + README + LICENSE） |

SHA256：

```text
6dc2f8571a7f0b8532a1961b9b38eb8a92ccf1ec746f7365b7066654e844d5c5 *SeatOne-Setup-2.0.1.exe
5e8cb08c6db74584ce14a602b61ee0a63ce04295867f9fa62e1fca2917e8208f *SeatOne.exe
252b5a25f7595981728d003aab020fb1df3577b098583fd542e71419f6aaecc3 *SeatOne-Portable-2.0.1.zip
```

## 升级说明

- 2.0.0 用户直接运行 `SeatOne-Setup-2.0.1.exe` 覆盖安装即可，无需卸载，无数据迁移。
- 若正在运行 2.0.0，先从托盘/控制台关闭或系统托盘退出，再覆盖安装。
- 本版本仍严格离线：零付费 API、零 MT5/券商连接、行情全部为 `SYNTHETIC` 合成数据，仅用于架构与规则验证，不构成投资建议。
