# LoomGrid 模块深度进化 · 批 2：algorithms（充放策略/优化/财务/电池）

你是 LoomGrid（工商业储能负荷曲线 + 储能测算工具，PySide6+QML）的资深算法工程师。
下面 4 个文件是算法层的核心：
- algorithms/dispatch.py  充放策略
- algorithms/milp.py       MILP 求解
- algorithms/finance.py    财务/IRR/NPV 等
- algorithms/battery.py   电池循环计数（rainflow 等）

仓库有 1336 条 pytest + 与旧版对拍脚本，你的每处改动都会被逐条测试+对拍（数值必须一致或有依据地更正确）。

## 任务：全面深度进化这 4 个文件

逐维度找「真问题 + 可落地的代码级改进」：
1. 正确性 / 边界（数值稳定性、除零、空数组、NaN、infeasible、退化情形）
2. 性能（可向量化 / 缓存 / 避免大对象复制）
3. 健壮性 / 错误信息
4. 可维护性（重复代码、魔法数字、过长的函数）

## 输出格式

对每一条改进：
- 【编号】一句话标题（如 ALG-01）
- 【为什么】现状（带文件名+函数名）
- 【改动】给出「旧代码片段 → 新代码片段」精确替换（原文逐字复制，是文件里唯一的子串；每处 ≤25 行）
- 【风险】改坏了会怎样，测什么能兜住

按价值/风险排序，最多 8 条。不要重写整个文件、不要改公开签名/默认返回值。

---


## algorithms/dispatch.py（661 行）

```python
# -*- coding: utf-8 -*-
"""
Dispatch Engines
================

三种调度求解：贪心、逐日仿真、线性规划。

本文件由 LoomGrid 主程序剥离而来，保留原始逻辑，仅去除 GUI 依赖。
原始出处：负荷曲线批量生成Ultra.py v3.2

依赖：numpy
"""

from __future__ import annotations
try:  # v3.2.11: 重复 helper 已抽到 _common.py（3 份拷贝 → 1 份）
    from ._common import (  # noqa: F401
        PeriodType, LRUCache, TIME_CACHE, INVALID_MINUTES, MINUTES_PER_HOUR, MINUTES_PER_DAY,
        TIME_CACHE_MAXSIZE, _TIME_HHMM_RE, _TIME_T_SLOT_RE, _FULLWIDTH_TRANS_TABLE,
        _RE_TIME_CN_COLON, _RE_TIME_CN_HM, _RE_TIME_COLON_SUFFIX, _HHMM_RE_CACHED, _RE_AMPM,
        _normalize_time_key, _parse_min, _to_hour, _canon_period_type, _normalize_periods,
        _expand_overnight, _normalize_time_column_name,
    )
except ImportError:      # 顶层模块直用（examples / tests 的 sys.path 用法）
    from _common import (  # noqa: F401
        PeriodType, LRUCache, TIME_CACHE, INVALID_MINUTES, MINUTES_PER_HOUR, MINUTES_PER_DAY,
        TIME_CACHE_MAXSIZE, _TIME_HHMM_RE, _TIME_T_SLOT_RE, _FULLWIDTH_TRANS_TABLE,
        _RE_TIME_CN_COLON, _RE_TIME_CN_HM, _RE_TIME_COLON_SUFFIX, _HHMM_RE_CACHED, _RE_AMPM,
        _normalize_time_key, _parse_min, _to_hour, _canon_period_type, _normalize_periods,
        _expand_overnight, _normalize_time_column_name,
    )
import numpy as np
from dataclasses import dataclass










BESS_SOC_MIN = 0.05


BESS_SOC_MAX = 0.95
BESS_DOD_DEFAULT = 0.90   # 可用 DOD = SOC_MAX - SOC_MIN，与主程序 BESS_DOD_DEFAULT 保持一致






































def simulate_daily_dispatch(load_array: np.ndarray, time_labels: list, periods: list,
                             capacity_kwh: float, power_kw: float,
                             efficiency: float = 0.9, initial_soc: float = 0.2,
                             soc_min: float = BESS_SOC_MIN, soc_max: float = BESS_SOC_MAX,
                             transformer_capacity: float | None = None) -> dict:
    """v2.16: 逐日充放电调度仿真 - 含 SOC 上下限保护 + 变压器负载校验.
    默认 SOC 范围 5%~95% (BESS_SOC_MIN / BESS_SOC_MAX), 初始 SOC=20%.
    v2.16: 新增 transformer_capacity 参数,充电时校验 当前负荷+充电功率 <= 变压器容量x0.9,
    超限则降功率或暂停充电,防止变压器过载.
    """
    n_days, n_points = load_array.shape
    # 零容量保护
    if capacity_kwh <= 0 or power_kw <= 0:
        return {'soc_trajectory': np.zeros((n_days, max(n_points, 2))), 'charge_kwh': np.zeros(n_days),
                'discharge_kwh': np.zeros(n_days), 'final_soc': 0.0,
                'transformer_limit_events': 0}
    if n_points < 2:
        return {'soc_trajectory': np.zeros((n_days, 2)), 'charge_kwh': np.zeros(n_days),
                'discharge_kwh': np.zeros(n_days), 'final_soc': 0.0,
                'transformer_limit_events': 0}
    hours = np.array([_parse_min(_normalize_time_column_name(t)) / 60.0 for t in time_labels])
    soc_trajectory = np.zeros((n_days, n_points + 1))
    charge_kwh = np.zeros(n_days)
    discharge_kwh = np.zeros(n_days)
    soc = initial_soc * capacity_kwh
    soc_low = soc_min * capacity_kwh
    soc_high = soc_max * capacity_kwh
    # v2.16: 变压器安全上限
    xfmr_limit = (transformer_capacity * 0.9) if (transformer_capacity and transformer_capacity > 0) else None
    xfmr_events = 0

    expanded = _expand_overnight(periods) if periods else []
    # v3.2.11: 预计算每时刻的时段类型（原实现在「天 × 点」双重循环里对每个点
    # 遍历 expanded 找命中段 —— 365 天×96 点×6 段 ≈ 21 万次 Python 判断）。
    # 语义保持「第一个命中的段生效」（与原 for ... break 相同）。
    seg_code = np.zeros(n_points, dtype=np.int8)   # 0=无/其他, 1=charge, 2=discharge
    if expanded:
        assigned = np.zeros(n_points, dtype=bool)
        for p in expanded:
            hit = (hours >= p['start']) & (hours < p['end']) & ~assigned
            if not hit.any():
                continue
            assigned |= hit
            if p['type'] in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
                seg_code[hit] = 1
            elif p['type'] in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
                seg_code[hit] = 2
    dt = 1.0 / n_points * 24  # 时间步长(小时)
    for d in range(n_days):
        soc_trajectory[d, 0] = soc / capacity_kwh * 100
        for t in range(n_points):
            seg_code_t = seg_code[t]
            load = load_array[d, t]
            if np.isnan(load): continue
            if seg_code_t == 1:
                # v3.2.5fix: 可充上限要除 η（soc 增量是 power*dt*η），原来少除→充电保守
                charge_power = min(power_kw, (soc_high - soc) / (dt * efficiency)) if soc < soc_high else 0
                # v2.16: 变压器负载校验 - 当前负荷+充电功率不得超过变压器安全上限
                if xfmr_limit is not None and charge_power > 0:
                    available_headroom = max(0, xfmr_limit - load)
                    if charge_power > available_headroom:
                        charge_power = 0.0 if available_headroom <= 0.01 else min(charge_power, available_headroom)
                        xfmr_events += 1
                soc += charge_power * dt * efficiency
                charge_kwh[d] += charge_power * dt
            elif seg_code_t == 2:
                # v3.2.5fix: 可放上限要乘 η（soc 减量是 power*dt/η），原来不乘→超放后靠 clamp 补能
                discharge_power = min(power_kw, (soc - soc_low) * efficiency / dt) if soc > soc_low else 0
                soc -= discharge_power * dt / efficiency
                discharge_kwh[d] += discharge_power * dt
            soc = max(soc_low, min(soc_high, soc))
            soc_trajectory[d, t + 1] = soc / capacity_kwh * 100

    return {'soc_trajectory': soc_trajectory, 'charge_kwh': charge_kwh,
            'discharge_kwh': discharge_kwh, 'final_soc': soc / capacity_kwh * 100,
            'transformer_limit_events': xfmr_events}


def greedy_dispatch_annual(
    load_kw: np.ndarray,
    pv_kw: np.ndarray | None = None,
    wind_kw: np.ndarray | None = None,
    batt_kwh: float = 500.0,
    c_rate: float = 0.5,
    eta_roundtrip: float = 0.90,
    soc_init_frac: float = 0.5,
    soc_min_frac: float = 0.1,
    soc_max_frac: float = 0.95,
    dt_hours: float = 0.25,
    eta_charge: float | None = None,
    eta_discharge: float | None = None,
) -> dict:
    """v2.19 SSS: 纯Python贪心调度引擎 - 逐时遍历,新能源优先.

    调度逻辑(每时步按序执行):
        1) 新能源直供负荷(direct = min(renewable, load))
        2) 多余电优先充电(受SOC上限和Pmax约束)
        3) 缺额优先放电(受SOC下限和Pmax约束)
        4) 未消纳新能源计入弃电
        5) 剩余缺额从电网购电

    Args:
        load_kw: 逐时负荷(kW), shape (n_timesteps,)
        pv_kw: 逐时光伏出力(kW), shape (n_timesteps,), None->全零
        wind_kw: 逐时风电出力(kW), shape (n_timesteps,), None->全零
        batt_kwh: 电池容量(kWh)
        c_rate: 充放电倍率(C-rate), 0.5=2小时充满
        eta_roundtrip: 往返效率, 默认0.90
        soc_init_frac: 初始SOC比例
        soc_min_frac: SOC下限比例
        soc_max_frac: SOC上限比例
        dt_hours: 时间步长(h), 默认0.25=15分钟
        eta_charge, eta_discharge: K7 效率口径 split 模式（直接给充/放效率）；
            两者都省略时用 eta_roundtrip 开方（roundtrip 模式，旧行为）

    Returns:
        {soc, grid_import, bess_charge, bess_discharge, curtailment,
         direct_use, total_gen, total_load, total_import, total_curtail}

    Note:
        - 仅适配新能源消纳优先场景,峰谷套利请使用 optimal_dispatch_lp()
        - dt_hours<=0 抛 ValueError (v2.29fix)；不再静默回退
        - SOC约束: 充放电后夹具 soc = max(soc_min, min(soc_max, soc))
    """
    # v2.29fix: dt_hours入口校验,防止SOC更新与功率限制使用不同步长
    if dt_hours <= 0:
        raise ValueError(f"dt_hours 必须 > 0, 当前值 {dt_hours}")
    n = len(load_kw)
    if pv_kw is None:
        pv_kw = np.zeros(n)
    if wind_kw is None:
        wind_kw = np.zeros(n)

    renewable = pv_kw + wind_kw
    E = batt_kwh
    Pmax = c_rate * E

    soc_min = soc_min_frac * E
    soc_max = soc_max_frac * E
    soc = soc_init_frac * E

    # K7 效率口径共存：roundtrip（默认，往返效率开方）| split（充/放效率直接给）
    if (eta_charge is None) != (eta_discharge is None):
        raise ValueError("eta_charge 与 eta_discharge 必须同时给或同时省略")

    if eta_charge is not None:
        eta_c = float(eta_charge)
        eta_d = float(eta_discharge)
    else:
        eta_c = eta_roundtrip ** 0.5
        eta_d = eta_roundtrip ** 0.5

    if not (0.0 < eta_c <= 1.0) or not (0.0 < eta_d <= 1.0):
        raise ValueError(
            f"充电/放电效率必须在 (0, 1] 之间: eta_c={eta_c}, eta_d={eta_d}"
        )

    soc_arr = np.zeros(n)
    grid_import = np.zeros(n)
    bess_ch = np.zeros(n)
    bess_dis = np.zeros(n)
    curtail = np.zeros(n)

    total_gen = 0.0
    total_load = 0.0
    total_import = 0.0
    total_curtail = 0.0
    direct_use = 0.0

    for t in range(n):
        ld = load_kw[t]
        ren = renewable[t]
        total_load += ld * dt_hours
        total_gen += ren * dt_hours

        # 1) 新能源直供
        direct = min(ren, ld)
        direct_use += direct * dt_hours
        surplus = ren - direct
        deficit = ld - direct

        # 2) 多余电充电
        ch_power = 0.0
        if surplus > 0 and soc < soc_max:
            max_ch_energy = (soc_max - soc) / eta_c
            max_ch_power = min(Pmax, max_ch_energy / dt_hours)
            ch_power = min(surplus, max_ch_power)
            soc += ch_power * eta_c * dt_hours
            bess_ch[t] = ch_power
        # v3.2.10: 弃电记账必须在「soc 是否已满」的条件之外。
        # 旧写法把 curtail 包在 `soc < soc_max` 里：soc 已满时整块跳过 →
        # surplus 全丢但不记弃电（实测 total_gen 14400 / direct 12000 / curtail 0，
        # 残差 2400 kWh），能量不守恒。
        if surplus > ch_power:
            curtail[t] = surplus - ch_power
            total_curtail += curtail[t] * dt_hours

        # 3) 缺额放电
        dis_power = 0.0
        if deficit > 0 and soc > soc_min:
            max_dis_energy = (soc - soc_min) * eta_d
            max_dis_power = min(Pmax, max_dis_energy / dt_hours)
            dis_power = min(deficit, max_dis_power)
            soc -= dis_power * dt_hours / eta_d
            bess_dis[t] = dis_power

        # 4) 剩余缺额从电网购电
        net_deficit = deficit - dis_power
        if net_deficit > 0:
            grid_import[t] = net_deficit
            total_import += net_deficit * dt_hours

        # 夹具
        soc = max(soc_min, min(soc_max, soc))
        soc_arr[t] = soc

    return {
        "soc": soc_arr,
        "grid_import": grid_import,
        "bess_charge": bess_ch,
        "bess_discharge": bess_dis,
        "curtailment": curtail,
        "direct_use": direct_use,
        "total_gen": total_gen,
        "total_load": total_load,
        "total_import": total_import,
        "total_curtail": total_curtail,
    }


def optimal_dispatch_lp(load_kw, buy_price, sell_price, batt_kwh=500, Pmax=250,
                         eta_c=0.95, eta_d=0.95, soc_min=0.1, soc_max=0.95,
                         soc_init=0.5, dt=0.25, demand_limit=None, demand_rate=0,
                         month_index=None, transformer_capacity=None,
                         revenue_basis='incremental',
                         allow_export=None, export_limit_kw=None) -> dict:
    """v3.2.10: 全局最优储能调度 (MILP, scipy.optimize.milp / HiGHS).

    相比旧版 linprog 实现，补上了三个建模缺口（2026-12-15 审查修复）：
      1) 充放互斥：每时段一个 0/1 变量 y[t]，ch[t] <= Pmax*y[t] 且 dis[t] <= Pmax*(1-y[t])。
         旧版 lp 没有互斥约束：sell_price > buy_price 时会在 96/96 时段同时满功率充放套利。
      2) 期末电量闭环：soc[T-1] == soc_init*batt_kwh。旧版终值不受约束，期初 SOC 库存
         会被「免费」卖到 soc_min —— soc_init=0.5 时一天虚增约 142 元（年化 ~4.7 万元）。
      3) 稀疏矩阵：旧版 dense A_ub，T=8760 时约 7.4 GB 内存会 OOM；现在用 scipy.sparse。

    决策变量 (4T+1 个, T=时间步数):
        ch[t] 充电功率(kW)   [0, Pmax]
        dis[t] 放电功率(kW)  [0, Pmax]
        soc[t] 时段末电量(kWh) [soc_min*E, soc_max*E]
        y[t]   0/1 充放态（1=可充, 0=可放）
        peak   需量(kW)（demand_limit 给定时才存在）

    目标: max sum((dis[t]*max(buy_price[t], sell_price[t]) - ch[t]*buy_price[t]) * dt) - peak*demand_rate

    约束:
        - soc[t] = soc[t-1] + eta_c*ch[t]*dt - dis[t]/eta_d*dt,   soc[-1 起点] = soc_init*E
        - ch[t] <= Pmax*y[t];  dis[t] <= Pmax*(1-y[t])            (充放互斥)
        - soc[T-1] == soc_init*E                                   (日循环闭合)
        - load[t] - dis[t] + ch[t] <= peak <= demand_limit         (需量约束, 可选)

    Args:
        load_kw: 逐时负荷(kW), shape (T,)
        buy_price: 购电价格(元/kWh), shape (T,)
        sell_price: 售电/节电价格(元/kWh), shape (T,)
        batt_kwh: 电池容量(kWh)
        Pmax: 最大充放电功率(kW)
        eta_c, eta_d: 充放电效率
        soc_min, soc_max: SOC比例限制
        soc_init: 初始SOC比例（同时是期末电量：日循环闭环，不允许把期初库存免费卖光）
        dt: 时间步长(h)
        demand_limit: 需量上限(kW), None=不约束
        demand_rate: 需量费率(元/kW/周期)
        month_index: 可选，长度 T 的月份标识（1..12）。给定时「按月」各一个 peak
            （需量电费 = demand_rate×Σ每月峰）；None → 沿用整段一个 peak 的旧行为
        transformer_capacity: 可选，变压器/并网容量（kW）。给定时加约束
            load[t] + ch[t] − dis[t] ≤ transformer_capacity（净购电不超它）；
            None → 不加（旧行为）

    Returns:
        {ch, dis, soc, revenue, peak_demand, feasible, optimal, message}
        optimal=True 表示求解器给的是最优解；False 表示达到 time_limit 时拿到的可行解
        若 scipy 不可用或无可行解, 返回 feasible=False
    """
    try:
        from scipy.optimize import milp as _milp, LinearConstraint, Bounds
        from scipy.sparse import lil_matrix
    except ImportError:
        return {'feasible': False, 'message': 'scipy未安装(需>=1.9 的 scipy.optimize.milp),无法使用调度求解'}

    T = len(load_kw)
    E = batt_kwh
    # v3.2.11: 月度需量。month_index 给定时按月各一个 peak（需量电费 = demand_rate×Σpeaks）；
    # None → 沿用「整段一个 peak」的旧行为（仅 demand_limit 给定时才有 peak 变量）。
    months = None
    _midx = None
    if month_index is not None:
        _mi = list(month_index)
        if len(_mi) != T:
            raise ValueError(f"month_index 长度 {len(_mi)} != T {T}")
        months = list(dict.fromkeys(_mi))               # 保持首次出现顺序
        _mpos = {m: j for j, m in enumerate(months)}
        _midx = np.asarray([_mpos[m] for m in _mi], dtype=int)
        n_peak = len(months)
    else:
        n_peak = 1 if demand_limit is not None else 0
    # v3.2.5fix: 购售电分开建模（grid_in/grid_out + 方向互斥），不再用 max(buy,sell) 当所有放电收益。
    # revenue_basis: 'incremental'=无储能电费−有储能电费（默认）；'net'=−有储能电费
    if revenue_basis not in ('incremental', 'net'):
        raise ValueError("revenue_basis 必须为 'incremental' 或 'net'")
    if T == 0 or not np.isfinite(dt) or dt <= 0:
        raise ValueError("负荷不能为空，dt 必须为正数")

    load_arr = np.asarray(load_kw, dtype=float)
    buy = np.asarray(buy_price, dtype=float)
    sell = np.asarray(sell_price, dtype=float)
    if any(a.shape != (T,) or not np.isfinite(a).all()
           for a in (load_arr, buy, sell)):
        raise ValueError("负荷与购售电价格必须是等长且有限的一维数组")

    # ch | dis | soc | y | grid_in | grid_out | grid_mode | peak
    gi = 4 * T
    go = 5 * T
    gm = 6 * T
    peak_idx = 7 * T
    n_vars = peak_idx + n_peak

    # 按每时段物理功率范围确定紧 Big-M。
    max_in = np.maximum(load_arr + Pmax, 0.0)
    max_out = np.maximum(Pmax - load_arr, 0.0)

    c = np.zeros(n_vars)
    c[gi:go] = buy * dt
    c[go:gm] = -sell * dt
    if n_peak:
        c[peak_idx:peak_idx + n_peak] = demand_rate

    # 变量上下界
    lb = np.zeros(n_vars)
    ub = np.zeros(n_vars)
    lb[:T] = 0.0; ub[:T] = Pmax
    lb[T:2 * T] = 0.0; ub[T:2 * T] = Pmax
    lb[2 * T:3 * T] = soc_min * E; ub[2 * T:3 * T] = soc_max * E
    lb[3 * T:4 * T] = 0.0; ub[3 * T:4 * T] = 1.0
    ub[gi:go] = max_in
    ub[go:gm] = max_out
    # K9 反送电口径：未传（None）保持旧行为；显式 False → 禁止反送（grid_out 固定 0）；
    # 显式 export_limit_kw → 反送上限。
    if allow_export is False:
        ub[go:gm] = 0.0
    elif export_limit_kw is not None:
        ub[go:gm] = np.minimum(ub[go:gm], float(export_limit_kw))
    ub[gm:peak_idx] = 1.0
    # 方向已由物理边界确定的时段，固定二值变量。
    lb[gm:peak_idx] = (max_out == 0).astype(float)
    ub[gm:peak_idx] = ((max_in > 0) | (max_out == 0)).astype(float)
    if n_peak:
        lb[peak_idx:peak_idx + n_peak] = 0.0
        ub[peak_idx:peak_idx + n_peak] = float(demand_limit) if demand_limit is not None else np.inf

    # 整型: 电池充放方向、电网购售方向
    integrality = np.zeros(n_vars)
    integrality[3 * T:4 * T] = 1
    integrality[gm:peak_idx] = 1

    # 新增 T 行电网平衡 + 2T 行购售互斥
    n_rows = 6 * T + 1 + (T if n_peak else 0) + (T if transformer_capacity is not None else 0)
    A = lil_matrix((n_rows, n_vars))
    con_lb = np.full(n_rows, -np.inf)
    con_ub = np.full(n_rows, np.inf)

    inv_eta_d = 1.0 / eta_d if eta_d > 0 else 1.0
    r = 0
    # SOC 递推: soc[t] - eta_c*dt*ch[t] + inv_eta_d*dt*dis[t] - soc[t-1] == base
    for t in range(T):
        A[r, 2 * T + t] = 1.0
        A[r, t] = -eta_c * dt
        A[r, T + t] = inv_eta_d * dt
        if t == 0:
            base = E * soc_init
        else:
            A[r, 2 * T + t - 1] = -1.0
            base = 0.0
        con_lb[r] = base; con_ub[r] = base
        r += 1
    # 终值闭环: soc[T-1] == soc_init*E（日循环；不允许把期初库存白卖到 soc_min）
    A[r, 2 * T + T - 1] = 1.0
    con_lb[r] = E * soc_init
    con_ub[r] = E * soc_init
    r += 1
    # 充放互斥: ch[t] <= Pmax*y[t] ; dis[t] <= Pmax*(1-y[t])
    for t in range(T):
        A[r, t] = 1.0
        A[r, 3 * T + t] = -Pmax
        con_ub[r] = 0.0
        r += 1
        A[r, T + t] = 1.0
        A[r, 3 * T + t] = Pmax
        con_ub[r] = Pmax
        r += 1
    for t in range(T):
        # grid_in - grid_out - ch + dis = load
        A[r, gi + t] = 1.0
        A[r, go + t] = -1.0
        A[r, t] = -1.0
        A[r, T + t] = 1.0
        con_lb[r] = con_ub[r] = load_arr[t]
        r += 1

        # grid_in <= max_in * grid_mode
        A[r, gi + t] = 1.0
        A[r, gm + t] = -max_in[t]
        con_ub[r] = 0.0
        r += 1

        # grid_out <= max_out * (1 - grid_mode)
        A[r, go + t] = 1.0
        A[r, gm + t] = max_out[t]
        con_ub[r] = max_out[t]
        r += 1

    if n_peak:
        # load[t] - dis[t] + ch[t] <= peak_month(t)
        for t in range(T):
            A[r, t] = 1.0
            A[r, T + t] = -1.0
            A[r, peak_idx + (int(_midx[t]) if _midx is not None else 0)] = -1.0
            con_ub[r] = -load_arr[t]
            r += 1

    if transformer_capacity is not None:
        # v3.2.13: 变压器/并网容量约束：净购电 load + ch − dis ≤ transformer_capacity
        load_arr2 = np.asarray(load_kw, dtype=float)
        for t in range(T):
            A[r, t] = 1.0
            A[r, T + t] = -1.0
            con_ub[r] = float(transformer_capacity) - load_arr2[t]
            r += 1

    res = _milp(c=c, integrality=integrality,
                bounds=Bounds(lb, ub),
                constraints=LinearConstraint(A.tocsr(), con_lb, con_ub),
                options={'time_limit': 120})   # v2.22fix: 防止大问题挂死GUI

    if res.x is not None and res.status in (0, 1):
        x = res.x
        ch = x[:T]; dis = x[T:2 * T]; soc = x[2 * T:3 * T]
        grid_in = np.maximum(x[gi:go], 0.0)
        grid_out = np.maximum(x[go:gm], 0.0)
        base_in = np.maximum(load_arr, 0.0)
        base_out = np.maximum(-load_arr, 0.0)

        baseline = float(np.sum(base_in * buy - base_out * sell) * dt)
        operating_cost = float(np.sum(grid_in * buy - grid_out * sell) * dt)

        extra = {'grid_in': grid_in, 'grid_out': grid_out}
        peak = float(grid_in.max())
        if n_peak:
            groups = _midx if _midx is not None else np.zeros(T, dtype=int)
            peaks = np.zeros(n_peak)
            base_peaks = np.zeros(n_peak)
            np.maximum.at(peaks, groups, grid_in)
            np.maximum.at(base_peaks, groups, base_in)
            baseline += float(base_peaks.sum() * demand_rate)
            operating_cost += float(peaks.sum() * demand_rate)
            if months is not None:
                extra['peak_demands'] = {
                    str(months[j]): round(float(peaks[j]), 1)
                    for j in range(n_peak)
                }

        revenue = (baseline - operating_cost
                   if revenue_basis == 'incremental' else -operating_cost)
        _opt = (res.status == 0)
        out = {'ch': ch, 'dis': dis, 'soc': soc, 'revenue': round(revenue, 2),
               'peak_demand': round(peak, 1), 'feasible': True, 'optimal': _opt,
               'message': (f'MILP最优解 (收益: {revenue:.2f}元)' if _opt
                           else f'MILP可行解·时限 (收益: {revenue:.2f}元)')}
        out.update(extra)
        return out
    return {'feasible': False, 'message': res.message}


def multi_year_dispatch(load_kw, buy_price, sell_price, batt_kwh: float = 1000, Pmax: float = 500,
                        years: int = 10, days_per_year: int = 330,
                        cycles_per_year: float | None = None, chemistry: str = "LFP",
                        ambient_temp_c: float = 25, eta_c: float = 0.95, eta_d: float = 0.95,
                        soc_min: float = 0.05, soc_max: float = 0.95, soc_init: float = 0.5,
                        dt: float = 0.25, discount_rate: float = 0.06,
                        soh_curve=None) -> dict:
    """v3.2.11: SOH 衰减接进调度 —— 逐年用「容量 × SOH」重跑 optimal_dispatch_lp。

    此前 `diagnostics._estimate_degradation` 算出 SOH 曲线后没有下文（dispatch/milp
    里的电池容量是常数）。这个 helper 把那条曲线接上：第 y 年可用容量 = batt_kwh×SOH_y，
    其余参数不变重解一次日调度，得到逐年收益与折现 NPV。

    Args:
        load_kw / buy_price / sell_price: 同 optimal_dispatch_lp（一条典型日）
        batt_kwh, Pmax: 第 1 年（全新）的容量与功率
        years: 年数；days_per_year: 每年等效运行天数（年收益 = 日收益 × 该值）
        cycles_per_year: 年均等效全循环数（默认 = days_per_year）
        chemistry / ambient_temp_c: 传给 _estimate_degradation
        discount_rate: 折现率（NPV 用）
        soh_curve: 可选，逐年的 SOH 百分比列表（如 battery.soh_curve_from_cycles 的输出）。
            给定时不再调用 _estimate_degradation，直接用这条曲线。

    Returns:
        {years: [{year, soh_pct, capacity_kwh, daily_revenue, annual_revenue}, ...],
         total_revenue, npv, replacement_year}
    """
    try:
        from .diagnostics import _estimate_degradation
    except ImportError:
        from diagnostics import _estimate_degradation

    if soh_curve is not None:                       # v3.2.12: 外部给 SOH 曲线（如 battery.rainflow）
        soh = [float(x) for x in list(soh_curve)[:years]]
        deg = {"replacement_year": next((i + 1 for i, x in enumerate(soh) if x < 70), None)}
    else:
        cyc = float(cycles_per_year) if cycles_per_year is not None else float(days_per_year)
        deg = _estimate_degradation(cyc, chemistry=chemistry, ambient_temp_c=ambient_temp_c,
                                    project_life_years=years)
        soh = deg.get("yearly_soh_pct") or []
    rows = []
    total = 0.0
    npv = 0.0
    for y in range(1, years + 1):
        s = float(soh[y - 1]) if y - 1 < len(soh) else float(soh[-1] if soh else 100.0)
        cap = batt_kwh * s / 100.0
        r = optimal_dispatch_lp(load_kw, buy_price, sell_price, batt_kwh=cap, Pmax=Pmax,
                                eta_c=eta_c, eta_d=eta_d, soc_min=soc_min, soc_max=soc_max,
                                soc_init=soc_init, dt=dt)
        daily = float(r.get("revenue", 0.0)) if r.get("feasible") else 0.0
        annual = daily * days_per_year
        total += annual
        npv += annual / ((1 + discount_rate) ** y)
        rows.append({"year": y, "soh_pct": s, "capacity_kwh": round(cap, 1),
                     "daily_revenue": round(daily, 2), "annual_revenue": round(annual, 2)})
    return {"years": rows, "total_revenue": round(total, 2), "npv": round(npv, 2),
            "replacement_year": deg.get("replacement_year")}


@dataclass
class DispatchParams:
    """三引擎共用的调度参数（v3.2.11 统一默认）。

    之前「效率」有三套默认在打架：spaces 的 0.93 单向、optimal_dispatch_lp 的 0.95/0.95、
    greedy 的 0.90 往返；SOC 窗口 / 初始 SOC 也各写各的。这里给一份规范默认，
    引擎按自己的参数名取（lp_kwargs / greedy_kwargs / simulate_kwargs）：
        optimal_dispatch_lp(load, buy, sell, batt_kwh=..., Pmax=..., **p.lp_kwargs())
        greedy_dispatch_annual(load, pv, **p.greedy_kwargs())
        simulate_daily_dispatch(arr, labels, periods, cap, power, **p.simulate_kwargs())
    """
    eta_c: float = 0.95
    eta_d: float = 0.95
    soc_min: float = 0.05
    soc_max: float = 0.95
    soc_init: float = 0.5
    dt_hours: float = 0.25

    @property
    def eta_roundtrip(self) -> float:
        return self.eta_c * self.eta_d

    def lp_kwargs(self) -> dict:
        return dict(eta_c=self.eta_c, eta_d=self.eta_d, soc_min=self.soc_min,
                    soc_max=self.soc_max, soc_init=self.soc_init, dt=self.dt_hours)

    def greedy_kwargs(self) -> dict:
        return dict(eta_roundtrip=self.eta_roundtrip, soc_init_frac=self.soc_init,
                    soc_min_frac=self.soc_min, soc_max_frac=self.soc_max,
                    dt_hours=self.dt_hours)

    def simulate_kwargs(self) -> dict:
        return dict(efficiency=self.eta_roundtrip ** 0.5, initial_soc=self.soc_init,
                    soc_min=self.soc_min, soc_max=self.soc_max)

```

## algorithms/milp.py（432 行）

```python
# -*- coding: utf-8 -*-
"""
MILP Capacity Planning
======================

基于 OR-Tools CBC 的混合整数线性规划容量规划，支持多设备选型、需量电费与更换周期。

本文件由 LoomGrid 主程序剥离而来，保留原始逻辑，仅去除 GUI 依赖。
原始出处：负荷曲线批量生成Ultra.py v3.2

依赖：numpy / pandas
"""

from __future__ import annotations
import numpy as np
from typing import List
from dataclasses import dataclass
from dataclasses import dataclass
import pandas as pd
import pandas as pd
from typing import List


@dataclass
class MilpDevice:
    """储能设备参数."""
    capacity: float          # kWh
    max_c_rate: float = 0.5  # 最大充放电倍率
    price: float = 0         # 单价(元)
    eta_ch: float = 0.95     # 充电效率
    eta_dis: float = 0.95


@dataclass
class MilpConfig:
    """MILP 规划配置."""
    devices: List[MilpDevice] = None       # 可选设备列表
    demands_price: dict = None             # {月份: 元/kW/月}
    discount_rate: float = 0.06            # 折现率(≥0→NPV模式,<0→净利润模式)
    lifecycle: int = 25                    # 项目寿命(年)
    soc_min: float = 0.05                  # 最小SOC
    soc_max: float = 0.95                  # 最大SOC
    soc_initial: float = 0.1               # 初始SOC
    device_count: int = 0                  # 固定设备数(>0则跳过选型)
    demand_limit: float = 0                # 电网功率上限(kW)
    pack_replace_months: int = 300         # Pack更换周期(月)
    cell_replace_months: int = 96          # 电芯更换周期(月)

    def __post_init__(self):
        """v3.2fix(P-31): devices/demands_price 默认是 None，但 solve_milp_capacity
        直接做 devices[j] 下标与 config.demands_price.get(...)，用默认配置调用必崩。
        这里统一兜底为空容器；devices 为空时由求解入口提前返回错误状态。"""
        if self.devices is None:
            self.devices = []
        if self.demands_price is None:
            self.demands_price = {}


@dataclass
class MilpResult:
    """MILP 求解结果."""
    objective: float = 0           # 目标值(NPV或净利润)
    capacity_kwh: float = 0        # 推荐容量
    power_kw: float = 0            # 推荐功率
    device_count: int = 0          # 设备台数
    demands: list = None           # 每月需量
    purchase: np.ndarray = None    # 逐时买电
    export: np.ndarray = None      # 逐时卖电
    charge: np.ndarray = None      # 逐时充电
    discharge: np.ndarray = None   # 逐时放电
    soc: np.ndarray = None         # 逐时SOC(0~1 比例, 已除以容量)
    status: str = 'unsolved'       # optimal/feasible/infeasible/error
    solve_time_s: float = 0


def _no_storage_benefit(df: pd.DataFrame, demands_price: dict) -> float:
    """无储能基准收益: 卖电-买电-需量费."""
    purchase_df = df.query("consume > produce")
    export_df = df.query("produce >= consume")
    return (
        (export_df["FiT"] * (export_df["produce"] - export_df["consume"])).sum()
        - (purchase_df["price"] * (purchase_df["consume"] - purchase_df["produce"])).sum()
        - ((df.groupby('month')['consume']
            .apply(lambda x: (x - df.loc[x.index, 'produce']).max())) * pd.Series(demands_price))
        .fillna(0).sum()
    )


def _safe_soc_normalize(soc_raw: np.ndarray, capacity_kwh: float) -> np.ndarray:
    """安全归一化SOC: capacity>0时除以容量, 否则返回零数组."""
    if capacity_kwh > 1e-8:
        return soc_raw / capacity_kwh
    return np.zeros_like(soc_raw)


def solve_milp_capacity(df: pd.DataFrame, config: MilpConfig, *, dt=None) -> MilpResult:
    """
    MILP 8760h 全局最优容量规划.

    df 列要求: datetime, produce(光伏kW), consume(负荷kW), FiT(上网电价),
               price(市电价), month(月), hour(时)
    可选: charge_sign(1充电/0静置/-1放电, 用于固定充放策略)

    v3.1fix (相对planning.py):
      - 放电约束: SOC*eta_dis (原为 SOC/eta_dis, 会超放5%)
      - 折现率: config.discount_rate (原错误使用device_count)
      - 三份重复代码 → 一份
    """
    import time; t0 = time.time()
    from ortools.linear_solver import pywraplp

    # v3.2.5fix: 空设备列表不再静默造一个 0 价设备（原来与 __post_init__ 注释矛盾）
    devices = config.devices
    if not devices:
        raise ValueError("MILP 容量规划至少需要一种真实设备")
    device_n = len(devices)
    if any(not (0 < d.eta_ch <= 1 and 0 < d.eta_dis <= 1)
           for d in devices):
        raise ValueError("设备充放电效率必须在 (0, 1] 内")

    if dt is None:
        if "datetime" in df.columns and len(df) >= 2:
            ts = pd.to_datetime(df["datetime"], errors="raise")
            gaps = ts.diff().iloc[1:].dt.total_seconds().to_numpy()
            if (not np.isfinite(gaps).all() or np.any(gaps <= 0)
                    or not np.allclose(gaps, gaps[0], rtol=0, atol=1e-6)):
                raise ValueError("datetime 必须递增且等间隔，或显式指定 dt")
            dt = float(gaps[0] / 3600.0)
        else:
            dt = 1.0  # 兼容旧版无 datetime 的小时数据
    dt = float(dt)
    if not np.isfinite(dt) or dt <= 0:
        raise ValueError("dt 必须为正数（小时）")
    months = sorted(df["month"].unique())
    n = len(df)
    n_to_M = df["month"].tolist()
    UB = float(df[["consume", "produce"]].max().max())  # 决策变量上界
    Z_UB = 1000  # 最大设备数

    solver = pywraplp.Solver.CreateSolver('SCIP')
    if not solver:
        solver = pywraplp.Solver.CreateSolver('CBC')
    if not solver:
        return MilpResult(status='error')
    solver.SuppressOutput()

    # ── 决策变量 ──
    D = {m: solver.NumVar(0, UB, f"d_{m}") for m in months}
    X_IN = [solver.NumVar(0, UB, f"xi_{i}") for i in range(n)]
    X_OUT = [solver.NumVar(0, UB, f"xo_{i}") for i in range(n)]
    Y_CH = [solver.NumVar(0, UB, f"yc_{i}") for i in range(n)]
    Y_DIS = [solver.NumVar(0, UB, f"yd_{i}") for i in range(n)]
    SOC = [solver.NumVar(0, solver.infinity(), f"s_{i}") for i in range(n)]
    Z = [solver.IntVar(0, Z_UB, f"z_{j}") for j in range(device_n)]
    B_Z = [solver.BoolVar(f"bz_{j}") for j in range(device_n)]

    # ── 储能容量/功率表达式 ──
    C_expr = solver.Sum(Z[j] * devices[j].capacity for j in range(device_n))
    P_expr = solver.Sum(Z[j] * devices[j].max_c_rate * devices[j].capacity for j in range(device_n))

    net0 = df["consume"].astype(float) - df["produce"].astype(float)
    buy0 = net0.clip(lower=0)
    sell0 = (-net0).clip(lower=0)
    benefit0 = float(
        ((sell0 * df["FiT"] - buy0 * df["price"]) * dt).sum()
        - sum(float(peak) * config.demands_price.get(m, 0)
              for m, peak in buy0.groupby(df["month"]).max().items())
    )

    export_income = solver.Sum(float(df.iloc[i]["FiT"]) * X_OUT[i] * dt for i in range(n))
    purchase_cost = solver.Sum(float(df.iloc[i]["price"]) * X_IN[i] * dt for i in range(n))
    demand_cost = solver.Sum(D[m] * config.demands_price.get(m, 0) for m in months)
    shell_cost = solver.Sum(Z[j] * devices[j].price * 0.4 for j in range(device_n))  # 壳体≈40%总价
    cell_cost = solver.Sum(Z[j] * devices[j].price * 0.6 for j in range(device_n))   # 电芯≈60%总价

    # ── 目标函数 ──
    if config.discount_rate >= 0:
        # 最大化NPV
        npv = -(shell_cost + cell_cost)
        for yr in range(config.lifecycle):
            cf = export_income - purchase_cost - demand_cost
            # v3.2fix: 更换年份落在项目期内才计提。原式 pack 300月//12=25, 而 range(lifecycle=25) 只到 24,
            # 判定恒假→最长寿命里最贵的一次更换被静默忽略, NPV 偏高。
            _pack_yr = max(1, int(round(config.pack_replace_months / 12.0)))
            _cell_yr = max(1, int(round(config.cell_replace_months / 12.0)))
            if _pack_yr < config.lifecycle and yr == _pack_yr:
                cf -= (shell_cost + cell_cost)
            if _cell_yr < config.lifecycle and yr == _cell_yr:
                cf -= cell_cost
            npv += cf / ((1 + config.discount_rate) ** (yr + 1))  # v3.1fix: discount_rate
        npv0 = sum(benefit0 / ((1 + config.discount_rate) ** (yr + 1)) for yr in range(config.lifecycle))
        solver.Maximize(npv - npv0)
    else:
        # 最大化净利润
        investment = (shell_cost * 12 / (config.pack_replace_months or 300)
                      + cell_cost * 12 / (config.cell_replace_months or 96))
        solver.Maximize(export_income - purchase_cost - demand_cost - investment - benefit0)

    # ── 需量帽 ──
    if config.demand_limit > 0:
        for m in months:
            solver.Add(D[m] <= config.demand_limit)

    # ── 约束条件 ──
    for i in range(n):
        row = df.iloc[i]
        prod = float(row["produce"])
        cons = float(row["consume"])

        # 功率平衡
        solver.Add(prod + X_IN[i] - X_OUT[i] + Y_DIS[i] - Y_CH[i] == cons)
        # 电网约束
        solver.Add(X_IN[i] <= D[n_to_M[i]])
        solver.Add(X_OUT[i] <= prod)
        # v3.2fix: 买电不得超过自身负荷——堵住"买谷电转卖"的账面套利(原仅令 X_OUT≤prod, 无耦合)
        solver.Add(X_IN[i] <= cons)
        # 储能功率约束
        solver.Add(Y_CH[i] <= P_expr)
        solver.Add(Y_DIS[i] <= P_expr)
        if device_n == 1:
            ch_j = [Y_CH[i]]
            dis_j = [Y_DIS[i]]
        else:
            ch_j = [solver.NumVar(0, UB, f"yc_{i}_{j}")
                    for j in range(device_n)]
            dis_j = [solver.NumVar(0, UB, f"yd_{i}_{j}")
                     for j in range(device_n)]
            solver.Add(Y_CH[i] == solver.Sum(ch_j))
            solver.Add(Y_DIS[i] == solver.Sum(dis_j))
            for j, dev in enumerate(devices):
                p_j = Z[j] * dev.capacity * dev.max_c_rate
                solver.Add(ch_j[j] <= p_j)
                solver.Add(dis_j[j] <= p_j)

        energy_in = dt * solver.Sum(
            ch_j[j] * dev.eta_ch for j, dev in enumerate(devices)
        )
        energy_out = dt * solver.Sum(
            dis_j[j] / dev.eta_dis for j, dev in enumerate(devices)
        )

        # SOC[i] 为时段起点，末时段直接递推至初始电量。
        if i == 0:
            solver.Add(SOC[0] == config.soc_initial * C_expr)
        solver.Add(SOC[i] >= config.soc_min * C_expr)
        solver.Add(SOC[i] <= config.soc_max * C_expr)
        solver.Add(energy_out <= SOC[i])
        next_soc = SOC[i + 1] if i + 1 < n else config.soc_initial * C_expr
        solver.Add(next_soc == SOC[i] + energy_in - energy_out)
        # 充放电来源约束
        solver.Add(Y_CH[i] <= prod + X_IN[i])
        # 强制充放标记
        cs = row.get("charge_sign") if "charge_sign" in df.columns else None
        if cs is not None and not pd.isna(cs):
            if cs < 0:
                solver.Add(Y_CH[i] == 0)
            elif cs > 0:
                solver.Add(Y_DIS[i] == 0)
            else:
                solver.Add(Y_CH[i] == 0)
                solver.Add(Y_DIS[i] == 0)

    # 末态闭环已并入逐时 SOC 递推。

    # 选型约束
    if config.device_count > 0:
        # 固定台数: 首台设备=指定数量, 其余为0
        solver.Add(Z[0] == config.device_count)
        for j in range(1, device_n):
            solver.Add(Z[j] == 0)
    else:
        for j in range(device_n):
            solver.Add(Z[j] <= Z_UB * B_Z[j])
            solver.Add(Z[j] >= B_Z[j])
        solver.Add(solver.Sum(B_Z[j] for j in range(device_n)) == 1)

    # ── 求解 ──
    status = solver.Solve()
    result = MilpResult(solve_time_s=time.time() - t0)

    if status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
        result.objective = solver.Objective().Value()
        result.capacity_kwh = C_expr.solution_value()
        result.power_kw = P_expr.solution_value()
        result.device_count = int(round(sum(Z[j].solution_value() for j in range(device_n))))
        result.demands = [D[m].solution_value() for m in months]
        result.purchase = np.array([x.solution_value() for x in X_IN])
        result.export = np.array([x.solution_value() for x in X_OUT])
        result.charge = np.array([y.solution_value() for y in Y_CH])
        result.discharge = np.array([y.solution_value() for y in Y_DIS])
        soc_raw = np.array([s.solution_value() for s in SOC])
        result.soc = _safe_soc_normalize(soc_raw, result.capacity_kwh)
        result.status = 'optimal' if status == pywraplp.Solver.OPTIMAL else 'feasible'
    else:
        result.status = 'infeasible'

    return result


def bridge_ultra_to_milp(monthly_data: dict, province: str = None,
                          strategy_periods: dict = None,
                          peak_price: float = 1.1, valley_price: float = 0.27,
                          flat_price: float = 0.7, fit_price: float = 0.41,
                          pv_data: dict = None,
                          tariff_periods: dict = None) -> pd.DataFrame:
    """
    将 Ultra 月度负荷数据桥接为 MILP 要求的 8760h DataFrame.

    monthly_data: {month_str: {'load_array': (n_days, n_pts), 'time_labels': [...], 'date_labels': [...]}}
    strategy_periods: {month: [(start_h, end_h, type), ...]} 分时电价时段
    pv_data: {month_str: array(n_days, n_pts)} 光伏发电数据(kW), None→全零
    返回: 含 produce/consume/FiT/price/month/hour 列的 DataFrame
    """
    rows = []
    for month_str, data in sorted(monthly_data.items()):
        arr = np.asarray(data.get('load_array', []))
        dates = data.get('date_labels', [])
        if arr.size == 0:
            continue
        m = int(month_str.split('-')[1]) if '-' in month_str else 1
        n_pts = arr.shape[1]
        n_days = arr.shape[0]

        # 获取当月光伏数据
        pv_arr = None
        if pv_data:
            pv_key = month_str
            if pv_key not in pv_data:
                # 尝试匹配月份数字
                for k in pv_data:
                    if str(m) in str(k):
                        pv_key = k
                        break
            if pv_key in pv_data:
                pv_arr = np.asarray(pv_data[pv_key])

        # 获取当月时段: tariff_periods(尖峰平谷,优先) / strategy_periods(充放电,兼容)
        month_periods = strategy_periods.get(str(m), []) if strategy_periods else []
        month_tariff = tariff_periods.get(str(m), []) if tariff_periods else []

        def _iter_period_slots(items):
            """v3.2fix: 兼容 (start,end,type) 元组与 {'start','end','type'} 字典两种时段格式."""
            for _it in items or []:
                if isinstance(_it, dict):
                    yield _it.get('start', 0.0), _it.get('end', 0.0), _it.get('type', '')
                else:
                    try:
                        yield _it[0], _it[1], _it[2]
                    except (TypeError, IndexError):
                        continue

        def _price_of_type(p_type) -> float:
            ts = str(getattr(p_type, 'value', p_type)).lower()
            # v3.2.10: 补「峰」中文词（原只认 尖/peak → 「高峰」落 flat_price）
            if 'peak' in ts or '尖' in ts or '峰' in ts or ts == '2':
                return peak_price
            if 'valley' in ts or '谷' in ts or ts == '4':
                return valley_price
            return flat_price

        def _to_float_hour(x):
            """v3.2.10: 时段端点兼容 float / 'HH:MM' 字符串；解析失败返回 None."""
            try:
                return float(x)
            except (TypeError, ValueError):
                pass
            ss = str(x).strip()
            if ':' in ss:
                parts = ss.split(':')
                try:
                    return float(parts[0]) + (float(parts[1]) if len(parts) > 1 else 0.0) / 60.0
                except (ValueError, IndexError):
                    return None
            return None

        def _get_price(hour: float) -> float:
            """根据分时电价时段确定该小时的电价. v3.2fix: 支持字典/元组与跨午夜时段."""
            src = month_tariff or month_periods
            if not src:
                return peak_price if (9 <= hour < 15 or 17 <= hour < 22) else valley_price
            for p_start, p_end, p_type in _iter_period_slots(src):
                s = _to_float_hour(p_start)
                e = _to_float_hour(p_end)
                if s is None or e is None:
                    continue
                if s <= e:
                    if s <= hour < e:
                        return _price_of_type(p_type)
                else:  # 跨午夜时段, 如 23:00-06:00
                    if hour >= s or hour < e:
                        return _price_of_type(p_type)
            return flat_price  # 默认平段

        for d_idx in range(n_days):
            # 日期解析
            raw_date = dates[d_idx] if d_idx < len(dates) else None
            if raw_date is None:
                dt_str = f"2024-{m:02d}-{d_idx+1:02d}"
            elif hasattr(raw_date, 'strftime'):
                dt_str = raw_date.strftime('%Y-%m-%d')
            else:
                dt_str = str(raw_date)[:10]

            for t_idx in range(n_pts):
                h = t_idx * (24.0 / n_pts)
                load = float(arr[d_idx, t_idx])
                if np.isnan(load):
                    load = 0.0
                # 光伏: 优先用pv_data, 其次从负负荷提取
                pv = 0.0
                if pv_arr is not None and d_idx < pv_arr.shape[0] and t_idx < pv_arr.shape[1]:
                    pv = float(pv_arr[d_idx, t_idx])
                    if np.isnan(pv):
                        pv = 0.0
                elif load < 0:
                    pv = -load
                    load = 0.0  # 负值全部归光伏

                rows.append({
                    'datetime': dt_str,
                    'consume': max(0, load),
                    'produce': max(0, pv),
                    'FiT': fit_price,
                    'price': _get_price(h),
                    'month': m,
                    'hour': int(h),
                })
    df = pd.DataFrame(rows)
    if 'datetime' in df.columns and len(df) > 0:
        df['datetime'] = pd.to_datetime(df['datetime'])
    return df

```

## algorithms/finance.py（227 行）

```python
# -*- coding: utf-8 -*-
"""
Financial Metrics
=================

NPV / IRR / 静态与动态回收期 / LCOE。

本文件由 LoomGrid 主程序剥离而来，保留原始逻辑，仅去除 GUI 依赖。
原始出处：负荷曲线批量生成Ultra.py v3.2

依赖：numpy
"""

from __future__ import annotations
import math
import numpy as np
import logging
import logging.handlers
from loguru import logger as log
import logging

log = logging.getLogger(__name__)


class FinanceEngine:
    """统一财务引擎。所有模块通过此类计算NPV/IRR/回收期,确保一致。

    .. deprecated:: v3.2.10
       与下方 calc_npv / calc_irr 是两套并存实现，默认值不同
       （life 10 vs 15、discount 0.06 vs 0.07、degradation 0.0 vs 0.02、残值 0.1 vs 0），
       且参数顺序相反：npv(investment, annual_cashflow) vs calc_npv(annual_cashflow, investment)。
       新代码请用 calc_* 系列。
    """

    @staticmethod
    def npv(investment, annual_cashflow, project_life=10, discount_rate=0.06,
            degradation=0.0, salvage_rate=0.1):
        """净现值。支持逐年衰减和残值。"""
        import math
        if math.isnan(annual_cashflow) or math.isinf(annual_cashflow) or math.isnan(investment):
            return float('-inf')
        npv_val = -investment
        for y in range(1, project_life + 1):
            cf = annual_cashflow * max(0, (1 - degradation) ** (y - 1))
            npv_val += cf / ((1 + discount_rate) ** y)
        npv_val += investment * salvage_rate / ((1 + discount_rate) ** project_life)
        return round(npv_val, 0)

    @staticmethod
    def irr(investment, annual_cashflow, project_life=10, degradation=0.0, guess=0.1):
        """Newton-Raphson法IRR。"""
        import math
        if math.isnan(investment) or math.isinf(investment): return 0.0
        if math.isnan(annual_cashflow) or annual_cashflow <= 0: return 0.0
        try:
            rate = guess
            for _ in range(200):
                npv_val = 0.0; dnpv = 0.0
                npv_val = -investment
                for y in range(1, project_life + 1):
                    cf = annual_cashflow * max(0, (1 - degradation) ** (y - 1))
                    npv_val += cf / ((1 + rate) ** y)
                    dnpv += -y * cf / ((1 + rate) ** (y + 1))
                if abs(dnpv) < 1e-12 or np.isnan(dnpv): break
                new_rate = rate - npv_val / dnpv
                if np.isnan(new_rate) or abs(new_rate - rate) < 1e-6:
                    rate = new_rate; break
                rate = new_rate
            rate = max(-0.99, min(0.99, rate))
            return round(rate * 100, 1)
        except Exception:
            return 0.0

    @staticmethod
    def payback(investment, annual_cashflow, degradation=0.0):
        """简单回收期(年)。"""
        if annual_cashflow <= 0: return 99.0
        cum = 0.0
        for y in range(1, 50):
            cf = annual_cashflow * max(0, (1 - degradation) ** (y - 1))
            if cf <= 0:
                break
            # v3.2.5fix: 原式减的是上一年的 cf（(1-deg)**(y-2)），插值年数算错；
            # 手算：150/100/0.5 应 2.0 年，原式给 3.0。
            if cum + cf >= investment:
                return round(y - 1 + (investment - cum) / cf, 1)
            cum += cf
        return 99.0

    @staticmethod
    def discounted_payback(investment, annual_cashflow, discount_rate=0.06, degradation=0.0):
        """折现回收期——累计折现现金流转正年份。"""
        if annual_cashflow <= 0: return 99.0
        cum = -investment
        for y in range(1, 31):
            cf = annual_cashflow * max(0, (1 - degradation) ** (y - 1))
            cum += cf / ((1 + discount_rate) ** y)
            if cum >= 0:
                prev_cum = cum - cf / ((1 + discount_rate) ** y)
                return round(y - 1 + (-prev_cum) / (cf / ((1 + discount_rate) ** y)), 1)
        return 99.0


def calc_npv(annual_cashflow: float, investment: float,
             project_life: int = 15, discount_rate: float = 0.07,
             degradation: float = 0.02) -> float:
    """净现值(考虑容量衰减). v2.27fix: NaN/Inf 输入防护."""
    if math.isnan(annual_cashflow) or math.isinf(annual_cashflow):
        return float('-inf')
    if math.isnan(investment) or math.isinf(investment):
        return float('-inf')
    npv = -investment
    for year in range(1, project_life + 1):
        cf = annual_cashflow * ((1 - degradation) ** (year - 1))
        npv += cf / ((1 + discount_rate) ** year)
    return npv


def calc_irr(investment: float, annual_cashflow: float,
             project_life: int = 15, degradation: float = 0.02,
             guess: float = 0.1, tolerance: float = 1e-6) -> float:
    """Newton-Raphson 法计算 IRR(%).
    v2.29fix: 修复Newton更新误置于for-else分支的退化bug,恢复为每次迭代更新.
    v2.29fix: 增加 NaN/Inf 输入防护,对齐 calc_npv/calc_lcos."""
    if math.isnan(investment) or math.isinf(investment):
        return None
    if math.isnan(annual_cashflow) or math.isinf(annual_cashflow):
        return None
    if annual_cashflow <= 0:
        return None
    try:
        rate = guess
        for _ in range(200):
            npv = -investment
            dnpv = 0.0
            for y in range(1, project_life + 1):
                cf = annual_cashflow * ((1 - degradation) ** (y - 1))
                d = (1 + rate) ** y
                npv += cf / d
                dnpv += -y * cf / ((1 + rate) ** (y + 1))
            if abs(dnpv) < 1e-12:
                break
            new_rate = rate - npv / dnpv
            if abs(new_rate - rate) < tolerance:
                return new_rate * 100
            rate = new_rate
        else:
            log.warning(f"calc_irr: Newton法未在200次迭代内收敛 (investment={investment}, cashflow={annual_cashflow})")
    except (ZeroDivisionError, OverflowError):
        pass
    # v3.2.10: Newton 不收敛时的二分兜底（README 曾承诺 brentq 兜底，实际全仓库没有）。
    # 不引入 scipy：直接对 NPV(r) 在 [-0.99, 10] 区间做二分。
    def _npv_at(r: float) -> float:
        total = -investment
        for y in range(1, project_life + 1):
            total += annual_cashflow * ((1 - degradation) ** (y - 1)) / ((1 + r) ** y)
        return total

    lo, hi = -0.99, 10.0
    try:
        f_lo, f_hi = _npv_at(lo), _npv_at(hi)
    except (OverflowError, ZeroDivisionError):
        return None
    if f_lo == 0.0:
        return lo * 100
    if f_hi == 0.0:
        return hi * 100
    if f_lo * f_hi < 0:
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            f_mid = _npv_at(mid)
            if f_mid == 0.0 or (hi - lo) < 1e-12:
                return mid * 100
            if f_lo * f_mid < 0:
                hi, f_hi = mid, f_mid
            else:
                lo, f_lo = mid, f_mid
        return 0.5 * (lo + hi) * 100
    # v2.15: 不收敛时返回 None 而非 nan,避免下游排序/比较出现不可预测行为
    return None


def calc_simple_payback(investment: float, annual_savings: float) -> float:
    """简单回收期 (年)."""
    if annual_savings <= 0:
        return float('inf')
    return investment / annual_savings


def calc_lcoe(total_cost: float, total_energy_kwh: float) -> float | None:
    """平准化度电成本（LCOE / LCOS）= 全生命周期总成本 / 全生命周期总放电量。

    v3.2.10: README 列了 LCOE 但全仓库没有实现，这里补上。
    分母用**放电量**（不是充电量）：中间有往返效率损耗。
    分母 <= 0 时返回 None。
    """
    if total_energy_kwh is None or total_energy_kwh <= 0:
        return None
    return total_cost / total_energy_kwh


def calc_payback_timeline(investment: float, monthly_savings: list[float]) -> dict:
    """计算投资回收时间线.

    Returns:
        {
            "payback_month": int (0-indexed),
            "cumulative_savings": [...],
            "remaining_investment": [...],
        }
    """
    cumulative = []
    cum_sum = 0.0
    payback_month = -1

    for i, saving in enumerate(monthly_savings):
        cum_sum += saving
        cumulative.append(cum_sum)
        if payback_month < 0 and cum_sum >= investment:
            payback_month = i

    return {
        "payback_month": payback_month,
        "cumulative_savings": cumulative,
        "remaining_investment": [investment - s for s in cumulative],
    }

```

## algorithms/battery.py（157 行）

```python
# -*- coding: utf-8 -*-
"""电池老化与循环计数（v3.2.12）。

两件事：
  1. `rainflow_count(series)` —— 对 SOC（或任一序列）做 rainflow 循环计数
     （ASTM E1049-85 的 turning-point / 3-point 简化法）；
  2. `soh_curve_from_cycles(...)` —— 用「等效全循环 EFC + DoD 幂律 + Arrhenius 温度」算年 SOH 曲线。

与 `diagnostics._estimate_degradation` 的关系：那个是「年循环数」直给的线性模型；
这里多了一步：从**真实的 SOC 轨迹**数循环（EFC + DoD 分布），更贴近调度解。

用法：
    from loomgrid_algos import battery
    rc = battery.rainflow_count(soc_kwh)              # efc / cycles / half_cycles
    soh = battery.soh_curve_from_cycles(rc["efc"] * 330, years=10)   # 年 SOH（%）
    dispatch.multi_year_dispatch(..., soh_curve=soh)  # 直接用这条曲线
"""
from __future__ import annotations

import math

R_GAS = 8.314
T_REF = 298.15


def rainflow_count(series, capacity_ref=1.0) -> dict:
    """雨流计数。SOC 为比例时 capacity_ref=1；为 kWh 时传额定容量。

    v3.2.5fix: 原三点法闭合规则错（[0,1,0.8] 得 cycles=[0.2] 丢了残余）；
    现改用四点栈实现，EFC 按原始轨迹的双向吞吐量 /(2×capacity_ref) 算。
    """
    return rainflow_count_4point(series, capacity_ref=capacity_ref)


def soh_curve_from_cycles(efc_per_year: float, years: int = 10,
                          k_cyc: float = 0.000025, dod_avg: float = 0.9,
                          dod_ref: float = 0.9, temp_c: float = 25.0,
                          k_cal: float = 0.012, ea_cal: float = 24000.0,
                          ea_cyc: float = 15000.0) -> list:
    """按 EFC + DoD 幂律 + Arrhenius 算逐年的 SOH（%）。

        Q_loss(y) = k_cal·accel_cal·y + k_cyc·accel_cyc·EFC_total(y)·(dod_avg/dod_ref)^0.8
        accel(T)  = exp( (Ea/R)·(1/298.15 − 1/(T+273.15)) )

    默认系数与 `diagnostics._estimate_degradation` 的 LFP 标定一致（25℃, 365 循环/年 ≈ 89% @5年）。
    """
    t_k = temp_c + 273.15
    accel_cal = math.exp((ea_cal / R_GAS) * (1.0 / T_REF - 1.0 / t_k))
    accel_cyc = math.exp((ea_cyc / R_GAS) * (1.0 / T_REF - 1.0 / t_k))
    dod_factor = (dod_avg / dod_ref) ** 0.8 if dod_ref > 0 else 1.0
    soh = []
    for y in range(1, int(years) + 1):
        q = k_cal * accel_cal * y + k_cyc * accel_cyc * efc_per_year * y * dod_factor
        soh.append(round(max(0.0, 1.0 - q) * 100.0, 2))
    return soh


def _turning_points(x):
    """去单调中点，取转折点（3 点/4 点法共用）。"""
    tp = [x[0]]
    for v in x[1:]:
        if v == tp[-1]:
            continue
        if len(tp) == 1 or (tp[-1] - tp[-2]) * (v - tp[-1]) < 0:
            tp.append(v)
        else:
            tp[-1] = v
    return tp


def rainflow_count_4point(series, capacity_ref=1.0) -> dict:
    """四点雨流计数；EFC 按原始 SOC 轨迹的双向吞吐量计算。

    v3.2.5fix: 原实现反复从头扫描删元素（O(n²)）且 EFC 只数循环次数不要幅度；
    现在用栈式四点闭合 + EFC = Σ|ΔSOC| / (2·capacity_ref)。
    """
    capacity_ref = float(capacity_ref)
    if not math.isfinite(capacity_ref) or capacity_ref <= 0:
        raise ValueError("capacity_ref 必须是有限正数")

    x = [float(v) for v in series]
    if not all(math.isfinite(v) for v in x):
        raise ValueError("SOC 序列不能包含 NaN 或 Inf")

    if len(x) < 2:
        return {
            "cycles": [],
            "half_cycles": [],
            "n_full": 0,
            "efc": 0.0,
        }

    # EFC 独立于雨流闭合及残余半循环的分类。
    throughput = math.fsum(
        abs(b - a) for a, b in zip(x, x[1:])
    )
    efc = throughput / (2.0 * capacity_ref)

    cycles = []
    stack = []

    for p in _turning_points(x):
        stack.append(p)

        while len(stack) >= 4:
            a, b, c, d = stack[-4:]
            r = abs(c - b)

            if r > abs(b - a) or r > abs(d - c):
                break

            cycles.append(r)
            del stack[-3:-1]

    half = [
        abs(b - a)
        for a, b in zip(stack, stack[1:])
    ]

    return {
        "cycles": cycles,
        "half_cycles": half,
        "n_full": len(cycles),
        "efc": float(efc),
    }


def compute_cycles(
    charge_kwh,
    discharge_kwh=None,
    capacity_kwh=1.0,
    cycle_metric="efc",
    efc_capacity_basis="rated",
    usable_kwh=None,
):
    """K6 循环口径。

    cycle_metric='efc'  → 等效满充放次数 = 放电量 / 容量基数；
    cycle_metric='cycles' → 完整循环 = min(充电量, 放电量) / 容量基数；
    efc_capacity_basis: 'rated' 用 capacity_kwh；'usable' 用 usable_kwh（未给回退 rated）。
    """
    if cycle_metric not in ("efc", "cycles"):
        raise ValueError("cycle_metric 必须为 efc 或 cycles")
    if efc_capacity_basis not in ("rated", "usable"):
        raise ValueError("efc_capacity_basis 必须为 rated 或 usable")

    capacity = float(capacity_kwh)
    if efc_capacity_basis == "usable" and usable_kwh is not None:
        capacity = float(usable_kwh)
    if not (capacity > 0):
        raise ValueError("容量基数必须 > 0")

    dis = float(discharge_kwh) if discharge_kwh is not None else float(charge_kwh)
    if cycle_metric == "cycles" and discharge_kwh is not None:
        dis = min(float(charge_kwh), float(discharge_kwh))
    return dis / capacity

```
