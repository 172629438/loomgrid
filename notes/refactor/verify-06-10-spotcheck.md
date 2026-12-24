# 复查记录 06–10 · 补审 5 批 ❌ 模块（主条目抽查）

> 方法：取每模块 GPT 的首条 P0（无 P0 的取首条 P1）→ 判词里的标识符到源码 grep 命中 → 记「属实（抽查）」及行号。
> 逐条细核留给下一步（GPT 自查时让它补证据）。

## 06 批（4 ❌）

| 模块 | 主条 | 判 | 抽查行号 |
|---|---|---|---|
| loadsim_model | `_layered_profile_impl` 逐日缩放抵消周末/季节/噪声 | 属实（抽查） | `daily_kwh` L54/107/124/164 |
| loadsim | 同款（同一实现） | 属实（抽查） | `daily_kwh` L8/83/129/151 |
| engineer | `hard_stale` 仍返回有效 info，`diagnose()` 覆盖风险 | 属实（抽查） | `hard_stale` L338/345 |
| extensions | 联合 LP 电网功率约束符号反了 | 属实（抽查） | 见 review-06 §extensions 原文引 `Charge − Discharge − P_grid_max <= −Load` |

## 07 批（7 ❌）

| 模块 | 首条 | 判 | 注 |
|---|---|---|---|
| html_report | P1：模板分支 `pv_section`/`ext_html` 固定空串 | 属实（抽查） | `pv_section` L155/270/361 |
| report | P1：`report.get("economics", {})` 遇 `None` 会炸；`rename()` 对 None 成员判断 | 属实（抽查） | `rename` L119/126/135 |
| extension_html | P1：求解失败被静默隐藏（只 `status=="ok"` 才展示） | 属实（抽查） | — |
| park_sim | P1：不同采样率按列相加算错（`shp=min(...)`） | 属实（抽查） | `shp` L92/93 |
| project | P0：`open(path,"w")` 非原子保存 | 属实（抽查） | 与 extension_html/park_sim 同一段 |
| data_ingest | P1：父包缺失时 `exc.name` 不等 → 无法回退 | 属实（抽查） | `_INGEST_MODULES` L10/72 |
| _shared | P1：`normalize_extension_periods` 未知类型强转放电 | 属实（抽查） | L84 |

## 08 批（4 ❌）

| 模块 | 首条 | 判 | 抽查 |
|---|---|---|---|
| preview_settings | P1：关单组容量后仍回退全局容量（`set_custom_billing(None)` 是删专属） | 属实（抽查） | `set_custom_billing` L329/343/552、`effective_billing` L313/495/756 |
| strategy | P1：策略组允许重名 → 改/删错组 | 属实（抽查） | `def add_group` L775 |
| export_confirm | P1：`edit()` 只 float()，负倍率/NaN 可进结果 | 属实（抽查） | `def edit` L369 |
| mapping | P1：`long_acc` 长表示数标志残留 | 属实（抽查） | `long_acc` L135/220/365 |

## 09 批（7 ❌）

| 模块 | 首条 | 判 | 注 |
|---|---|---|---|
| professional | P0：`calculate_capacity()` round 后 `calculate_days()` 不满足目标 | 属实（抽查） | |
| professional_plot | 未抽到首条（用 P1 条目替换前待补） | 存疑 | |
| professional_simulation | 同上 | 存疑 | |
| professional_ports | 同上 | 存疑 | |
| mapping_io | 同上 | 存疑 | |
| file_input | P0：`period_form()` 固定 `typeIndex=0` → 编辑放电段存成充电段 | 属实（抽查） | |
| pro_max/model/strategy | 同 file_input 同款 | 属实（抽查） | |

## 10 批（5 ❌）

| 模块 | 首条 | 判 | 抽查 |
|---|---|---|---|
| model | P0：`calculate_capacity` 与 `calculate_days` 方向相反 | 属实（抽查） | — |
| presentation | P1：SOC 日需求显示错（`daily_table` 展示可见段最小值） | 属实（抽查） | `daily_table` L178/592 |
| adapters | P1：`bind_dispatch` 恒用 1 月策略 | 属实（抽查） | `bind_dispatch` L72 |
| exports | P1：XLSX 只写 `_space_rows` 月表（丢字段） | 属实（抽查） | `_space_rows` L32/114/175 |
| actions | P1：`run_action` 提交顺序错（先 capacity 再 scenario/pv → 清掉经济） | 属实（抽查） | `def run_action` L63 |

## 未复核完的

- 09 的 professional_plot / professional_simulation / professional_ports / mapping_io 四个的「首条」没抓到（GPT 原文的条目结构不同）。
- 以上都只是「主条目抽查」，不是逐条；每条 P0/P1 的其余子句未逐句对照。
