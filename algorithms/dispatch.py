# -*- coding: utf-8 -*-
# mypy: disable-error-code="no-redef"
# （上面这条：try/except 双向 import 是顶层直用模式的既定写法，不是真的重复定义）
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
    from _common import (  # noqa: F401  # type: ignore[no-redef]
        PeriodType, LRUCache, TIME_CACHE, INVALID_MINUTES, MINUTES_PER_HOUR, MINUTES_PER_DAY,
        TIME_CACHE_MAXSIZE, _TIME_HHMM_RE, _TIME_T_SLOT_RE, _FULLWIDTH_TRANS_TABLE,
        _RE_TIME_CN_COLON, _RE_TIME_CN_HM, _RE_TIME_COLON_SUFFIX, _HHMM_RE_CACHED, _RE_AMPM,
        _normalize_time_key, _parse_min, _to_hour, _canon_period_type, _normalize_periods,
        _expand_overnight, _normalize_time_column_name,
    )
import numpy as np
from dataclasses import dataclass










# 仅测试/对拍用：置 True 强制完整 MILP 路径（不走 LP 松弛优先），默认关闭。
_FORCE_MILP = False

BESS_SOC_MIN = 0.05


BESS_SOC_MAX = 0.95
BESS_DOD_DEFAULT = 0.90   # 可用 DOD = SOC_MAX - SOC_MIN，与主程序 BESS_DOD_DEFAULT 保持一致






































def simulate_daily_dispatch(load_array: np.ndarray, time_labels: list, periods: list,
                             capacity_kwh: float, power_kw: float,
                             efficiency: float = 0.95, initial_soc: float = 0.5,
                             soc_min: float = BESS_SOC_MIN, soc_max: float = BESS_SOC_MAX,
                             transformer_capacity: float | None = None) -> dict:
    """v2.16: 逐日充放电调度仿真 - 含 SOC 上下限保护 + 变压器负载校验.
    默认 SOC 范围 5%~95% (BESS_SOC_MIN / BESS_SOC_MAX), 初始 SOC=50%（initial_soc=0.5）.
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
    if not (0.0 < efficiency <= 1.0):
        raise ValueError(f"充放电效率必须在 (0, 1] 之间: efficiency={efficiency}")
    # A-08：初始 SOC 越界时旧实现由夹逼凭空造电/删电（0→5%），LP 则判不可行——统一改为报错
    if not (soc_min <= initial_soc <= soc_max):
        raise ValueError(
            f"初始 SOC 必须在 [soc_min, soc_max] 内: initial_soc={initial_soc}, "
            f"soc_min={soc_min}, soc_max={soc_max}")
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
    # v3.2.31fix: 时间步长按时间标签差分算（原 24/n_points）。97 列 00:00..24:00 的日曲线
    # 被均分成 97 份 → 每个受控时段少 1.03%（800→791.75 kWh）；24:00 只作日终点不占间隔。
    _valid_hours = bool(
        hours.size == n_points
        and np.isfinite(hours).all()
        and np.all(hours >= 0) and np.all(hours <= 24)
        and (n_points <= 1 or np.all(np.diff(hours) > 0))
    )
    if _valid_hours:
        _diff = np.diff(hours)
        dt_arr = np.empty(n_points, dtype=float)
        dt_arr[:-1] = _diff
        dt_arr[-1] = float(_diff[-1]) if _diff.size else 24.0 / n_points
    else:
        dt_arr = np.full(n_points, 24.0 / n_points)
    # v3.2.31fix（性能）：内层 365×96 步改用 Python list 索引（numpy 标量取/写比 list 慢数倍），
    # 每天先写暂存 list 再整行赋回；语义与原逐点写完全一致。
    _rows = np.asarray(load_array, dtype=float).tolist()
    _codes = seg_code.tolist()
    _dts = [float(x) for x in dt_arr]
    _min = min
    _max = max
    for d in range(n_days):
        _row = _rows[d]
        _traj = [0.0] * (n_points + 1)
        _traj[0] = soc / capacity_kwh * 100
        _ch = 0.0
        _dis = 0.0
        for t in range(n_points):
            dt = _dts[t]
            seg_code_t = _codes[t]
            load = _row[t]
            if load != load:
                # 缺失负荷不调度，但电池状态必须延续。
                _traj[t + 1] = _traj[t]
                continue
            if seg_code_t == 1:
                charge_power = _min(power_kw, (soc_high - soc) / (dt * efficiency)) if soc < soc_high else 0
                if xfmr_limit is not None and charge_power > 0:
                    available_headroom = _max(0, xfmr_limit - load)
                    if charge_power > available_headroom:
                        charge_power = 0.0 if available_headroom <= 0.01 else _min(charge_power, available_headroom)
                        xfmr_events += 1
                soc += charge_power * dt * efficiency
                _ch += charge_power * dt
            elif seg_code_t == 2:
                discharge_power = _min(power_kw, (soc - soc_low) * efficiency / dt) if soc > soc_low else 0
                soc -= discharge_power * dt / efficiency
                _dis += discharge_power * dt
            soc = _max(soc_low, _min(soc_high, soc))
            _traj[t + 1] = soc / capacity_kwh * 100
        soc_trajectory[d] = np.asarray(_traj)
        charge_kwh[d] += _ch
        discharge_kwh[d] += _dis
    return {'soc_trajectory': soc_trajectory, 'charge_kwh': charge_kwh,
            'discharge_kwh': discharge_kwh, 'final_soc': soc / capacity_kwh * 100,
            'transformer_limit_events': xfmr_events}


def greedy_dispatch_annual(
    load_kw: np.ndarray,
    pv_kw: np.ndarray | None = None,
    wind_kw: np.ndarray | None = None,
    batt_kwh: float = 500.0,
    c_rate: float = 0.5,
    eta_roundtrip: float = 0.9025,
    soc_init_frac: float = 0.5,
    soc_min_frac: float = 0.05,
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

    if not (soc_min_frac <= soc_init_frac <= soc_max_frac):
        raise ValueError(
            f"初始 SOC 必须在 [soc_min, soc_max] 内: soc_init_frac={soc_init_frac}, "
            f"soc_min_frac={soc_min_frac}, soc_max_frac={soc_max_frac}")
    soc_min = soc_min_frac * E
    soc_max = soc_max_frac * E
    soc = soc_init_frac * E

    # K7 效率口径共存：roundtrip（默认，往返效率开方）| split（充/放效率直接给）
    if (eta_charge is None) != (eta_discharge is None):
        raise ValueError("eta_charge 与 eta_discharge 必须同时给或同时省略")

    if eta_charge is not None:
        eta_c = float(eta_charge)
        eta_d = float(eta_discharge)  # type: ignore[arg-type]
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

    # v3.2.31fix（性能）：8760 步内层改 Python list 索引 + 末了再转回 ndarray，语义不变。
    _lds = np.asarray(load_kw, dtype=float).tolist()
    _rens = np.asarray(renewable, dtype=float).tolist()
    _soc_list = [0.0] * n
    _gi_list = [0.0] * n
    _ch_list = [0.0] * n
    _dis_list = [0.0] * n
    _cur_list = [0.0] * n
    _min = min
    _max = max
    from math import isfinite as _isfinite
    missing_steps = 0
    for t in range(n):
        ld = _lds[t]
        if not _isfinite(ld):
            # 缺失负荷步不调度、SOC 延续（与 simulate_daily_dispatch 同口径）。
            missing_steps += 1
            _soc_list[t] = soc
            continue
        ren = _rens[t]
        if not _isfinite(ren):
            ren = 0.0
        total_load += ld * dt_hours
        total_gen += ren * dt_hours

        # 1) 新能源直供
        direct = _min(ren, ld)
        direct_use += direct * dt_hours
        surplus = ren - direct
        deficit = ld - direct

        # 2) 多余电充电
        ch_power = 0.0
        if surplus > 0 and soc < soc_max:
            max_ch_energy = (soc_max - soc) / eta_c
            max_ch_power = _min(Pmax, max_ch_energy / dt_hours)
            ch_power = _min(surplus, max_ch_power)
            soc += ch_power * eta_c * dt_hours
            _ch_list[t] = ch_power
        # v3.2.10: 弃电记账必须在「soc 是否已满」的条件之外。
        if surplus > ch_power:
            _cur_list[t] = surplus - ch_power
            total_curtail += _cur_list[t] * dt_hours

        # 3) 缺额放电
        dis_power = 0.0
        if deficit > 0 and soc > soc_min:
            max_dis_energy = (soc - soc_min) * eta_d
            max_dis_power = _min(Pmax, max_dis_energy / dt_hours)
            dis_power = _min(deficit, max_dis_power)
            soc -= dis_power * dt_hours / eta_d
            _dis_list[t] = dis_power

        # 4) 剩余缺额从电网购电
        net_deficit = deficit - dis_power
        if net_deficit > 0:
            _gi_list[t] = net_deficit
            total_import += net_deficit * dt_hours

        # 夹具
        soc = _max(soc_min, _min(soc_max, soc))
        _soc_list[t] = soc

    soc_arr = np.asarray(_soc_list)
    grid_import = np.asarray(_gi_list)
    bess_ch = np.asarray(_ch_list)
    bess_dis = np.asarray(_dis_list)
    curtail = np.asarray(_cur_list)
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
        "missing_steps": missing_steps,
    }


def optimal_dispatch_lp(load_kw, buy_price, sell_price, batt_kwh=500, Pmax=250,
                         eta_c=0.95, eta_d=0.95, soc_min=0.1, soc_max=0.95,
                         soc_init=0.5, dt=0.25, demand_limit=None, demand_rate=0,
                         month_index=None, transformer_capacity=None,
                         revenue_basis='incremental',
                         allow_export=None, export_limit_kw=None,
                         pmax_charge=None, pmax_discharge=None) -> dict:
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
        peak   需量(kW)（demand_limit 或 demand_rate 给定时才存在）

    目标: min sum((grid_in[t]*buy_price[t] - grid_out[t]*sell_price[t]) * dt) + demand_rate*sum(peak)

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
        Pmax: 最大充放电功率(kW)（未单独给 pmax_charge/pmax_discharge 时两侧都用它）
        pmax_charge: 可选，充电功率上限(kW)；默认取 Pmax。充电功率小于放电功率的电池给这个。
        pmax_discharge: 可选，放电功率上限(kW)；默认取 Pmax。
        eta_c, eta_d: 充放电效率
        soc_min, soc_max: SOC比例限制
        soc_init: 初始SOC比例（同时是期末电量：日循环闭环，不允许把期初库存免费卖光）
        dt: 时间步长(h)
        demand_limit: 需量上限(kW), None=不约束
        demand_rate: 需量费率(元/kW/周期)
        month_index: 可选，长度 T 的月份标识（1..12）。给定时「按月」各一个 peak
            （需量电费 = demand_rate×Σ每月峰）；None → 整段一个 peak（demand_limit 或 demand_rate 非 0 时）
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
        from scipy.sparse import coo_matrix
    except ImportError:
        return {'feasible': False, 'message': 'scipy未安装(需>=1.9 的 scipy.optimize.milp),无法使用调度求解'}

    T = len(load_kw)
    E = batt_kwh
    # v3.2.11: 月度需量。month_index 给定时按月各一个 peak（需量电费 = demand_rate×Σpeaks）；
    # None → 沿用「整段一个 peak」的旧行为（仅 demand_limit 给定时才有 peak 变量）。
    months = None
    _midx: np.ndarray | None = None
    if month_index is not None:
        _mi = list(month_index)
        if len(_mi) != T:
            raise ValueError(f"month_index 长度 {len(_mi)} != T {T}")
        months = list(dict.fromkeys(_mi))               # 保持首次出现顺序
        _mpos = {m: j for j, m in enumerate(months)}
        _midx = np.asarray([_mpos[m] for m in _mi], dtype=int)
        n_peak = len(months)
    else:
        # v3.2.31fix: demand_rate 非 0 也要建 peak 变量（原只认 demand_limit，
        # 只想优化需量费而不设上限的调用方需量费静默为 0）。
        n_peak = 1 if (demand_limit is not None or demand_rate) else 0
    # v3.2.5fix: 购售电分开建模（grid_in/grid_out + 方向互斥），不再用 max(buy,sell) 当所有放电收益。
    # revenue_basis: 'incremental'=无储能电费−有储能电费（默认）；'net'=−有储能电费
    if revenue_basis not in ('incremental', 'net'):
        raise ValueError("revenue_basis 必须为 'incremental' 或 'net'")
    if T == 0 or not np.isfinite(dt) or dt <= 0:
        raise ValueError("负荷不能为空，dt 必须为正数")
    if not (0.0 < eta_c <= 1.0 and 0.0 < eta_d <= 1.0):
        raise ValueError(
            f"充电/放电效率必须在 (0, 1] 之间: eta_c={eta_c}, eta_d={eta_d}"
        )

    load_arr = np.asarray(load_kw, dtype=float)
    buy = np.asarray(buy_price, dtype=float)
    sell = np.asarray(sell_price, dtype=float)
    p_ch = float(Pmax if pmax_charge is None else pmax_charge)
    p_dis = float(Pmax if pmax_discharge is None else pmax_discharge)
    if p_ch < 0 or p_dis < 0 or not (np.isfinite(p_ch) and np.isfinite(p_dis)):
        raise ValueError(f"充放电功率上限必须是非负有限数: pmax_charge={p_ch}, pmax_discharge={p_dis}")
    if any(a.shape != (T,) or not np.isfinite(a).all()
           for a in (load_arr, buy, sell)):
        raise ValueError("负荷与购售电价格必须是等长且有限的一维数组")

    # ch | dis | soc | y | grid_in | grid_out | grid_mode | peak
    gi = 4 * T
    go = 5 * T
    gm = 6 * T
    peak_idx = 7 * T
    n_vars = peak_idx + n_peak
    # 弃光/限发变量：allow_export=False 时负负荷（或反送被禁）需要地方吸收，
    # 否则约束不可行（v0.6.1）。只在禁止反送时启用，不改变既有可行域大小。
    cur_idx = peak_idx + n_peak
    # v3.2.31fix: export_limit_kw（允许反送但限额）同样需要弃光/限发变量吸收余电，
    # 否则负负荷超出「限额+可充电量」时约束无解（被误报为不可行）。
    need_curtail = (allow_export is False) or (export_limit_kw is not None)
    if need_curtail:
        n_vars = cur_idx + T

    # 按每时段物理功率范围确定紧 Big-M（充电上限 p_ch、放电上限 p_dis 可不同）。
    max_in = np.maximum(load_arr + p_ch, 0.0)
    max_out = np.maximum(p_dis - load_arr, 0.0)

    c = np.zeros(n_vars)
    c[gi:go] = buy * dt
    c[go:gm] = -sell * dt
    if n_peak:
        c[peak_idx:peak_idx + n_peak] = demand_rate

    # 变量上下界
    lb = np.zeros(n_vars)
    ub = np.zeros(n_vars)
    lb[:T] = 0.0; ub[:T] = p_ch
    lb[T:2 * T] = 0.0; ub[T:2 * T] = p_dis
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
    if need_curtail:
        lb[cur_idx:cur_idx + T] = 0.0
        ub[cur_idx:cur_idx + T] = np.maximum(-load_arr, 0.0)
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
    # v0.6.1 P-opt：约束装配从 lil_matrix 逐格赋值（T=8760 时约 5 万次 Python 赋值）
    # 改成 COO 三元组一次性构造再转 CSR —— 每个 (行, 列, 值) 与逐格写法逐项相同。
    n_rows = 6 * T + 1 + (T if n_peak else 0) + (T if transformer_capacity is not None else 0)
    con_lb = np.full(n_rows, -np.inf)
    con_ub = np.full(n_rows, np.inf)

    inv_eta_d = 1.0 / eta_d
    _r_parts, _c_parts, _v_parts = [], [], []

    def _put(rows, cols, vals):
        _r_parts.append(np.asarray(rows, dtype=np.int64))
        _c_parts.append(np.asarray(cols, dtype=np.int64))
        _v_parts.append(np.asarray(vals, dtype=float))

    _t: np.ndarray = np.arange(T)
    # SOC 递推: soc[t] - eta_c*dt*ch[t] + inv_eta_d*dt*dis[t] - soc[t-1] == base
    _put(_t, 2 * T + _t, np.ones(T))
    _put(_t, _t, np.full(T, -eta_c * dt))
    _put(_t, T + _t, np.full(T, inv_eta_d * dt))
    if T > 1:
        _put(_t[1:], 2 * T + _t[1:] - 1, np.full(T - 1, -1.0))
        con_lb[1:T] = 0.0
        con_ub[1:T] = 0.0
    con_lb[0] = con_ub[0] = E * soc_init
    # 终值闭环: soc[T-1] == soc_init*E（日循环；不允许把期初库存白卖到 soc_min）
    _put([T], [2 * T + T - 1], [1.0])
    con_lb[T] = con_ub[T] = E * soc_init
    # 充放互斥: ch[t] <= p_ch*y[t] ; dis[t] <= p_dis*(1-y[t])（2T 行）
    _r_ch: np.ndarray = T + 1 + 2 * _t
    _r_dis: np.ndarray = _r_ch + 1
    _put(_r_ch, _t, np.ones(T))
    _put(_r_ch, 3 * T + _t, np.full(T, -p_ch))
    con_ub[_r_ch] = 0.0
    _put(_r_dis, T + _t, np.ones(T))
    _put(_r_dis, 3 * T + _t, np.full(T, p_dis))
    con_ub[_r_dis] = p_dis
    # 电网平衡 + 购售互斥（每时段 3 行）
    _r_bal: np.ndarray = 3 * T + 1 + 3 * _t
    _r_in: np.ndarray = _r_bal + 1
    _r_out: np.ndarray = _r_bal + 2
    _put(_r_bal, gi + _t, np.ones(T))
    _put(_r_bal, go + _t, np.full(T, -1.0))
    _put(_r_bal, _t, np.full(T, -1.0))
    _put(_r_bal, T + _t, np.ones(T))
    if need_curtail:
        _put(_r_bal, cur_idx + _t, np.full(T, -1.0))
    con_lb[_r_bal] = load_arr
    con_ub[_r_bal] = load_arr
    # grid_in <= max_in * grid_mode
    _put(_r_in, gi + _t, np.ones(T))
    _put(_r_in, gm + _t, -max_in)
    con_ub[_r_in] = 0.0
    # grid_out <= max_out * (1 - grid_mode)
    _put(_r_out, go + _t, np.ones(T))
    _put(_r_out, gm + _t, max_out)
    con_ub[_r_out] = max_out
    if n_peak:
        # load[t] - dis[t] + ch[t] <= peak_month(t)
        _r_pk: np.ndarray = 6 * T + 1 + _t
        _put(_r_pk, _t, np.ones(T))
        _put(_r_pk, T + _t, np.full(T, -1.0))
        _pk_col: np.ndarray = peak_idx + (_midx if _midx is not None else np.zeros(T, dtype=np.int64))
        _put(_r_pk, _pk_col, np.full(T, -1.0))
        con_ub[_r_pk] = -load_arr
    if transformer_capacity is not None:
        # v3.2.13: 变压器/并网容量约束：净购电 load + ch − dis ≤ transformer_capacity
        _r_tr: np.ndarray = 6 * T + 1 + (T if n_peak else 0) + _t
        _put(_r_tr, _t, np.ones(T))
        _put(_r_tr, T + _t, np.full(T, -1.0))
        con_ub[_r_tr] = float(transformer_capacity) - load_arr
    from scipy.sparse import coo_matrix
    _A = coo_matrix(
        (np.concatenate(_v_parts), (np.concatenate(_r_parts), np.concatenate(_c_parts))),
        shape=(n_rows, n_vars),
    ).tocsr()
    _bounds = Bounds(lb, ub)
    _constraints = LinearConstraint(_A, con_lb, con_ub)

    # 2026-12-30: LP 松弛优先（精确加速，不改可行域）。
    # 整型变量放宽后得到 MILP 最优值的上界；若松弛解本身满足「充放互斥」
    # 与「购售互斥」（同一时段没有同时充放/同时购售），它就是一个 MILP
    # 可行解 —— 上界由可行解达到，必为最优，无需进入 8760 个二值变量的
    # 分支定界（月度需量 8760 点曾实测 82s）。只有出现互斥冲突时才退回
    # 完整 MILP；因此结果与直接解 MILP 一致，不是启发式近似。
    res = None
    if not _FORCE_MILP:
        _lp_res = _milp(c=c, integrality=np.zeros(n_vars),
                        bounds=_bounds, constraints=_constraints,
                        options={'time_limit': 120})
        if _lp_res.status == 0 and _lp_res.x is not None:
            _x = _lp_res.x
            _tol = 1e-7 * max(1.0, float(Pmax),
                               (float(np.max(max_in)) if T else 0.0))
            _ch0, _dis0 = _x[:T], _x[T:2 * T]
            _gi0, _go0 = _x[gi:go], _x[go:gm]
            _clean = bool(
                np.all(np.minimum(_ch0, _dis0) <= _tol)
                and np.all(np.minimum(_gi0, _go0) <= _tol)
            )
            if _clean:
                res = _lp_res
    if res is None:
        res = _milp(c=c, integrality=integrality,
                    bounds=_bounds, constraints=_constraints,
                    options={'time_limit': 120})   # v2.22fix: 防止大问题挂死GUI

    if res.x is not None and res.status in (0, 1):
        x = res.x
        ch = x[:T]; dis = x[T:2 * T]; soc = x[2 * T:3 * T]
        grid_in = np.maximum(x[gi:go], 0.0)
        grid_out = np.maximum(x[go:gm], 0.0)
        base_in = np.maximum(load_arr, 0.0)
        base_out = np.maximum(-load_arr, 0.0)
        if allow_export is False:
            # 禁止反送：无储能基准也不能计售电抵扣（否则增量收益被高估）。
            base_out = np.zeros_like(base_out)

        baseline_energy_cost = float(np.sum(base_in * buy - base_out * sell) * dt)
        energy_cost = float(np.sum(grid_in * buy - grid_out * sell) * dt)
        buy_cost = float(np.sum(grid_in * buy) * dt)
        sell_revenue = float(np.sum(grid_out * sell) * dt)
        baseline_demand_cost = 0.0
        demand_cost = 0.0

        # allow_export 进结果：trace.dispatch_breakdown 对账时要知道无储能基准
        # 是否允许反送售电（False 时基准不能计售电抵扣，见 CORE-P2-4）。
        extra = {'grid_in': grid_in, 'grid_out': grid_out,
                 'allow_export': allow_export}
        peak = float(grid_in.max())
        if n_peak:
            groups = _midx if _midx is not None else np.zeros(T, dtype=int)
            peaks = np.zeros(n_peak)
            base_peaks = np.zeros(n_peak)
            np.maximum.at(peaks, groups, grid_in)
            np.maximum.at(base_peaks, groups, base_in)
            baseline_demand_cost = float(base_peaks.sum() * demand_rate)
            demand_cost = float(peaks.sum() * demand_rate)
            if months is not None:
                extra['peak_demands'] = {
                    str(months[j]): round(float(peaks[j]), 1)
                    for j in range(n_peak)
                }

        baseline = baseline_energy_cost + baseline_demand_cost
        operating_cost = energy_cost + demand_cost
        revenue = (baseline - operating_cost
                   if revenue_basis == 'incremental' else -operating_cost)
        extra.update({
            'revenue_basis': revenue_basis,
            'demand_enabled': bool(n_peak),
            'baseline_energy_cost': baseline_energy_cost,
            'baseline_demand_cost': baseline_demand_cost,
            'baseline_cost': baseline,
            'energy_cost': energy_cost,
            'buy_cost': buy_cost,
            'sell_revenue': sell_revenue,
            'demand_cost': demand_cost,
            'operating_cost': operating_cost,
        })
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
        from diagnostics import _estimate_degradation  # type: ignore[no-redef]

    if soh_curve is not None:                       # v3.2.12: 外部给 SOH 曲线（如 battery.rainflow）
        soh = [float(x) for x in list(soh_curve)[:years]]
        deg = {"replacement_year": next((i + 1 for i, x in enumerate(soh) if x < 70), None)}
    else:
        cyc = float(cycles_per_year) if cycles_per_year is not None else float(days_per_year)
        deg = _estimate_degradation(cyc, chemistry=chemistry, ambient_temp_c=ambient_temp_c,
                                    project_life_years=years)
        soh = deg.get("yearly_soh_pct") or []  # type: ignore[assignment]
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
