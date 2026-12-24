## 逐模块结论

### algorithms/_common.py

- 判定：❌ 有 bug
- 依据：`_parse_min()` 的标准时间解析路径基本正确，但兜底正则缺少范围校验；`_to_hour()` 将非法时间静默转换为合法午夜。由于这是公共模块，错误会传播到时段、空间、调度和诊断模块。
- 问题（若无写「无」）：
  - **P0：非法时段端点被当作 00:00，可能导致整段策略错误。** `_to_hour("abc")`、`_to_hour(None)` 均返回 `0.0`，且 `_normalize_periods()` 不检查端点合法性。例如原本意图配置 08:00—12:00，起始时间录入错误后会变成 00:00—12:00。建议保留旧函数兼容性，新增严格解析入口，算法内部使用严格模式，失败直接抛出 `ValueError`，不能在已经转换为 0 后再校验。
  - **P1：`_parse_min()` 的 HH:MM 兜底路径没有检查时、分范围。** 例如 `"24:30:00"` 会被解析为 1440，`"12:60:00"` 会被解析为 780，`"25:00:00"` 甚至可能返回 1500。所有解析分支应共用同一套范围判断：
    ```python
    def _hm_to_minutes(h: int, m: int) -> int:
        if h == 24 and m == 0:
            return MINUTES_PER_DAY
        if 0 <= h < 24 and 0 <= m < 60:
            return h * 60 + m
        return INVALID_MINUTES
    ```
  - **P1：AM/PM 解析不严格。** `_RE_AMPM.search()` 允许部分匹配，且未要求原始小时处于 1～12，负号保护又在该分支之后。建议使用 `fullmatch()`，在进位前校验小时，并禁止非法 AM/PM 输入重新落入普通 HH:MM 兜底。
  - **P1：`_to_hour()` 接受 NaN、Inf、负数及越界时间。** `"08:90"` 会被转换为 9.5，数值 `25` 也直接返回。建议要求有限数且 `0 <= hour <= 24`；24 时只允许零分零秒。
  - **P1：时段输入缺少完整性校验。** `_normalize_periods()` 对缺字段、错误元组、未知类型采取跳过或保留策略；`_expand_overnight()` 对 `23:00—00:00` 会额外生成零长度段。建议校验后再展开，删除零长度段，并明确 `start == end` 表示空时段还是全天。
  - **P1：T/P 槽位固定为 15 分钟。** 对 48 点数据，若列名采用 T1～T48，当前只会解析到 11:45，而不是 23:30。建议在时间轴层显式传入 `slot_minutes`，默认 15 保持兼容。
  - **P2：浮点小时舍入可能产生 `"14:60"` 一类标签。** 建议先计算总分钟，再通过 `divmod()` 格式化：
    ```python
    minutes = int(round(val * 60))
    h, m = divmod(minutes, 60)
    ```
  - **P2：LRU 缓存统计并非完全线程安全。** `stats()`、`hit_rate` 读取计数时没有加锁；负数 `maxsize` 会在清空后继续执行 `popitem()` 并报错。
- 优化建议：
  - `_normalize_time_column_name()` 与 `_normalize_time_key()` 合并，减少中文时间、全角时间、槽位格式的重复实现。
  - 在统一入口处理 `datetime.time`、整数、浮点、字符串，避免调用方先对非字符串执行正则。
  - 建议内部统一使用整数分钟或秒，展示时再转换为小时浮点数，减少边界比较误差。
  - 时间解析缓存应缓存真正重复且昂贵的路径；目前不少路径只写缓存、不读缓存，收益有限。

### algorithms/battery.py

- 判定：❌ 有 bug
- 依据：`rainflow_count()` 的三点法循环识别方向和删除规则不符合标准雨流计数逻辑；两个雨流函数输出的 `efc` 实际是加权循环次数，而不是储能意义上的等效全循环次数。`soh_curve_from_cycles()` 的 Arrhenius 温度方向正确。
- 问题（若无写「无」）：
  - **P0：EFC 定义错误，直接影响电池寿命、换电年份和多年收益。** 当前只计算 `n_full + 0.5 × n_half`，没有考虑循环幅度。100 kWh 电池做一次 10 kWh 循环，当前结果为 1 EFC，实际按额定容量口径应为 0.1 EFC。

    若 SOC 输入单位为 kWh，建议显式传入参考容量：
    ```python
    efc = (
        sum(cycles) + 0.5 * sum(half_cycles)
    ) / reference_capacity_kwh
    ```
    如果只是需要 EFC，不需要 DoD 分布，直接计算 SOC 总吞吐量更简单：
    ```python
    def equivalent_full_cycles(soc_kwh, reference_capacity_kwh):
        x = np.asarray(soc_kwh, dtype=float)
        if x.ndim != 1 or not np.isfinite(x).all():
            raise ValueError("SOC 必须是一维有限数序列")
        if not np.isfinite(reference_capacity_kwh) or reference_capacity_kwh <= 0:
            raise ValueError("参考容量必须为正")
        return float(np.abs(np.diff(x)).sum() /
                     (2 * reference_capacity_kwh))
    ```
    额定容量还是可用容量作为分母必须明确，两者不能混用。
  - **P0：`rainflow_count()` 会将尚未闭合的小波动错误识别成完整循环。** 例如 `[0, 1, 0.8]`，当前识别出幅度 0.2 的完整循环，丢失此前从 0 上升至 1 的残余部分。正确的残余半循环幅度应为 1 和 0.2。建议按 ASTM 三点法重写闭合判断及首端点特殊处理，或先统一到经过标准算例验证的四点法。
  - **P1：两个算法的 EFC 相等不能证明雨流计数正确。** 当前每删除两个转折点就增加一个完整循环，因此仅用循环个数计算的 EFC 很容易天然相等，即使幅度分布完全不同。测试应比较循环幅度、半循环及总幅度，而不只是 EFC。
  - **P1：调度输出直接送入雨流计数会遗漏第一步变化。** `optimal_dispatch_lp()` 返回的是各时步末 SOC，不包含初始 SOC。模块示例会漏掉初始状态至第一个时步的能量变化。建议在接入时补回初始值：
    ```python
    soc_path = np.r_[soc_init * batt_kwh, result["soc"]]
    ```
  - **P1：SOH 输入缺少物理边界。** `temp_c=-273.15` 会除零，负 DoD 可能产生复数，负循环数会使 SOH 超过 100%，`dod_ref <= 0` 被静默替换为无修正。应逐项校验有限性、温度、循环数、DoD、寿命及衰减系数。
  - **P1：EFC 与 DoD 幂律的标定口径不明确。** 纠正 EFC 后，原 `k_cyc` 是否仍适用需要重新验证，避免循环深度已经计入 EFC，又使用未重新标定的 DoD 因子重复修正。
- 优化建议：
  - 两个雨流函数复用 `_turning_points()`。
  - 四点法目前反复从头扫描并删除列表元素，最坏为 O(n²)，长周期 SOC 建议使用栈式实现。
  - 与 `diagnostics.py` 共享电池化学体系、温度加速因子、SOH 计算核心和更换阈值。
  - 将普通循环计数命名为 `cycle_count`，另行输出 `efc`，避免历史结果被误解。

### algorithms/casefile.py

- 判定：❌ 有 bug
- 依据：`validate_case()` 正确检查了必要序列非空和长度一致，但没有完整验证数值、参数和版本；`run_case()` 还会静默丢弃一部分实际调度参数，不能保证案例完整复现。
- 问题（若无写「无」）：
  - **P1：案例文件可能通过校验，却无法运行或得出无效结果。** `[None]`、`["abc"]`、`[NaN]`、负容量、零效率、非法 SOC 均未在校验阶段拒绝。建议复用调度模块的统一参数校验器。
  - **P1：`params` 中未列入 `PARAM_KEYS` 的参数全部被静默丢弃。** 包括 `demand_limit`、`demand_rate`、`transformer_capacity`、`month_index`。用户以为案例包含需量优化条件，实际运行的是另一套模型。建议扩展参数白名单，并对未知参数明确报错。
  - **P1：`dt` 有两个来源，且冲突时无提示。** 顶层 `dt` 与 `params.dt` 不一致时，顶层优先；示例同时保存两份。建议新格式只存一处，旧格式兼容读取：
    ```python
    p = case.get("params", {})
    if "dt" in case and "dt" in p:
        if not math.isclose(float(case["dt"]), float(p["dt"])):
            raise ValueError("case.dt 与 params.dt 不一致")
    dt = float(case.get("dt", p.get("dt", 0.25)))
    ```
  - **P1：JSON 默认允许写出 NaN 和 Infinity。** 这不是标准 JSON，也不利于跨语言复现。建议保存时设置 `allow_nan=False`，读取后执行有限性检查。
  - **P2：`case.get("params") or {}` 会让空列表、空字符串等非法参数通过类型检查。** 应先检查原始类型。
  - **P2：没有校验 `version`，且摘要缺少承诺的期末 SOC。** 同时没有向调用方传递 `optimal`，时限内仅获得可行解也可能被当作最优结果。
- 优化建议：
  - 保存文件采用临时文件写入后原子替换，避免保存中断破坏原案例。
  - 案例增加算法版本、时间轴口径、求解器及关键求解选项，提升审计复现能力。
  - 将 `run_case()` 的参数提取、数值校验与结果摘要拆成独立函数。

### algorithms/diagnostics.py

- 判定：❌ 有 bug
- 依据：`analyze_load_fingerprint()` 中白班制晚间变化方向写反；数据不足、全 NaN、日期与时间标签不匹配时处理不完整。`_estimate_degradation()` 的温度加速公式正确，但注释中的寿命标定与实际计算结果不一致。
- 问题（若无写「无」）：
  - **P1：白班制晚间判断符号反了。** 当前：
    ```python
    evening_jump = (eve_avg - post_avg) / eve_avg
    ```
    正常下班后负荷下降时，`evening_jump` 应为正，但代码要求 `< 0`，反而会把晚间负荷上升视为白班特征。建议：
    ```python
    if evening_jump > 0 or evening_mask.sum() == 0:
        ...
    ```
    实际产品最好再设定有业务依据的降幅阈值，并将缺少晚间数据时的置信度调低。
  - **P1：空列和全 NaN 数据没有可靠保护。** `(3, 0)` 矩阵会在 `np.nanmax()` 报错；全 NaN 会产生一系列无效特征，最终仍可能被标为常规模式。建议在计算前检查：
    ```python
    if (arr.ndim != 2 or arr.shape[0] < 3 or arr.shape[1] == 0
            or not np.isfinite(arr).any()):
        return insufficient_result
    ```
  - **P1：日期、时间标签长度不一致会越界或布尔索引报错。** `date_labels` 长于天数时可能访问越界，短于天数会漏掉日期；`time_labels` 与列数不符时掩码无效。应严格校验两者长度。
  - **P1：光伏主导判据误判风险高。** `arr < peak_all * 0.005` 将停产、夜间零负荷、缺电和负净负荷都视为同类。白天生产、晚间停产的企业也可能被直接判定为光伏主导。建议将“低负荷占比”和“负净负荷占比”分开，并结合午间时段或实际光伏出力判断；缺少证据时不要直接判定为光伏。
  - **P1：行业匹配特征并非全部同口径。** 指纹的 `night_share` 是夜间均值/全局峰值，模板的 `base_load` 是生成参数，二者不一定相同；`cv` 使用普通 `std/mean`，存在全 NaN 日时会污染结果。建议明确特征定义、有效样本数和缺失特征处理。
  - **P1：退化模型标定说明错误。** 按当前参数、25℃、365 EFC/年计算：

    | 化学体系 | 年衰减率 | 实际第5年 SOH | 实际首次低于70% | 注释更换年份 |
    |---|---:|---:|---:|---:|
    | LFP | 2.1125% | 89.44% | 第15年 | 第13年 |
    | NMC | 3.26% | 83.70% | 第10年 | 第8年 |

    应确认是模型系数错误还是文档错误，不能让项目报告继续引用不一致的寿命结论。
  - **P1：短项目期返回错误年份的 SOH。** `project_life_years=3` 时，`year5_soh_pct`、`year10_soh_pct` 都返回第3年的 SOH。建议超出项目寿命时返回 `None`，或者明确独立计算长期预测值。
  - **P2：NaN 温度、NaN 循环数、非整数寿命未正确处理。** 此外，无年份日期默认采用系统当前年，会导致相同数据在不同年份得到不同的工作日分类。
- 优化建议：
  - 日期只解析一次，复用于工作日和季节性分析。
  - 全部特征使用明确的有效样本掩码；对接近零均值的负净负荷不要直接计算普通 CV。
  - `match_fingerprint_to_industry()` 不要用宽泛的 `except Exception: pass` 隐藏模板和计算错误。
  - 删除重复的 `logging`、`defaultdict` 和实际未使用的 `loguru` 导入。
  - 置信度应标明为规则评分，而不是未经统计校准的概率。

### algorithms/dispatch.py

- 判定：❌ 有 bug
- 依据：`optimal_dispatch_lp()` 的 SOC 递推、充放互斥、终值闭环及稀疏矩阵方向基本正确，但购售电收益模型和需量费口径存在重大问题；`simulate_daily_dispatch()` 在 SOC 边界处不满足能量守恒。
- 问题（若无写「无」）：
  - **P0：MILP 使用 `max(buy_price, sell_price)` 作为全部放电收益，物理和结算逻辑错误。**

    放电有两种去向：替代购电和向电网售电。当前没有限制替代购电量不得超过实际负荷。

    例如负荷为 0、峰段购电价 1 元/kWh、上网价 0 元/kWh，当前模型仍会将每放出 1 kWh 计为 1 元收益，实际上收益应为 0。

    建议显式引入电网购电功率 `grid_in`、售电功率 `grid_out`：
    ```python
    grid_in[t] - grid_out[t] == load[t] + ch[t] - dis[t]
    ```
    电费应根据真实电网交换功率计算：
    ```python
    energy_cost = np.sum(
        (buy_price * grid_in - sell_price * grid_out) * dt
    )
    ```
    再与无储能基准电费比较得到增量收益。禁止反送电时直接令 `grid_out == 0`；存在负电价或卖价高于买价时，还必须保证同一计量点买卖互斥。
  - **P0：需量费与套利收益采用不同基准。** 当前电量部分计算的是储能增量收益，需量部分却扣除全部实际需量费，而没有加回无储能需量费。例如无储能需量 1000 kW、优化后 800 kW、费率 40 元/kW，正确需量收益为 8000 元，当前却计为 -32000 元。

    若 `revenue` 表示储能收益，应统一为：
    ```python
    demand_saving = demand_rate * (
        baseline_peaks.sum() - actual_peaks.sum()
    )
    revenue = energy_saving + demand_saving
    ```
    基准需量是常数，不影响既有相应目标下的最优调度，但会显著改变报告收益、NPV 和回收期。
  - **P0：`simulate_daily_dispatch()` 放电上限未乘放电效率，导致超放后通过钳位凭空补能。** 假设剩余可放电量为 10 kWh、效率 0.9，实际最多向交流侧输出 9 kWh，当前可以记为 10 kWh。充电侧则反向低估了可充功率。应改为：
    ```python
    eta_c = eta_d = efficiency  # 保持现有单向效率定义

    charge_power = min(
        power_kw,
        max(0.0, soc_high - soc) / (eta_c * dt)
    )
    discharge_power = min(
        power_kw,
        max(0.0, soc - soc_low) * eta_d / dt
    )
    ```
    SOC 钳位只能处理浮点误差，不能用来掩盖能量不守恒。
  - **P1：仅设置 `demand_rate` 不会启用需量优化。** 在 `month_index=None`、`demand_limit=None` 的情况下，即使费率很高也不会创建 peak 变量。建议：
    ```python
    n_peak = int(demand_limit is not None or demand_rate > 0)
    ```
  - **P1：返回的需量不一定是真实需量。** 没有 peak 变量时直接返回原负荷峰值；费率为 0 时，求解器没有义务让 peak 变量取最小值。应根据解重新计算：
    ```python
    net_import = np.maximum(load_arr + ch - dis, 0.0)
    peak = float(net_import.max())
    ```
    月度结果也应按结算月份对实际购电功率分组求最大值。
  - **P1：月度索引不能可靠处理跨年账单。** 如果提供 1～12 的月份数字，多个年份相同月份会被合并。建议使用 `(year, month)` 或 `YYYY-MM` 作为计费周期键。
  - **P1：逐日仿真没有限制放电不得超过负荷。** 当用户不允许反送时，可能将负荷 10 kW 的时段放电至 500 kW。建议增加明确的 `allow_export` 参数，自用模式下加：
    ```python
    discharge_power = min(discharge_power, max(0.0, load))
    ```
  - **P1：NaN 负荷会产生虚假的 SOC 跌零。** `simulate_daily_dispatch()` 遇到 NaN 直接 `continue`，对应轨迹位置没有赋值，保持初始化的 0。应根据缺失数据策略报错，或保持前值并记录缺失：
    ```python
    if not np.isfinite(load):
        soc_trajectory[d, t + 1] = soc / capacity_kwh * 100
        continue
    ```
  - **P1：三个调度引擎缺少共用的入口校验。** 包括空序列、二维误输入、长度不一致、非有限数、负容量、非正时间步长、非法 SOC、效率不在 `(0,1]`。特别是 MILP 的：
    ```python
    inv_eta_d = 1.0 / eta_d if eta_d > 0 else 1.0
    ```
    会把非法放电效率静默变成 100%，必须取消这种回退。
  - **P1：`greedy_dispatch_annual()` 未强制转换输入数组。** 如果 `pv_kw` 和 `wind_kw` 都是 Python 列表，`pv_kw + wind_kw` 是拼接而非逐点相加。应统一执行 `np.asarray(..., dtype=float)` 并校验形状。
  - **P1：时间轴默认等间隔满 24 小时。** `simulate_daily_dispatch()` 使用 `24/n_points`，完整的 96/48/24 点正确，但缺点、不等间隔、重复时间、以 24:00 为结束标签的序列均可能错算。MILP 也仅支持标量 `dt`，应明确拒绝不等间隔输入，或扩展为逐点 `dt[t]`。
  - **P1：`multi_year_dispatch()` 把求解失败当作零收益。** 缺少 SciPy、不可行、超时无解，均可能生成一份看似成功的多年财务报告。应显式传递求解状态，失败年份不得自动按零收益结算。
  - **P1：多年调度的容量与 NPV 口径需要修正。** 第1年直接使用年末 SOH，与“第1年全新容量”的说明不符；`npv` 实际上是收益现值，未扣初始投资、运维和更换成本。应改名为 `revenue_pv`，或接入真实项目现金流。外部 SOH 曲线不足时也不应无提示地延用末值。
  - **P2：零容量返回的轨迹维度不一致。** 正常返回 `(n_days, n_points+1)`，零容量分支却使用 `(n_days, max(n_points, 2))`。
  - **P2：`DispatchParams` 还没有真正统一三个引擎。** 当 `eta_c != eta_d` 时，贪心和仿真取几何平均，只保留往返效率，无法保留单向效率及中间 SOC；仿真接口也没有使用 `dt_hours`。
- 优化建议：
  - 把调度分为物理约束、计量点功率、电费结算、收益汇总四层，避免求解目标与报告口径耦合。
  - 使用 NumPy 切片构造目标系数，使用 COO/CSC 批量构造稀疏矩阵，减少年度模型的 Python 循环。
  - 返回原始精度的 `revenue_raw`、月度实际需量、基准电费、优化后电费及求解 gap，展示层再舍入。
  - 对全零价格、完全平价等存在大量等价解的场景，可选用二阶段优化：第一阶段最大化收益，第二阶段在收益最优前提下最小化电池吞吐量，避免无意义循环。

### algorithms/finance.py

- 判定：❌ 有 bug
- 依据：`calc_npv()` 对合法参数的逐年衰减、折现公式正确，`calc_irr()` 的导数方向也正确。但旧版 `FinanceEngine.payback()` 存在确定性计算错误，IRR 的求根区间和异常处理不够可靠。
- 问题（若无写「无」）：
  - **P1：`FinanceEngine.payback()` 回收年度的插值公式错误。** 已累计当年现金流后，代码减去的是上一年的现金流，而不是当年的现金流。例如投资 150 元、首年现金流 100 元、年衰减 50%，正确回收期是 2 年，当前返回 3 年。分母强制 `max(cf, 1)` 还会使小金额计算失真。建议：
    ```python
    cum = 0.0
    for y in range(1, 50):
        cf = annual_cashflow * (1 - degradation) ** (y - 1)
        if cf <= 0:
            break
        if cum + cf >= investment:
            return round(y - 1 + (investment - cum) / cf, 1)
        cum += cf
    return 99.0
    ```
  - **P1：Newton 法可能进入 `rate <= -1` 的非经济区间。** 即使最终数值收敛，也可能得到没有财务意义的根。仅判断相邻两次利率变化不足以证明 IRR 正确，应同时检查有限性、`rate > -1` 和 NPV 残差。
  - **P1：IRR 二分兜底使用固定区间 `[-0.99, 10]`。** 极低或极高回报项目可能存在有效根但被漏掉。对于当前“初始投资为负、后续现金流非负”的常规现金流，可动态扩张上界，并使用有括区间的求根方法。
  - **P1：旧版 IRR 将结果硬限制在 ±99%。** 超过 99% 的真实 IRR 会被压成 99%；部分异常还会返回 0，和真实零收益无法区分。建议停止在产品核心路径使用旧接口。
  - **P1：缺少财务参数边界检查。** `discount_rate=-1` 会除零；`degradation>1` 会产生正负交替现金流；非正项目寿命、非有限折现率、无投资场景没有统一处理。
  - **P1：`calc_lcoe()` 的名称与公式需要明确口径。** `总成本/总放电量` 是未折现的平均度电成本。如果作为正式 LCOS 指标，需要使用同一折现口径的成本现值和放电量现值，并明确充电购电成本、运维、更换和残值是否已计入。现有接口可保留为简单成本比值。
  - **P2：`calc_simple_payback()`、`calc_lcoe()` 没有完整处理 NaN 和 Inf；`calc_irr()` 返回类型应为 `float | None`。**
  - **P2：`calc_payback_timeline()` 的 `remaining_investment` 回收后会变成负数。** 如果字段表示剩余未回收投资，应钳位到 0；如果表示净投资余额，应修改字段命名。
- 优化建议：
  - 建立唯一的年度现金流生成器，NPV、IRR、折现回收期、财务拆解共同使用。
  - `FinanceEngine` 保留为兼容包装层，但必须显式传递旧默认值、残值及舍入规则。
  - 财务计算内部统一使用元和小数利率，IRR 的百分数转换只在明确的接口边界执行。
  - 使用 `math.fsum()` 或统一的折现现金流数组，减少累计误差；不要在逐年计算时提前舍入。

### algorithms/loadgen.py

- 判定：❌ 有 bug
- 依据：`_generate_load_profile()` 的逐日归一化抵消了日间随机变化、周末衰减和季节系数；设备 Markov 转移存在不可达分支。当前生成曲线与参数声明的物理意义存在明显偏差。
- 问题（若无写「无」）：
  - **P0：逐日归一化使周末、季节、日间波动基本失效。** 无设备时，设 `profile = base × 日系数`，随后：
    ```python
    scale = daily_kwh / (profile.sum() * dt_hours)
    ```
    日系数在乘回时完全抵消。因此只要当天系数大于零，`weekend_atten=0.4` 和 `1.0` 生成的每日负荷完全相同，夏冬季也没有预期电量差异。

    如果 `daily_kwh` 表示整个模拟周期的日均电量，建议先生成全部日期的相对曲线，再统一缩放：
    ```python
    total_kwh = profiles.sum() * dt_hours
    if total_kwh <= 0:
        if daily_kwh > 0:
            raise ValueError("无法由全零曲线生成目标电量")
    else:
        profiles *= daily_kwh * n_days / total_kwh
    ```
    若表示标准工作日电量，则先归一化标准日，再施加日期系数，不再逐日归一化。
  - **P1：`peak_kw` 没有实际约束生成负荷峰值。** 无设备时甚至完全不参与计算；有设备时仅作为设备相对权重。若产品宣称同时满足目标电量和峰值，应建立约束缩放或有界分配算法，并先检查必要条件 `daily_kwh <= 24 * peak_kw`（按日均目标与统一峰值上限口径）。
  - **P1：Markov 停机分支永远不可达。** 目前：
    ```python
    if r < p_restart:       # 0.30
        state = 2
    elif r < p_off:         # 0.05
        state = 0
    ```
    第二个条件不可能成立。若两个是互斥转移概率，应改为：
    ```python
    if r < p_restart:
        state = 2
    elif r < p_restart + p_off:
        state = 0
    ```
  - **P1：设备曲线只生成一天，然后复制到全部日期。** 所有日期对应时刻的故障、恢复和负荷形状完全相同，不符合逐日随机设备运行的预期。建议按日期生成或连续维护 Markov 状态。
  - **P1：设备转移概率没有考虑时间粒度。** 24、48、96 点下使用相同的每步故障概率，会使每日故障次数随采样频率变化。应先声明基准时间单位，再将概率转换到实际 `dt`；严格处理多状态过程时使用统一转移模型。
  - **P1：班制统一应用默认 08:00—17:00 的衰减窗口。** 三班制、全天候行业也会受到相同的上下班限制；跨午夜班制如 22:00—06:00 则无法正确识别。应按班制提供默认窗口，并复用跨午夜判断逻辑。
  - **P1：行业目录和实际生成器并未真正统一。** `list_industries()` 返回 25 个行业，生成器只查 10 个 `INDUSTRY_PARAMS`。例如直接传入 `"电解铝"` 会静默回退成 `"机械加工"`。应建立明确的目录名到生成参数映射，未支持行业不得无提示回退。
  - **P1：设备功率的单位口径不清晰。** 设备以 kW 输入，除以 `peak_kw` 后与无量纲曲线相加，最终又整体缩放，导致设备实际贡献不再等于输入功率。
  - **P2：`n_points=0` 会产生除零等错误；负天数、负 CV、非法设备概率均没有统一校验。** 硬编码起始日期为 2025-01-01 也不利于真实项目的工作日和季节复现。
- 优化建议：
  - 将“生成归一化形状”“生成日期系数”“设备绝对功率”“目标电量与峰值校准”拆成四步。
  - 日期系数采用 NumPy 广播生成，减少按天重复处理。
  - 保留现有种子生成器作为兼容模式；需要更换随机数实现时，应标记算法版本，避免同一案例同一种子输出变化。
  - 增加生成后统计报告：实际日均电量、最大负荷、工作日/周末比、季节比、CV、负荷率，直接对照目标参数验收。

### algorithms/milp.py

- 判定：❌ 有 bug
- 依据：`solve_milp_capacity()` 的基本功率平衡方向和期末 SOC 闭环正确，但时间粒度、购电约束、同时充放、设备选型效率和更换成本均存在实质性建模问题。`bridge_ultra_to_milp()` 并没有真正将 96/48 点数据转换为小时数据。
- 问题（若无写「无」）：
  - **P0：时间步长完全缺失，96 点数据直接进入模型会导致严重量纲错误。** 桥接函数保留每一个采样点，求解器却把每行按 1 小时处理。结果如下：

    | 每日点数 | 实际 dt | 电量、电费积分倍率 | SOC 单步能量变化倍率 |
    |---|---:|---:|---:|
    | 24 | 1 h | 1 倍 | 1 倍 |
    | 48 | 0.5 h | 2 倍 | 2 倍 |
    | 96 | 0.25 h | 4 倍 | 4 倍 |

    推荐保留原始采样粒度，增加 `dt_hours` 列，而不是简单降采样：
    ```python
    dt = df["dt_hours"].to_numpy(dtype=float)

    purchase_cost = solver.Sum(
        price[i] * X_IN[i] * dt[i] for i in range(n)
    )
    export_income = solver.Sum(
        fit[i] * X_OUT[i] * dt[i] for i in range(n)
    )
    ```
    SOC 建议使用 `n+1` 个状态：
    ```python
    solver.Add(SOC[0] == config.soc_initial * C_expr)
    for i in range(n):
        solver.Add(
            SOC[i + 1] == SOC[i]
            + eta_ch * Y_CH[i] * dt[i]
            - Y_DIS[i] * dt[i] / eta_dis
        )
    solver.Add(SOC[n] == SOC[0])
    ```
    无储能基准、自放电限制、首尾状态也必须同步按 dt 修正。需量本身是 kW，不乘 dt。
  - **P0：`X_IN[i] <= cons` 实际禁止了正常的电网低谷充电。** 在没有光伏时，功率平衡要求：
    ```text
    X_IN = consume + Y_CH - Y_DIS
    ```
    加上 `X_IN <= consume`，必然推出 `Y_CH <= Y_DIS`。在充放效率小于 1 且 SOC 闭环条件下，纯负荷项目无法进行正常电网充放套利。

    应移除这条错误限制，使用真实并网容量约束：
    ```python
    solver.Add(X_IN[i] <= grid_import_limit)
    ```
    禁止购电转卖应通过买卖互斥、电量来源追踪或明确的上网规则实现，不能限制购电不超过原始负荷。
  - **P0：没有购售电互斥。** `X_OUT <= prod` 与 `X_IN <= cons` 并不能阻止同时买卖。例如光伏和负荷均为 100 kW，购电价 0.27、上网价 0.41，当前允许同时买入和卖出 100 kW，即使电池完全不工作，也可以在一个净计量点上制造账面收益。

    对单一净计量点，建议加入方向二元变量和有效上界：
    ```python
    solver.Add(X_IN[i] <= M_in[i] * grid_mode[i])
    solver.Add(X_OUT[i] <= M_out[i] * (1 - grid_mode[i]))
    ```
    若业务采用独立买卖计量，则应另建对应结算模型。
  - **P0：没有充放互斥。** 在负电价、弃光限制或某些特殊约束下，模型可能同时充放，通过效率损耗消耗电量获利或满足约束。建议：
    ```python
    solver.Add(Y_CH[i] <= P_expr)
    solver.Add(Y_DIS[i] <= P_expr)
    solver.Add(Y_CH[i] <= M_ch * batt_mode[i])
    solver.Add(Y_DIS[i] <= M_dis * (1 - batt_mode[i]))
    ```
    注意 `P_expr` 是决策表达式，不能直接与二元变量相乘，否则不再是 MILP。`M_ch/M_dis` 应采用由设备和并网条件推导的紧上界。
  - **P0：多设备选型始终使用第一种设备的效率。** 即使最终选中第二种设备，SOC 仍使用 `devices[0].eta_ch/eta_dis`。这会使选型成本收益比较失真。由于当前业务已经限制只选一种型号，最容易验证的修法是按型号分别建模求解，再比较各型号目标；或者建立分设备充放变量并使用对应效率。
  - **P0：更换成本只计算一次，而且折现年份错位。** 默认 96 个月电芯周期、25 年项目寿命，应按照既定期末更换规则考虑第 8、16、24 年。当前仅在 `yr == 8` 扣一次，且按第9年折现。

    建议按实际月份枚举更换事件：
    ```python
    for m in range(replace_months, lifecycle * 12, replace_months):
        replacement_pv += replacement_cost / (
            (1 + discount_rate) ** (m / 12)
        )
    ```
    同时明确 Pack 更换是否已经包含电芯，防止同月重复扣除，提前更换 Pack 时还应重置相应电芯寿命周期。
  - **P0：设备列表为空时自动使用零价格设备。** `config.devices or [MilpDevice(...)]` 与配置注释承诺的“返回错误”相反。默认设备价格为 0，可能产生没有资本开支的虚假最优方案。应拒绝空列表；免费设备必须由调用方明确指定。
  - **P1：自动选型强制至少购买一台。** `sum(B_Z) == 1` 且 `Z[j] >= B_Z[j]`，意味着即使项目全部方案都亏损，也必须选择设备。若目标是经济最优容量，建议允许无储能方案：
    ```python
    solver.Add(solver.Sum(B_Z.values()) <= 1)
    ```
    若业务要求强制建设，则应提供显式配置，并报告相对不投资方案的亏损。
  - **P1：`UB` 使用原负荷和发电峰值作为全部变量上界不合理。** 可能截断合法的充电购电功率、设备功率和需量。全零负荷与光伏时 `UB=0`，所有功率被锁死。应分别设置购电、售电、电池功率、计费需量上界。
  - **P1：无储能基准需量可能为负。** `_no_storage_benefit()` 对整月净上网项目直接取负净负荷的最大值，会产生负需量费。应先取购电功率正部：
    ```python
    net_import = (df["consume"] - df["produce"]).clip(lower=0)
    peaks = net_import.groupby(df["billing_period"]).max()
    ```
    同时统一 `demands_price` 键类型，避免字符串月份与整数月份匹配失败。
  - **P1：年度收益假设没有校验数据覆盖期。** 一天、一个月或两年的数据都可以进入求解，随后被当作“一年收益”重复折现。必须明确支持完整年、代表日权重或自定义代表周期，需量费与电量费分别计算对应权重。
  - **P1：桥接函数无视 `time_labels`，生成的 `datetime` 只有日期。** 96 个点具有相同的午夜时间戳，`hour=int(h)` 又丢失分钟。乱序、缺点、24:00 和跨月情况下无法可靠恢复真实账期。应使用实际日期及槽位起始时间构造完整时间戳。
  - **P1：桥接函数月份匹配存在误配。** `str(m) in str(k)` 会让 1 月匹配到 10、11、12 月，甚至年份字符串中的数字；`month_str` 不含 `-` 时固定取 1 月。应采用规范化的年月键精确匹配。
  - **P1：时段及电价转换不完整。** `_price_of_type()` 没有直接识别普通 `"charge"`、`"discharge"`，部分策略会落入平价；`province` 参数没有实际作用。应区分电价类型和充放策略类型，避免将策略误当作实际电价。
  - **P1：负荷与光伏数据口径不明确。** 若 `load_array` 本身已经是净负荷，又提供独立 PV，会存在重复扣减光伏风险。PV 数组形状不匹配时也会静默混合使用两种提取规则。建议明确 `gross_load` / `net_load` 输入模式并严格校验同形状。
  - **P1：空 DataFrame、NaN、非法设备效率缺少保护。** 空表可能在 `SOC[n-1]` 报错，`eta_dis=0` 会除零，NaN 负荷被桥接函数直接当成 0，可能虚构充电空间。
  - **P2：求解器异常、无界、未求解全部归类为 `infeasible`。** 实现实际优先 SCIP、其次 CBC，与模块说明不一致；没有设置时间上限，年度 MILP 可能长时间阻塞。
- 优化建议：
  - 将数据桥接、基准账单、设备约束、目标函数和求解结果提取拆成独立函数。
  - 使用 `df[col].to_numpy()` 或 `itertuples()`，避免建模过程中多次 `df.iloc[i]`。
  - 年度现金流相同的部分先计算年金现值系数，不必每年重复构造整套大型 OR-Tools 表达式。
  - 预先构造更换事件表，单独测试其金额、月份和折现结果。
  - `MilpResult` 增加选中设备型号、基准账单、实际账单、投资、更换成本现值、求解器名称和最优间隙，便于核算。

### algorithms/pareto.py

- 判定：❌ 有 bug
- 依据：`pareto_front()` 对有限数值实现的严格 Pareto 支配关系正确，效率曲线公式也符合其经验假设；问题主要集中在 `capacity_sweep()` 的失败处理、年化和候选参数口径。
- 问题（若无写「无」）：
  - **P1：不可行方案被当作零收益方案参与 Pareto。** 求解失败后 `daily=0.0`，当所有方案失败时，多个无效方案仍可能全部进入前沿。建议保留 `feasible`、`optimal`、`message`，只允许有效候选参与比较。
  - **P1：日收益直接乘运行天数可能重复计算需量费用。** `lp_kwargs` 允许传入 `demand_rate`，但月度需量费不能按天重复 330 次。应分别年化电量收益、月度需量收益和其他固定费用。
  - **P1：`max(1.0, cap * Pmax_ratio)` 会产生不合理的功率下限。** 0 kWh 对应 1 kW，0.1 kWh、0.5C 对应的 0.05 kW 也被改成 1 kW。建议直接使用：
    ```python
    pm = float(Pmax) if Pmax is not None else float(cap) * Pmax_ratio
    ```
    零容量作为无储能基准，明确令功率为零。
  - **P1：候选结果提前舍入后再做 Pareto 比较。** 原本有严格支配关系的候选可能因两位小数舍入而被判为相等。建议保留内部原始精度。
  - **P1：NaN 会破坏支配比较。** 数值与 NaN 的大小比较均为假，使无效方案可能成为非支配解。应拒绝 NaN，同时允许有明确语义的正无穷回收期。
  - **P1：未校验输入周期。** 如果传入的本来就是月度或年度负荷，仍会乘 `days_per_year`，导致重复年化。
  - **P2：项目成本只按 kWh 计算。** 在固定功率、不同功率比或 PCS 成本显著的方案比较中，可能低估高功率方案投资。若产品要支持功率和容量联合选型，应单列元/kW 与元/kWh 成本。
  - **P2：效率曲线未校验 `0 < eta_low <= eta_peak <= 1`，且目前没有实际接入调度。** 不应让用户误认为容量扫描已经考虑变负载效率。
- 优化建议：
  - NPV 和回收期调用 `finance.py`，不要重复实现。
  - 对重复容量、重复功率参数缓存求解结果。
  - 当前 Pareto 算法 O(n²) 对几十个方案足够；若扩大到数千个候选，默认双目标可以使用排序加扫描优化至 O(n log n)，注意保留并列非支配方案。
  - 扫描时对可行但未证明最优的解加标记，避免把求解精度差异误判为方案优劣。

### algorithms/periods.py

- 判定：❌ 有 bug
- 依据：`periods_to_price_series()` 的普通半开区间和跨午夜布尔判断正确，但 24:00 时间戳、输入格式验证、时段重叠优先级与其他模块不一致。
- 问题（若无写「无」）：
  - **P1：24:00 不能可靠地直接构造 `pd.Timestamp`。** 月末、年末的 24:00 本质上是次日 00:00，但当前直接拼字符串，通常会触发解析错误。建议：
    ```python
    mins = np.asarray([_parse_min(t) for t in time_labels])
    if np.any((mins < 0) | (mins > 1440)):
        raise ValueError("存在非法时间标签")
    timestamps = (
        pd.Timestamp(date_str).normalize()
        + pd.to_timedelta(mins, unit="m")
    )
    ```
    还必须区分 24:00 是前一个采样区间的结束标签，还是下一个区间的起始标签，不能只修时间戳而不修计价归属。
  - **P1：`_validate_tariff_periods()` 会接受不完整的时段。** 当前 `len(p) >= 2` 即可通过，但平铺和内层时段至少需要三个字段。首条是平铺、后续为分层的混合输入也可能通过。建议严格区分格式、校验每一项，并检查月份范围、端点和类型。
  - **P1：时段重叠规则不一致。** 价格序列采用后写覆盖先写；逐日调度采用第一个时段生效；空间计算则可能对重叠部分重复积分。应统一检查时段重叠，默认拒绝冲突，只有明确配置优先级时才允许覆盖。
  - **P1：缺失电价默认为 0，容易产生虚假免费充电。** `price_map` 中即使配置了 `"平时": 0.7`，未覆盖时段仍使用 `default_price=0.0`。建议区分“未提供默认价”和“明确指定零电价”：
    ```python
    if default_price is None:
        default_price = price_map["平时"]
    ```
    严格模式下则直接报告未覆盖时段，零电价与负电价均应保留。
  - **P1：`_segment_periods()` 展开跨午夜时段后可能改变场次含义。** 例如 22:00—06:00 会被排序成当天凌晨和当天晚上两个充电段，若用于计算连续充电场次、跨日充满能力，会与真实的单次跨夜事件不符。建议保留原始 `period_id` 和跨日偏移。
  - **P1：`_parse_time_min()` 再次独立实现时间解析。** 不支持公共解析器能够处理的中文、全角、槽位以及严格范围校验，可能出现空间模块可识别、价格模块却无法识别的输入。
  - **P2：`expand_month_periods()` 没有验证月份唯一覆盖。** 两套季节规则同时包含某月份时，静默取第一套；平铺输入下甚至不校验月份是否为 1～12。
- 优化建议：
  - 抽出统一的时段编译器，生成时间槽、计价类型、策略类型和冲突掩码，供价格、空间和调度复用。
  - `_segment_periods()` 中间结束与末尾结束的标签生成逻辑提取为独立函数。
  - 用整数分钟判定相邻，不再使用 `abs(diff) < 0.01` 小时的隐含 36 秒容差。
  - 删除重复的 `pandas` 导入。

### algorithms/sensitivity.py

- 判定：⚠ 有疑点
- 依据：`tornado()` 的单因子跨度计算和 `monte_carlo()` 的独立抽样、均值、总体标准差和分位数计算方向正确，但统计入口和异常样本处理不够健壮。
- 问题（若无写「无」）：
  - **P1：`n=0` 会在分位数计算阶段报错，负数或非整数样本数也没有明确提示。** 应要求正整数：
    ```python
    if not isinstance(n, (int, np.integer)) or n <= 0:
        raise ValueError("n 必须为正整数")
    ```
  - **P1：一次 NaN 或 Inf 就可能污染全部 Monte Carlo 统计。** 调度求解失败、无回收期或财务参数无效时尤其常见。建议默认严格报错，并携带样本编号和参数；若支持跳过失败样本，必须返回 `n_requested`、`n_valid`、`n_failed` 和失败率，不能无提示剔除。
  - **P1：正态分布可能抽出负容量、负效率、非法 SOC 等物理无效值。** 通用抽样器本身不一定知道物理边界，应提供可选约束校验器或截断分布，并声明重采样后的统计含义。
  - **P2：`dict(base_kwargs)` 是浅拷贝。** `evaluate()` 如修改嵌套数组或字典，会污染基准及后续样本。建议明确 `evaluate` 为纯函数，必要时由调用方配置深拷贝。
  - **P2：分位数键使用 `int(p)` 会产生覆盖。** 例如 `2.5` 与 `2.9` 都会生成 `p2`。建议：
    ```python
    out[f"p{float(p):g}"] = float(value)
    ```
  - **P2：Tornado 只比较两个端点。** 对非单调响应，端点结果相同并不代表参数不敏感。应将当前指标明确命名为“端点跨度”，需要时增加中间采样，但不要改变现有默认指标。
- 优化建议：
  - 在抽样循环前一次性解析、验证分布规格，包括上下界、标准差和有限性。
  - 所有分位数一次调用 `np.percentile(outs, percentiles)`。
  - 固定种子的复现性还依赖参数迭代顺序和 `evaluate()` 本身是否确定，建议记录二者。
  - 对昂贵的 MILP 评价函数提供可选的批处理或进程并行执行，控制每个求解器的线程数，避免多层并行过载。

### algorithms/spaces.py

- 判定：❌ 有 bug
- 依据：`compute_daily_spaces()` 复用分段结果的设计正确，Mode A 放电空间按正负荷面积计算、空间不乘电池效率，也符合源码明确约定的几何口径。主要问题是采样时间语义、缺失值传播以及边界积分。
- 问题（若无写「无」）：
  - **P0：积分方法与区间平均功率数据的语义不一致。** `segment_indices()` 取右端点，`segment_weights()` 使用中点/梯形权重。这适合部分瞬时采样曲线，但不一定适合电表每 15 分钟平均功率。

    例如 00:00、01:00 对应的区间平均负荷为 100、300 kW，计算 `[00:00,01:00)` 的放电空间，正确结果应为 100 kWh，当前会得到 200 kWh。

    建议显式区分：
    - `interval_start`：标签表示区间起点；
    - `interval_end`：标签表示区间终点；
    - `instantaneous`：标签表示瞬时功率，保留现有曲线积分模式。

    对区间平均功率应使用真实时间交集权重：
    ```python
    def interval_weights(slot_start, slot_end, start, end):
        return np.maximum(
            0.0,
            np.minimum(slot_end, end) - np.maximum(slot_start, start)
        )
    ```
    这样既能覆盖 96/48/24 点，又能正确处理非整点分段。现有图表若采用瞬时曲线，应保留原积分模式，而不是直接替换。
  - **P1：时段内一个 NaN 可能导致整段有效负荷全部归零。** 当前先 `np.sum()`，再执行 `np.nan_to_num(space, nan=0.0)`，只要一个点是 NaN，整段结果就可能变成 0。建议按有效点计算积分，并同时计算有效时长与覆盖率；不能把缺失数据直接解释为没有空间。
  - **P1：Inf 可能被转换成极大的有限数。** `np.nan_to_num()` 默认还会处理正负无穷，可能制造异常大的 kWh。应在入口拒绝 Inf，不允许它进入空间运算。
  - **P1：缺失时间点被删除后，剩余采样点可能吸收整段缺口。** 删除无效标签虽然避免了错位，但 `segment_weights()` 会将相邻样本的权重扩大，缺失数小时仍可能被当作完整覆盖。建议保留真实区间范围，并设置最大允许缺口和覆盖率。
  - **P1：全部时间标签无效时返回结构不符合约定。**
    ```python
    return [empty], [empty], [], []
    ```
    前两个列表长度为 1，后两个长度为 0，直接破坏函数明确要求的四列表同长。建议直接抛出数据错误，或者返回四个空列表并额外提供错误状态。
  - **P1：`time_labels` 和负荷列数未校验。** 标签过多可能导致数组索引错误，过少时则可能静默遗漏负荷列。重复时间也没有明确处理。
  - **P1：时段边界之间没有采样点时直接返回 0。** 例如小时数据计算 08:15—08:45，当前 `left >= right` 后直接跳过。对于区间功率应计算重叠时长，对于瞬时曲线应按约定插值边界。
  - **P1：`billing.value=0` 被视为未提供容量线。** 对禁止购电、允许消纳反送电的场景，0 kW 是合法且重要的边界。应区分 `None` 和数值 0：
    ```python
    cap = billing.get("value") if billing is not None else None
    ```
    若产品规定 Mode A 必须使用正容量线，则应明确报错，不应通过真值判断隐式转义。
  - **P1：Mode B/C 当前公式完全相同，且容量线约束在正容量下数学上基本冗余。** 因为可充电量来自负负荷，而对 `cap >= 0`：
    ```text
    min(P, max(-L, 0)) ≤ max(cap - L, 0)
    ```
    所以额外的 `min(charge_space, cap_space)` 通常不会改变结果。若业务要求 B/C 有差异，说明缺少业务条件；若确实相同，应在接口说明中明确。
  - **P1：容量线单位没有定义。** 若 GUI 输入的是变压器容量 kVA，直接减去负荷 kW 在量纲上不成立。需要明确该字段已经转换为允许有功功率 kW，或者在进入算法前结合功率因数和安全系数计算。
  - **P2：`ignore_negative=True` 会使 B/C 的负负荷充电空间全部归零。** 数学上符合当前代码，但在光伏消纳项目中很容易误用，建议增加参数组合提示。
  - **P2：`_compute_time_dt()` 与 `segment_weights()` 重复，且前者对空数组、`end_hour=0` 等边界存在问题。**
- 优化建议：
  - 每套时间标签与策略只编译一次积分权重，按月或多方案重复使用。
  - 在不改变缺失值策略的前提下，可将分段积分转换为功率矩阵与权重矩阵乘法。
  - `ignore_negative=False` 时不需要无条件复制整个负荷矩阵。
  - 将空间结果明确命名为交流侧几何空间，另行计算受 SOC、功率、效率及前后时序约束的可实现搬移电量。二者不能直接等同。

### algorithms/trace.py

- 判定：❌ 有 bug
- 依据：`npv_breakdown()` 对合法参数与 `calc_npv()` 的公式基本一致；`dispatch_breakdown()` 复用了调度目标的错误收益口径，并且在缺失报告值、需量舍入和需量未启用时存在错误的对账结果。
- 问题（若无写「无」）：
  - **P1：调度拆解复用了 `max(buy, sell)` 的错误模型。** `load_kw` 参数完全没有参与计算，无法判断放电究竟替代了多少购电、向电网输出了多少。即使 `match=True`，也只能证明两处公式相同，不能证明真实账单正确。建议由负荷、充放电和购售电功率独立复算基准账单与优化后账单。
  - **P1：缺失 `reported_revenue` 时反而返回匹配成功。**
    ```python
    "match": (reported is None) or ...
    ```
    没有被核对值不能视为核对成功，应改为：
    ```python
    match = (
        reported is not None
        and np.isfinite(reported)
        and abs(net - float(reported)) <= 0.02
    )
    ```
    更推荐增加 `verification_status="missing"`，区分缺失和不匹配。
  - **P1：使用已舍入到 0.1 kW 的需量复核电费。** 单月需量最大舍入误差接近 0.05 kW，费率 40 元/kW 时即可产生约 2 元误差，远高于 0.02 元的容差。全年累计时误差更大。应使用未舍入需量或逐点购电功率复算。
  - **P1：仅传入 `demand_rate` 时，拆解与求解器行为不一致。** 目前求解器可能未创建 peak 变量，但结果仍包含原负荷 `peak_demand`，拆解模块却据此扣除需量费。应依据真实启用的计费配置复核，而不是仅检查返回字典中有没有该字段。
  - **P1：不可行解、缺字段、序列不等长处理不完整。** 空 `ch/dis` 与非空价格数组会广播失败，长度为 1 的错误数组则可能被广播成整段有效数据。应先检查 `feasible` 和所有数组形状。
  - **P2：NPV 拆解存在多处舍入。** 用户将展示的逐年 PV 相加，不保证严格等于最终 NPV；对 NaN 和 Inf 的处理也与 `finance.calc_npv()` 不一致。
- 优化建议：
  - NPV 复用统一现金流生成器，但调度对账应从物理功率和实际计费规则独立重算，不要仅复制求解器目标函数。
  - 返回 `difference`、`tolerance`、`energy_balance_error`、`soc_balance_error` 等可量化审计字段。
  - 内部保留原始精度，展示字段另行舍入；金额比较同时使用合理的绝对与相对容差。

## 全局问题

### 1. 审查范围与严重性

本次实际收到 **13 个模块**，不是描述中的 14 个。以下结论基于提供源码的静态审查及公式推演，未实际运行 SciPy、OR-Tools 或现有测试集；未提供的第 14 个模块不作判定。

| 模块 | 判定 | 最高等级 | 核心风险 |
|---|---|---|---|
| `_common.py` | ❌ | P0 | 非法时间静默变成午夜 |
| `battery.py` | ❌ | P0 | 雨流闭合规则和 EFC 定义错误 |
| `casefile.py` | ❌ | P1 | 案例参数丢失、不可完整复现 |
| `diagnostics.py` | ❌ | P1 | 白班判断反向、寿命标定不一致 |
| `dispatch.py` | ❌ | P0 | 虚假套利、需量收益及能量守恒 |
| `finance.py` | ❌ | P1 | 衰减回收期错误、IRR 边界 |
| `loadgen.py` | ❌ | P0 | 日间波动和季节系数被抵消 |
| `milp.py` | ❌ | P0 | 时间量纲、购电约束及投资模型 |
| `pareto.py` | ❌ | P1 | 无效方案进入前沿、错误年化 |
| `periods.py` | ❌ | P1 | 24:00、覆盖和时段冲突 |
| `sensitivity.py` | ⚠ | P1 | 无效样本污染统计 |
| `spaces.py` | ❌ | P0 | 区间功率与瞬时曲线积分混淆 |
| `trace.py` | ❌ | P1 | 收益拆解不具备独立核验能力 |

这里的 P0 指可能系统性改变项目容量、收益、投资决策或物理可行性的错误；P1 指确定性局部错误、重要边界缺失或高风险口径问题；P2 指低风险兼容性、维护性和性能问题。部分 P0 与产品输入口径有关，例如空间积分在瞬时采样模式下可以成立，但不能直接用于区间平均功率。

**整体建议：在 P0 修复及回归验证完成前，不建议将当前版本的 MILP 最优容量、套利收益、EFC 和多年投资收益直接作为正式项目决策依据。**

### 2. 全包缺少统一的物理量和财务口径

目前最明显的问题不是单个常数写错，而是多个模块各自建立了不同的物理模型。

| 项目 | 当前不一致 | 建议统一口径 |
|---|---|---|
| 电池容量 | 额定容量、可用容量混用风险 | 额定 kWh，另列可用 SOC 窗口 |
| SOC | kWh、0～1、0～100 三种输出 | 内部统一 kWh，输出字段显式带单位 |
| 效率 | 0.93、0.95、0.90 单向或往返 | `eta_c`、`eta_d` 单向，往返为乘积 |
| DoD | SOC 窗口、独立百分比 | 默认 `soc_max - soc_min`，避免重复折减 |
| 时间步长 | 由点数推断、固定 0.25、隐含 1 h | 每个时间槽显式携带 `dt_hours` |
| 功率 | 部分模型交流侧定义不明确 | 统一交流侧 kW，SOC 为电池内部 kWh |
| 负荷 | 原始负荷、净负荷混用 | 明确 `gross_load`、`generation`、`net_load` |
| 容量线 | 可能来自 kVA 或 kW | 算法仅接收允许有功功率 kW |
| 需量 | 原始峰值、优化变量、真实购电峰值 | 结算窗口内实际购电功率峰值 |
| 收益 | 增量电量收益减完整需量费 | 无储能账单减储能后账单 |
| NPV | 收益现值、净现值混用 | 投资、运维、更换、残值完整现金流 |
| SOH | 年初、年末未区分 | 明确 `soh_start`、`soh_end` |
| EFC | 加权次数、能量等效次数混用 | 按明确参考容量归一化的能量吞吐量 |

建议将 `DispatchParams` 扩展为全包真正使用的不可变参数对象，同时保留旧函数签名作为兼容入口。不能只新增一套默认值，却让绝大多数调用继续绕开它。

### 3. 时间轴应独立成为公共基础设施

建议新增 `algorithms/timegrid.py`，由时段、电价、调度、空间和 MILP 共同使用。

```python
@dataclass(frozen=True)
class TimeGrid:
    start_minutes: np.ndarray
    end_minutes: np.ndarray
    dt_hours: np.ndarray
    billing_period: np.ndarray
    label_position: str
```

至少统一以下规则：

- 完整 96、48、24 点对应 0.25、0.5、1 小时。
- 时间区间统一采用 `[start, end)`。
- 区分起始标签、结束标签和瞬时采样，不允许根据列名格式随意猜测。
- 拒绝未经处理的重复时间、负间隔、无效时间、标签与数据错位。
- 24:00 可作为当天结束边界；如果作为时间戳，应正确滚动至次日、次月或次年。
- 跨午夜的样本与时段保留真实日期关联，不能把同一天凌晨和晚上默认理解为连续的跨夜事件。
- 需量计费按实际账期及需量窗口计算，并非所有采样功率的最大值都天然等于结算需量。
- 带时区数据应在项目当地时间判断电价和账期，按真实经过时间计算能量；涉及夏令时的地区不能一律假定每天恰好 24 小时。
- 缺失数据不应无条件补零，也不能通过拉长邻近点权重补足整天。

### 4. 建立唯一的电费结算引擎

`dispatch.py`、`milp.py`、`trace.py` 目前对电费和收益采取了不同实现。建议统一为以下定义：

```python
net_grid = load_kw - generation_kw + ch_kw - dis_kw

grid_in = np.maximum(net_grid, 0.0)
grid_out = np.maximum(-net_grid, 0.0)

energy_bill = np.sum(
    (grid_in * buy_price - grid_out * sell_price) * dt_hours
)

demand_bill = sum(
    max_import_kw[m] * demand_rate[m]
    for m in billing_periods
)

total_bill = energy_bill + demand_bill
```

储能项目的增量收益统一为：

```python
storage_saving = baseline_bill - optimized_bill
```

求解器内部使用等价的线性约束和目标函数，求解完成后再由独立结算函数从物理结果复算。

这样才能正确覆盖：

- 售电价为 0；
- 购电价为 0；
- 负购电价、负上网价；
- 售电价高于购电价；
- 光伏自发自用；
- 禁止反送电；
- 需量降低或需量增加；
- 充电产生的新峰值；
- 零容量基准项目。

**尤其要避免将所有放电量直接乘以某个最大电价。**

### 5. 建立统一输入校验和异常返回规范

当前各模块混用：

- 返回 0；
- 返回 `None`；
- 返回 `inf`、`-inf`；
- 返回 `99.0`；
- 返回 `feasible=False`；
- 静默使用默认设备、默认时间和默认价格。

财务、Pareto 和敏感性模块很难判断这些值中哪些是真实业务结果，哪些是错误。

建议统一要求：

```python
def validate_dispatch_inputs(load, buy, sell, dt, eta_c, eta_d,
                             soc_min, soc_init, soc_max):
    arrays = [
        np.asarray(x, dtype=float)
        for x in (load, buy, sell)
    ]

    if any(a.ndim != 1 or a.size == 0 for a in arrays):
        raise ValueError("负荷和价格必须是非空一维序列")

    if len({a.size for a in arrays}) != 1:
        raise ValueError("负荷和价格序列长度不一致")

    if not all(np.isfinite(a).all() for a in arrays):
        raise ValueError("负荷和价格包含 NaN 或 Inf")

    if not np.isfinite(dt) or dt <= 0:
        raise ValueError("时间步长必须为正")

    if not (0 < eta_c <= 1 and 0 < eta_d <= 1):
        raise ValueError("单向效率必须在 (0, 1]")

    if not (0 <= soc_min <= soc_init <= soc_max <= 1):
        raise ValueError("SOC 参数不合法")

    return arrays
```

校验价格时只检查有限性，**不能因为电价为零或负数就一律拒绝**。负电价属于模型必须正确处理的合法场景。

建议求解状态至少区分：

```text
optimal
feasible
infeasible
unbounded
time_limit_no_solution
invalid_input
solver_unavailable
solver_error
```

只有明确的业务零收益才能写成零，求解失败绝不能自动转换成零收益。

### 6. 财务、退化与年化重复实现

建议拆分并只保留一套核心实现：

| 能力 | 当前重复位置 | 建议归属 |
|---|---|---|
| 时间解析 | `_common`、`periods`、`milp` | `timegrid.py` / `_common.py` |
| SOH 与 Arrhenius | `battery`、`diagnostics` | `battery.py` |
| NPV | `finance`、`pareto`、`trace`、`dispatch`、`milp` | `finance.py` |
| 电费结算 | `dispatch`、`milp`、`trace` | `billing.py` |
| 年度收益换算 | `dispatch`、`pareto`、`milp` | 统一代表周期与年化工具 |
| 积分权重 | `spaces` 两套实现 | `timegrid.py` |
| 行业参数 | `loadgen` 两套表、`diagnostics` 映射 | 统一行业目录 |

另一个重要问题是**衰减可能被重复计提**：如果多年调度已经逐年按 SOH 重算收益，后续 NPV 就不应再次对同一收益应用 `degradation`。反之，如果只计算首年收益，再使用衰减近似，应明确这是近似模型。

### 7. 性能与代码维护

- `milp.py` 年度大模型的主要瓶颈是建模和求解，应优先减少 `df.iloc`、重复年度表达式和不必要的二元变量，使用紧上界。
- `dispatch.py` 已使用稀疏矩阵，这是正确方向，可以进一步向量化目标系数、约束索引和数据填充。
- `spaces.py`、`periods.py`、`diagnostics.py` 每次调用重复解析同一时间标签，建议缓存编译后的统一时间轴，而不只是缓存单个时间字符串。
- `battery.py` 四点法优先优化为栈式算法。
- Pareto 和 Monte Carlo 需要共享求解缓存、超时控制及失败统计。
- 多处 `from loguru import logger as log` 随后又被标准 `logging` 覆盖。这不仅是冗余，还会使没有安装 `loguru` 的环境在导入模块时直接失败。
- 删除重复导入、空白行和已失效的历史注释；`from ._common import (...)` 只导入实际使用的对象。
- 对源码中“Pro 与 Ultra 独立实现”的历史注释进行仓库级核对。如果产品层仍存在独立拷贝，应优先消除，否则共享算法包修复后两端仍可能给出不同结果。

### 8. 建议建立必须通过的数学回归测试

只比较新旧版本输出是否一致不够，因为旧结果本身可能存在错误。建议增加以下可独立推导期望值的测试。

| 编号 | 测试场景 | 必须满足的结果 |
|---|---|---|
| T01 | 恒定负荷 100 kW，24/48/96 点 | 日电量均为 2400 kWh |
| T02 | 完整恒定曲线，00:00—08:00 | 各粒度积分均为 800 kWh |
| T03 | 100 kW 区间功率，08:15—08:45 | 电量为 50 kWh |
| T04 | 22:00—06:00 跨午夜 | 总时长 8 小时 |
| T05 | 1月31日 24:00 | 正确滚动至2月1日 00:00，并符合标签计价语义 |
| T06 | 12月31日 24:00 | 正确跨年，不合并错误账期 |
| T07 | 无负荷、上网价0、购电价非负 | 不得产生虚假正套利收益 |
| T08 | 平价、效率小于1、SOC闭环、无需量费 | 纯电量套利最优收益为0 |
| T09 | 负电价、售电价高于购电价 | 单计量点不得同时买卖，电池不得同时充放 |
| T10 | 可用电量10 kWh、放电效率0.9 | 最大交流侧输出9 kWh |
| T11 | 需量1000降至800 kW，费率40 | 需量收益8000元 |
| T12 | 只传需量费率、不传需量帽 | 仍应启用需量优化 |
| T13 | 无光伏、存在明显峰谷价差 | 容量 MILP 应允许电网充电套利 |
| T14 | 100 kWh电池，SOC走0→10→0 | 按额定容量计算0.1 EFC |
| T15 | SOC序列0→1→0.8 | 残余半循环幅度1和0.2 |
| T16 | 投资150，首年现金流100，衰减50% | 静态衰减回收期2年 |
| T17 | 25年寿命，96个月电芯周期 | 按既定规则计提第8、16、24年更换 |
| T18 | 无设备合成负荷、周末系数0.4 | 其他系数一致时，周末电量为工作日40% |
| T19 | 全 NaN、空数据、序列长度不一致 | 显式错误，不生成正常业务结果 |
| T20 | 零容量、无储能基准 | 增量储能收益为0，电网账单可复核 |
| T21 | 同一项目跨调度、拆解模块 | 电费、需量、收益在原始精度下匹配 |
| T22 | 所有容量方案求解失败 | Pareto 前沿为空，并报告失败原因 |

另外建议对每个有效调度解自动执行以下不变量检查：

```python
# 电池内部能量守恒
soc_expected = soc_start + np.cumsum(
    (eta_c * ch - dis / eta_d) * dt
)
np.testing.assert_allclose(soc_end_series, soc_expected, atol=1e-6)

# 充放互斥
assert np.all(np.minimum(ch, dis) <= 1e-6)

# SOC 上下限
assert np.all(soc_end_series >= soc_low - 1e-6)
assert np.all(soc_end_series <= soc_high + 1e-6)

# 电网功率平衡
np.testing.assert_allclose(
    generation + grid_in + dis,
    load + grid_out + ch + curtailment,
    atol=1e-6,
)

# 闭环模型
assert abs(soc_end_series[-1] - soc_start) <= 1e-6
```

实际测试容差应结合求解器可行性容差和项目规模设置，且只对声明要求闭环的模型执行终值断言。

## 最值得改的 Top 5（按收益排序）

| 排名 | 修改项 | 优先级 | 涉及模块 | 收益 |
|---|---|---|---|---|
| **1** | **重建统一购售电结算与需量收益模型** | P0 | dispatch、milp、trace、pareto | 消除无负荷虚假套利、需量费基准错误、同时买卖及负电价异常收益，直接修复投资收益可信度 |
| **2** | **统一时间轴和 kW→kWh 积分，修复容量 MILP 的 dt 缺失** | P0 | milp、spaces、periods、_common、dispatch | 消除 48/96 点数据的 2～4 倍量纲错误，以及跨月、24:00 和边界积分偏差 |
| **3** | **修复电池物理约束与容量选型模型** | P0 | dispatch、milp | 修复纯负荷项目无法电网充电、超放、同时充放、多型号效率错用、免费默认设备及强制投资问题 |
| **4** | **修复 EFC、雨流计数，并统一多年衰减和更换现金流** | P0 | battery、diagnostics、dispatch、milp、finance | 修复寿命、可用容量、换电年份和全生命周期 NPV 偏差，避免多年收益系统性失真 |
| **5** | **修复合成负荷归一化，建立全包输入与数学回归测试** | P0/P1 | loadgen、casefile、sensitivity、全部核心模块 | 恢复季节性、周末衰减、日间波动的实际效果，防止错误输入及未来版本改动再次产生静默错算 |

建议按此顺序实施。前四项修复会改变部分历史项目的计算结果，应提升算法版本号，保留旧案例与新结果的差异报告，并以物理守恒、真实账单和独立数学算例作为验收依据，而不是要求与旧版错误结果完全一致。