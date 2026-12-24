# 算法 / 业务深审 · 摘要（2026-12-24）

审稿人：GPT-6.3 Astra（OpenAI /v1/responses，reasoning effort high）
原文：`notes/refactor/gpt-review-01-algorithms.md`（33,995 字）

## 第一批：`algorithms/`（13 个模块，3300 行）

GPT 判定：**12 个 ❌ 有 bug + 1 个 ⚠ 有疑点**。P0 一共 10 条（其中多条是「模型口径错」而不是笔误）。

### P0 清单（GPT 判定；「已核」= 我亲自打开源码看过）

| # | 位置 | 问题 | 我的核对 |
|---|---|---|---|
| 1 | `dispatch.py:380` | `benefit = np.maximum(buy, sell)` 当全部放电收益，**且没有「放电 ≤ 负荷」约束** → 负荷 0 也能按峰价套利 | **已核**（读 L374-383、无负荷约束），属实 |
| 2 | `dispatch.py:464` | 需量费直接扣全额、没减基准 → 「收益」口径错 | 未逐行核（GPT 判定） |
| 3 | `dispatch.py:151`+`154` | `simulate_daily_dispatch` 放电上限没乘 η、超放后靠 clamp 补能 | 未核 |
| 4 | `milp.py` | **没有 dt**：96 点数据当 1 h 算（电量/电费 ×4） | 未核 |
| 5 | `milp.py` | `X_IN[i] <= cons` → 推出 `Y_CH <= Y_DIS`，纯负荷项目无法从电网充电 | 未核 |
| 6 | `milp.py` | 无购售互斥、无充放互斥 | 未核 |
| 7 | `milp.py` | 多设备选型永远用 `devices[0]` 的效率 | 未核 |
| 8 | `milp.py` | 换电成本只算一次（yr==8） | 未核 |
| 9 | `milp.py` | `devices=[]` 时自动造一个 0 价设备 | 未核 |
| 10 | `battery.py` | EFC 只数循环次数不看幅度；雨流三点法闭合规则错 | 未核 |
| 11 | `loadgen.py` | 逐日归一化把周末/季节/日间系数抵消掉 | 未核 |
| 12 | `spaces.py` | 右端点/中点权重 ≠ 区间平均功率积分 | 未核 |
| 13 | `_common.py` | `_to_hour('abc')` → 0.0（非法时间静默变 00:00） | 未核 |

### P1 代表项（挑最要紧的）

- `finance.FinanceEngine.payback()` 回收期插值减错年份（§fin）
- `diagnostics` 白班制晚上判定符号反了（`evening_jump < 0`）
- `diagnostics._estimate_degradation` 标定说明与实际计算不一致（LFP 第 5 年 89.44% vs 注释 13 年）
- `periods` 24:00 用 `pd.Timestamp` 直接构造会炸；时段重叠三处规则不一致
- `pareto` 不可行方案当 0 收益进前沿；`max(1.0, cap*Pmax_ratio)` 功率下限硬造 1 kW
- `trace` 缺失 reported_revenue 反返回 match=True
- `sensitivity` n=0 崩；NaN 污染 Monte Carlo

### 影响面（我查的）

`algorithms.*` 被 **Pro Max 的 analysis 层**引用（`pro_max/analysis/_source.algo()`：diagnostics /
periods / spaces / battery / finance / dispatch / milp / …；另有 loadsim→loadgen、risk→sensitivity）。
Pro 侧（pro/）没有直接 import algorithms。

### 小老板要拍板的

GPT 说「前四项修复会改变历史项目的计算结果」。
按您的要求，**先报不改**：是否按 GPT 的 Top5 顺序修、修完是否接受历史数字变化，
等您一句话再动。`algorithms/` 之外的（core / services / pro / pro_max）审查还在跑。
