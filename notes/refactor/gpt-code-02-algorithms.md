# LoomGrid · 批 2：algorithms 深度审查

本次按**实际结果错误 > 求解可靠性 > 数值稳定性 > 性能 > 可维护性**排序，筛选出 8 项值得落地的改动。

重点不是代码风格，而是那些可能导致**储能收益虚高、容量推荐错误、循环寿命失真、求解失败或财务指标错误**的问题。

以下补丁均基于你提供的源码编写：

- 不修改公开函数签名。
- 不修改正常输入的默认参数及返回结构。
- 旧代码片段按所贴源码逐字摘取，选用具有唯一性的上下文。
- 每个替换片段不超过 25 行。
- 对可能影响旧版数值对拍的改动，明确给出数学依据和测试建议。

**验证范围说明：**本次是源码级静态审查及数学推导，未实际运行仓库中的 1336 条 pytest 和旧版对拍脚本。下文不会把预期测试结果表述为已通过。

---

## 一、改进总览

| 编号 | 文件 | 核心问题 | 价值 | 回归风险 | 正常数值影响 |
|---|---|---|---|---|---|
| ALG-01 | milp.py | 桥接数据丢失日内时间，无法自动推断 dt | P0 | 低 | 修复时间戳 |
| ALG-02 | dispatch.py | NaN 负荷导致 SOC 轨迹凭空归零 | P0 | 极低 | 仅缺失点 |
| ALG-03 | milp.py | 允许同一时刻购售电，产生虚假套利 | P0 | 中高 | 有依据地修正 |
| ALG-04 | finance.py | Newton 可能收敛至小于 −100% 的伪 IRR | P1 | 低 | 仅异常迭代路径 |
| ALG-05 | milp.py | 求解异常被错误报告为不可行 | P1 | 极低 | 不影响数值 |
| ALG-06 | dispatch.py | 非法效率被静默替换或触发除零 | P1 | 低 | 仅非法输入 |
| ALG-07 | battery.py | 雨流转折点乘法下溢导致漏计循环 | P2 | 极低 | 仅极小幅度序列 |
| ALG-08 | milp.py | 8760h 建模反复构造 pandas 行对象 | P2 | 低 | 预期数值一致 |

---

# ALG-01｜修复 MILP 桥接数据丢失日内时间，打通自动 dt 推断

**优先级：P0｜风险：低｜建议第一批合入**

### 【为什么】

文件：`algorithms/milp.py`

函数：

- `bridge_ultra_to_milp()`
- `solve_milp_capacity()`

这是一个明确的上下游接口不兼容问题。

桥接函数已经计算了：

```python
h = t_idx * (24.0 / n_pts)
```

但是生成记录时，`datetime` 只保存日期：

```python
'datetime': dt_str,
```

因此一个具有 96 个采样点的自然日会变成：

```text
2024-01-01 00:00:00
2024-01-01 00:00:00
2024-01-01 00:00:00
...
```

而求解器在没有显式指定 `dt` 时要求：

```python
np.any(gaps <= 0)
```

不能成立。

结果是两个模块即使按照各自文档正常调用，也无法直接衔接。

```python
df = bridge_ultra_to_milp(monthly_data)
result = solve_milp_capacity(df, config)
```

多采样点数据会触发：

```text
ValueError: datetime 必须递增且等间隔，或显式指定 dt
```

如果上层通过强制 `dt=1.0` 绕过检查，15 分钟数据的电量积分还可能放大四倍。

### 【改动】

分两处替换。将每天的起始时间只解析一次，同时保留现有日期解析逻辑。

#### 替换 1：预计算当日零点及采样间隔

**旧代码：**

```python
            else:
                dt_str = str(raw_date)[:10]

            for t_idx in range(n_pts):
                h = t_idx * (24.0 / n_pts)
```

**→ 新代码：**

```python
            else:
                dt_str = str(raw_date)[:10]

            day_start = pd.Timestamp(dt_str)
            day_ns = 86_400_000_000_000

            for t_idx in range(n_pts):
                h = t_idx * (24.0 / n_pts)
                offset_ns = (t_idx * day_ns + n_pts // 2) // n_pts
```

#### 替换 2：保存真正的逐时刻时间戳

**旧代码：**

```python
                rows.append({
                    'datetime': dt_str,
                    'consume': max(0, load),
```

**→ 新代码：**

```python
                rows.append({
                    'datetime': day_start + pd.Timedelta(offset_ns, unit="ns"),
                    'consume': max(0, load),
```

这里使用整数纳秒计算，而不是逐点累加浮点小时，避免累计时间漂移。

保留函数末尾原有的 `pd.to_datetime()`，避免扩大补丁范围。

### 【风险】

`datetime` 的业务含义从“当天日期”恢复为“采样点时间”。

如果某些调用方使用：

```python
df.groupby("datetime")
```

统计每日数据，需要改为按 `df["datetime"].dt.normalize()` 分组。

`month`、`hour`、购售电价、负荷和光伏列均保持原有计算逻辑。

**建议测试：**

| 输入 | 预期 |
|---|---|
| 1 天 × 24 点 | 间隔 3600 秒 |
| 1 天 × 48 点 | 间隔 1800 秒 |
| 2 天 × 96 点 | 全部间隔 900 秒 |
| 1 天 × 288 点 | 间隔 300 秒 |
| 96 点跨午夜 | `23:45 → 次日 00:00` |
| 非连续自然日 | 仍由求解器拒绝自动推断 |

核心断言：

```python
gaps = df["datetime"].diff().dropna().dt.total_seconds()
np.testing.assert_allclose(gaps, 900.0, rtol=0, atol=1e-6)
assert df["datetime"].is_monotonic_increasing
assert df["datetime"].is_unique
```

注意：本补丁不会擅自补齐缺失自然日，也不改变已有的默认日期年份规则。

---

# ALG-02｜修复 NaN 负荷导致 SOC 轨迹出现虚假归零

**优先级：P0｜风险：极低｜建议直接合入**

### 【为什么】

文件：`algorithms/dispatch.py`

函数：`simulate_daily_dispatch()`

当前代码：

```python
if np.isnan(load): continue
```

直接跳过本时间步。

但 `soc_trajectory` 初始化为全零数组，本时间步没有写入 SOC，就会保留 `0.0`。

内部的实际 `soc` 并没有归零。

因此出现了**返回轨迹与内部电池状态不一致**的问题。

例如：

```python
load_array = np.array([[100.0, np.nan, 100.0, 100.0]])
initial_soc = 0.5
```

无任何充放策略时：

```text
原结果：[50, 50, 0, 50, 50]
正确值：[50, 50, 50, 50, 50]
```

这不只是绘图问题。

若后续将该轨迹用于 `battery.rainflow_count()`，一个缺失采样点就可能引入虚假的充放循环、吞吐量和电池衰减。

### 【改动】

**旧代码：**

```python
            seg_code_t = seg_code[t]
            load = load_array[d, t]
            if np.isnan(load): continue
            if seg_code_t == 1:
```

**→ 新代码：**

```python
            seg_code_t = seg_code[t]
            load = load_array[d, t]
            if np.isnan(load):
                # 缺失负荷不调度，但电池状态必须延续。
                soc_trajectory[d, t + 1] = soc_trajectory[d, t]
                continue
            if seg_code_t == 1:
```

直接复制上一时刻的百分比，而不是重新计算除法，可以保证缺失点 SOC 与上一时刻逐位一致。

### 【风险】

极低。

保持原来的行为：

- 缺失时刻不充电。
- 缺失时刻不放电。
- 不增加变压器限功率事件。
- 不进行负荷插值。
- 不改变内部 SOC。
- 不改变 `final_soc`。

只修正原先错误的轨迹输出。

**建议测试：**

```python
r = simulate_daily_dispatch(
    np.array([[100.0, np.nan, 100.0, 100.0]]),
    ["00:00", "06:00", "12:00", "18:00"],
    [],
    capacity_kwh=100,
    power_kw=50,
    initial_soc=0.5,
)

np.testing.assert_array_equal(
    r["soc_trajectory"],
    [[50.0, 50.0, 50.0, 50.0, 50.0]],
)
assert r["final_soc"] == 50.0
```

还应覆盖：

- 首点 NaN。
- 末点 NaN。
- 连续多个 NaN。
- 整天 NaN。
- 前一天末点与次日首点均为 NaN。

无 NaN 数据应与旧版完全一致。

---

# ALG-03｜容量规划增加购售电方向互斥，消除虚假套利

**优先级：P0｜风险：中高｜建议独立提交并专项对拍**

### 【为什么】

文件：`algorithms/milp.py`

函数：`solve_milp_capacity()`

这是本轮发现的最重要的优化模型正确性问题。

当前容量规划存在：

```python
solver.Add(X_OUT[i] <= prod)
solver.Add(X_IN[i] <= cons)
```

注释认为已经堵住了低价买电、高价转售。

但这两个约束不能保证：

\[
X_{\mathrm{IN},t}\times X_{\mathrm{OUT},t}=0
\]

即不能保证购售电互斥。

### 最小反例

设某时段：

| 参数 | 数值 |
|---|---:|
| 光伏发电 | 100 kW |
| 自身负荷 | 100 kW |
| 市电价格 | 0.30 元/kWh |
| 上网电价 | 0.80 元/kWh |
| 电池充放电 | 0 kW |
| 时间步长 | 1 h |

正常净计量模型：

```text
购电 = 0
售电 = 0
收益 = 0 元
```

但当前模型允许：

```text
购电 = 100 kW
售电 = 100 kW
收益 = 100 × (0.80 - 0.30)
     = 50 元
```

所有现有功率平衡和上下界约束均满足。

这笔收益与储能无关，却可能计入储能项目增量收益。

更关键的是：

- `benefit0` 使用净负荷计算。
- 有储能模型允许同时购买和出售。
- `dispatch.optimal_dispatch_lp()` 已采用购售互斥。

三个位置的计量口径不一致。

### 【改动】

仅在光伏与负荷都大于零时增加一个方向变量，使用已有的物理上界作为紧 Big-M。

**旧代码：**

```python
        # 电网约束
        solver.Add(X_IN[i] <= D[n_to_M[i]])
        solver.Add(X_OUT[i] <= prod)
        # v3.2fix: 买电不得超过自身负荷——堵住"买谷电转卖"的账面套利(原仅令 X_OUT≤prod, 无耦合)
        solver.Add(X_IN[i] <= cons)
        # 储能功率约束
```

**→ 新代码：**

```python
        # 电网约束：统一采用净计量，同一时段不得同时购售电。
        solver.Add(X_IN[i] <= D[n_to_M[i]])
        if prod > 0.0 and cons > 0.0:
            grid_buy = solver.BoolVar(f"grid_buy_{i}")
            solver.Add(X_IN[i] <= cons * grid_buy)
            solver.Add(X_OUT[i] <= prod * (1 - grid_buy))
        else:
            # 无光伏或无负荷时，原上界已自然确定购售方向。
            solver.Add(X_IN[i] <= cons)
            solver.Add(X_OUT[i] <= prod)
        # 储能功率约束
```

新增约束为：

\[
0\le X_{\mathrm{IN},t}\le L_tz_t
\]

\[
0\le X_{\mathrm{OUT},t}\le G_t(1-z_t)
\]

其中：

\[
z_t\in\{0,1\}
\]

没有使用任意的 `1e6` 或 `1e9` Big-M，直接复用既有功率边界，降低松弛模型的数值问题。

### 【风险】

这是 8 项中回归风险最高的一项，因为它修复的是**可行域定义**。

#### 风险一：旧版收益可能下降

尤其是：

- 上网价格高于购电价格。
- 负电价时段。
- 光伏高渗透率项目。
- 原模型存在同购同售的项目。

这种下降有明确的物理和计量依据。

#### 风险二：求解规模增大

8760 小时中有光伏且有负荷的时段将增加二进制变量。

建议同时记录：

```text
求解时间
最优目标值
设备数量
推荐容量
求解状态
最大约束残差
```

#### 风险三：计量合同差异

如果某些业务实际采用光伏全额上网、负荷独立购电的双计量合同，则不能直接套用净计量互斥。

但从当前 `benefit0` 和 `optimal_dispatch_lp()` 的实现来看，净计量是更一致的默认口径。

**建议测试：**

使用上述最小反例，设置：

```python
config.device_count = 1
config.discount_rate = 0.0
config.lifecycle = 1
```

设备价格设为零，`charge_sign=0`，排除储能操作影响。

断言：

```python
assert result.status == "optimal"
assert abs(result.objective) < 1e-6

assert np.all(
    np.minimum(result.purchase, result.export) <= 1e-6
)
```

同时检查普通电价场景的功率平衡：

```python
np.testing.assert_allclose(
    df["produce"].to_numpy()
    + result.purchase
    - result.export
    + result.discharge
    - result.charge,
    df["consume"].to_numpy(),
    atol=1e-6,
    rtol=0,
)
```

**不建议将本项与其他性能补丁一起提交**，否则求解时间或最优解发生变化时难以定位原因。

---

# ALG-04｜限制 IRR Newton 迭代的经济有效域，避免返回伪根

**优先级：P1｜风险：低**

### 【为什么】

文件：`algorithms/finance.py`

函数：`calc_irr()`

当前 Newton 迭代只检查：

```python
abs(dnpv) < 1e-12
```

以及：

```python
abs(new_rate - rate) < tolerance
```

没有检查：

- 当前迭代利率是否有限。
- 新利率是否有限。
- 利率是否大于 −100%。
- 导数或 NPV 是否已经为 NaN/Inf。

对于普通储能项目的一次性投资、正向年度现金流，标准折现模型的经济有效域为：

\[
r>-1
\]

但在整数次幂计算中，`r < -1` 并不必然产生异常，而可能收敛到数学上的另一个根。

### 可直接复现的反例

```python
calc_irr(
    investment=100,
    annual_cashflow=50,
    project_life=2,
    degradation=0,
    guess=-1.5,
)
```

对应：

\[
-100+\frac{50}{1+r}+\frac{50}{(1+r)^2}=0
\]

令：

\[
x=1+r
\]

则：

\[
100x^2-50x-50=0
\]

两个解分别为：

\[
r=0,\quad r=-1.5
\]

原实现从 `guess=-1.5` 开始，可能直接返回：

```text
-150.0%
```

而经济有效的 IRR 是：

```text
0.0%
```

现有函数已经实现了二分兜底，只需要让不合法的 Newton 路径及时进入兜底即可。

### 【改动】

#### 替换 1：屏蔽非法初值

**旧代码：**

```python
    try:
        rate = guess
        for _ in range(200):
            npv = -investment
            dnpv = 0.0
```

**→ 新代码：**

```python
    try:
        rate = guess
        for _ in range(200):
            # 标准折现现金流的经济有效域为 rate > -1。
            if not math.isfinite(rate) or rate <= -1.0:
                break
            npv = -investment
            dnpv = 0.0
```

#### 替换 2：拒绝非有限或越界的 Newton 更新

**旧代码：**

```python
            if abs(dnpv) < 1e-12:
                break
            new_rate = rate - npv / dnpv
            if abs(new_rate - rate) < tolerance:
                return new_rate * 100
            rate = new_rate
```

**→ 新代码：**

```python
            if (not math.isfinite(npv) or not math.isfinite(dnpv)
                    or abs(dnpv) < 1e-12):
                break
            new_rate = rate - npv / dnpv
            if not math.isfinite(new_rate) or new_rate <= -1.0:
                break
            if abs(new_rate - rate) < tolerance:
                return new_rate * 100
            rate = new_rate
```

不调整原有初始猜测、容差、迭代上限、百分比单位或二分区间。

### 【风险】

对于正常收敛的 Newton 路径，浮点运算顺序完全不变。

发生变化的仅是：

- 初值小于等于 −100%。
- Newton 更新越过 −100%。
- 中间计算出现非有限值。

这些情况原本可能返回不合法的 IRR，现在转入已有的二分逻辑。

**建议测试：**

```python
import pytest

assert calc_irr(
    100, 50, project_life=2,
    degradation=0, guess=-1.5,
) == pytest.approx(0.0, abs=1e-8)

assert calc_irr(
    100, 110, project_life=1,
    degradation=0,
) == pytest.approx(10.0, abs=1e-6)

assert calc_irr(
    100, 80, project_life=1,
    degradation=0,
) == pytest.approx(-20.0, abs=1e-6)
```

额外检查：

```python
irr = calc_irr(1000, 150)

assert irr is not None
assert irr > -100.0
assert math.isfinite(irr)
```

本补丁不扩大原有二分区间 `[-0.99, 10]`，因此极端 IRR 的完整覆盖应作为另外的财务规范变更处理。

---

# ALG-05｜区分真正不可行与求解器异常，避免误导容量规划

**优先级：P1｜风险：极低**

### 【为什么】

文件：`algorithms/milp.py`

函数：`solve_milp_capacity()`

当前代码将所有非最优、非可行结果统一映射为：

```python
result.status = 'infeasible'
```

但 OR-Tools 的状态含义并不相同。

| OR-Tools 状态 | 实际含义 | 当前返回 |
|---|---|---|
| `OPTIMAL` | 已求得最优解 | optimal |
| `FEASIBLE` | 已找到可行解 | feasible |
| `INFEASIBLE` | 已证明不可行 | infeasible |
| `UNBOUNDED` | 目标无界 | infeasible |
| `ABNORMAL` | 求解异常 | infeasible |
| `NOT_SOLVED` | 未完成求解 | infeasible |
| 其他错误状态 | 模型或求解错误 | infeasible |

这会导致 GUI 或上层业务做出错误判断。

例如：

```text
求解器异常
    ↓
返回 infeasible
    ↓
GUI 提示“当前配置无可行方案”
    ↓
用户错误调整容量或变压器参数
```

`MilpResult` 已经定义了 `error`，无需改变公开返回结构。

### 【改动】

**旧代码：**

```python
        result.status = 'optimal' if status == pywraplp.Solver.OPTIMAL else 'feasible'
    else:
        result.status = 'infeasible'

    return result
```

**→ 新代码：**

```python
        result.status = 'optimal' if status == pywraplp.Solver.OPTIMAL else 'feasible'
    elif status == pywraplp.Solver.INFEASIBLE:
        result.status = 'infeasible'
    else:
        # 无界、求解异常、未求解等均不等于已证明不可行。
        result.status = 'error'

    return result
```

### 【风险】

不影响任何已求得解的目标值、容量、功率和 SOC。

需要检查上层是否存在如下逻辑：

```python
if result.status == "infeasible":
    ...
else:
    使用求解结果
```

应当按成功状态白名单判断：

```python
if result.status in ("optimal", "feasible"):
    ...
```

**建议测试：**

通过 mock 求解器的 `Solve()` 返回值进行状态映射测试：

| 模拟状态 | 预期返回 |
|---|---|
| INFEASIBLE | infeasible |
| UNBOUNDED | error |
| ABNORMAL | error |
| NOT_SOLVED | error |

再保留一个真实不可行案例：

- 固定正容量。
- 禁止充放。
- 无光伏。
- 负荷 100 kW。
- 需量上限 50 kW。

真实不可行仍然必须返回 `infeasible`。

---

# ALG-06｜统一调度效率有效域，消除静默替换与除零

**优先级：P1｜风险：低**

### 【为什么】

文件：`algorithms/dispatch.py`

函数：

- `optimal_dispatch_lp()`
- `simulate_daily_dispatch()`

目前三个调度引擎对效率的处理不同。

| 引擎 | 效率为 0 时 |
|---|---|
| `greedy_dispatch_annual` | 抛 ValueError |
| `simulate_daily_dispatch` | 可能除零 |
| `optimal_dispatch_lp` | 放电效率被静默替换为 1.0 |

其中最危险的是：

```python
inv_eta_d = 1.0 / eta_d if eta_d > 0 else 1.0
```

例如用户传入：

```python
eta_d = 0
```

优化器实际使用的放电效率却是：

```python
eta_d = 1.0
```

也就是把无效设备计算为 100% 放电效率设备。

更隐蔽的是 `eta_d=np.nan`：

```python
np.nan > 0
```

结果为 False，同样会走到 `1.0` 分支。

而 `eta_c > 1` 或 `eta_d > 1` 又可能让优化模型获得非物理能量增益。

### 【改动】

#### 替换 1：在 MILP 建模之前校验效率

**旧代码：**

```python
    if T == 0 or not np.isfinite(dt) or dt <= 0:
        raise ValueError("负荷不能为空，dt 必须为正数")

    load_arr = np.asarray(load_kw, dtype=float)
```

**→ 新代码：**

```python
    if T == 0 or not np.isfinite(dt) or dt <= 0:
        raise ValueError("负荷不能为空，dt 必须为正数")
    if not (0.0 < eta_c <= 1.0 and 0.0 < eta_d <= 1.0):
        raise ValueError(
            f"充电/放电效率必须在 (0, 1] 之间: eta_c={eta_c}, eta_d={eta_d}"
        )

    load_arr = np.asarray(load_kw, dtype=float)
```

链式比较自然排除 NaN、正负无穷、零值和负值。

#### 替换 2：删除放电效率的静默兜底

**旧代码：**

```python
    inv_eta_d = 1.0 / eta_d if eta_d > 0 else 1.0
    r = 0
```

**→ 新代码：**

```python
    inv_eta_d = 1.0 / eta_d
    r = 0
```

#### 替换 3：逐日仿真增加同口径校验

**旧代码：**

```python
    hours = np.array([_parse_min(_normalize_time_column_name(t)) / 60.0 for t in time_labels])
    soc_trajectory = np.zeros((n_days, n_points + 1))
```

**→ 新代码：**

```python
    if not (0.0 < efficiency <= 1.0):
        raise ValueError(f"充放电效率必须在 (0, 1] 之间: efficiency={efficiency}")
    hours = np.array([_parse_min(_normalize_time_column_name(t)) / 60.0 for t in time_labels])
    soc_trajectory = np.zeros((n_days, n_points + 1))
```

校验位置刻意放在现有零容量、点数不足的提前返回之后，保留原有退化输入的兼容行为。

### 【风险】

合法效率输入的浮点计算路径不变。

原来依赖以下非标准行为的调用将收到 `ValueError`：

- 效率为 0。
- 效率为负。
- 效率超过 100%。
- 将百分数 `95` 误当比例 `0.95`。
- 效率为 NaN/Inf。

这是应当显式拒绝的输入，不建议自动将 `95` 转为 `0.95`，因为自动猜测单位会掩盖上游数据问题。

**建议测试：**

```python
@pytest.mark.parametrize(
    "eta",
    [0.0, -0.1, 1.01, 95.0, np.nan, np.inf, -np.inf],
)
def test_invalid_dispatch_efficiency(eta):
    with pytest.raises(ValueError):
        optimal_dispatch_lp(
            [100.0, 100.0],
            [0.3, 1.0],
            [0.2, 0.2],
            eta_d=eta,
        )
```

对以下合法值做旧版对拍：

```python
[0.8, 0.9, 0.93, 0.95, 0.999, 1.0]
```

对于使用 SCIP/HiGHS 的求解结果，应同时验证目标值和功率约束，而不仅是轨迹逐元素相等。

---

# ALG-07｜雨流转折点使用方向比较，避免乘法下溢漏计

**优先级：P2｜风险：极低**

### 【为什么】

文件：`algorithms/battery.py`

函数：`_turning_points()`

当前通过斜率乘积判断是否发生方向改变：

```python
(tp[-1] - tp[-2]) * (v - tp[-1]) < 0
```

数学上成立，但浮点运算中没有必要计算两个斜率的乘积。

例如：

```python
x = [0.0, 1e-200, 0.0]
```

实际发生了：

```text
上升 → 下降
```

但斜率乘积为：

\[
10^{-200}\times(-10^{-200})=-10^{-400}
\]

低于 IEEE-754 双精度可表示的最小非零数量级，下溢为 `-0.0`。

而：

```python
-0.0 < 0
```

为 False。

导致本应保留的转折点被覆盖。

这里还有一个小的性能问题：

```python
for v in x[1:]:
```

会复制一份长度为 `n-1` 的列表引用数组。

对于年度高分辨率轨迹，这是可以直接避免的额外分配。

### 【改动】

`itertools.islice` 可以避免列表切片复制，使用大小方向不等判断代替斜率乘积。

**旧代码：**

```python
    tp = [x[0]]
    for v in x[1:]:
        if v == tp[-1]:
            continue
        if len(tp) == 1 or (tp[-1] - tp[-2]) * (v - tp[-1]) < 0:
            tp.append(v)
        else:
            tp[-1] = v
    return tp
```

**→ 新代码：**

```python
    from itertools import islice

    tp = [x[0]]
    for v in islice(x, 1, None):
        last = tp[-1]
        if v == last:
            continue
        # 相邻非零斜率方向相反即为转折点，避免乘法下溢。
        if len(tp) == 1 or (last > tp[-2]) != (v > last):
            tp.append(v)
        else:
            tp[-1] = v
    return tp
```

对于已排除相邻重复值的有限序列：

\[
(a-b)(c-a)<0
\]

与：

```python
(a > b) != (c > a)
```

方向判断等价，后者不需要实际计算差值乘积。

### 【风险】

正常工程 SOC 序列应产生相同的：

- 转折点顺序。
- 完整循环幅度。
- 残余半循环幅度。
- 完整循环次数。

`efc` 本来就使用原始吞吐量独立计算，本补丁不改变其计算路径。

**建议测试：**

```python
r = rainflow_count([0.0, 1e-200, 0.0])

assert r["cycles"] == []
assert r["half_cycles"] == [1e-200, 1e-200]
assert r["efc"] == 1e-200
```

常规序列回归：

```python
cases = [
    [],
    [0.5],
    [0.5, 0.5, 0.5],
    [0.0, 1.0],
    [0.0, 1.0, 0.8],
    [0.0, 1.0, 0.0],
    [0.1, 0.9, 0.3, 0.8, 0.1],
    [0.1, 0.1, 0.9, 0.9, 0.1],
]
```

此外建议增加一个非常有价值的雨流守恒性质测试：

```python
r = rainflow_count(series, capacity_ref=capacity)

reconstructed = (
    sum(r["cycles"]) + 0.5 * sum(r["half_cycles"])
)

assert reconstructed == pytest.approx(
    r["efc"] * capacity,
    rel=1e-10,
    abs=1e-12,
)
```

该断言能同时捕获完整循环丢失、半循环丢失和错误闭合。

---

# ALG-08｜MILP 建模预提取列数组，消除逐时 pandas 行对象分配

**优先级：P2｜风险：低｜性能收益值得实测**

### 【为什么】

文件：`algorithms/milp.py`

函数：`solve_milp_capacity()`

目前有三处非常明显的 pandas 热路径。

```python
float(df.iloc[i]["FiT"])
```

```python
float(df.iloc[i]["price"])
```

```python
row = df.iloc[i]
```

它们位于两个目标表达式和一个逐时约束构造循环内。

对于年度数据：

| 数据规模 | `df.iloc[i]` 行提取次数 |
|---|---:|
| 8760 小时 | 26,280 |
| 35,040 个 15 分钟点 | 105,120 |
| 105,120 个 5 分钟点 | 315,360 |

每次行提取都可能产生：

- pandas Series 对象。
- 列索引解析。
- 混合 dtype 的行级类型处理。
- 临时对象分配。
- 后续 Python 垃圾回收压力。

尤其是 DataFrame 同时包含 `datetime`、浮点和整数列时，逐行提取完全没有必要。

这里不能简单将 OR-Tools 约束整体 NumPy 向量化，但可以把**数据访问和符号建模分离**。

### 【改动】

分四处替换，保持变量顺序、目标函数求和顺序和约束添加顺序不变。

#### 替换 1：一次性提取建模所需列

**旧代码：**

```python
    months = sorted(df["month"].unique())
    n = len(df)
    n_to_M = df["month"].tolist()
    UB = float(df[["consume", "produce"]].max().max())  # 决策变量上界
    Z_UB = 1000  # 最大设备数
```

**→ 新代码：**

```python
    months = sorted(df["month"].unique())
    n = len(df)
    n_to_M = df["month"].tolist()
    UB = float(df[["consume", "produce"]].max().max())  # 决策变量上界
    Z_UB = 1000  # 最大设备数

    # 列式提取，避免逐时 df.iloc[i] 构造混合类型 Series。
    produce_values = df["produce"].to_numpy(dtype=float, copy=False)
    consume_values = df["consume"].to_numpy(dtype=float, copy=False)
    fit_values = df["FiT"].to_numpy(dtype=float, copy=False)
    price_values = df["price"].to_numpy(dtype=float, copy=False)
    charge_signs = (
        df["charge_sign"].to_numpy(copy=False)
        if "charge_sign" in df.columns else None
    )
```

保留原有 UB 计算方式，避免顺带改变 pandas 对缺失值的处理语义。

`copy=False` 表示允许复用底层数组，不保证所有 dtype 都能零复制。

#### 替换 2：目标表达式使用列数组

**旧代码：**

```python
    export_income = solver.Sum(float(df.iloc[i]["FiT"]) * X_OUT[i] * dt for i in range(n))
    purchase_cost = solver.Sum(float(df.iloc[i]["price"]) * X_IN[i] * dt for i in range(n))
```

**→ 新代码：**

```python
    export_income = solver.Sum(
        float(fit_values[i]) * X_OUT[i] * dt for i in range(n)
    )
    purchase_cost = solver.Sum(
        float(price_values[i]) * X_IN[i] * dt for i in range(n)
    )
```

这里保留 `float()`，避免将 NumPy 标量直接交给 OR-Tools 的符号运算重载。

#### 替换 3：逐时约束不再提取整行

**旧代码：**

```python
    # ── 约束条件 ──
    for i in range(n):
        row = df.iloc[i]
        prod = float(row["produce"])
        cons = float(row["consume"])
```

**→ 新代码：**

```python
    # ── 约束条件 ──
    for i in range(n):
        prod = float(produce_values[i])
        cons = float(consume_values[i])
```

#### 替换 4：充放电标记使用预提取列

**旧代码：**

```python
        # 强制充放标记
        cs = row.get("charge_sign") if "charge_sign" in df.columns else None
        if cs is not None and not pd.isna(cs):
```

**→ 新代码：**

```python
        # 强制充放标记
        cs = charge_signs[i] if charge_signs is not None else None
        if cs is not None and not pd.isna(cs):
```

### 【风险】

对于正常数值类型 DataFrame，本项不改变数学模型。

保持：

- 所有变量创建顺序。
- 各项约束添加顺序。
- `solver.Sum` 的迭代顺序。
- 系数的乘法顺序。
- `float()` 标量转换。
- `charge_sign` 的缺失值判断。

主要需要防范 pandas 扩展 dtype 的差异，例如：

```text
Float64
Int64
object
pd.NA
```

如果某些列含有不可转换为空浮点的 `pd.NA`，异常可能比旧版更早出现，需要纳入输入兼容测试。

**建议测试：**

| DataFrame 类型 | 要点 |
|---|---|
| 全 float64 | 结果对拍 |
| float32 | 系数转换一致性 |
| 整数负荷 | 功率及收益 |
| 混合 datetime、float、int | 常规桥接场景 |
| 非连续 DataFrame index | 保持位置访问语义 |
| 无 charge_sign | 正常自由调度 |
| charge_sign 含 NaN | 保留自由时段 |
| charge_sign 为 ±1、0 | 保持方向约束 |

性能评测建议将建模和实际求解分开记录：

```text
DataFrame 预处理耗时
决策变量创建耗时
目标表达式创建耗时
约束创建耗时
Solver.Solve() 耗时
进程峰值内存
```

预期收益主要来自建模阶段，并不意味着 SCIP/CBC 的分支定界过程本身会加速。

不建议在没有基准测试的情况下承诺具体加速倍数。

---

# 二、建议的合入及对拍顺序

为了最大限度保住现有 1336 条 pytest 和旧版对拍基线，建议拆成三个提交批次。

## 第一批：确定性错误修复

```text
ALG-02  NaN 时刻 SOC 状态延续
ALG-05  求解器状态正确分类
ALG-06  非法效率显式拒绝
ALG-07  雨流转折点方向判断
```

建议提交信息：

```text
fix(algorithms): preserve SOC across missing samples and harden numerical guards
```

预期：

- 合法常规输入的财务及调度数值不变。
- 旧版正常场景的轨迹一致。
- 新增边界测试可复现修复前后的区别。

## 第二批：接口衔接、财务及建模性能

```text
ALG-01  恢复逐采样点 datetime
ALG-04  IRR 经济有效域保护
ALG-08  pandas 列式访问
```

建议提交信息：

```text
fix(algorithms): restore MILP timestamps and validate IRR iteration domain
```

```text
perf(milp): extract numeric columns before building solver expressions
```

重点对拍桥接后的时间步长、目标函数系数和正常 IRR。

## 第三批：优化模型正确性

```text
ALG-03  购售电互斥
```

建议独立提交：

```text
fix(milp): enforce mutually exclusive grid import and export
```

该项需要维护单独的预期差异清单。

不能简单以“与旧版收益不同”判定回归，应先检查旧版是否存在同时购售电造成的虚假收益。

---

# 三、四个模块的对拍验收标准

建议在原有逐字段对拍之外增加物理和数学不变量，这些断言比单纯比较旧版输出更能发现长期隐藏的错误。

| 模块 | 验收指标 | 推荐容差 |
|---|---|---|
| dispatch | 无 NaN 常规仿真轨迹 | 优先逐元素完全一致 |
| dispatch | SOC 上下限 | `atol=1e-9` |
| dispatch | 缺失点 SOC 状态延续 | 完全一致 |
| dispatch | LP 功率平衡 | `atol=1e-6` |
| milp | 功率平衡 | `atol=1e-6` |
| milp | 购售电互斥 | `min(in,out) <= 1e-6` |
| milp | 首末 SOC 闭环 | `atol=1e-6`，结合容量尺度 |
| milp | 正常场景目标值 | `rtol=1e-7`，结合求解精度 |
| finance | 正常 Newton 收敛结果 | 优先与旧版完全一致 |
| finance | IRR 经济有效域 | `IRR > -100%` |
| battery | 常规循环列表 | 完全一致 |
| battery | 吞吐量与雨流幅度守恒 | `rtol=1e-10` |

特别注意：**MILP 存在多重最优解时，不能只按逐时轨迹完全相同验收。** 应先验证目标值、可行性、能量守恒和所有硬约束，再判断不同轨迹是否属于等价最优解。

---

**最终建议：优先合入 ALG-01、ALG-02、ALG-05、ALG-06；ALG-03 单独进行业务口径确认和专项回归。** 其中 ALG-03 对储能投资测算可信度的影响最大，ALG-01 则直接影响两个核心模块能否正常衔接。其余改动均可以控制在局部替换范围内，无需重构整个算法层。