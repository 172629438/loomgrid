# LoomGrid 重构工作区 · notes/refactor

> 2026-12-24 起 · **主线**：Fusion v2.3.40 → **Pro**；Ultra v3.2.10 → **Pro Max**

## 目标（一句话）

先逐行理解、再与 GPT-6.3 Astra（max 思考）共同设计、然后重构成
**最强架构 / 最强性能 / 最强前端 UI** 的两个新程序（Pro Max 另加强动画、交互）；
**业务逻辑与旧程序等价**，要有对拍证据。

## 冻结基线（2026-12-24）

| 线 | 文件 | 行数 | SHA-256 |
|---|---|---:|---|
| Fusion v2.3.40 | `apps/负荷曲线批量生成工具 Pro 融合版 (v2.3).py` | 9,533 | `19002213126082d940c78a3e435f0600fd2cb681c4bafbe042fa1f2e6bb8c703` |
| Ultra v3.2.10 | `apps/负荷曲线批量生成Ultra.py` | 36,476 | `99371f550c37f00270d302f9e482649fbd0f4619a47398bc43b279d12519ccf4` |

> 以上基线取自 main `e73ef3c`（2026-12-24）。改前任何「先理解」的结论都以这两个 SHA 为准。

## 目录

| 文件 | 用途 |
|---|---|
| `fusion-inventory.json` / `ultra-inventory.json` | AST 顶层节点（类/函数）+ 方法清单，全部带 line range |
| `fusion-understanding.md` / `ultra-understanding.md` | **逐行理解账本**：line range → 符号 → 理解（覆盖 100%） |
| `check_coverage.py` | 账本覆盖校验：并集 == 1..N（100%），不过则退出 1 |
| `gpt-session-*.md` | 与 GPT-6.3 Astra 的会诊记录（请求摘要 / 响应要点） |
| `ultra-deep-1..6.md` | Ultra 6 段逐行精读原始报告（只读子代理产出，供账本复核） |

## 覆盖口径（"每一行都理解了"的判据）

1. 账本里每一行是一个区间条目：`| start-end | symbol | 理解 |`
2. `check_coverage.py` 读取这些区间，断言并集恰好覆盖 `1..N`，无重叠无遗漏。
3. 区间分两类：top-level 节点（AST 给出的精确 range）+ module-level 间隙段（imports/常量/注释块）。
4. 通过后打印 `COVERAGE 100% (N/N)`。

## 状态

- [x] 1 冻结 + 盘点（本文件 + inventory JSON）
- [x] 2 Fusion 逐行深读（账本）
- [x] 3 Ultra 逐行深读（账本）
- [x] 4 GPT 第一轮会诊（02:12 真·GPT-6.3 Astra，直连 /v1/responses 流式，`gpt-session-02.md`；
  01:25 重派误走 deepseek-flash → `gpt-session-01.md` 已更正为代笔稿）
- [x] 5 Pro 架构（`docs/adr/0001`）+ 设计系统（`0002`）+ 模块地图
- [x] 6 Pro Max 架构（`0003`）+ 动效/交互设计系统（`0004`）
- [x] 7 Pro 实现 + 对拍（48/48）+ 性能（0.182s / 65.3MB）
- [x] 8 Pro Max 实现 + 对拍（48/48）+ 性能（0.180s / 66.0MB）
- [x] 9 文档 / 命名收尾（README 命名块 + 入口）


## 2026-12-24 夜 · 复查 → GPT 自查 → 修复 → 补审

| 文件 | 用途 |
|---|---|
| verify-01-algorithms.md 等 4 份 | 我对四批 GPT 深审 P0 的逐条复查（属实/存疑+证据） |
| gpt-selfcheck-01.md | 把复查发回 GPT 自查（确认 23 / 撤回 18 / 降级口径 9） |
| gpt-koujing-01.md + koujing-decisions-2026-12-24.md | 口径 K1–K10 讨论：全部建议共存 |
| gpt-review-05..10.md + 两篇 digest | 补审：pro_max/analysis 其余 22 模块 + pro/model · pro_max/professional 18 模块 |
| ui-dialog-audit-2026-12-24.md | UI 对话框逐按钮点击审计（部分完成） |
| ISSUES-2026-12-24.md | 问题总台账（已修 23 条 + 未决） |
