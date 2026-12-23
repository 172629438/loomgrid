# 架构决策记录（ADR）

> LoomGrid 重构期（Fusion v2.3.40 → **Pro**，Ultra v3.2.10 → **Pro Max**）的设计定稿。
> 每条 ADR 只写「定了什么、为什么、代价是什么、怎么验」。改设计先改 ADR，再改代码。

| 编号 | 标题 | 状态 |
|---|---|---|
| [0001](0001-pro-architecture.md) | Pro 架构：内核不动，表现层重写（QML + 单进程 Facade） | 已定稿 · 经 GPT 会诊复核 |
| [0002](0002-design-system.md) | 设计系统 v1：双主题 token、组件、六态、可达性 | 已定稿 |
| [0003](0003-pro-max-architecture.md) | Pro Max 架构：全功能线（Ultra v3.2.10 → Pro Max） | 已定稿 · 经 GPT 会诊复核 |
| [0004](0004-motion-interaction.md) | 动效与交互设计系统（Pro Max） | 已定稿 |

## 输入（事实来源）

| 材料 | 位置 |
|---|---|
| Fusion v2.3.40 逐行理解账本（9,533 行 · 100%） | `notes/refactor/fusion-understanding.md` |
| Ultra v3.2.10 逐行理解账本（36,476 行 · 100%） | `notes/refactor/ultra-understanding.md` |
| 旧版 Pro 重构方案（2026-11-10，方向稿） | `docs/Pro重构方案-v1.md` |
| 四程序深度理解报告 | `docs/深度理解报告.md` |
| 冻结基线（SHA-256） | `notes/refactor/README.md` |

## 状态约定

- **已定稿**：方向定、可据以动工。
- **GPT 会诊复核**：2026-12-24 02:37 真·GPT-6.3 Astra（reasoning.effort=max，直连 /v1/responses 流式）
  回了审查报告 `notes/refactor/gpt-session-02.md`（60,864 字；resp id resp_06483d40…）；00:37 首派因网络失败、
  01:25 重派误走 deepseek-flash（`gpt-session-01.md` 已更正为代笔稿）。
