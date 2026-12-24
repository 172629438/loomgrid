# 复查记录 05 · `pro_max/analysis` 补审 05 批（9 模块：5 ❌ 4 ⚠）

> 复查人：金轮。原文：`gpt-review-05.md`
> 本轮只复查 ❌ 模块的主 P0（逐条点亮）；⚠ 模块暂记「待查」。

| 模块 | GPT 判 | 我查的主 P0 | 复查 | 证据 |
|---|---|---|---|---|
| curve_fit | ❌ | `compute_fitted_curves()` 删全 NaN 列后不恢复时间轴 | **属实** | `pro_max/analysis/curve_fit.py` `compute_fitted_curves` 里 `arr = arr[:, valid_cols]`（约 L1082）后直接跑拟合，返回长度= valid_cols 数，不还原原列 |
| forecast | ❌ | `_naive()` 切片 `train[-horizon:min(len(train), horizon*2)]` | **属实** | `forecast.py:242` 原文即 `train[-horizon:min(len(train), horizon * 2)]`（历史 60 天、horizon 7 时 start=53 > stop=14 → 空切片） |
| curve_fusion | ❌ | `_slice_to_month` 无匹配返回原数据；`is_raw_b` 比 `d[:2]`（"20"）而不是月 | **属实** | `curve_fusion.py:480-499`：`target_mm = month_str[-2:]`，`mask = [d[:2] == target_mm …]`，`if not indices: return data`（原样返回全量） |
| data_quality | ❌ | `_clean_asset_data_mad` 用 `median_curve[:arr.shape[1]]` 回写低分句 | **属实** | `data_quality.py:186` 原文 `clean_arr.append(median_curve[:arr.shape[1]])` |
| pv | ❌ | PVGIS `P` 单位 W 未转 kW（直接当功率曲线） | **属实** | `pv.py:159` `[item.get("P", 0) for …]` 直接进 `hourly_power`→`daily_hours`→`pv_profile`；只有 `annual_kwh` 才 `/1000`（L185） |
| time_fit | ⚠ | — | 待查 | |
| curve_plot | ⚠ | — | 待查 | |
| curve_naming | ⚠ | — | 待查 | |
| pv_month_match | ⚠ | — | 待查 | |

> 说明：每个 ❌ 模块 GPT 一般给了 2-5 条 P0，本轮只逐条核了「主 P0」那一条（行号见上），其余 P0 未逐条核。
