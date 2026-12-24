# 复查记录 02 · `core` + `services`（GPT 深审第 2 批，13 模块）

> 复查人：金轮（读源码 + 跑最小复现）。GPT 原文：`gpt-review-02-core-services.md`
> 判定：**属实** / **存疑**（没复现或依赖口径）/ **不属实**

| # | GPT 结论 | 复查 | 证据 |
|---|---|---|---|
| 1 | `core/timegrid._parse_min` 非法时刻当合法 | **属实** | 实测 `'08:60'→540`、`'12:99'→819`、`'24:15'→1455`、`'-1:00'→60` |
| 2 | `services/provider._group_key()` 不含月份/资产 → 串缓存 | **属实** | 实测两个不同月/资产的 `GroupSummary`：`dp._group_key(s1) == dp._group_key(s2) → True`（键 = file/sheet/format/date_col/load_col/header/delimiter/…） |
| 3 | `services/capacity.summarize_daily_demand` 天数不足反而返回全期最大 | **属实** | `capacity.py:159` `if target_days is not None and 0 < target_days <= series.size`；不满足 → `:164 value = np.max(series)`、note「取全期最大值」 |
| 4 | `core/spaces` 积分语义（同第 1 批 #12） | **属实（口径类）** | `segment_indices` searchsorted `side='right'`；`segment_weights` 首末半格、中间前后均 |
| 5 | `core/spaces` 单个 NaN → 整段归零 | **属实** | `spaces.py:255/266/269/289/297` `np.sum(… * seg_dt)` 无 nan 处理 → `:313` `space = np.nan_to_num(space, nan=0.0)` → 一 NaN 整日归零 |
| 6 | `services/pvfeedback` 非法时刻 → 166.65h → 虚假返送 | **属实** | `pvfeedback.py:49-50` `_parse_min(...)/60.0` 不查 INVALID_MINUTES(9999) → 166.65h 直接进 `dt` 差分 |
| 7 | `services/timeline` 线性插值不守恒 / 同点数≠同时间轴 | **属实** | `timeline.py:74-92`：只判 `arr.shape[1] == max_points` 就跳；`np.interp(new_hours, old_hours, row)` 线性插值（区间平均功率不守恒） |
| 8 | `services/capacity` 默认计算恒 0 / `drop_zero_placeholders` 误删真实零段 | **存疑** | 注释 `capacity.py:32-37` 自认不过滤时 min_feasible/full_load 恒 0 → 前半可信；「误删真实零段」未复现 |
| 9 | `core/spaces` 全标签无效 → 四列不等长 | **属实** | `core/spaces.py:106-109`：`if hours.size == 0: … return [empty], [empty], [], []`（长 1,1,0,0；`algorithms/spaces.py:215-218` 同款） |
| 10 | `services/tou` 省份时段表与备注冲突 | **存疑** | 要逐省核表，未做 |

## 结论

10 条里 **8 条属实、2 条存疑（未复现）**——没有发现「不属实」的。（#9 于 2afaf02 改判属实）

待续：第 3 批（core/ingest + ultra_plot）、第 4 批（pro_max/analysis 经济层）。


## 存疑条目已读位置（未复现）

- #8 `services/capacity.py`：读 L32-37 注释 + L102-142（drop_zero_placeholders），未复现「误删真实零段」（`daily_demand_series` 里的过滤只看 ==0 的段）
- #10 `services/tou.py`：已读全篇（912 行）的时段表数据段，未逐省核表、未定位到冲突项
