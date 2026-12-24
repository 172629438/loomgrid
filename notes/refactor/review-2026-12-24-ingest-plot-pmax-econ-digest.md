# 算法 / 业务深审 · 摘要（第三、四批）

审稿人：GPT-6.3 Astra（reasoning high）

## 第三批：`core/ingest.py` + `pro_max/plot/ultra_plot.py`

原文：`notes/refactor/gpt-review-03-ingest-plot.md`（39,574 字，**在 ultra_plot 的「优化建议」处被 20k 输出
上限截断**——缺「全局问题 / Top5」两节；`core/ingest.py` 部分完整）

- `core/ingest.py`：❌ 有 bug
  - P0：`_smart_classify_columns` 累计提示是整表级却作用到单列；区间电量 vs 累计示数混类
  - P0：`_to_dt` 的 `24:00` 判断误伤带秒时间；24:00 的自然日与业务归属没区分
  - P0：`_convert_accumulated_to_power` / `_wide_row_accumulated_to_power` 长表、宽表的差分归属相反
  - P0：`_mapping_is_long_shape` 合并时间戳的累计长表被分到宽表
  - P0：多资产跨日判断在分组之前；重复时间被强行给 3 分钟间隔；连续累计被误报「无法差分」
  - P1：分块读取仍全量留存（内存峰值）、`on_bad_lines='skip'` 静默丢行、缓存键不含解析参数
- `pro_max/plot/ultra_plot.py`：❌ 有 bug（**这一节被截断，只到优化建议中段**）
  - P0：`_draw_curves_core(replace_with_fit=True)` → `too_many` 未初始化（UnboundLocalError）
  - P0：`_calc_sliding_window_demand` 窗口多含了一个采样区间；不足完整窗口的均值也参加最大需量
  - P0：48/24 点数据被当可精确计算 15 分钟需量
  - P0：平段被误画成放电高峰；横轴按点数推算而非真实时间
  - P0：拟合曲线删除全 NaN 列后恢复位置错；`_fit_ahc_dtw` 超 200 天降采样可能无限递归

## 第四批：`pro_max/analysis/` 经济·容量·电价·优化·风险（13 个模块，4123 行）

原文：`notes/refactor/gpt-review-04-pmax-econ.md`（31,088 字）

判定：capacity ❌、dispatch ❌、demand ❌、finance ❌、settlement ⚠、settlement_extra ❌、
optimizer ❌、mpc ❌、tariff ❌、tariff_periods ❌、risk ❌、simulation ❌、comparison ❌

P0 摘录（每条都带源码位置，详见原文）：

| 模块 | P0 摘要 |
|---|---|
| capacity | 需量收益系统性高估：假定额定功率全用于削峰，不看尖峰时长/SOC/充电新峰 |
| demand | `rolling(min_periods=1)` 让首个采样点单独成为 15 分钟需量（5 分钟数据 [90,0,0] → 90kW 而不是 30）；24:00 归属错 |
| finance | 简单回收期插值减错年份；IRR 不验证残差、强行夹在 ±99% |
| settlement_extra | 恒定正电价时 `avg_peak = 均价×1.2` 虚构 20% 价差；负电价被 `max(0, ·)` 截断 |
| optimizer | SOC 方程缺 dt（96 点 ×4）；第一个时段不进 SOC 且无日终约束；光伏+电网可同时满功率充；折现回收期公式错；需量收益 `×demand_c/12` 又按「能削全部 p_kw」算；光伏利用率量纲错 |
| mpc | 第 0 步可免费充放、终态约束没进动态方程；同时充放套利；充电成本无依据打三折；削峰功率量纲错 |
| tariff | 市场化曲线被压成「最大值/最小值/中位数」再套默认时段 → 虚构固定分时策略 |
| risk | `econ.get('irr', 0)` 把失败结果当真实结果参与统计 |
| simulation | SOC 下限凭空多放电（同 dispatch 的 η 问题） |

GPT 的话：**如果只允许先改三个文件：`optimizer.py`、`mpc.py`、`finance.py`。**

## 汇总

| 批次 | 文件 | 字数 | 结论 |
|---|---|---|---|
| 01 | algorithms/（13 模块） | 33,995 | 12 ❌ 1 ⚠ |
| 02 | core + services（13 模块） | 34,614 | 11 ❌ 2 ⚠ |
| 03 | core/ingest + ultra_plot | 39,574（截断） | ❌ / ❌ |
| 04 | pro_max/analysis 经济层（13 模块） | 31,088 | 12 ❌ 1 ⚠ |

> 全部为 GPT 静态审稿结论；我只逐条核过 `dispatch.py` 的 `max(buy,sell)` 一条（属实）。
> 按小老板口径：**先报，不改**。
