# LoomGrid Pro / Pro Max 重构 · 交付物清单

> 2026-12-24 凌晨 · 对应仓库 main `53f6e5f`

## 1. 可运行的两个程序（源码）

| 线 | 入口 | 说明 |
|---|---|---|
| **Pro**（Fusion v2.3.40 的重构体） | `python -m pro` | QML 主窗 + 映射 / 预览（含预览图）/ 导出确认 三个对话框 |
| **Pro Max**（Ultra v3.2.10 的重构体） | `python -m pro_max` | 同骨架骨架 + Ultra 绘图栈 / 扫描栈原样搬运 |

```bash
cd C:\Users\LENOVO\.hanako\repos\loomgrid-audit
python -m pro          # 或 python -m pro_max
```

依赖：PySide6 6.11 · numpy · pandas · matplotlib · scipy（本机已装）。

## 2. 对拍与性能（可复跑）

| 命令 | 结果 |
|---|---|
| `python tools/parity_pro.py` | PARITY_PRO: ALL GREEN — 12 锚点 × 4 场景 = 48/48 |
| `python tools/parity_pro_max.py` | PARITY_PRO_MAX: ALL GREEN — 48/48 |
| `python tools/perf_pro.py` | Pro 0.182s / 65.3MB vs Fusion 0.801s / 120.1MB |
| `python tools/perf_pro_max.py` | Pro Max 0.180s / 66.0MB vs Ultra 1.032s / 148.4MB |
| `python notes/refactor/check_coverage.py notes/refactor/fusion-understanding.md notes/refactor/ultra-understanding.md` | COVERAGE 100% (9533/9533) / (36476/36476) |

记录：`baseline/parity-pro-2026-12-24.json` · `baseline/parity-pro-max-2026-12-24.json` ·
`baseline/perf-pro-2026-12-24.json` · `baseline/perf-pro-max-2026-12-24.json`

## 3. 文档

| 文档 | 内容 |
|---|---|
| `docs/adr/0001-pro-architecture.md` | Pro 架构（QML + 内核零改动 + 请求令牌 + 12 锚点对拍） |
| `docs/adr/0002-design-system.md` | 设计系统 v1（deep/light 双主题 token，实测对比度） |
| `docs/adr/0003-pro-max-architecture.md` | Pro Max 架构（`analysis/**` 17 模块 + `_units.py`） |
| `docs/adr/0004-motion-interaction.md` | 动效与交互设计系统 |
| `notes/refactor/fusion-understanding.md` | Fusion v2.3.40 逐行理解账本（9,533 行 · 100%） |
| `notes/refactor/ultra-understanding.md` | Ultra v3.2.10 逐行理解账本（36,476 行 · 100%） |
| `notes/refactor/gpt-session-02.md` | **GPT-6.3 Astra 会诊（真）** 60,864 字 · resp id `resp_06483d40…` · usage in 62,459 / out 54,875 |
| `notes/refactor/gpt-session-01.md` | deepseek-flash 代笔稿（已更正署名） |

## 4. 代码结构

```
pro/            Pro 包：app.py / contracts.py / pipeline/ / bridge/ / imaging/ / qml/
pro_max/        Pro Max 包：同骨架 + plot/ultra_plot.py + pipeline/ultra_scan.py + ultra_provider.py
lgui/           共用表现层 kit：theme token + ReplyChannel
tools/          parity_pro*.py · perf_pro*.py · extract_ultra_*.py
```

## 5. 已知缺口（复核 04 的两条 P1，下一场做）

1. `ultra-understanding.md` 的 732 个区间里约 47% 是占位文字（「空行/注释」），抽查 3 处把真实代码写成空行 —— 区间覆盖 100% 成立，但「逐行理解」内容需补实。
2. Pro Max 没有 `analysis/` 层（13 步诊断 / MILP / Forecast / MPC / extensions 未迁）；对拍 48/48 靠搬 `ultra_plot` / `ultra_scan` + `ultra_provider` patch 得来。
3. 未打包 exe；QML 界面只到骨架（专业分析窗、策略编辑器、模板/ETA 未迁）。
