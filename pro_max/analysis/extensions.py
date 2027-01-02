"""高级分析：Rainflow、SARIMA、联合 LP、退化及序贯调度。"""

from __future__ import annotations

import logging
import math
import warnings

import numpy as np

from ._shared import (
    expand_periods,
    normalize_extension_periods,
    parse_min,
    period_kind,
    raw_hours,
    segment_codes,
    soc_limits,
    source,
)
from .extension_html import _ext_html_section


log = logging.getLogger(__name__)

# Ultra 原程序里的 EXT_CONFIG（35668-35674）没迁进 pro_max；_run_extensions(config=None)
# 以前 source("EXT_CONFIG") 直接 RuntimeError、被 engineer 吞掉 → 主链 report 无 extensions。
# 这里补一份常量供显式 bind_source(EXT_CONFIG=DEFAULT_EXT_CONFIG) 启用（默认不绑，对拍不变）。
# rainflow 子字典新增 K6 两个口径键：cycle_metric（efc|cycles）、efc_capacity_basis（rated|usable）。
DEFAULT_EXT_CONFIG = {
    "rainflow": {
        "enabled": True,
        "cycle_metric": "efc",
        "efc_capacity_basis": "rated",
    },
    "peak_predict": {"enabled": True, "method": "sarima", "history_min_months": 3},
    "joint_optimize": {
        "enabled": True,
        "solver": "scipy",
        "weight_energy": 1.0,
        "weight_demand": 1.0,
    },
    "degradation": {"enabled": True, "chemistry": "LFP", "ambient_temp_c": 25},
}


def enable_default_extensions():
    """K6 显式启用入口：绑 EXT_CONFIG=DEFAULT_EXT_CONFIG（默认不绑，对拍不变）。"""
    from ._shared import bind_source

    bind_source(EXT_CONFIG=DEFAULT_EXT_CONFIG)
    return DEFAULT_EXT_CONFIG


def _rainflow_cycle_count(soc_sequence, capacity_kwh=1000):
    """SOC 轨迹 → 等效满循环 / 半循环直方图（委托 algorithms.battery.rainflow_count）。

    v3.2.31fix: 旧实现自带另一套 4 点式，只在严格符号翻转处取转折点——SOC 平台
    （充满/放空后 delta=0）会把转折点全部吞掉，闭合循环只记 1 个半循环；与
    algorithms.battery 的口径（去重转折点 + 吞吐 EFC）不一致（平台 SOC 下 EFC 0.13 vs 9.0）。
    现只保留 battery 一套实现：全循环振幅记两个半循环、残余半循环照算，
    EFC = Σ半振幅/2 = 吞吐量/(2·容量)。
    """
    from algorithms.battery import rainflow_count

    empty = {
        "equivalent_full_cycles": 0,
        "half_cycles": [],
        "dod_bins": {},
        "total_throughput_kwh": 0.0,
    }

    seq = np.asarray(soc_sequence, dtype=np.float64)
    if seq.size < 3:
        return dict(empty, note="序列太短,跳过Rainflow")

    if seq.max() > 1.5:
        seq = seq / 100.0
    seq = np.clip(seq, 0.0, 1.0)

    try:
        rc = rainflow_count(seq.tolist(), capacity_ref=1.0)
    except Exception:
        return dict(empty, note="无有效循环")

    cycles = [float(v) for v in (rc.get("cycles") or [])]
    halves = [float(v) for v in (rc.get("half_cycles") or [])]
    half_amps = []
    for r in cycles:
        half_amps.append(r)
        half_amps.append(r)
    half_amps.extend(halves)
    half_amps = [a for a in half_amps if a > 0.005]

    if not half_amps:
        return dict(empty, note="无有效循环")

    bins = {
        "0-20%": 0,
        "20-40%": 0,
        "40-60%": 0,
        "60-80%": 0,
        "80-100%": 0,
    }

    for dod in half_amps:
        if dod <= 0.20:
            bins["0-20%"] += 1
        elif dod <= 0.40:
            bins["20-40%"] += 1
        elif dod <= 0.60:
            bins["40-60%"] += 1
        elif dod <= 0.80:
            bins["60-80%"] += 1
        else:
            bins["80-100%"] += 1

    equivalent_full = sum(half_amps) / 2.0
    throughput = sum(half_amps) * capacity_kwh

    return {
        "equivalent_full_cycles": round(equivalent_full, 2),
        "half_cycles": len(half_amps),
        "dod_bins": bins,
        "total_throughput_kwh": round(throughput, 1),
        "note": (
            f"共计{len(half_amps)}个半循环,"
            f"等效{equivalent_full:.1f}个全循环"
        ),
    }


def _peak_predict_sarima(
    daily_peaks,
    forecast_days=30,
    history_min=14,
):
    result = {
        "method": "sarima",
        "status": "skipped",
        "forecast": [],
        "conf_lower": [],
        "conf_upper": [],
        "peak_day_indices": [],
    }

    peaks = np.asarray(daily_peaks, dtype=np.float64)
    peaks = peaks[~np.isnan(peaks)]

    if len(peaks) < history_min:
        result["note"] = (
            f"历史数据不足({len(peaks)}天 < {history_min}天),"
            "跳过SARIMA预测"
        )
        return result

    try:
        from statsmodels.tsa.statespace.sarimax import SARIMAX

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")

            model = SARIMAX(
                peaks,
                order=(1, 0, 1),
                seasonal_order=(
                    1, 0, 1, min(7, len(peaks) // 2)
                ),
                enforce_stationarity=False,
                enforce_invertibility=False,
            )

            fitted = model.fit(disp=False, maxiter=50)
            forecast_result = fitted.get_forecast(
                steps=forecast_days
            )

            fc = np.asarray(forecast_result.predicted_mean)
            ci = np.asarray(
                forecast_result.conf_int(alpha=0.20)
            )

        hist_max = float(np.max(peaks))
        fc_max = float(np.max(fc))

        delta = (
            round((fc_max - hist_max) / hist_max * 100, 1)
            if hist_max > 0 else 0
        )

        result.update({
            "status": "ok",
            "forecast": [round(float(v), 1) for v in fc],
            "conf_lower": [
                round(float(v), 1) for v in ci[:, 0]
            ],
            "conf_upper": [
                round(float(v), 1) for v in ci[:, 1]
            ],
            "peak_day_indices": [
                int(i) for i in np.argsort(fc)[-3:][::-1]
            ],
            "predicted_max_kw": round(fc_max, 1),
            "historical_max_kw": round(hist_max, 1),
            "delta_pct": delta,
            "note": (
                f"SARIMA预测未来{forecast_days}天峰值"
                f"{fc_max:.0f}kW(历史峰值{hist_max:.0f}kW, "
                f"变化{delta:+.1f}%)"
            ),
        })

    except Exception as exc:
        result["status"] = "error"
        result["note"] = f"SARIMA拟合失败: {exc}"

    return result


def _lp_price_vector(
    n_days,
    n_points,
    time_labels,
    periods,
    tariff_info,
):
    peak = tariff_info.get("peak", 1.0)
    valley = tariff_info.get("valley", 0.3)
    flat = tariff_info.get("flat", 0.6)

    daily = np.full(n_points, flat)
    expanded = expand_periods(periods)

    for index in range(n_points):
        hour = (
            parse_min(time_labels[index]) / 60.0
            if index < len(time_labels)
            and isinstance(time_labels[index], str)
            else index / n_points * 24
        )

        for period in expanded:
            start, end = period["start"], period["end"]

            hit = (
                start <= hour < end
                if start <= end
                else hour >= start or hour < end
            )

            if hit:
                kind = period_kind(
                    period["type"],
                    extended=True,
                )

                if kind == 2:
                    daily[index] = peak
                elif kind == 1:
                    daily[index] = valley

                break

    return np.tile(daily, n_days)


def _joint_optimize_lp(
    load_array,
    time_labels,
    periods,
    tariff_info,
    capacity_kwh,
    power_kw,
    config=None,
):
    config = config or {}

    weight_energy = config.get("weight_energy", 1.0)
    weight_demand = config.get("weight_demand", 1.0)

    result = {"status": "skipped", "note": ""}

    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2 or arr.shape[0] < 1 or arr.shape[1] < 2:
        result["note"] = "数据维度不满足联合优化要求"
        return result

    n_days, n_points = arr.shape
    n = n_days * n_points

    prices = _lp_price_vector(
        n_days,
        n_points,
        time_labels,
        periods,
        tariff_info,
    )

    load_flat = arr.flatten()
    dt_h = 24.0 / max(n_points, 1)

    try:
        from scipy.optimize import linprog
        from scipy.sparse import coo_matrix
    except ImportError:
        result["note"] = "scipy 未安装,无法运行联合优化"
        return result

    # v3.2.31fix（F-EXT-02）：与其它模块同源（EXT_CONFIG 顶层 efficiency，系统往返 RTE 口径）；
    # 单边 = sqrt(RTE)。原写死 0.95/0.95（往返 0.9025），与 rainflow 模拟的 0.90 不一致。
    eff_rt = float(config.get("efficiency", 0.90) or 0.90)
    eff_one_way = math.sqrt(max(eff_rt, 0.01))
    eff_c = eff_one_way
    eff_d = eff_one_way

    low, high = soc_limits()

    soc_min = low * capacity_kwh
    soc_max = high * capacity_kwh
    init_soc = 0.20 * capacity_kwh

    i_ch = 0
    i_dis = n
    i_soc = 2 * n
    i_grid = 3 * n
    n_vars = 3 * n + 1

    objective = np.zeros(n_vars)
    objective[i_ch:i_ch + n] = weight_energy * prices * dt_h
    objective[i_dis:i_dis + n] = -weight_energy * prices * dt_h
    demand_price = 0.0
    try:
        demand_price = float(tariff_info.get("demand", 0.0) or 0.0)
    except (TypeError, ValueError, AttributeError):
        demand_price = 0.0
    # v3.2.31fix: 需量目标要乘需量电价（元/kW），原先是裸权重 1.0 与元量纲混加。
    objective[i_grid] = weight_demand * demand_price

    bounds = (
        [(0, power_kw)] * n
        + [(0, power_kw)] * n
        + [(soc_min, soc_max)] * n
        + [(0, max(np.nanmax(arr) * 1.5, power_kw * 2))]
    )

    # COO 三元组，严格保留旧约束的顺序和系数。
    eq_row, eq_col, eq_val = [], [], []
    ub_row, ub_col, ub_val = [], [], []

    b_eq = []
    b_ub = []

    def add_eq(items, rhs):
        row = len(b_eq)
        for column, value in items:
            eq_row.append(row)
            eq_col.append(column)
            eq_val.append(value)
        b_eq.append(rhs)

    def add_ub(items, rhs):
        row = len(b_ub)
        for column, value in items:
            ub_row.append(row)
            ub_col.append(column)
            ub_val.append(value)
        b_ub.append(rhs)

    # v3.2.31fix: soc[t] 定义为「时段 t 末」电量；t=0 的充放电同样要进守恒
    # （原递推从 t=1 开始，第 0 步放电不扣 SOC，每天白送一格套利电量）。
    add_eq((
        (i_soc, 1.0),
        (i_ch, -eff_c * dt_h),
        (i_dis, dt_h / eff_d),
    ), init_soc)

    for t in range(1, n):
        add_eq((
            (i_soc + t, 1.0),
            (i_soc + t - 1, -1.0),
            (i_ch + t, -eff_c * dt_h),
            (i_dis + t, dt_h / eff_d),
        ), 0.0)

    for i in range(n):
        # v3.2.31fix: 约束应为 grid ≥ load + ch − dis（原符号写反成 load − ch + dis）。
        add_ub((
            (i_ch + i, 1.0),
            (i_dis + i, -1.0),
            (i_grid, -1.0),
        ), -load_flat[i])
        # v3.2.31fix: 放电不得超过当时负荷（原模型可按零售峰价凭空卖电）
        add_ub(((i_dis + i, 1.0),), max(0.0, float(load_flat[i])))

    delta_tol = 0.20 * capacity_kwh

    for day in range(n_days):
        day_end = (day + 1) * n_points - 1

        add_ub(
            ((i_soc + day_end, 1.0),),
            init_soc + delta_tol,
        )
        add_ub(
            ((i_soc + day_end, -1.0),),
            -init_soc + delta_tol,
        )

    for i in range(n):
        add_ub((
            (i_ch + i, 1.0),
            (i_dis + i, 1.0),
        ), power_kw)

    try:
        a_eq = coo_matrix(
            (eq_val, (eq_row, eq_col)),
            shape=(len(b_eq), n_vars),
            dtype=np.float64,
        ).tocsr()

        a_ub = coo_matrix(
            (ub_val, (ub_row, ub_col)),
            shape=(len(b_ub), n_vars),
            dtype=np.float64,
        ).tocsr()

        solved = linprog(
            objective,
            A_ub=a_ub,
            b_ub=np.asarray(b_ub, dtype=np.float64),
            A_eq=a_eq,
            b_eq=np.asarray(b_eq, dtype=np.float64),
            bounds=bounds,
            method="highs",
            options={"time_limit": 120},
        )

        if not solved.success:
            return {
                "status": "infeasible",
                "note": f"联合优化无可行解: {solved.message}",
            }

        charge = solved.x[i_ch:i_ch + n]
        discharge = solved.x[i_dis:i_dis + n]
        soc = solved.x[i_soc:i_soc + n]

        grid_import = load_flat + charge - discharge

        cost_storage = np.sum(grid_import * prices * dt_h)
        cost_bare = np.sum(load_flat * prices * dt_h)

        daily_save = float(cost_bare - cost_storage) / max(n_days, 1)

        soc_pred = np.zeros(n)

        for t in range(n):
            prev = init_soc if t == 0 else soc_pred[t - 1]
            soc_pred[t] = (
                prev
                + eff_c * charge[t] * dt_h
                - discharge[t] * dt_h / eff_d
            )

        soc_error = float(np.max(np.abs(soc - soc_pred)))

        result.update({
            "status": "ok",
            "optimal_charge_kw": [
                round(float(v), 1) for v in charge[:96]
            ],
            "optimal_discharge_kw": [
                round(float(v), 1) for v in discharge[:96]
            ],
            "optimal_soc_kwh": [
                round(float(v), 1) for v in soc[:96]
            ],
            "max_grid_import_kw": round(float(np.max(load_flat + charge - discharge)), 1),
            "energy_cost_with_storage": round(
                float(cost_storage), 2
            ),
            "energy_cost_without_storage": round(
                float(cost_bare), 2
            ),
            "daily_savings": round(daily_save, 2),
            "objective_value": round(float(solved.fun), 2),
            "soc_consistency_error_kwh": round(soc_error, 4),
            "efficiency_roundtrip": round(eff_rt, 4),
            "efficiency_one_way": round(eff_one_way, 6),
            "note": (
                f"联合优化收敛,日节省{daily_save:.0f}元"
                f"(SOC递推误差{soc_error:.3f}kWh)"
                "(独立计算作为对比基准已包含在原报告中)"
            ),
        })

    except ImportError:
        result["status"] = "error"
        result["note"] = "联合优化不可用: scipy未安装"

    except Exception as exc:
        result["status"] = "error"
        result["note"] = f"联合优化求解异常: {exc}"

    return result


def _estimate_degradation(
    equiv_full_cycles_per_year: float,
    chemistry: str = "LFP",
    ambient_temp_c: float = 25,
    project_life_years: int = 15,
) -> dict:
    if (
        equiv_full_cycles_per_year is None
        or equiv_full_cycles_per_year < 0
    ):
        equiv_full_cycles_per_year = 0

    if chemistry not in ("LFP", "NMC"):
        chemistry = "LFP"
        log.warning("未知电池化学类型,回退为LFP")

    if ambient_temp_c < -50 or ambient_temp_c > 80:
        log.warning("环境温度%sdegC超出合理范围,已钳位", ambient_temp_c)
        ambient_temp_c = max(-50, min(80, ambient_temp_c))

    if project_life_years < 1 or project_life_years > 50:
        log.warning("项目寿命%s年超出合理范围", project_life_years)
        project_life_years = max(1, min(50, project_life_years))

    if chemistry == "LFP":
        k_cal_25 = 0.012
        k_cyc_25 = 0.000025
        label = "LFP (磷酸铁锂)"
    else:
        k_cal_25 = 0.018
        k_cyc_25 = 0.000040
        label = "NMC (三元锂)"

    ea_cal = 24000
    ea_cyc = 15000

    gas_constant = 8.314
    reference_temp = 298.15
    actual_temp = ambient_temp_c + 273.15

    accel_cal = math.exp(
        (ea_cal / gas_constant)
        * (1.0 / reference_temp - 1.0 / actual_temp)
    )
    accel_cyc = math.exp(
        (ea_cyc / gas_constant)
        * (1.0 / reference_temp - 1.0 / actual_temp)
    )

    k_cal = k_cal_25 * accel_cal
    k_cyc = k_cyc_25 * accel_cyc

    yearly_soh = []
    cumulative_cycles = 0.0
    replacement_year = None

    for year in range(1, project_life_years + 1):
        cumulative_cycles += equiv_full_cycles_per_year

        loss = k_cal * year + k_cyc * cumulative_cycles
        soh = max(0.0, 1.0 - loss)

        yearly_soh.append(round(soh * 100, 1))

        if replacement_year is None and soh < 0.70:
            replacement_year = year

    year5 = yearly_soh[4] if len(yearly_soh) >= 5 else yearly_soh[-1]
    year10 = (
        yearly_soh[9] if len(yearly_soh) >= 10 else yearly_soh[-1]
    )

    replacement_text = (
        f"预计第{replacement_year}年需更换"
        if replacement_year
        else f"{project_life_years}年内未触发更换阈值(SOH>70%)"
    )

    return {
        "chemistry": chemistry,
        "chemistry_label": label,
        "ambient_temp_c": ambient_temp_c,
        "cycles_per_year": equiv_full_cycles_per_year,
        "yearly_soh_pct": yearly_soh,
        "year5_soh_pct": year5,
        "year10_soh_pct": year10,
        "replacement_year": replacement_year,
        "cal_loss_rate": round(k_cal * 100, 2),
        "cyc_loss_rate": round(k_cyc * 100, 5),
        "note": (
            f"{label},{ambient_temp_c}degC环境下"
            f"(日历衰减{k_cal * 100:.1f}%/年 + "
            f"循环衰减{k_cyc * 100:.4f}%/次),"
            f"第5年SOH~={year5}%,"
            f"{replacement_text}"
        ),
    }


def _sequential_plan(
    load_array,
    time_labels,
    periods,
    capacity_kwh,
    power_kw,
):
    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2:
        return {
            "status": "skipped",
            "note": "数据维度不满足序贯规划要求",
        }

    n_days, n_points = arr.shape

    charge_windows = []
    discharge_windows = []

    for period in expand_periods(periods):
        kind = period_kind(period["type"], extended=True)
        window = {
            "start": period["start"],
            "end": period["end"],
        }

        if kind == 1:
            charge_windows.append(window)
        elif kind == 2:
            discharge_windows.append(window)

    hours = raw_hours(time_labels, n_points)
    peak_targets = []

    for window in discharge_windows:
        mask = (
            (hours >= window["start"])
            & (hours < window["end"])
        )

        if not np.any(mask):
            continue

        indices = np.where(mask)[0]

        for day in range(n_days):
            window_loads = arr[day, mask]
            local_idx = int(np.argmax(window_loads))
            global_idx = int(indices[local_idx])

            peak_targets.append({
                "day": day,
                "t_idx": global_idx,
                "load_kw": float(arr[day, global_idx]),
            })

    daily_charge = capacity_kwh * 0.80
    daily_discharge = capacity_kwh * 0.80

    return {
        "status": "ok",
        "phase1_charge_windows": len(charge_windows),
        "phase1_discharge_windows": len(discharge_windows),
        "phase2_peak_targets": len(peak_targets),
        "phase2_top3_peaks": sorted(
            peak_targets,
            key=lambda item: item["load_kw"],
            reverse=True,
        )[:3],
        "phase3_daily_charge_headroom_kwh": round(
            daily_charge, 1
        ),
        "phase3_daily_discharge_headroom_kwh": round(
            daily_discharge, 1
        ),
        "note": (
            f"序贯规划: {len(charge_windows)}个充电窗口, "
            f"{len(discharge_windows)}个放电窗口, "
            f"{len(peak_targets)}个需量峰值目标"
        ),
    }


def _simulate_soc_for_rainflow(
    load_array,
    time_labels,
    periods,
    capacity_kwh,
    power_kw,
    efficiency=0.90,
):
    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2:
        return np.asarray([0.5])

    n_days, n_points = arr.shape

    supplied = raw_hours(time_labels, n_points)
    hours = np.zeros(n_points)

    count = min(n_points, len(supplied))
    hours[:count] = supplied[:count]

    codes = segment_codes(
        hours,
        periods,
        extended=True,
    )

    eff_one_way = math.sqrt(max(efficiency, 0.01))
    low, high = soc_limits()

    soc = 0.2 * capacity_kwh
    soc_min = low * capacity_kwh
    soc_max = high * capacity_kwh

    sequence = []

    for _ in range(min(n_days, 30)):
        for t in range(n_points):
            dt = 1.0 / n_points * 24

            if codes[t] == 1:
                # v3.2.31fix: 充电上限除 η（soc 增量 = charge*dt*η）——原缺 /η，
                # 到顶后 soc 越过 soc_max 再由 clamp 扣回（凭空少电）。
                charge = (
                    min(power_kw, (soc_max - soc) / (dt * eff_one_way))
                    if dt > 0 else 0
                )
                soc += charge * dt * eff_one_way

            elif codes[t] == 2:
                # v3.2.31fix: 放电上限乘 η（soc 减量 = discharge*dt/η）——原缺 *η，
                # 见底后 soc 越过 soc_min 再由 clamp 补回（凭空造电）。与 dispatch 已修公式一致。
                discharge = (
                    min(power_kw, (soc - soc_min) * eff_one_way / dt)
                    if dt > 0 else 0
                )
                soc -= discharge * dt / eff_one_way

            soc = max(soc_min, min(soc_max, soc))
            sequence.append(float(soc / capacity_kwh))

    return np.asarray(sequence)


def _attach_k6_cycle_metric(rainflow, soc_seq, capacity_kwh, cfg, soc_valid):
    """K6 循环口径：用 SOC 轨迹相邻增量估电池侧充/放电量，交给 compute_cycles。

    与雨流的 equivalent_full_cycles 并列（新字段 rainflow["k6"]），不改旧字段语义。
    soc_valid=False（模拟异常回退的直线）时不计算，免得拿兜底序列造指标。
    """
    if not soc_valid or not isinstance(rainflow, dict):
        return
    try:
        seq = np.asarray(soc_seq, dtype=np.float64)
    except (TypeError, ValueError):
        return
    if seq.ndim != 1 or seq.size < 2 or not np.all(np.isfinite(seq)):
        return
    try:
        cap = float(capacity_kwh)
    except (TypeError, ValueError):
        return
    if not (cap > 0):
        return

    rc = cfg.get("rainflow", {}) or {}
    metric = rc.get("cycle_metric", "efc")
    basis = rc.get("efc_capacity_basis", "rated")
    try:
        low, high = soc_limits()
    except Exception:
        low, high = 0.0, 1.0

    delta = np.diff(seq)
    charge_kwh = float(delta.clip(min=0).sum() * cap)
    discharge_kwh = float((-delta).clip(min=0).sum() * cap)

    from algorithms.battery import compute_cycles

    try:
        value = compute_cycles(
            charge_kwh, discharge_kwh, cap,
            cycle_metric=metric, efc_capacity_basis=basis,
            usable_kwh=cap * (high - low),
        )
    except ValueError as exc:
        log.warning("K6 循环口径跳过: %s", exc)
        return

    rainflow["k6"] = {
        "value": float(value),
        "cycle_metric": metric,
        "efc_capacity_basis": basis,
        "charge_kwh": charge_kwh,
        "discharge_kwh": discharge_kwh,
        "source": "simulated_soc_delta",
    }


def _run_extensions(raw_data, report, config=None):
    cfg = source("EXT_CONFIG", default=None) if config is None else config
    if cfg is None:
        return {}
    results = {}

    arr = raw_data.get("load_array")

    if arr is None or arr.size == 0:
        return results

    time_labels = raw_data.get("time_labels", [])
    periods = normalize_extension_periods(
        raw_data.get("periods")
    )

    # 旧入口从 raw_data 取 recommendation，并非 report。
    recommendation = raw_data.get("recommendation", {})
    capacity_kwh = recommendation.get("capacity_kwh", 1000)
    power_kw = recommendation.get("power_kw", 500)
    tariff_info = raw_data.get("tariff_info", {})

    soc_valid = True
    try:
        soc_seq = _simulate_soc_for_rainflow(
            arr,
            time_labels,
            periods,
            capacity_kwh,
            power_kw,
            efficiency=cfg.get("efficiency", 0.90),
        )
    except Exception as exc:
        log.debug("Rainflow SOC 模拟失败: %s", exc)
        soc_seq = np.linspace(0.2, 0.9, 96)
        soc_valid = False

    if cfg.get("rainflow", {}).get("enabled"):
        if soc_valid:
            results["rainflow"] = _rainflow_cycle_count(
                soc_seq,
                capacity_kwh,
            )
            _attach_k6_cycle_metric(
                results["rainflow"], soc_seq, capacity_kwh, cfg, soc_valid,
            )
        else:
            # v3.2.31fix（F-EXT-04）：SOC 模拟失败时不再拿 linspace(0.2,0.9) 假曲线
            # 算循环/吞吐（看起来合理但全假），显式标 error，退化走 365 次/年默认。
            results["rainflow"] = {
                "status": "error",
                "note": "SOC 模拟失败，跳过 Rainflow 与 k6（不用兜底直线造数）",
                "equivalent_full_cycles": 0,
                "half_cycles": [],
                "dod_bins": {},
                "total_throughput_kwh": 0.0,
            }

    if (
        cfg.get("peak_predict", {}).get("enabled")
        and arr.ndim == 2
    ):
        daily_peaks = np.nanmax(arr, axis=1)
        history_min = (
            cfg["peak_predict"].get("history_min_months", 3)
            * 30
        )

        if arr.shape[0] < history_min:
            results["peak_predict"] = {
                "note": (
                    f"历史数据不足({arr.shape[0]}天 < "
                    f"{history_min}天),跳过SARIMA预测"
                ),
                "status": "skipped",
            }
        else:
            results["peak_predict"] = _peak_predict_sarima(
                daily_peaks,
                forecast_days=min(30, arr.shape[0]),
                history_min=history_min,
            )

    if cfg.get("joint_optimize", {}).get("enabled") and periods:
        _joint_cfg = dict(cfg["joint_optimize"])
        _joint_cfg.setdefault("efficiency", cfg.get("efficiency", 0.90))
        results["joint_optimize"] = _joint_optimize_lp(
            arr,
            time_labels,
            periods,
            tariff_info,
            capacity_kwh,
            power_kw,
            _joint_cfg,
        )

    if cfg.get("degradation", {}).get("enabled"):
        rainflow = results.get("rainflow", {})

        observed_days = max(1, min(int(arr.shape[0]), 30))
        observed_cycles = float(
            rainflow.get("equivalent_full_cycles", 0) or 0
        )

        cycles_per_year = (
            observed_cycles * (365.0 / observed_days)
            if observed_cycles > 0
            else 365.0
        )

        results["degradation"] = _estimate_degradation(
            cycles_per_year,
            cfg["degradation"].get("chemistry", "LFP"),
            cfg["degradation"].get("ambient_temp_c", 25),
        )

    if periods:
        results["sequential_plan"] = _sequential_plan(
            arr,
            time_labels,
            periods,
            capacity_kwh,
            power_kw,
        )

    return results


rainflow_cycle_count = _rainflow_cycle_count
peak_predict_sarima = _peak_predict_sarima
joint_optimize_lp = _joint_optimize_lp
estimate_degradation = _estimate_degradation
sequential_plan = _sequential_plan
run_extensions = _run_extensions
ext_html_section = _ext_html_section
