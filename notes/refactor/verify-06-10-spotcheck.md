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

---

## GPT 自查裁定（gpt-selfcheck-02.md，2026-12-24 23:29）

32 条 ❌ 主条经 GPT 二次自查（只给了它我的抽查记录，没给源码）：

| 处理结果 | 数量 |
|---|---:|
| 同意，保留主条 | 3 |
| 同意但降级／补证 | 18 |
| 反驳原判 | 1 |
| 撤回原判 | 10 |

- 无条件保留 3 条：**curve_fit**（L1082 删全 NaN 列不恢复时间轴）、**forecast**（L242 `_naive` 历史 60 → horizon 7 空切片）、**curve_fusion**（L480–499 无匹配月份回退全量 + `d[:2]` 截取）。
- 反驳 1 条：extensions（联合 LP 功率约束符号其实对，是原审查错）。
- 撤回 10 条：engineer、preview_settings、mapping、professional_plot、professional_simulation、professional_ports、mapping_io、model、exports、actions。
- 降级 18 条里「技术机制成立、需补证」6 条：loadsim_model、loadsim、report、park_sim、data_ingest、export_confirm。
- 其余 12 条归为口径／策略问题，不当 bug 改。

### 已修（3 条保留主条 + 同源副本）

- `pro_max/analysis/curve_fit.py` + `pro_max/plot/ultra_plot.py` `compute_fitted_curves`：删全 NaN 列拟合后按原列位置还原（被删列填 NaN）。
- `pro_max/analysis/forecast.py` `_naive`：改取 `train[-horizon:]` 作平铺模板，不再出现 `train[-horizon:horizon*2]` 空切片。
- `pro_max/analysis/curve_fusion.py` `_slice_to_month`：无匹配月份返回空结果（0 行）；月份解析改用统一 `_month_of()`，带年份/无年份标签都认。
- 测试：`test_nan_column_removed_in_fit` 改断言 24 列 + 第 4 列 NaN；新增 `test_naive_long_history_no_empty_slice`、`test_slice_missing_month_returns_empty`、`test_slice_raw_b_with_year_labels`。

### 已修（6 条机制成立项里 4 条）

- `pro_max/analysis/report.py` `from_diagnosis`：8 个 `report.get(k, {})` 改 `report.get(k) or {}`，`risks` 同（值为 None 时 `"key" in None` 会炸）。
- `pro_max/analysis/data_ingest.py` `_resolve`：`ModuleNotFoundError.name` 是父包名时也继续下一候选。
- `pro_max/analysis/park_sim.py` `simulate_park`：资产曲线维度不一致直接 `ValueError`，不再按列静默截断。
- `pro_max/dialog_sessions.py` + `pro/model/export_confirm.py`：倍率/容量 `float()` 后补 `math.isfinite`，NaN/Inf 不再入表（`batch_billing` 也补）。
- 测试 +6：`test_report_from_diagnosis_none_sections`、`test_non_finite_inline_value_rejected`、`test_non_finite_billing_rejected`、`test_batch_non_finite_capacity_rejected`、`test_non_finite_multiplier_rejected`、`test_non_finite_billing_rejected`。
- 未改：loadsim_model / loadsim（固定日电量 vs 保留周末季节变化的模型取舍，GPT 也归入口径问题）。


