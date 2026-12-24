# 复查记录 01 · `algorithms/`（GPT 深审第 1 批，13 模块）

> 复查人：金轮（读源码 + 跑最小复现）。GPT 原文：`gpt-review-01-algorithms.md`
> 判定口径：**属实** = 源码能直接读到 / 复现命令能复现；**存疑** = 依赖口径或边界假设；**不属实** = 复现不出来。

| # | GPT 结论 | 复查 | 证据 |
|---|---|---|---|
| 1 | `dispatch.py:380` `max(buy, sell)` 当全部放电收益、无「放电≤负荷」约束 | **属实** | `algorithms/dispatch.py:380` `benefit = np.maximum(buy, sell)`；`:383` `c[T+t] = -benefit[t]*dt`；约束段无 `dis ≤ load`（`:411-454`） |
| 2 | 需量费按全额扣、未减基准 | **属实（口径类）** | `:385` `c[peak]=demand_rate`；`revenue = -res.fun`（`:464`）→ revenue = 套利 − 全额需量费，没有 `+ baseline_peak×rate` 的回加 |
| 3 | `simulate_daily_dispatch` 放电上限没乘 η，靠 clamp 补能 | **属实** | `:141` `charge_power = min(power_kw,(soc_high-soc)/dt)`、`:148` `soc += charge_power*dt*eff`；`:151` `discharge_power=min(power_kw,(soc-soc_low)/dt)`、`:152` `soc -= discharge_power*dt/eff` → 超放 → `:154` clamp |
| 4 | `milp.py` 没有 dt（96 点当 1h，×4） | **属实** | 桥接 `:364-387` 每天 `n_pts` 行（96 点 96 行、`h=t_idx*24/n_pts`）；`:147` `price*X_IN` 无 dt；`:200-202` SOC 递推无 dt |
| 5 | `milp.py` `X_IN<=cons` → 推 `Y_CH<=Y_DIS`，纯负荷无法电网充电 | **属实** | `:192` `solver.Add(X_IN[i] <= cons)`（注释标 v3.2fix 有意）；能量平衡 `:187` |
| 6 | `milp.py` 无购售互斥、无充放互斥 | **属实** | `:187-195` 全线性、无方向二元变量；整型只有选型 `Z/B_Z` |
| 7 | 多设备选型永远用 `devices[0]` 效率 | **属实** | `:115-116` `eta_ch = devices[0].eta_ch; eta_dis = devices[0].eta_dis` |
| 8 | 换电成本只算一次、折现年错位 | **属实** | `:162-166` `if _cell_yr < lifecycle and yr == _cell_yr: cf -= cell_cost`；折现 `(1+r)**(yr+1)` → yr=8 是第 9 年 |
| 9 | `devices=[]` 时自动造 0 价设备 | **属实** | `:112` `devices = config.devices or [MilpDevice(capacity=261.248, max_c_rate=0.5)]` + `MilpDevice.price` 默认 0（`:29`）；与 `__post_init__` 注释「空列表由入口报错」矛盾 |
| 10 | `battery` EFC 只数次数不看幅度；雨流三点法闭合规则错 | **属实** | `battery.py:63` `efc = len(cycles)+0.5*len(half)`；实测 `rainflow_count([0,1,0.8])` → `cycles=[0.2], half=[]`，而 `rainflow_count_4point([0,1,0.8])` → `half=[1.0,0.2]` |
| 11 | `loadgen` 逐日归一化抵消季节/周末/日间系数 | **属实** | `loadgen.py:216-219`：`profile = base*smoothed*atten*season + ...` → `actual_daily = sum(profile)*dt` → `scale=daily_kwh/actual_daily` → `load = profile*scale` |
| 12 | `spaces` 右端点/梯形权重 ≠ 区间平均功率积分 | **属实（口径类）** | `spaces.py` `segment_indices` 用 `searchsorted(..., side='right')` 含右端；`segment_weights` 首末各吃半格、中间前后均值；GPT 例 [0,1] 100↔300 会算出 200 而非 100 |
| 13 | `_common._to_hour('abc') → 0.0`，非法时间静默变 00:00 | **属实** | 实测 `_to_hour('abc') == 0.0`、`_to_hour(None) == 0.0` |
| 14 | `finance.FinanceEngine.payback()` 回收期插值减错年份 | **属实** | `algorithms/finance.py:82` 的 `cum - annual*max(0,(1-deg)**(y-2))` 减的是上一年 cf；手算 investment=150 / annual=100 / degradation=0.5 → 返回 3.0（正确 2.0）。IRR 不验残差一条未单独验（不背书） |

## 本轮顺手确认的其它（不在 GPT 清单）

- `core.timegrid._parse_min`：实测 `'08:60'→540`、`'12:99'→819`、`'24:15'→1455`、`'-1:00'→60`（对应第 2 批的 P0，已在此一并复现）

## 结论

第 1 批 13 条 P0 **全部属实**；另补了一条 GPT 清单里的 `finance.payback()`（#14，也属实）。
（其中 #2、#12 属「口径类」——是不是 bug 取决于业务约定；#5 是作者有意的 v3.2fix，权衡结果。）
**按 GPT 自查后的修正**：#3 另包含充电侧「上限少除 η」的保守问题；#2 不影响最优解、只影响报告值；#10 应拆成「雨流闭合」与「EFC 不看幅度」两个独立缺陷。

> 注：#14（finance.payback）是 GPT 自查之后补的——自查时它看到的 verify-01 只有 13 条，所以 gpt-selfcheck-01 里说「verify-01 的 13 条里没有 finance」，两者不矛盾。
