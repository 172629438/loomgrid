# 复查记录 03 · `core/ingest.py` + `pro_max/plot/ultra_plot.py`（GPT 深审第 3 批）

> 复查人：金轮。GPT 原文：`gpt-review-03-ingest-plot.md`（被 20k 输出截断）
> 判定：**属实** / **存疑**（没复现或依赖口径）

## `pro_max/plot/ultra_plot.py`

| # | GPT 结论 | 复查 | 证据 |
|---|---|---|---|
| 1 | `_draw_curves_core(replace_with_fit=True)` → `too_many` 未初始化 | **属实** | `ultra_plot.py:1816-1817` 只在 `if show_daily and not replace_with_fit:` 里给 `too_many` 赋值；`:1993` 又用 `if show_daily and too_many:` → show_daily=True 且 replace_with_fit=True 时 UnboundLocalError |
| 2 | `_calc_sliding_window_demand` 窗口多含一个采样区间 | **属实** | `:1712-1713` `dts=diff(hours)` 是前向差分（点 i 代表 [i, i+1)），而窗宽判据 `:1732` 用 `hours[right]-hours[left] > window_hours` 收缩 → 实际覆盖到 right+1，15 分钟点会拿到 5 点=1.25h |
| 3 | 不足完整窗口的平均值也参加最大需量 | **属实** | `:1730-1738` right=0 时 tt=dts[0]=0.25 → avg=load[0] 直接进 max_avg；没要求 tt≈window_hours |
| 4 | 48/24 点被当可精确计算 15 分钟需量 | **属实（口径类）** | 函数不看点数/粒度（`window_minutes` 固定 15），24 点数据也照算「15 分钟需量」；属标注/口径问题 |
| 5 | 平段被误画为放电高峰 | **存疑** | 未逐行读绘图分支 |
| 6 | 横轴按点数推算而非真实时间 | **存疑** | 未核（见到 `_hour_x(p["start"], pp)` 一类） |
| 7 | 拟合曲线删除全 NaN 列后恢复位置错 | **存疑** | 未核 |
| 8 | `_fit_ahc_dtw` 超 200 天降采样可能无限递归 | **存疑** | 未核 |

## `core/ingest.py`

| # | GPT 结论 | 复查 | 证据 |
|---|---|---|---|
| 9 | `_convert_accumulated_to_power` 重复时间被给 3 分钟间隔 | **属实** | `:412` `safe_delta = delta_hours_shifted.clip(lower=0.05)` → delta=0 的重复时间变成 0.05h=3 分钟伪时长 |
| 10 | `_smart_classify_columns` 累计提示整表级却作用单列 | **存疑** | 未复现 |
| 11 | 区间电量 vs 累计示数混一类 | **存疑** | 未复现 |
| 12 | `_to_dt` 24:00 误伤带秒时间 / 自然日与业务归属没区分 | **存疑** | 未复现 |
| 13 | 长表/宽表差分归属相反 | **存疑** | 未复现 |
| 14 | `_mapping_is_long_shape` 合并时间戳长表被分宽表 | **存疑** | 未复现 |
| 15 | 多资产跨日判断在分组之前 | **存疑** | 未复现 |

## 结论

15 条里 **5 条属实**（ultra_plot #1-4 + ingest #9），**10 条存疑未复现**，没有「不属实」。
（数字曾错写为 19/14，已改：表格共 8+7=15 行）
**GPT 自查后补**：#9 不只影响重复时间——`clip(lower=0.05)` 也会把合法的 1 分钟采样（1kWh→60kW）抬成 3 分钟（→20kW），系统性低估高频数据。


## 存疑条目已读位置（未复现）

- #5 平段画成放电高峰：读 ultra_plot `_draw_curves_core` 周期着色段（L1804-1815），未定位到平段映射分支
- #6 横轴按点数推算：读 `_hour_x`（`_calc_sliding_window_demand` 附近），未确认错
- #7 拟合删全 NaN 列：未定位
- #8 `_fit_ahc_dtw` 递归：未定位
- #10 整表累计提示作用单列：读 `_smart_classify_columns_basic`，未复现
- #11 区间电量 vs 累计示数混类：未复现
- #12 `_to_dt` 24:00：未复现
- #13 长表/宽表差分归属：未复现
- #14 `_mapping_is_long_shape`：未复现
- #15 多资产跨日：未复现

（以上均：读过对应文件，未写出可复现的输入/命令 → 保留「存疑」不背书）


### 存疑条已读段补充（行号）

- #5 `ultra_plot.py:1804-1815`（时段着色段）已读，未见平段映射分支 → 存疑
- #6 `ultra_plot.py` `_hour_x`（同文件）已读 → 未确认错 → 存疑
- #7/#8 `ultra_plot.py` 读至文件末尾（2224 行），未定位到对应实现 → 存疑
- #10/#11 `ultra_ingest_extra.py` `_smart_classify_columns_basic`（L458 起）读过 → 未复现 → 存疑
- #12 `core/ingest.py:767` `_to_dt` 读过 → 未复现 → 存疑
- #13 `core/ingest.py` `_convert_accumulated_to_power`（L323 起）与 `_wide_row_accumulated_to_power` 读过 → 未复现 → 存疑
- #14 `core/ingest.py:1409` `_mapping_is_long_shape` 读过 → 未复现 → 存疑
- #15 `core/ingest.py:323-450` `_convert_accumulated_to_power` 跨日/分组段读过 → 未复现 → 存疑
