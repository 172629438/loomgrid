## 逐模块结论

### pro_max/analysis/capacity.py

- 判定：❌ 有 bug
- 依据：`calc_investment()` 的容量成本与功率成本相加，量纲正确；但 `scan_capacity()` 将理论套利和理论削峰直接年化，未使用衰减参数，且财务收益与 LCOS 的成本口径不一致。
- 问题（若无写「无」）：
  - **P0｜需量收益系统性高估。** `scan_capacity()` 假定储能额定功率全部转化为削峰功率，不考虑尖峰持续时间、SOC、充电造成的新峰值以及可用容量。0.5h 与 6h 系统在相同功率下得到完全相同的需量收益，会严重误导容量选择。建议根据调度前后的月最大需量计算：
    ```python
    annual_demand_saving = sum(
        (before - after) * demand_charge_rate
        for before, after in zip(
            monthly_before, monthly_after, strict=True
        )
    )
    ```
    如果只有典型日，至少提供可实现削峰系数，并明确标注为估算结果。
  - **P1｜需量年化存在确定的比例偏差。** 当前使用 `365 / 30`，相当于一年收取 12.1667 个月的需量费，比 12 个月多约 1.39%。按月计费应乘 12。
  - **P1｜套利公式没有明确效率口径。** `capacity_kwh * 0.8 * price_spread` 只在 0.8 表示可交付电量比例、且价差已经扣除充电损耗时成立。若传入普通峰谷价差，则高估收益。以交流侧放电量为基准，应为：
    ```python
    daily_arbitrage = discharge_kwh * (
        peak_price - valley_price / rte
    )
    ```
    如果允许主动放弃亏损套利，再对可选套利收益取非负值。
  - **P1｜NPV、IRR、回收期使用毛收益。** 固定运维、变动运维只进入 LCOS，`degradation_rate` 完全未使用，`annual_savings` 与 `annual_revenue` 实际相同。应分别计算毛收益、运维费和逐年净现金流，并在 NPV、IRR、回收期中使用一致口径。
  - **P1｜空负荷产生虚构方案。** `peak_load = ... else 1.0` 会在没有负荷时生成储能投资方案。NaN、Inf、负负荷、非正时长、异常功率比例也没有充分校验。
    ```python
    if not load_profile:
        return []
    if not all(math.isfinite(x) and x >= 0 for x in load_profile):
        raise ValueError("负荷必须为有限非负数")
    if not (0 < start <= end and 0 < power_factor <= 1):
        raise ValueError("扫描范围或功率比例无效")
    ```
    若允许 NumPy 数组，第一行应使用 `len(load_profile) == 0`。
  - **P1｜没有倍率可行性检查。** `capacity = power * duration` 本身正确，但 0.5h 对应 2C，未验证电池是否支持。并且当前只扫描时长，功率始终固定为峰值的 30%，并非真正的功率—容量联合优化。
  - **P2｜NREL 成本单位需要核实。** 电池和 BOS 做了汇率换算，但 `_NREL_DATA.variable_om` 没有换算。如果该值为美元/kWh，则会低估变动运维费。`get_nrel_costs()` 的未知场景回退值还混用了中等电池成本与先进 BOS 成本。
  - **P2｜扫描步数没有上限。** 已防止浮点步长无法推进，但极小的有效 `step` 仍可能导致数亿次循环。未知敏感性参数也会被静默跳过。
- 优化建议：
  - 将投资参数解析、峰值计算移出重复计算路径，避免循环内 `calc_investment()` 再次解析相同参数。
  - 用整数索引生成时长，避免 `duration += step` 的累计误差，并设置最大扫描点数。
  - 将当前算法单独命名为“典型日快速估算”，与基于真实调度的容量优化明确区分。

### pro_max/analysis/dispatch.py

- 判定：❌ 有 bug
- 依据：可见的 `_legacy_user_side_bess()` 中，电网功率平衡、充放电互斥、SOC 更新及购电费用方向正确；问题主要是参数约束不完整及套利终态处理。文件末尾存在动态替换，实际运行版本还需核对 `algo("dispatch")`。
- 问题（若无写「无」）：
  - **P1｜初始 SOC、终态 SOC 和效率未完整校验。** `_validate()` 没有检查 `soc_min <= soc_max`、初始 SOC 是否在边界内、效率是否大于 0，也没有覆盖所有标量的 NaN/Inf。`eta_dis=0` 会直接除零，越界初始 SOC 可能产生虚假放电量。
    ```python
    if not (0 <= bess.soc_min <= bess.soc_max <= bess.capacity):
        raise ValueError("SOC 能量边界无效")
    if not (bess.soc_min <= inp.initial_soc <= bess.soc_max):
        raise ValueError("初始 SOC 越界")
    if not (0 < bess.eta_ch <= 1 and 0 < bess.eta_dis <= 1):
        raise ValueError("效率必须在 (0, 1] 内")
    if inp.terminal_soc_target is not None and not (
        bess.soc_min <= inp.terminal_soc_target <= bess.soc_max
    ):
        raise ValueError("终态 SOC 越界")
    ```
    这里的 SOC 实际为 **kWh**，不是 0～1 的比例。
  - **P1｜负需量费会使优化无界。** `max_grid` 只有下界，没有上界；当 `demand_charge_rate < 0` 时，最小化目标可以通过无限增大它持续下降。应拒绝非有限或负需量费。
  - **P1｜套利默认允许消耗初始库存。** `_legacy_bess_arbitrage()` 默认 `enforce_terminal_soc=False`，即使全天电价相同，也能靠放掉初始电量获得正收益。这对有限时域调度可以成立，但不能直接作为可重复日套利收益。用于经济测算时应强制终态等于初态，或者计入库存价值。
  - **P1｜独立套利入口几乎没有输入校验。** 空价格且强制终态时访问 `soc[-1]`，`eta=0` 会除零，默认 `initial_soc=5` 与自定义小容量也可能冲突。全零电价还应处理 PuLP 常数目标可能返回 `None` 的情况。
  - **P1｜时间序列只验证长度。** 时间戳乱序、重复、缺点、实际间隔与 `step_hours` 不一致均不会被发现。跨月数据还会共用一个 `max_grid`，若按月计费将少算需量费。
  - **P2｜负电价政策不一致。** 用户侧入口拒绝负电价，套利入口允许负电价。应明确“传统目录电价”和“现货价格”两类输入政策，而不是无条件拒绝所有负价。
  - **P2｜求解失败和约束报告不足。** 已检查 `Optimal`，但未区分求解器不可用、不可行、无界和超时；`constraint_violations={}` 始终为空，不能证明解满足约束。需量费为零时，辅助变量也不保证等于实际峰值，报告宜直接从 `grid_values` 重算。
- 优化建议：
  - 充放电互斥可由两个二元变量减为一个，数学语义不变：
    ```python
    model += charge[t] <= bess.p_ch_max * is_ch[t]
    model += discharge[t] <= bess.p_dis_max * (1 - is_ch[t])
    ```
  - 共用参数校验、SOC 平衡检查和求解状态处理函数。
  - 对实际绑定版本和 legacy 版本分别执行测试，避免只测到没有投入运行的兼容代码。

### pro_max/analysis/demand.py

- 判定：❌ 有 bug
- 依据：`calc_demand()` 的月度、日度最大值聚合方向正确，但 `calc_sliding_window()` 不是严格的完整时间窗口计算，`load_array_to_series()` 也没有处理 24:00 和计量区间归属。
- 问题（若无写「无」）：
  - **P0｜不完整窗口可能直接成为最大需量。** `rolling(..., min_periods=1)` 允许首个采样点单独成为 15 分钟需量。例如 5 分钟数据 `[90, 0, 0]`，完整窗口平均为 30kW，当前滑动结果最大值却是 90kW。固定窗口的 `resample().mean()` 同样可能接受不完整窗口。
    ```python
    steps = window_minutes // dt_minutes
    windows = power.rolling(
        window=steps,
        min_periods=steps,
    ).mean()
    ```
    以上仅适用于已经确认等间隔、无缺点且窗口整除采样间隔的数据。
  - **P0｜24:00 和月末计量归属错误。** `pd.Timestamp(f"{date_str} {time_str}")` 通常不能直接解析 `24:00`。即使改为次日 00:00，如果原始标签表示区间终点，1 月 31 日最后一笔电量也可能被归到 2 月。必须明确标签是区间起点还是终点。
    ```python
    ts = pd.Timestamp(date_str) + pd.Timedelta(minutes=minutes)
    if timestamp_is_interval_end:
        ts -= pd.Timedelta(minutes=dt_minutes)
    ```
    月度归组和电价匹配都应基于同一种区间约定。
  - **P1｜用前两个点推断整条序列的间隔。** 重复时间戳导致 `dt=0`，乱序产生负间隔，缺失采样点则按相邻行继续滚动，可能将相隔数小时甚至数月的数据拼成一个需量窗口。
  - **P1｜48/24 点数据不能还原真实 15 分钟需量。** 30/60 分钟平均功率只能作为粗粒度代理值，`max(1, round(...))` 却将其当作精确 15 分钟需量。应拒绝精确计费，或者返回 `estimated=True` 和原始采样分辨率。
  - **P1｜数组与标签未严格对齐。** `load_array_to_series()` 按标签索引数组，标签多时越界，标签少时静默丢数据。`compare_demand()` 对非空一维数组直接解包 `arr.shape` 也会报错。`load_dict_to_series()` 对重复索引直接保留第一条，可能掩盖真实数据冲突。
  - **P1｜多月账单不能用全局最大需量代替。** `calc_demand_charge()` 只返回全局最大值乘单月费率。如果调用方将它理解为整个分析期账单，就会少算多个月的金额。应增加：
    ```python
    monthly_cost = result.monthly_max * price
    total_cost = float(monthly_cost.sum())
    ```
    保留原字段时，应注明其为“最大单月需量费用”。
  - **P1｜两个对比算法不是同一窗口定义。** `compare_demand()` 手工算法采用每日居中窗口并复制边界，pandas 使用全序列尾随窗口，可能跨日甚至跨缺失日期。两者的偏差并不能直接说明算法准确性。
  - **P2｜其他边界缺口。** `window_minutes <= 0`、未知 `window_type`、非法时间字符串未严格拒绝；`periods_to_price_series()` 遇到重叠时段以后写覆盖先写，缺失时段默认电价 0，可能制造免费充电机会。MW 转换入口与 `DemandConfig.power_unit` 重复使用还可能发生二次换算。
- 优化建议：
  - 统一构建 `DatetimeIndex`，使用日期加时间偏移量的向量化方式替代逐点字符串解析。
  - 对规则采样负荷使用 NumPy 滑动窗口或累计和，替代 `compare_demand()` 的双层 Python 循环。
  - 将“窗口定义、完整率、采样间隔、计量时间戳归属”写入结果元数据。

### pro_max/analysis/finance.py

- 判定：❌ 有 bug
- 依据：`_legacy_lcos()` 的折现成本除以折现电量框架正确，`FinanceEngine.discounted_payback()` 的跨年插值也基本正确；但 `payback()` 插值存在明确公式错误，`irr()` 会将未收敛结果当成有效 IRR。
- 问题（若无写「无」）：
  - **P0｜简单回收期插值公式错误。** `FinanceEngine.payback()` 在累计值中减掉了上一年的现金流 `previous_cf`，而不是本年现金流 `cf`。存在衰减时结果错误；`max(cf, 1)` 还会扭曲小额现金流的比例。
    ```python
    previous = cumulative
    cumulative += cf

    if cumulative >= investment and cf > 0:
        return round(
            year - 1 + (investment - previous) / cf,
            1,
        )
    ```
    例如投资 150、首年收益 100、年衰减 10%，正确回收期约 1.6 年，当前得到 1.7 年。
  - **P0｜IRR 未收敛也会返回看似有效的百分比。** `FinanceEngine.irr()` 在导数过小、迭代耗尽、牛顿法跳出有效定义域时，没有验证 NPV 残差，最后还把结果强制限制在 `[-99%, 99%]`。真实 IRR 为 150% 的项目会被报告为 99%，失败也可能返回初始猜测附近的值。
  - **P1｜IRR、NPV 的现金流口径不一致。** `npv()` 默认包含 10% 期末残值，`irr()` 不包含残值，两个指标不能直接交叉验证。建议先构造同一条现金流，再分别计算两个指标。
  - **P1｜折现率和寿命校验不足。** `discount_rate=-1` 会产生除零；小于 -1 会出现交替符号折现；非正寿命、非有限残值率和衰减率也可能产生无意义结果。
  - **P1｜衰减率大于 100% 的处理错误。** `max(0, (1-degradation)**n)` 会在奇数年归零、偶数年重新产生现金流。应限制衰减率为 `[0,1]`，而不是通过幂运算后的截断修复。
  - **P1｜异常状态与真实财务值混淆。** `irr()` 失败返回 0，回收失败返回 99，NPV 非法输入返回 `-inf`，后续风险统计和方案排名无法区分真实零收益、无法回收和计算失败。
  - **P2｜LCOS 的业务定义不完整。** `_legacy_lcos()` 没有充电购电成本、电量衰减和残值，并使用固定年度吞吐量。这可以作为设备侧储能成本，但不能直接解释为包含充电成本的全口径 LCOS。
- 优化建议：
  - 将 IRR 改为有区间保护的求根方法，并验证根对应的 NPV 残差；传统单次投资、后续非负现金流场景可使用 `scipy.optimize.brentq`。
  - 固定年度现金流可以复用年金现值因子，零折现率单独处理：
    ```python
    factor = (
        project_life
        if discount_rate == 0
        else -math.expm1(
            -project_life * math.log1p(discount_rate)
        ) / discount_rate
    )
    ```
  - 中间计算不做金额或百分比取整，仅在展示层四舍五入。
  - `calc_npv/calc_irr/calc_simple_payback` 来自外部算法包，本文件不能证明这些实际绑定函数也存在或不存在上述问题。

### pro_max/analysis/settlement.py

- 判定：⚠ 有疑点
- 依据：`settle_dispatch()` 中电量费用 `价格×功率×小时`、需量费用 `最大功率×费率`、双向吞吐成本及总费用相加，量纲和符号均正确。风险主要来自输入契约和需量计费口径。
- 问题（若无写「无」）：
  - **P1｜最大瞬时购电功率不一定是计费需量。** 当调度粒度不是规定的需量窗口，直接 `max(grid_import)` 可能高估或低估实际账单。应允许传入经过 `demand.py` 计算的计费需量，并区分 `max_grid_import` 与 `billing_demand_kw`。
  - **P1｜外部传入的最大需量完全可信。** 即使传入负值或明显小于实际峰值的值也会被直接结算。若语义是物理最大功率，建议重算并校验：
    ```python
    actual_peak = max(grid_import, default=0.0)
    if max_grid_import is not None and not math.isclose(
        max_grid_import, actual_peak,
        rel_tol=1e-7, abs_tol=1e-5,
    ):
        raise ValueError("最大购电功率与调度序列不一致")
    ```
    如果传入的是窗口需量，则应使用独立字段，不做上述等值比较。
  - **P1｜NaN、Inf、负功率缺少校验。** `step_hours=NaN` 能绕过 `<=0`；任一价格或功率的 NaN 都会污染总费用。没有上网结算定义时，负 `grid_import` 不能直接按购电价抵扣。
  - **P1｜循环成本费率定义可能产生两倍偏差。** 当前按充放电量之和收费。如果 `cycle_cost_rate` 的来源是“每放出 1kWh 的寿命成本”，再对充电量收费就重复计算了。应明确是单向放电成本还是双向吞吐成本。
  - **P2｜报表没有保留循环成本。** `to_schedule_report()` 仅返回电量费、需量费和总费用；存在循环成本时，用户会发现前两项相加不等于总费用。
  - **P2｜空序列行为需明确。** 当前空序列默认零费用，但如果同时传入非零 `max_grid_import`，仍会产生需量费。应明确是否支持仅结算合同需量的场景。
- 优化建议：
  - 使用 `math.fsum()` 累计全年费用，减少长序列浮点累计误差。
  - 保留当前单计费周期函数，增加外层按月分组结算，不要在本函数内部隐式假设整年费率周期。
  - 增加结算恒等式测试：`total_cost == energy_cost + demand_cost + cycle_cost`。

### pro_max/analysis/settlement_extra.py

- 判定：❌ 有 bug
- 依据：`_calc_demand_saving()` 和 `_calc_energy_saving()` 的节省方向正确，允许负节省也是合理的；但 `_calc_monthly_settlement()` 会在恒定电价下凭空生成套利收益。
- 问题（若无写「无」）：
  - **P0｜恒定正电价产生虚假套利收益。** 所有价格相同时 `peak_prices` 为空，`avg_peak` 被设为均价的 1.2 倍，产生不存在的 20% 价差。例如全天价格均为 1 元/kWh、吞吐量 10kWh，会虚构约 2 元节省。
    ```python
    avg_peak = (
        sum(peak_prices) / len(peak_prices)
        if peak_prices else avg_price
    )
    avg_valley = (
        sum(valley_prices) / len(valley_prices)
        if valley_prices else avg_price
    )
    ```
    这只能修复恒价问题；正式结算仍应使用实际充放电时序。
  - **P0｜负电价结算被截断。** `energy_with = max(0, ...)` 会抹掉负电费。甚至在储能吞吐量为零时，也可能使储能前后账单不相等。若市场允许负电价，不应对总电费做非负截断。
  - **P1｜月度套利估算没有考虑效率和时序。** 当前算法仅按吞吐量乘平均峰谷价差，不知道何时充电、何时放电，也没有扣除损耗。对实际结算，应直接计算：
    ```python
    energy_without = math.fsum(
        load * price * dt
        for load, price in zip(load_kw, prices, strict=True)
    )
    energy_with = math.fsum(
        grid * price * dt
        for grid, price in zip(grid_kw, prices, strict=True)
    )
    ```
    若输入本身是 kWh，则不再乘 `dt`。
  - **P1｜序列长度不一致时静默少算。** `zip(..., strict=False)` 截断较长序列，但均价又使用全部价格，导致基础电费和规则价差基于不同样本。应使用 `strict=True` 并校验空值、有限性。
  - **P1｜等效循环次数可能翻倍。** `throughput / capacity` 仅适用于单向放电吞吐量。若吞吐量定义为充放电量之和，常见的等效全循环口径应为 `throughput / (2 * capacity)`，并明确是电芯侧还是交流侧。
  - **P2｜回收月份存在索引歧义。** `_calc_payback_timeline()` 第一月回本返回 0，而业务月份通常从 1 开始。`remaining_investment` 回本后变为负数，也需要区分“未回收投资”和“累计净收益”。
  - **P2｜异常比例被静默修正。** `energy_savings_ratio` 超界直接截断，NaN 也可能被 `min/max` 意外转成普通值，建议首先做有限性校验。
- 优化建议：
  - 将本模块拆分为“月度粗估”和“实际账单结算”两条明确接口，避免估算函数被用于正式收益报告。
  - 与 `settlement.py` 共用费用定义、单位及校验器。
  - 重点增加恒价、全零价、负价、零吞吐量四类回归测试。

### pro_max/analysis/optimizer.py

- 判定：❌ 有 bug
- 依据：`StorageOptimizer` 的方案网格和多目标比较框架可以保留，但 `_solve_milp_one_day()` 存在能量平衡错误，`_evaluate()` 存在回收期、需量和光伏利用率错误，是本次审查中影响最大的模块。
- 问题（若无写「无」）：
  - **P0｜SOC 方程缺少时间步长。** `_solve_milp_one_day()` 中充放电变量单位为 kW，SOC 单位为 kWh，却没有乘 `dt`。96 点下每步能量变化被放大 4 倍，48 点放大 2 倍，只有 24 点恰好量纲正确。最终汇总再乘 `dt` 无法修复优化过程中的错误。
  - **P0｜第一个时段不进入 SOC，且没有日终约束。** `soc[0]` 被固定为初态，循环只在 `i > 0` 时更新，导致第 0 段的充放电不计入状态；同时允许代表日重复消耗初始库存。建议统一用 `n+1` 个状态：
    ```python
    dt = 24.0 / n_points
    soc = [
        solver.NumVar(
            c_kwh * soc_min,
            c_kwh * soc_max,
            f"s_{i}",
        )
        for i in range(n_points + 1)
    ]
    solver.Add(soc[0] == c_kwh * initial_soc)

    for i in range(n_points):
        solver.Add(
            soc[i + 1] == soc[i]
            + (charge[i] + pv_charge[i]) * eta_ch * dt
            - discharge[i] * dt / eta_dis
        )

    solver.Add(soc[-1] == soc[0])
    ```
    最后一条适用于可重复代表日；连续多日仿真应传递真实终态。
  - **P0｜光伏与电网可以同时以额定功率充电。** `charge` 和 `pv_charge` 分别允许达到 `p_kw`，两者合计可能达到 2 倍额定功率。峰时还允许光伏充电与放电并存，且没有完整的光伏—负荷—电网功率平衡。
    ```python
    solver.Add(charge[i] + pv_charge[i] <= p_kw)
    ```
    对不允许同时充放的 PCS，还需添加充放电互斥。光伏自用优先时，不能把已供给现场负荷的光伏再次算作免费可充电量。
  - **P0｜折现回收期公式完全错误。** `_evaluate()` 中累计折现使用 `(1 + discount) ** year`，插值却改用 `discount ** year`，而且跨年插值符号也不正确，会得到负回收期或接近错误整年的数值。建议删除重复实现：
    ```python
    payback = FinanceEngine.discounted_payback(
        investment, net, discount_rate=0.06
    )
    ```
    如需保留 20 年上限，应将上限作为公共函数参数。
  - **P0｜需量收益同时存在倍率错误和可实现性错误。** `sum(min(peak, p_kw) * demand_c / 12 ...)` 若 `demand_c` 为元/kW/月，完整 12 个月只计算了约一个月的费用；另一方面又假定储能可削减全部额定功率，两个错误不能相互抵消。应基于每月调度后的电网需量计算差值，不能只依赖原负荷峰值。
  - **P0｜光伏利用率量纲及时间范围错误。** 分子 `annual_pv_charge` 是年化 kWh，分母 `np.sum(self.pv)` 是功率采样值之和，缺少 `dt`，且不一定覆盖一年。可能出现明显超过 100% 的利用率。应在同一统计时域比较：
    ```python
    pv_generation_kwh = np.sum(
        np.maximum(pv, 0)
    ) * dt
    utilization = (
        pv_charge_kwh / pv_generation_kwh * 100
        if pv_generation_kwh > 0 else 0.0
    )
    ```
    该指标实际是“光伏进入储能比例”，不等于全站光伏消纳率。
  - **P1｜贪心分支丢弃全部光伏充电量。** `_dispatch_greedy()` 累加了 `dpv`，最终却返回 `0.0`。求解器缺失时，光伏目标和光伏优先收益会直接失效。应返回 `dpv / divisor`。
  - **P1｜往返效率可能应用两次。** 两条调度路径均把 `BESS_EFF_RT` 同时当作充电效率和放电效率，实际往返效率变成其平方。若该常量确实定义为往返效率，应使用 `eta_ch = eta_dis = sqrt(rte)`，或提供两个独立参数。
  - **P1｜MILP 与贪心的物理边界不一致。** MILP 使用 0～100% SOC，贪心使用 5%～`BESS_SOC_MAX`；贪心还不检查变压器限制。输入相同时，是否安装求解器会改变可行域，而不只是改变求解质量。
  - **P1｜事后截断电量破坏能量守恒。** `_evaluate()` 对 `dc/dd` 单独执行 `min(..., 0.9 * capacity)`，无法保证截断后的充放电量仍满足效率和 SOC 平衡，还会错误压制合法的多循环运行。
  - **P1｜电价时段没有实际使用 `time_labels`。** 按均匀 0～24 小时重建时间轴，`<= peak_end` 多计一个峰时点；跨午夜峰段会失效，平价参数没有参与实际调度。缺点数据还会被错误拉伸为完整 24 小时。
  - **P1｜财务字段名和现金流含义不一致。** `irr` 实际为简单年净收益率，并非 IRR。电价年增长 2% 先做十年算术平均，再当作每年的固定收益折现，也不等于逐年增长现金流的 NPV。
  - **P1｜天数与日期边界不完整。** 日期数量超过负荷天数时，`peaks[index]` 越界；日期缺失时需量收益变零。按字符串 `[5:7]` 取月份会合并不同年份，非标准日期会解析失败。只有一天数据也会被直接年化 365 倍，未标记低样本可信度。
  - **P1｜求解失败被静默掩盖。** `_dispatch()` 捕获所有异常，包括代码错误和输入错误；部分代表日失败时，只对成功日求均值，会产生选择偏差。应只对预期的求解器不可用或不可行状态降级，并返回求解成功率、降级原因。
  - **P2｜最优方案初始化可能锁死异常值。** `_optimize_cost()` 未筛选首个候选方案的 NaN、负回收期或无效回收期；首个错误回收期为负数时，正常正回收期很难替换它。无光伏时 `best_pv` 也会选出任意第一个方案。
- 优化建议：
  - 将物理调度和经济评价拆开。不同设备单价、成本场景不影响当前调度约束，同一 `(power, capacity)` 的调度结果可跨场景缓存，避免重复求解 SCIP。
  - 将功率、容量、效率、SOC 边界、峰谷时段统一为不可变计算配置，避免 `_optimize_cost()` 临时修改实例状态。
  - 当前代表日模型没有整数变量，并非严格意义的 MILP；若不引入互斥变量，可使用线性规划求解器降低开销。
  - 代表日按月份实际天数加权，并保留极端峰值日，避免仅取月中一天造成需量与年收益偏差。

### pro_max/analysis/mpc.py

- 判定：❌ 有 bug
- 依据：执行层的充放电 SOC 更新方向基本正确，但 `_milp_plan()` 的首尾状态未闭合，计划与执行的电价及约束不同，`optimize()` 返回的节省和削峰指标也不具备正确的结算含义。
- 问题（若无写「无」）：
  - **P0｜MILP 第一个动作和终态约束都没有真正进入能量平衡。** `states[0]` 固定后，只对 `i > 0` 更新 `states[i]`，而 `states[n]` 从未参与动态方程。结果是第 0 步可以免费充放电，终态下限可以由一个独立变量轻易满足。
    ```python
    for i in range(n):
        solver.Add(
            states[i + 1] == states[i]
            + charge[i] * cfg.eta_ch * dt
            - discharge[i] * dt / cfg.eta_dis
        )
    ```
    同时应将状态边界设为 `capacity * soc_min` 至 `capacity * soc_max`。
  - **P0｜计划允许同一时段充放电套利。** 放电和充电使用了不同的价格表达式，峰时卖出按峰价，充电却按平价，且没有互斥约束。优化器可能在同一步通过价差获得不存在的收益。应使用统一购电价格和电网功率平衡，必要时加互斥变量。
  - **P0｜收益计算将充电成本无依据地打了三折。** `total_saving -= energy * price * 0.3` 导致购电充电成本低估 70%。光伏充电也不能统一按三折电价处理，应按实际电网购电差额及光伏机会成本计算：
    ```python
    grid_before = max(0.0, load)
    grid_after = max(0.0, load + charge_kw - discharge_kw)
    step_saving = (grid_before - grid_after) * price * dt
    total_saving += step_saving
    ```
    上式适用于不计上网收入的用户侧模型；允许售电时需加入独立上网结算。
  - **P0｜削峰功率计算量纲错误。** `total_discharge / horizon_steps` 是每步平均放电电量，不是最大需量削减功率，也忽略充电产生的新峰值。应保存调度后购电曲线：
    ```python
    peak_reduction_kw = (
        np.max(grid_before_series)
        - np.max(grid_after_series)
    )
    ```
    正式需量收益还需使用规定的固定或滑动需量窗口。
  - **P1｜求解器不可用时，纯贪心可能完全不充电。** 无光伏且 `milp_plan=None` 时，`pv_available + milp_ch` 始终为 0，谷段不会主动购电充电，只能消耗初始 SOC。应设计独立的、真正可运行的贪心充电逻辑。
  - **P1｜计划和执行时段不一致。** MILP 把 9～21 点整体看作峰时，执行层却分为三段峰时；执行还无条件向计划放电量增加 `0.3 * batt_kw`。因此返回的实际轨迹不是求解器优化的轨迹，不能直接使用其最优性结论。
  - **P1｜负净负荷导致不合理强制充电。** `charge[i] + net_load[i] >= 0` 要求储能吸收全部光伏剩余。当剩余功率大于储能能力时，可能直接不可行。应允许光伏上网或弃光，并显式建模。
  - **P1｜容量限制和需量费配置未生效。** `capacity_line`、`demand_charge` 在核心优化中未使用，无法保证变压器或合同容量安全，也没有实际优化基本电费。
  - **P1｜步长、预测长度和空数组存在崩溃风险。** `n_pts=0` 除零，`n_pts>1440` 使 `freq=0`；一维输入会索引失败，预测值短于目标长度会发生广播或越界。超过 96 点时 MILP 又硬截为 96 步，后半段只剩不完整的降级策略。
  - **P1｜光伏消纳报告错误。** `np.sum(pv_pred)` 缺少 `dt`，而且是全部预测光伏量，并非实际被储能消纳的电量。以是否发生放电作为输出光伏消纳的条件也不成立。
  - **P1｜反馈默认参数失效。** `feedback(actual_load, step_idx=-1)` 中 `0 <= step_idx` 会拒绝默认的最后一条记录。未反馈的步骤又默认 `actual_load=0`，达到 24 条记录后可能拿虚假零负荷更新模型。
    ```python
    if not self._history:
        return
    if step_idx == -1:
        step_idx = len(self._history) - 1
    if not 0 <= step_idx < len(self._history):
        raise IndexError("执行步骤不存在")
    self._history[step_idx].actual_load = actual_load
    ```
    未反馈值应使用 `None` 或 NaN，并只使用有效反馈更新模型。
  - **P2｜SOC 和动作报告语义不够明确。** `current_soc` 未校验，`MPCStep.cost_saving` 实际保存累计节省而非单步节省；配置中的 `horizon_steps` 和 `control_interval_min` 也被 `optimize()` 原地覆盖。
- 优化建议：
  - 共用同一套时段掩码、SOC 转移、电网功率和费用计算函数，计划与执行只允许存在明确的安全修正。
  - 将预测、优化计划、单步执行、已确认反馈分开；`record_execution()` 不自动写入预测计划的设计是正确的，应保留。
  - 预计算电价数组和时段掩码；循环仅保留不可向量化的 SOC 状态推进。
  - 对降级方案输出明确的 `solver_status`、`fallback_reason` 和计划覆盖长度。

### pro_max/analysis/tariff.py

- 判定：❌ 有 bug
- 依据：`_import_market_prices_inner()` 先解析后提交、使用锁更新数据库的思路正确，但 `tariff_to_strategy()` 没有真正使用已导入的时段归一化与合法性检查，市场价格曲线导入也丢失了时间结构。
- 问题（若无写「无」）：
  - **P0｜市场化价格曲线被转换成虚构的固定分时策略。** `_parse_market_csv()` 对时间—价格曲线只提取最大值、最小值和中位数，并套用 `_DEFAULT_MARKET_PERIODS`。即使最低价实际在中午，也会生成默认夜间充电策略。导入后的策略不再代表原始市场电价。
  - **P1｜CSV 曲线没有验证时间点和价格列。** 时间列实际上没有被使用，价格列取第一个非时间字段，可能误取日期、编号或其他列。空表、NaN、重复时间、乱序及不足 96 点都没有正确处理；备注却固定写成“96点价格曲线”。
  - **P1｜外部价格库只校验结构，不校验实际内容。** `_validate_tariff_periods()` 允许非法时间、字符串时间、重叠时段、非法月份和未知类型进入数据库。`tariff_to_strategy()` 随后直接比较端点，可能发生字符串字典序比较或字符串与数字混用报错。
  - **P1｜尖峰及部分中文电价类型被漏掉。** `_canon_period_type()` 已支持 `sharp_peak`、尖峰和中文充放电类型，但 `tariff_to_strategy()` 只识别少量原始英文类型，未知类型直接跳过。应在策略生成前统一转换。
  - **P1｜跨午夜和平段跨中午处理不完整。** `(22, 0)` 会生成额外 `(0, 0)` 零时长段；两充两放模式下，`(11, 13, "flat")` 按起点判定为整段充电，没有按 12:00 拆分。若业务定义为上午充、下午放，应拆段。
  - **P1｜季节月份缺失时错误回退。** `_select_month_periods()` 找不到月份时直接返回第一套规则，`month=0/13`、月份覆盖不完整均可能套用错误电价。应校验月份 1～12 以及是否被唯一覆盖。
  - **P1｜电价数据库有效性门禁可能失效。** `check_tariff_db_freshness()` 解析异常返回“无需警告”，未来日期也会被当作新鲜数据；`_load_external_tariff_db()` 即使没有任何有效省份，也可能更新时间并返回成功。
  - **P1｜市场 JSON 和 CSV 导入绕过统一校验。** CSV 缺失 `periods` 时可能得到空列表，空单元格可能为 NaN；JSON 甚至可以通过只含部分字段的记录覆盖完整内置省份。价格本身也未统一检查有限性。
  - **P1｜后台加载存在结果不确定性。** 模块导入即启动线程，计算可能发生在外部库加载前后，且后台线程可能覆盖用户刚导入的同名省份。锁只能保证单次操作安全，不能保证业务优先级。
  - **P2｜浅拷贝不能提供不可变快照。** `_safe_get_tariff_db()` 和 `_safe_get_tariff_province()` 返回的嵌套列表仍与全局对象共享，调用方可能在锁外修改数据库内部数据。
- 优化建议：
  - 将所有电价入口统一为“解析 → 归一化 → 校验 → 构建快照 → 原子提交”。
  - 时间曲线应保留原始时间戳和价格数组，按真实价格调度；固定分时策略只能作为明确标注的近似转换结果。
  - 电价原始类型与调度动作分开，避免把尖峰、深谷等信息过早压缩为充电或放电。
  - 对一次批量分析固定使用同一份带版本号、电价生效日期和来源的只读快照。

### pro_max/analysis/tariff_periods.py

- 判定：❌ 有 bug
- 依据：`_normalize_periods()` 支持多种输入格式，`_expand_overnight()` 和 `_valid_periods()` 的半开区间重叠思路基本正确；但合法的午夜结束时段会被错误拒绝，非法输入又可能静默通过。
- 问题（若无写「无」）：
  - **P1｜合法的 `22:00—00:00` 被判为零时长。** `_expand_overnight()` 拆成 `[22,24)` 和 `[0,0)`，后者触发 `_valid_periods()` 的零时长检查。应只保留有正长度的拆分段：
    ```python
    if end < start:
        if start < 24:
            result.append({
                "start": start, "end": 24.0, "type": ptype,
            })
        if end > 0:
            result.append({
                "start": 0.0, "end": end, "type": ptype,
            })
    ```
    同时应单独禁止 `24:00—00:00` 等没有实际时长的输入。
  - **P1｜非法记录会被静默丢弃。** `_normalize_periods()` 对长度不足、类型为空的记录直接 `continue`，全部非法时变成空列表，`_valid_periods()` 又返回合法。例如 `[(8, 12)]` 可能被判定为有效。
  - **P1｜时间解析未严格限制格式。** `_to_hour()` 允许 `"1.5:30"`、`"-1:59"` 等不符合正常时钟语法的输入，还允许直接数值 NaN/Inf 和越界小时进入后续处理。应在解析时检查有限性、小时整数及 `24:00:00` 特例。
  - **P1｜未知时段类型可能通过校验。** `_canon_period_type()` 对无法识别的类型原样返回，`_valid_periods()` 不检查类型集合。后续算法如果忽略该类型，将出现时段缺失却不报错。
  - **P2｜零时长容差过大。** `abs(start-end) < 0.001` 小时约为 3.6 秒，意味着 1 秒或 3 秒合法短时段也被拒绝。如果要支持秒级输入，建议改用整数秒表示时间。
  - **P2｜相邻项比较不能完整列出所有重叠对。** 当前排序后比较相邻项能发现是否存在重叠，但嵌套区间可能遗漏部分冲突对，错误报告不完整。
  - **P2｜覆盖率未检查。** 对部分充放电动作表，缺口可以表示待机；对全天分时电价表，缺口则意味着价格未定义。应提供不同的校验模式，而非默认混用。
- 优化建议：
  - 内部统一使用整数分钟或秒，边界输出时再转十进制小时，消除浮点端点误差。
  - `_valid_periods()` 归一化后又调用 `_expand_overnight()` 重复归一化，可以拆出只接受规范化结果的内部函数。
  - 统一采用左闭右开 `[start, end)` 规则，增加 `[0,24)` 全天、跨午夜、相邻时段、嵌套重叠和零时长测试。

### pro_max/analysis/risk.py

- 判定：❌ 有 bug
- 依据：`run_monte_carlo()` 的随机种子、分位数计算、取消回调框架合理，但无效结果被当作正常样本、多个指标样本错位，以及亏损概率定义不准确，会直接污染风险报告。
- 问题（若无写「无」）：
  - **P0｜缺失经济指标被当作真实结果参加统计。** `econ.get("irr", 0)`、`econ.get("npv", 0)`、`econ.get("payback_years", 99)` 会把 `{}` 这样的失败结果统计成正常模拟，导致亏损概率、P50 和回收期分布错误。
  - **P1｜各指标独立过滤导致样本错位。** 三个数组分别删除 NaN，长度可能不同，且同一下标不再对应同一次模拟。还有可能 IRR 已写入、后续 NPV 转换报错，失败样本仍保留部分有效字段。
    ```python
    values = np.asarray([
        econ["irr"],
        econ["npv"],
        econ["payback_years"],
    ], dtype=float)

    if not np.isfinite(values).all():
        raise ValueError("经济指标非有限")

    irr_arr[i], npv_arr[i], payback_arr[i] = values
    ```
    如果“无法回收”属于合法业务结果，应作为独立状态保存，不能简单与计算失败合并删除。
  - **P1｜只过滤 NaN，不过滤 Inf。** `±inf` 会污染均值、标准差和分位数；恰好其他财务模块存在返回 `-inf` 的路径，应改为 `np.isfinite()`。
  - **P1｜亏损概率的业务定义有偏差。** `irr_valid <= 0` 表示非正 IRR 比例，不代表按项目折现率衡量的投资亏损概率。通常应同时报告：
    ```python
    loss_probability = np.mean(npv_valid < 0) * 100
    nonpositive_irr_probability = np.mean(irr_valid <= 0) * 100
    below_benchmark = np.mean(irr_valid < 8.0) * 100
    ```
    当前“低于 8%”使用 `<= 8.0`，与文字定义也不一致。
  - **P1｜负基准参数的默认分布可能报错。** `std_val=base_val*0.1` 对负基准生成负标准差；`low=base*0.8` 和 `high=base*1.2` 对负基准顺序反转。零基准的三角分布也可能退化而无法采样。
    ```python
    std_val = spec.get("std", abs(base_val) * 0.1)
    low, high = sorted((base_val * 0.8, base_val * 1.2))
    ```
    显式配置的非法上下界应报错，而不是自动交换。
  - **P1｜没有校验模拟参数。** `n_simulations <= 0`、负标准差、`min > max`、三角分布众数不在边界内、未知分布类型等缺乏一致处理。`np.clip()` 在上下界颠倒时还可能返回看似有效的常数样本。
  - **P1｜回收失败的 99 年哨兵值会扭曲风险分布。** 应单独报告无法回收概率，回收期分位数仅对实际回收的场景计算，并说明条件样本数。
  - **P2｜敏感性扫描静默缺点。** `run_sensitivity_analysis()` 遇到异常直接漏掉对应参数点，`steps=0` 返回空结果，缺失字段又以 0 代替。绘图层可能把失败点两边直接连线。
  - **P2｜概率分位数命名需明确。** 当前 P10/P90 是统计学第 10/90 百分位；如果业务采用收益超越概率，P90 保守收益对应的可能是统计学第 10 百分位，不能直接混用。
- 优化建议：
  - 每次模拟先完整解析到局部变量，再原子写入样本数组，并保存模拟编号、失败原因和业务状态。
  - 保留随机数生成方式和种子以维持 Ultra 结果兼容，新增实现可单独支持 `np.random.default_rng()`。
  - 进度回调应在正常完成时补发一次最终进度；大量模拟可分批生成样本，提高取消响应速度。
  - 独立参数采样属于模型假设，电池成本、衰减和效率等存在相关性时，建议支持可选相关矩阵。

### pro_max/analysis/simulation.py

- 判定：❌ 有 bug
- 依据：`_simulate_daily_dispatch()` 的跨日 SOC 延续和充电变压器余量方向正确，但放电可用功率上限没有考虑效率，随后直接截断 SOC，破坏能量守恒。该文件也存在外部函数动态优先绑定。
- 问题（若无写「无」）：
  - **P0｜接近 SOC 下限时凭空产生放电量。** 放电功率上限使用 `(soc - soc_low) / dt`，实际 SOC 扣减却是 `power * dt / efficiency`。例如可用电量 10kWh、效率 90%，最大可交付电量应为 9kWh，当前却可能记录 10kWh，最后依靠 SOC 截断隐藏超放。
    ```python
    power = min(
        power_kw,
        max(0.0, soc - soc_low) * eta_dis / dt,
    )
    soc -= power * dt / eta_dis
    ```
  - **P1｜充电功率上限也不正确。** 允许的交流充电功率应考虑充电损耗，否则接近上限时会不必要地降低充电功率：
    ```python
    power = min(
        power_kw,
        max(0.0, soc_high - soc) / (eta_ch * dt),
    )
    ```
  - **P1｜放电不受现场负荷限制。** 负荷为 0 时也可以持续放电。若用户侧不允许逆流，应增加 `power <= max(0, load)`；若允许上网，则必须单独记录上网电量和上网收益。
  - **P1｜NaN 导致 SOC 轨迹出现虚假归零。** 遇到 NaN 直接 `continue`，内部 SOC 不变，但 `trajectory[day,t+1]` 保留初始化零值。应保持状态或显式标记缺测：
    ```python
    if not np.isfinite(load):
        trajectory[day, t + 1] = soc / capacity_kwh * 100
        continue
    ```
    同时输出缺测计数，不能把缺测时段解释为正常待机。
  - **P1｜效率定义不清，且零效率会除零。** 单一 `efficiency=0.9` 同时用于充电和放电，实际往返效率为 81%。若该参数代表 90% 往返效率，则应拆成单向效率；无论何种口径都应限制在 `(0,1]`。
  - **P1｜时间标签长度、缺点及跨午夜依赖未校验。** `dt=24/n_points` 适用于完整等间隔日，不适用于丢失若干点的日数据。`codes[t]` 在标签不足时可能越界；`normalized_hours()` 和 `segment_codes()` 未提供，无法确认 24:00 与跨午夜行为。
  - **P1｜无效初始状态可能通过截断创造或消灭电量。** 应满足：
    ```python
    0 <= soc_min <= initial_soc <= soc_max <= 1
    ```
    SOC 截断只应修正浮点误差，不应用来替代物理功率约束。
  - **P2｜异常路径返回形状不一致。** 正常轨迹为 `(n_days, n_points + 1)`，无效容量或功率时却为 `(n_days, max(n_points, 2))`。零功率但有有效电池容量时，合理结果应是 SOC 保持初值，而不是全部归零。
  - **P2｜SOC 输出单位与其他模块不同。** 输入为比例，输出 `final_soc` 与轨迹为 0～100 百分数，容易被 MPC 或其他算法误读为比例。
- 优化建议：
  - 将单步充放电可行功率计算提取为共享函数，与 MPC、贪心调度统一。
  - 增加每次仿真的能量守恒残差：
    ```python
    residual = (
        final_energy - initial_energy
        - total_charge * eta_ch
        + total_discharge / eta_dis
    )
    ```
    正常情况下应接近 0。
  - 时段编码保持预计算；SOC 的逐步递推不适合直接全向量化，性能不足时可考虑编译加速，而不是牺牲状态依赖。

### pro_max/analysis/comparison.py

- 判定：❌ 有 bug
- 依据：不可变方案参数模型和依赖注入方式较好，但 `compare_schemes()` 会覆盖调用方计费参数，`_scheme_rows()` 会将平局误判为 B 优，`compare_scenarios()` 在无有效方案时也返回虚假的最佳索引。
- 问题（若无写「无」）：
  - **P1｜方案对比擅自修改计费基线。** `independent_billing={"value": scheme.capacity_kwh / 2.0}` 将容量按固定 2h 换算为功率，而且丢弃调用方真实 `billing` 配置。对于 200kW/800kWh 的 4h 系统，会传入数值 400，而不是实际功率 200。若 `billing` 表示合同容量或需量，更不应由储能容量反推。
    ```python
    independent_billing = (
        dict(billing) if billing is not None else None
    )
    ```
    具体应依据 `diagnose_fn` 的计费契约决定是否需要另传储能功率。两个方案应共享同一条基准账单。
  - **P1｜平局一律显示 B 优。** `_scheme_rows().winner()` 只区分 A 是否严格占优，数值相等时直接返回 B。缺失字段默认 0 还可能使缺失投资成本、回收期的方案错误胜出。
    ```python
    if va is None or vb is None:
        return "不可比较"
    if not (math.isfinite(va) and math.isfinite(vb)):
        return "不可比较"
    if math.isclose(va, vb, rel_tol=1e-8, abs_tol=1e-8):
        return "相同"
    ```
  - **P1｜峰谷价差无条件显示相同。** 即使两个诊断结果返回不同 `spread`，仍输出“相同”。应实际比较，或明确统一使用公共输入的电价。
  - **P1｜全部禁用、全部失败、空场景时仍返回最佳索引 0。** `best_irr=-999` 和 `best_idx=0` 属于不可靠哨兵；当第一个结果为 NaN 时还可能出现索引和有效性不一致。应改为：
    ```python
    best_idx = None
    best_irr = None

    if math.isfinite(irr) and (
        best_irr is None or irr > best_irr
    ):
        best_irr = irr
        best_idx = index

    best = results[best_idx] if best_idx is not None else None
    ```
  - **P1｜敏感性成本单位存在跨模块千倍风险。** `SLIDER_SPECS.system_cost` 单位为元/Wh，`GlobalEconomics.system_cost_per_kwh` 单位为元/kWh，但 `normalize_sensitivity_params()` 只转换效率和衰减率。如果归一化结果直接传给后者，1.4 元/Wh 会被误当成 1.4 元/kWh。建议输出带显式单位的键：
    ```python
    result["system_cost_per_kwh"] = result.pop("system_cost") * 1000
    ```
    在确认旧调用方契约后实施，避免已有调用方重复乘 1000。
  - **P1｜效率和 DoD 使用百分数与比例混杂。** `Scenario` 中为 90，敏感性归一化后为 0.9，而 `econ_calc_fn()` 接收哪一种没有明确约束。应在适配层完成一次且仅一次转换。
  - **P2｜滑块刻度用 `int()` 截断存在浮点误差。** 理论整数刻度可能因为二进制浮点表示变成略小于整数的值。应使用 `round()` 或十进制定点刻度，并拒绝非正步长。
  - **P2｜诊断结果缺失值与异常处理不一致。** `compare_schemes()` 任一方案失败会导致整个对比失败；`compare_scenarios()` 却允许单方案失败。建议统一状态和错误信息，避免缺失结果被格式化为零。
- 优化建议：
  - 提取统一指标比较器，集中定义“大优、小优、平局容差、不可比较状态”。
  - 方案参数、经济指标和显示结果使用固定数据模型，不依赖大量字符串字典键。
  - 将单位转换放在输入适配边界，显示层只负责格式化，不再承担计算语义。

## 全局问题

本次为基于所提供源码的静态审查，未执行求解器和回归测试。**尤其需要注意：Pro Max 中部分模块并不是实际算法实现，而是动态路由及兼容实现。** `algo("dispatch")`、`algo("finance")`、`algorithms.sensitivity`、`DEFAULT_API`、`_shared`、`ForecastEngine` 等源代码未提供，不能把兼容实现的审查结论直接等同于实际运行版本的结论。

### 1. 物理模型没有统一的单位契约

当前最危险的不是某一个公式写错，而是不同模块对同一变量采用不同含义，且没有明确转换边界。

| 物理量 | 当前混用情况 | 建议内部统一 |
|---|---|---|
| 功率 | kW、MW | kW |
| 电量/容量 | kWh、功率采样值之和 | kWh |
| SOC | 0～1、0～100、kWh | 状态计算用 kWh，接口明确标注比例 |
| 效率 | 单向效率、往返效率 | `eta_ch`、`eta_dis`、`rte` 分开 |
| 功率方向 | 充电为正、放电为正 | 交流侧净功率 `charge - discharge` |
| 电价 | 元/kWh、未明确负价策略 | 元/kWh，允许范围由市场规则决定 |
| 单位投资 | 元/Wh、元/kWh、美元/kWh | 元/kWh、元/kW |
| 需量费 | 单周期、月度、年化混用 | 元/kW/月 |
| IRR | 小数、百分数、简单收益率 | 内部小数，对外显式 `irr_percent` |
| DoD、衰减率 | 百分数和比例混用 | 内部 0～1 |

建议建立 `BatterySpec`、`TimeGrid`、`TariffSpec`、`EconomicSpec` 四个共享配置对象，禁止在算法内部猜测单位。

### 2. 必须统一能量守恒方程

`dispatch.py` 的 legacy 用户侧方程可以作为基础参考，`optimizer.py`、`mpc.py`、`simulation.py` 应使用相同物理定义。

```python
dt = interval_minutes / 60.0

energy_next = (
    energy_now
    + charge_kw * eta_ch * dt
    - discharge_kw * dt / eta_dis
)

grid_kw = (
    load_kw - pv_kw
    + charge_kw - discharge_kw
)
```

应统一保证以下约束：

- `energy_min <= energy_next <= energy_max`。
- 充放电功率不超过设备功率及倍率限制。
- 光伏充电与电网充电共享 PCS 功率上限。
- 不允许逆流时应保证合法的电网功率，并处理光伏弃电。
- 不允许同时充放电时应显式互斥。
- `n` 个动作必须对应 `n+1` 个 SOC 状态。
- 代表日循环设置终态约束；连续仿真传递 SOC；有限时域计划给出明确的终端库存价值或目标。

**不能通过事后截断 SOC 或充放电量来掩盖不可行的调度。**

### 3. 时间轴是跨模块的系统性缺陷

当前至少存在四种时间处理方式：字符串解析、前两个点推断间隔、`24/n_points`、按索引构造 0～24 小时。它们在完整 96 点数据上可能表现相近，但在跨月、缺点、跨午夜时会产生不同结果。

建议全局建立统一时间轴，至少包含：

```python
@dataclass(frozen=True)
class TimeGrid:
    timestamps: tuple
    interval_minutes: int
    interval_end_labels: bool
    is_complete: bool
```

必须明确以下规则：

- 96/48/24 点分别对应 0.25/0.5/1 小时，前提是完整等间隔日。
- 不能仅根据实际剩余点数反推采样间隔。
- `24:00` 是日末边界，不是额外的第 97 个有效功率区间。
- 时间标签为区间终点时，应先转换成所属计量区间再做月度归组。
- 时段统一为左闭右开 `[start, end)`。
- 跨午夜拆段后删除零长度部分。
- 采样缺口不得无提示地跨越、补零或拉伸。
- 低分辨率负荷不能被宣称为精确的高分辨率计费需量。

### 4. 需量计算与需量收益缺少唯一可信来源

当前分别存在：

- `capacity.py`：固定额定功率直接计算年需量收益。
- `dispatch.py`：全时域最大购电功率。
- `demand.py`：固定或滑动窗口。
- `optimizer.py`：原负荷月峰值与额定功率取较小值。
- `mpc.py`：总放电电量除以时段数。
- `settlement.py`：外部传入最大值或序列最大值。

这些方法对同一套负荷、同一套储能会产生不同的需量结果。

建议由一个公共计费模块完成：

```python
monthly_saving = (
    monthly_demand_before_kw
    - monthly_demand_after_kw
) * monthly_demand_price

annual_saving = monthly_saving.sum()
```

其中 `monthly_demand_before_kw` 和 `monthly_demand_after_kw` 必须使用同样的窗口、采样完整性规则和计费月份定义。允许节省为负数，因为错误充电确实可能增加需量费。

### 5. 财务指标没有建立在同一现金流上

当前出现毛收益计算 IRR、净收益计算 NPV、简单收益率冒充 IRR、LCOS 单独计运维、期末残值仅出现在部分指标中的情况。

建议建立唯一的项目现金流生成器：

```python
cashflows = [-net_investment]

for year in range(1, project_life + 1):
    net_cashflow = (
        arbitrage_revenue[year]
        + demand_saving[year]
        + other_revenue[year]
        - fixed_om[year]
        - variable_om[year]
        - replacement_cost[year]
    )

    if year == project_life:
        net_cashflow += salvage_value

    cashflows.append(net_cashflow)
```

然后统一计算：

- NPV：同一现金流按指定折现率折现。
- IRR：使同一现金流 NPV 为零的利率。
- 简单回收期：累计未折现现金流过零插值。
- 折现回收期：累计折现现金流过零插值。
- ROI：明确是否为年度简单 ROI 或全生命周期 ROI。
- LCOS：按明确的成本范围和可交付放电量口径单独计算。

不应把“复刻 Ultra 的历史结果”和“该公式财务上正确”视为同一件事。

### 6. 数据不足和失败状态被过度包装成有效结果

当前常见处理包括：

- 空负荷按 1kW 计算；
- 缺失结果按 0 元、0% 处理；
- 回收失败按 99 年处理；
- IRR 求解失败返回 0 或最后一次迭代；
- MILP 失败后静默切换贪心；
- 代表日求解失败后仅统计成功日期；
- 单日数据直接扩展为全年。

这些处理会导致结果页面看起来完整，但用户无法判断可信度。

建议统一输出状态：

```python
{
    "status": "ok",  # estimated / partial / infeasible / failed
    "solver_status": "optimal",
    "valid_days": 365,
    "expected_days": 365,
    "coverage_ratio": 1.0,
    "fallback_used": False,
    "warnings": [],
}
```

数值为零、无法计算、未回收、模型不可行、求解失败必须是不同状态。对于确实可用的有限样本估算，也应保留估算结果并明确标记，不应伪装为完整年度结果。

### 7. 应建立物理与业务不变量回归测试

重构体最需要的不是只比较一组 Ultra 输出，而是同时验证旧版兼容性和业务正确性。

| 测试场景 | 必须满足的结果 |
|---|---|
| 全天恒定正电价、终态等于初态、无需量费 | 最优套利收益不大于 0；可待机时为 0 |
| 全零电价 | 电量费用为 0，不产生虚假收益 |
| 零充放电量 | 储能前后电量账单完全相同 |
| 负电价 | 按明确的市场规则结算，不能无条件截断费用 |
| 100kW 恒负荷运行 24h | 96/48/24 点均得到 2400kWh |
| 同一物理调度的不同采样分辨率 | 在边界对齐时能量守恒、费用一致 |
| 效率为 100% 且首尾 SOC 相同 | 总充电量等于总放电量 |
| 单向效率均为 95%、循环闭合 | 放电量约为充电量的 90.25% |
| 1 月 31 日 24:00 终点标签 | 最后一个计量区间属于 1 月 |
| 跨午夜时段 `22:00—00:00` | 合法且只有 2 小时 |
| 跨午夜时段 `22:00—06:00` | 合法且覆盖 8 小时 |
| 5 分钟采样 `[90,0,0]`、15 分钟完整窗口 | 最大需量为 30kW |
| 每月降低 100kW，费率 40 元/kW/月 | 完整年度节省 48000 元 |
| 零折现率、无衰减和残值 | NPV 等于累计现金流 |
| 求出的有效 IRR | 代回同一现金流后 NPV 接近 0 |
| 无负荷、无日期、缺点、NaN | 不创建虚假收益或静默补齐 |
| 求解器不可用或不可行 | 明确降级或失败，并可追溯 |
| 所有方案失败或禁用 | 最佳方案为 `None` |
| 所有风险模拟失败 | 返回失败状态，而非零收益分布 |

建议为 Ultra 历史结果建立一套 `legacy_golden` 测试，为正确物理及经济模型建立另一套 `correctness` 测试。对已经确认的历史 bug，不应以“新旧结果必须相同”为理由长期保留在正式计算路径。

## 最值得改的 Top 5（按收益）

| 排名 | 改动 | 涉及模块 | 主要收益 | 优先级 |
|---|---|---|---|---|
| 1 | 统一 SOC 方程、时间步长、效率、首尾边界和功率限制 | optimizer、mpc、simulation、dispatch | 消除虚假电量、96/48 点倍率错误、免费放电及不可行调度 | P0 |
| 2 | 建立统一时间轴和月度需量计费引擎 | demand、capacity、optimizer、settlement、mpc | 消除跨月错误、不完整窗口误计、需量收益倍率错误和虚假削峰 | P0 |
| 3 | 建立统一项目现金流，重写 IRR 和回收期计算 | finance、optimizer、capacity、risk、comparison | 消除错误回收期、伪 IRR、毛净收益混用，恢复投资排序可信度 | P0 |
| 4 | 用真实时序价格和购电曲线结算，修复光伏及负价处理 | tariff、tariff_periods、settlement_extra、optimizer、mpc | 消除恒价虚假套利、负电价截断、光伏重复计量和市场曲线失真 | P0 |
| 5 | 统一输入校验、失败状态、求解降级报告和版本回归测试 | 全部 13 个模块 | 防止无效数据生成正常报告，保证 Ultra 搬迁可追溯，并降低后续维护成本 | P1 |

**如果只允许先改三个文件：优先 `optimizer.py`、`mpc.py`、`finance.py`。** 前两个决定储能究竟能充放多少电、能削多少峰，第三个决定这些调度收益最终是否值得投资。三者目前都存在能够改变最优方案排序的确定性公式错误。