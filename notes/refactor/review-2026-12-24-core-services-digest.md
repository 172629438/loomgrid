# 算法 / 业务深审 · 摘要（第二批：core + services）

审稿人：GPT-6.3 Astra（reasoning high）
原文：`notes/refactor/gpt-review-02-core-services.md`（34,614 字）

范围：`core/timegrid.py` `core/spaces.py` `core/models.py` `core/periods.py` +
`services/tou.py` `provider.py` `capacity.py` `loadsim.py` `pvfeedback.py` `export.py`
`timeline.py` `tariff_ledger.py` `tasks.py`（共 13 个文件，3773 行）
未含：`core/ingest.py`、绘图实现、API 调用链、地方政策原文（GPT 自己声明）。

## 判定

| 模块 | 判定 |
|---|---|
| core/timegrid.py | ❌ |
| core/spaces.py | ❌ |
| core/models.py | ⚠ |
| core/periods.py | ❌ |
| services/tou.py | ❌ |
| services/provider.py | ❌ |
| services/capacity.py | ❌ |
| services/loadsim.py | ❌ |
| services/pvfeedback.py | ❌ |
| services/export.py | ❌ |
| services/timeline.py | ❌ |
| services/tariff_ledger.py | ⚠ |
| services/tasks.py | ❌ |

## GPT 的 Top 5（按收益）

| 排名 | 级别 | 改动 | 收益 |
|---|---|---|---|
| 1 | P0 | 修 `DataProvider._group_key()` —— 现在只返回文件级 `_cache_key()`，没带月份/资产/映射维度 → 跨月跨资产串数据 | 改造成本很低 |
| 2 | P0 | 用时段方向过滤占位段；修容量汇总与「天数不足反而推荐最大容量」 | 低-中 |
| 3 | P0 | 统一时间轴 + 采样语义（区间平均 vs 瞬时），补能量守恒重采样与积分 | 中-高 |
| 4 | P0 | 公共数据质量校验（NaN / Inf / 非法时间 / 缺点） | 中 |
| 5 | P1 | 交流侧空间 / 电池侧容量 / 效率 / DOD / SOC 口径边界；核省级策略数据 | 中-高 |

## 逐条 P0（GPT 原文摘）

- `core/timegrid._parse_min`：`08:60`→540、`12:99`→819、`24:15`→1455、`-1:00`→60 全都当合法
- `core/spaces`：单个 NaN → 整段归零；瞬时积分权重 vs 区间平均；全标签无效时返回四列不等长
- `services/tou`：部分省份时段表与自身备注冲突
- `services/provider._group_key()`：跨月/跨资产串缓存；列顺序被缓存键忽略
- `services/capacity`：默认计算可能恒为 0；`drop_zero_placeholders` 误删真实零段；天数不足返回「全期最大容量」
- `services/pvfeedback`：非法时刻 9999 分钟 → 166.65 h → 虚假返送电量几十倍
- `services/timeline`：线性插值不保电量守恒；同点数≠同时间轴

## 备注

- 以上均为 GPT 静态审稿结论，我没有逐条复核（只核了上一批的 `dispatch.py` max(buy,sell) 一条，属实）。
- 按小老板的口径：**原逻辑有问题的先报，不动代码**。
- 尚未审：`core/ingest.py`、`pro_max/analysis/*`（38 文件 1.4 万行）、`pro/model/*`、
  `pro_max/plot/ultra_plot.py` 等 → 下一批。
