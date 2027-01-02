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
import re
from typing import List, Optional
from dataclasses import dataclass
import pandas as pd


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
    devices: Optional[List[MilpDevice]] = None       # 可选设备列表
    demands_price: Optional[dict] = None             # {月份: 元/kW/月}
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
    demands: Optional[list] = None           # 每月需量
    purchase: Optional[np.ndarray] = None    # 逐时买电
    export: Optional[np.ndarray] = None      # 逐时卖电
    charge: Optional[np.ndarray] = None      # 逐时充电
    discharge: Optional[np.ndarray] = None   # 逐时放电
    soc: Optional[np.ndarray] = None         # 逐时SOC(0~1 比例, 已除以容量)
    status: str = 'unsolved'       # optimal/feasible/infeasible/error
    solve_time_s: float = 0


def _safe_soc_normalize(soc_raw: np.ndarray, capacity_kwh: float) -> np.ndarray:
    """安全归一化SOC: capacity>0时除以容量, 否则返回零数组."""
    if capacity_kwh > 1e-8:
        return soc_raw / capacity_kwh
    return np.zeros_like(soc_raw)


def _replacement_years(replace_months: int, lifecycle: int) -> list[int]:
    """按 1-based 项目年列出更换年份；项目寿命边界当年不换（strict < lifecycle）。"""
    if replace_months is None or replace_months <= 0 or lifecycle <= 1:
        return []
    step = max(1, int(round(replace_months / 12.0)))
    return list(range(step, lifecycle, step))


def _month_number(key):
    """从月份键里取 1..12 的月份数字。

    v0.7 P1-8: 旧桥接用 month_str.split('-')[1]，资产名带连字符
    ('A-1|2025-01') 或斜杠日期 ('2025/01') 都解析失败/落错月。
    这里统一支持：'1' / '1月' / '2025-01' / '2025/01' / '202501' /
    '20250101' / 'A-1|2025-01'。无法识别或越界直接抛 ValueError。
    """
    s = str(key).strip()
    if "|" in s:
        # work_dict 的键是 asset|YYYY-MM；资产名本身可以含 '-'，只取最后一个 '|' 之后。
        s = s.rsplit("|", 1)[-1].strip()
    if not s:
        raise ValueError(f"无法从月份键 {key!r} 解析月份")
    if re.fullmatch(r"\d+", s):
        if len(s) in (6, 8):          # YYYYMM / YYYYMMDD
            month = int(s[4:6])
        elif len(s) <= 2:             # '1' / '01'
            month = int(s)
        else:
            month = None
        if month is not None and 1 <= month <= 12:
            return month
        raise ValueError(f"无法从月份键 {key!r} 解析月份（需为 1..12）")
    m = re.match(r"^(\d{4})\s*[-/.年]\s*(\d{1,2})(?!\d)", s)
    if m:
        month = int(m.group(2))
        if 1 <= month <= 12:
            return month
        raise ValueError(f"无法从月份键 {key!r} 解析月份（需为 1..12）")
    m = re.fullmatch(r"(\d{1,2})\s*月(?:份)?", s)
    if m:
        month = int(m.group(1))
        if 1 <= month <= 12:
            return month
    raise ValueError(
        f"无法从月份键 {key!r} 解析月份（支持 '2025-01'、'2025/01'、"
        f"'202501'、'A-1|2025-01' 等）")


def _pv_month_number(key):
    """从 pv_data 的键里取月份数字；认不出返回 None（PV 键找不到只是不匹配）。"""
    try:
        return _month_number(key)
    except (TypeError, ValueError):
        return None


def _normalize_demands_price(raw) -> dict[int, float]:
    """把 demands_price 的月键统一成 1..12 的 int，值转成有限 float。

    v0.7 P1-11: GUI 传 {'1': 30.0}，而目标函数按 int 月查表，键型不一致时
    需量电费与无储能基准同时落 0。入口统一归一，非法月键/非数值直接报错。
    """
    if not raw:
        return {}
    out: dict[int, float] = {}
    for key, val in raw.items():
        month = None
        if isinstance(key, bool):
            month = None
        elif isinstance(key, (int, np.integer)):
            month = int(key)
        elif isinstance(key, (float, np.floating)):
            if np.isfinite(key) and float(key).is_integer():
                month = int(key)
        else:
            s = str(key).strip()
            if re.fullmatch(r"[+-]?\d+", s):
                month = int(s)
        if month is None or not 1 <= month <= 12:
            raise ValueError(
                f"demands_price 的月键必须是 1..12 的整数或数字字符串，收到 {key!r}")
        try:
            price = float(val)
        except (TypeError, ValueError):
            raise ValueError(
                f"demands_price[{key!r}] 必须为数值，收到 {val!r}") from None
        if not np.isfinite(price):
            raise ValueError(f"demands_price[{key!r}] 必须为有限数值，收到 {val!r}")
        if month in out and out[month] != price:
            raise ValueError(
                f"demands_price 月键归一后冲突：第 {month} 月有多个不同价格")
        out[month] = price
    return out


def _periods_for_month(periods, month: int):
    """按月份取时段配置：兼容 int 键、'1'/'01'、以及 '2025-01' / 'asset|2025-01'。"""
    if not periods:
        return []
    if month in periods:
        return periods[month]
    for key in (str(month), f"{month:02d}"):
        if key in periods:
            return periods[key]
    for key, val in periods.items():
        if _pv_month_number(key) == month:
            return val
    return []


def _demand_price_for(month_prices: dict, month_val) -> float:
    """按 df['month'] 的实际值取归一后的需量电价（缺省 0）。"""
    try:
        if month_val in month_prices:
            return month_prices[month_val]
    except TypeError:
        pass
    try:
        key = _month_number(month_val)
    except (TypeError, ValueError):
        try:
            key = int(month_val)
        except (TypeError, ValueError):
            return 0.0
    return float(month_prices.get(key, 0.0))


def solve_milp_capacity(df: pd.DataFrame, config: MilpConfig, *, dt=None,
                        time_limit_s=None) -> MilpResult:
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

    # P1-11: 月键统一成 1..12 的 int（不再受 int/str 键型影响），非法键报错。
    demands_price = _normalize_demands_price(config.demands_price)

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
    month_price = {m: _demand_price_for(demands_price, m) for m in months}
    n = len(df)
    n_to_M = df["month"].tolist()
    UB = float(df[["consume", "produce"]].max().max())  # 决策变量上界
    Z_UB = 1000  # 最大设备数
    # 购电/充放上界要能容纳「负荷 + 最大装机充电功率」：旧 UB 只取 max(consume,produce)，
    # 把电网购电充电卡死在负荷以下（v0.6.1).
    _max_dev_power = max((float(d.capacity) * float(d.max_c_rate) for d in devices), default=0.0)
    FLOW_UB = max(UB, 1.0) + Z_UB * _max_dev_power

    # 列式提取，避免逐时 df.iloc[i] 构造混合类型 Series。
    produce_values = df["produce"].to_numpy(dtype=float, copy=False)
    consume_values = df["consume"].to_numpy(dtype=float, copy=False)
    fit_values = df["FiT"].to_numpy(dtype=float, copy=False)
    price_values = df["price"].to_numpy(dtype=float, copy=False)
    charge_signs = (
        df["charge_sign"].to_numpy(copy=False)
        if "charge_sign" in df.columns else None
    )

    solver = pywraplp.Solver.CreateSolver('SCIP')
    if not solver:
        solver = pywraplp.Solver.CreateSolver('CBC')
    if not solver:
        return MilpResult(status='error')
    solver.SuppressOutput()
    if time_limit_s:
        # 求解时限：超时后线程能自行结束，不再留下永久后台求解（v0.6.1 修 PM-08）
        try:
            solver.SetTimeLimit(int(float(time_limit_s) * 1000))
        except Exception:
            pass

    # ── 决策变量 ──
    # P1-10: D 是「月最大购电功率」，电网购电可覆盖负荷+充电，上界必须与
    # X_IN 同为 FLOW_UB；旧 UB=max(consume,produce) 把购电充电锁死在负荷以下。
    # demand_limit 约束仍在下方单独保留（真正封顶由配置的 demand_limit 决定）。
    D = {m: solver.NumVar(0, FLOW_UB, f"d_{m}") for m in months}
    X_IN = [solver.NumVar(0, FLOW_UB, f"xi_{i}") for i in range(n)]
    X_OUT = [solver.NumVar(0, FLOW_UB, f"xo_{i}") for i in range(n)]
    Y_CH = [solver.NumVar(0, FLOW_UB, f"yc_{i}") for i in range(n)]
    Y_DIS = [solver.NumVar(0, FLOW_UB, f"yd_{i}") for i in range(n)]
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
        - sum(float(peak) * month_price.get(m, 0.0)
              for m, peak in buy0.groupby(df["month"]).max().items())
    )

    export_income = solver.Sum(
        float(fit_values[i]) * X_OUT[i] * dt for i in range(n)
    )
    purchase_cost = solver.Sum(
        float(price_values[i]) * X_IN[i] * dt for i in range(n)
    )
    demand_cost = solver.Sum(D[m] * month_price[m] for m in months)
    shell_cost = solver.Sum(Z[j] * devices[j].price * 0.4 for j in range(device_n))  # 壳体≈40%总价
    cell_cost = solver.Sum(Z[j] * devices[j].price * 0.6 for j in range(device_n))   # 电芯≈60%总价

    # ── 目标函数 ──
    if config.discount_rate >= 0:
        # 最大化NPV
        npv = -(shell_cost + cell_cost)
        cell_replace_years = set(_replacement_years(config.cell_replace_months, config.lifecycle))
        pack_replace_years = set(_replacement_years(config.pack_replace_months, config.lifecycle))
        for year in range(1, config.lifecycle + 1):
            cf = export_income - purchase_cost - demand_cost
            if year in pack_replace_years:
                cf -= (shell_cost + cell_cost)
            if year in cell_replace_years:
                cf -= cell_cost
            npv += cf / ((1 + config.discount_rate) ** year)
        npv0 = sum(
            benefit0 / ((1 + config.discount_rate) ** year)
            for year in range(1, config.lifecycle + 1)
        )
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
        prod = float(produce_values[i])
        cons = float(consume_values[i])

        # 功率平衡
        solver.Add(prod + X_IN[i] - X_OUT[i] + Y_DIS[i] - Y_CH[i] == cons)
        # 电网约束：统一采用净计量，同一时段不得同时购售电。
        solver.Add(X_IN[i] <= D[n_to_M[i]])
        # 购售电互斥（净计量）：同一时段不得同时买、卖；购电可覆盖「负荷 + 充电」。
        # 旧写法 X_IN<=cons 把电网充电禁掉 → 无 PV 时 TOU 套利失效（v0.6.1 修）。
        grid_buy = solver.BoolVar(f"grid_buy_{i}")
        solver.Add(X_IN[i] <= (cons + FLOW_UB) * grid_buy)
        solver.Add(X_OUT[i] <= prod * (1 - grid_buy))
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
        cs = charge_signs[i] if charge_signs is not None else None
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
        # 允许 0 台：全 0（不装）是合法解，亏损项目不该被迫装 1 台（v0.6.1 修）。
        solver.Add(solver.Sum(B_Z[j] for j in range(device_n)) <= 1)

    # ── 求解 ──
    status = solver.Solve()
    result = MilpResult(solve_time_s=time.time() - t0)

    if status in (pywraplp.Solver.OPTIMAL, pywraplp.Solver.FEASIBLE):
        result.objective = solver.Objective().Value()
        result.capacity_kwh = C_expr.solution_value()
        result.power_kw = P_expr.solution_value()
        result.device_count = int(round(sum(Z[j].solution_value() for j in range(device_n))))
        purchase_values = np.array([x.solution_value() for x in X_IN])
        result.purchase = purchase_values
        # D 是松弛上界：需量价 > 0 时最优解会把 D 压到实际峰值；= 0 时 D 可以
        # 停在 FLOW_UB 任意值。对外回报的月需量按解出的逐时购电复算（= 月最大购电）。
        result.demands = [
            float(purchase_values[df["month"].to_numpy() == m].max())
            if bool((df["month"].to_numpy() == m).any()) else 0.0
            for m in months
        ]
        result.export = np.array([x.solution_value() for x in X_OUT])
        result.charge = np.array([y.solution_value() for y in Y_CH])
        result.discharge = np.array([y.solution_value() for y in Y_DIS])
        soc_raw = np.array([s.solution_value() for s in SOC])
        result.soc = _safe_soc_normalize(soc_raw, result.capacity_kwh)
        result.status = 'optimal' if status == pywraplp.Solver.OPTIMAL else 'feasible'
    elif status == pywraplp.Solver.INFEASIBLE:
        result.status = 'infeasible'
    else:
        # 无界、求解异常、未求解等均不等于已证明不可行。
        result.status = 'error'

    return result


def bridge_ultra_to_milp(monthly_data: dict, province: Optional[str] = None,
                          strategy_periods: Optional[dict] = None,
                          peak_price: float = 1.1, valley_price: float = 0.27,
                          flat_price: float = 0.7, fit_price: float = 0.41,
                          pv_data: Optional[dict] = None,
                          tariff_periods: Optional[dict] = None) -> pd.DataFrame:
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
        m = _month_number(month_str)
        n_pts = arr.shape[1]
        n_days = arr.shape[0]

        # 获取当月光伏数据
        pv_arr = None
        if pv_data:
            pv_key = month_str
            if pv_key not in pv_data:
                # 尝试匹配月份数字：必须等于 m。旧写法 str(m) in str(k) 会让 1 月
                # 命中 '10'/'11'/'12' 这类键（v0.6.1 P-opt 修）。
                for k in pv_data:
                    if _pv_month_number(k) == m:
                        pv_key = k
                        break
            if pv_key in pv_data:
                pv_arr = np.asarray(pv_data[pv_key])

        # 获取当月时段: tariff_periods(尖峰平谷,优先) / strategy_periods(充放电,兼容)
        month_periods = _periods_for_month(strategy_periods, m)
        month_tariff = _periods_for_month(tariff_periods, m)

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
            ts = str(getattr(p_type, 'value', p_type)).strip().lower()
            # v3.2.31fix: 标准词 charge/discharge（services.tou.derive_periods 的输出）
            # 先精确判定；不能直接子串匹配（'charge' 是 'discharge' 的子串）。
            if ts in ('charge', '充电', '充电(低谷)', 'valley', '谷'):
                return valley_price
            if ts in ('discharge', '放电', '放电(高峰)', 'peak', '尖', '峰'):
                return peak_price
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

            day_start = pd.Timestamp(dt_str)
            day_ns = 86_400_000_000_000

            for t_idx in range(n_pts):
                h = t_idx * (24.0 / n_pts)
                offset_ns = (t_idx * day_ns + n_pts // 2) // n_pts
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
                    'datetime': day_start + pd.Timedelta(offset_ns, unit="ns"),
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
