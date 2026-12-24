# 口径决定（GPT 讨论结论）· 2026-12-24

> 来源：`notes/refactor/gpt-koujing-01.md`（GPT-6.3 Astra，22,045 字 — 撞 12k 输出上限被截尾）
> 小老板口径：**倾向共存**（若多种口径都真实存在）。

**结论：10 条全部建议共存**，但不是给用户加 10 个随意切换的开关，而是分四类设计：

| 类型 | 条目 | 原则 |
|---|---|---|
| 同时输出多个指标 | K1 需量收益基准、K3 容量口径、K6 EFC | 两种指标都独立有价值 → 都算 |
| 按数据真实语义选 | K2 积分语义、K5 24:00 归属、K8 容量线单位 | 由数据来源/物理定义决定，不靠用户偏好 |
| 精度等级共存 | K4 时间粒度 | 可估算，必须披露「估算值」 |
| 输入共存、内部统一 | K7 效率 | 多种输入表达，一套物理计算 |
| 真实业务规则共存 | K9 反送电、K10 负电价 | 由并网/电价合同决定 |

## 汇总表

| 口径 | 决定 | 新参数名 | 默认值 |
|---|---|---|---|
| K1 需量收益基准 | 共存，增量收益为正式指标 | `revenue_basis` | `incremental` |
| K2 积分语义 | 共存，数据集级配置 | `sample_semantics`、`timestamp_position` | `interval_average`、`start` |
| K3 容量口径 | 共存，独立指标体系 | `space_mode` | `geometric` |
| K4 时间粒度 | 共存，严格区分核算/估算 | `demand_policy`、`demand_window_minutes` | `strict`、`15` |
| K5 24:00 归属 | 共存，物理时间统一 | `midnight_24_belongs_to` | `auto` |
| K6 EFC | 共存，EFC 名称唯一化 | `cycle_metric`、`efc_capacity_basis` | `efc`、`rated` |
| K7 效率 | 输入共存、内部统一单向 | `efficiency_mode`、`eta_roundtrip`、`eta_charge`、`eta_discharge` | `roundtrip`、`0.90` |
| K8 容量线单位 | 共存，明确物理单位 | `capacity_basis`、`capacity_kw`、`transformer_kva`、`power_factor` | `active_kw` |
| K9 反送电 | 共存，默认禁止反送 | `allow_export`、`export_limit_kw`、`export_price` | `False` |
| K10 负电价 | 共存，统一有符号价格 | `negative_price_policy` | `allow`（需满足结算/求解条件） |

## 分阶段（GPT 给的顺序）

1. **P0 先建版本兼容 + 改误导性名称**：`calculation_version: "v1" | "v2"`；历史项目自动 v1，新建默认 v2。
   先把 K1/K3/K4/K6/K7/K8/K9/K10 的「标签/披露」补上（不改历史结果）。
2. **P0 统一时间轴**：K2 → K5 → K4（建 core/time_axis.py）。
3. **统一设备物理参数与约束**（K7 等）。
4. **统一电费结算、负电价、收益归因**（K1/K9/K10）。
5. **循环寿命与生命周期财务**（K6）。
6. **口径回归测试**（T1–T10）。

> 原文被 12k 输出上限截断（缺最后一段），结构完整（K1–K10 + 汇总表 + 六阶段）。
