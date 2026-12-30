# LoomGrid · Roadmap

> 2026-12-15 · 「行业顶尖」路线图：可信层 → 数据护城河 → 模型深度 → 交付层 → 社区
> 状态标记：✅ 已做 / 🚧 在做 / ⬜ 计划 / 💤 暂缓

## 已落地（2026-12-15）

- ✅ `docs/METHODOLOGY.md` —— 口径说明书（空间/容量/三引擎/MILP/月度需量/衰减/财务/loadgen/电价台账/已知边界）
- ✅ `docs/ACCURACY.md` + `tests/verify_accuracy.py` —— 18 个手算锚点（误差表可复算）
- ✅ `algorithms/battery.py` —— rainflow 循环计数 + SOH 曲线（EFC × DoD^0.8 × Arrhenius）
- ✅ `algorithms/sensitivity.py` —— tornado 单因子敏感 + Monte Carlo
- ✅ `algorithms/trace.py` —— 数字可溯源拆解（NPV 逐年 / 调度分项 ↔ revenue）
- ✅ `algorithms/pareto.py` —— 效率曲线 + 容量 Pareto 扫描
- ✅ `algorithms/casefile.py` + `tools/loomgrid_cli.py` —— case JSON 存/读/跑
- ✅ `services/tariff_ledger.py` —— 33 省电价政策台账（source/checked/usable/stale）
- ✅ `tools/ci_local.py` —— 本地一键门禁（7 套 verify + doc_numbers + ruff + mypy）
- ✅ 月度需量（`optimal_dispatch_lp(month_index=...)`）、多年度衰减调度（`multi_year_dispatch(soh_curve=...)`）
- ✅ ruff / mypy 配置（`pyproject.toml`）

## P1 · 可信层（继续加厚）

- 🚧 **外部对拍**：NREL SAM（PySAM 8.0.0 Battwatts）第一轮已做（2026-12-23，见 `docs/ACCURACY.md`）：
  同 case 同 dispatch — 首日指令与年放电量一致；充电量 / 净购差 −4.77% / −0.83% 来自 SAM 简化模型。
  余下：SAM 详细电池模型（BatteryStateful，显式效率参数）、Pvsamv1/grid、HOMER Grid（无授权）。—— 最高优先。
- ⬜ **不确定性进报告**：tornado/MC 接进 GUI 与报告模板（现在是算法层能力）。
- ✅ **8760 点月度需量耗时**（v3.2.13 实测）：744 点 1.0 s / 2160 点 2.9 s / **8760 点 82.2–82.7 s，optimal=True**（两次实测都是求解器最优，非时限可行）。
  2026-12-30：**LP 松弛优先精确加速**上线 —— 松弛解满足充放/购售互补条件时即为 MILP 最优解直接采用，冲突才回退 MILP；8760 点月度需量+变压器案例 **2.2 s、optimal=True**，96 点典型日 ~20ms→4.7ms。
  若未来更慢 → 按日分块 + 日间 SOC 边界衔接。

## P2 · 数据护城河（电价）

- ⬜ **政策历史台账**：每条记录的生效/失效日期、变更历史（当前只有「当前版 + checked」）。
- ⬜ **时效自动化**：盯各省发改委/电网公告 → 有更新进 issue 队列。
- ⬜ **市场化电价**：现货/中长期价输入已支持（`buy_price` 任意序列）；下一步：偏差考核、需求响应/虚拟电厂收益。
- ⬜ 两部制基本电费细项（容量 vs 需量）、力调电费、政府性基金及附加。

## P3 · 模型深度

- ✅ rainflow 4 点法（ASTM E1049-85）：`battery.rainflow_count_4point`（与 3 点法 EFC 一致，30 组随机）。
- ⬜ DoD/倍率/温度交互项标定。
- ⬜ 效率曲线：`pareto.efficiency_curve` 是 shape 假定 → 用厂家 PCS/电池曲线拟合替换。
- ✅ LP 的变压器容量约束：`optimal_dispatch_lp(transformer_capacity=…)`（净购电 ≤ cap）。
- ⬜ 多目标 Pareto 进界面（收益 / 寿命 / 需量 → 三选一决策页）。
- ⬜ 光伏衰减 / 温度模型、需量预测。

## P4 · 交付层

- ⬜ 报告：METHODOLOGY 引用、假设列表、敏感性、可溯源数字。
- ✅ 批量测算 CLI（2026-12-30）：`demo / run / sweep / sensitivity / trace / npv / batch`；`batch pro|pro_max <files...> --out DIR` 直接走无头出图管线（Pro / Pro Max 实测各出图 1 张 + HTML 报告）；`sweep` 输出容量 Pareto 前沿，`sensitivity` 输出 tornado + Monte Carlo。
- ✅ PyPI 发布：`loomgrid-algos` 3.2.4 已上架（2026-12-24），3.2.5 已发（2026-12-28）→ https://pypi.org/project/loomgrid-algos/
- ⬜ 桌面版（Ultra/Fusion）接入新算法能力。

## P5 · 工程 / 社区

- ⬜ CI matrix：py3.10–3.13 × win/linux；coverage 门限。
- ⬜ CI workflow 的 `check_wheel.py` EXPECTED 需同步到 15 文件
  （改 `.github/workflows/*` 需要 `workflow` scope 的 token）。
- 🚧 英文文档：`docs/METHODOLOGY_EN.md` 已加（摘要版）；可扩全译 / ACCURACY 英文章节。
- ⬜ 公开 benchmark 数据集（anchors 之外），欢迎 PR 提交。

### 不做

- 不做微网 / 离网 / 多能互补（HOMER 主场）。
- 不合并三引擎（它是验算手段）。
- 不在 benchmark 补齐前继续堆功能。
