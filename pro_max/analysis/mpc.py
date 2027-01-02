"""MPC：预测、可选 SCIP 计划、贪心微调、执行反馈。"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np

from .forecast import ForecastConfig, ForecastEngine


log = logging.getLogger(__name__)


@dataclass
class MPCConfig:
    horizon_steps: int = 96
    control_interval_min: int = 15
    battery_capacity_kwh: float = 500
    battery_power_kw: float = 250
    soc_min: float = 0.05
    soc_max: float = 0.95
    eta_ch: float = 0.95
    eta_dis: float = 0.95
    peak_price: float = 1.1
    valley_price: float = 0.3
    flat_price: float = 0.7
    # 预留字段：当前 MILP/贪心目标未接入需量项（v3.2.31fix 注释，见审查 F-MPC-01）；
    # 保留字段名以兼容既有配置，不参与 optimize() 的求解。
    demand_charge: float = 40
    capacity_line: float = 0
    # Optional user time-of-use periods [{'start','end','type'}...] or
    # [(start, end, type)...].  None keeps the legacy fixed window.
    tariff_periods: list | None = None


@dataclass
class MPCStep:
    action: str = "idle"
    power_kw: float = 0.0
    energy_kwh: float = 0.0
    soc_before: float = 0.0
    soc_after: float = 0.0
    cost_saving: float = 0.0
    predicted_load: float = 0.0
    actual_load: float = 0.0


@dataclass
class MPCResult:
    steps: list[MPCStep] | None = None
    total_saving: float = 0.0
    total_charge_kwh: float = 0.0
    total_discharge_kwh: float = 0.0
    peak_reduction_kw: float = 0.0
    soc_trajectory: np.ndarray | None = None
    recommendations: list | None = None


class MPCController:
    def __init__(self, config: MPCConfig | None = None):
        self.config = config or MPCConfig()
        self._engine = ForecastEngine(
            ForecastConfig(horizon_hours=24)
        )
        self._soc = 0.1
        self._history: list[MPCStep] = []

    def _tariff(self, hour):
        cfg = self.config
        periods = getattr(cfg, 'tariff_periods', None)
        if periods:
            for item in periods:
                try:
                    if isinstance(item, dict):
                        s, e, t = item.get('start'), item.get('end'), item.get('type')
                    else:
                        s, e, t = item[0], item[1], item[2]
                    s = float(s)
                    e = float(e)
                except (TypeError, ValueError, IndexError):
                    continue
                hit = (s <= hour < e) if s <= e else (hour >= s or hour < e)
                if not hit:
                    continue
                kind = str(getattr(t, 'value', t)).lower()
                if ('discharge' in kind or 'peak' in kind
                        or '尖' in kind or '峰' in kind):
                    return True, False, cfg.peak_price
                if ('charge' in kind or 'valley' in kind
                        or '谷' in kind):
                    return False, True, cfg.valley_price
                return False, False, cfg.flat_price
            # 给了用户时段表后，未被任何时段覆盖的时刻是平段（不再回落到旧硬编码窗口）
            return False, False, cfg.flat_price
        is_peak = (
            9 <= hour < 12
            or 14 <= hour < 17
            or 18 <= hour < 21
        )
        is_valley = 0 <= hour < 8
        price = (
            cfg.peak_price if is_peak
            else cfg.valley_price if is_valley
            else cfg.flat_price
        )
        return is_peak, is_valley, price

    def _milp_plan(self, net_load, freq):
        cfg = self.config

        try:
            from ortools.linear_solver import pywraplp

            solver = pywraplp.Solver.CreateSolver("SCIP")
            if not solver:
                return None

            solver.SuppressOutput()
            n = min(cfg.horizon_steps, len(net_load))
            if n <= 0:
                return None

            dt = freq / 60.0
            capacity = cfg.battery_capacity_kwh
            power = cfg.battery_power_kw

            charge = [
                solver.NumVar(0, power, f"ch_{i}")
                for i in range(n)
            ]
            discharge = [
                solver.NumVar(0, power, f"dis_{i}")
                for i in range(n)
            ]
            mode = [
                solver.BoolVar(f"mode_{i}")
                for i in range(n)
            ]
            states = [
                solver.NumVar(
                    cfg.soc_min * capacity,
                    cfg.soc_max * capacity,
                    f"s_{i}",
                )
                for i in range(n + 1)
            ]

            # current_soc 低于 soc_min 时与 NumVar 下界冲突 → infeasible 静默降级贪心（v0.6.1）
            _soc0 = max(cfg.soc_min, min(cfg.soc_max, float(self._soc)))
            solver.Add(states[0] == capacity * _soc0)

            prices = [
                self._tariff((i * freq / 60) % 24)[2]
                for i in range(n)
            ]

            for i in range(n):
                solver.Add(charge[i] <= power * mode[i])
                solver.Add(discharge[i] <= power * (1 - mode[i]))
                solver.Add(
                    discharge[i] <= max(0.0, float(net_load[i]))
                )

                solver.Add(
                    states[i + 1] == states[i]
                    + charge[i] * cfg.eta_ch * dt
                    - discharge[i] * dt / cfg.eta_dis
                )

            # v3.2.31fix（F-MPC-01）：期末电量不得低于期初（原 * 0.8 允许每天清 20% 库存套现）。
            solver.Add(states[n] >= states[0])

            revenue = solver.Sum(
                (discharge[i] - charge[i]) * prices[i] * dt
                for i in range(n)
            )
            solver.Maximize(revenue)

            status = solver.Solve()

            if status in (
                pywraplp.Solver.OPTIMAL,
                pywraplp.Solver.FEASIBLE,
            ):
                return [
                    (
                        charge[i].solution_value(),
                        discharge[i].solution_value(),
                    )
                    for i in range(n)
                ]

        except Exception as exc:
            log.debug("MPC MILP 不可用，降级为贪心: %s", exc)

        return None

    def optimize(
        self,
        load_array: np.ndarray,
        current_soc: float | None = None,
        date_labels: list | None = None,
        time_labels: list | None = None,
        pv_array: np.ndarray | None = None,
    ) -> MPCResult:
        cfg = self.config

        if current_soc is not None:
            self._soc = current_soc

        n_pts = load_array.shape[1]
        freq = int(24 * 60 / n_pts)

        # v3.2.31fix（F-MPC-01）：不再无条件覆盖用户配置的 horizon_steps；
        # 取 min(配置值, 一整天点数)（配置为空/非正 → 用满一天）。
        _full_day = int(24 * 60 / freq)
        cfg.control_interval_min = freq
        cfg.horizon_steps = (
            min(int(cfg.horizon_steps), _full_day)
            if getattr(cfg, "horizon_steps", 0) and int(cfg.horizon_steps) > 0
            else _full_day
        )

        self._engine.config.freq_minutes = freq
        forecast = self._engine.fit_predict(
            load_array,
            date_labels,
            time_labels,
        )

        pred = (forecast.point if forecast.point is not None else np.zeros(cfg.horizon_steps))[:cfg.horizon_steps]
        pv_pred = np.zeros(cfg.horizon_steps)

        if pv_array is not None and pv_array.size > 0:
            pv_flat = pv_array.flatten()
            count = min(len(pv_flat), cfg.horizon_steps)
            pv_pred = pv_flat[-count:]

            if len(pv_pred) < cfg.horizon_steps:
                pv_pred = np.pad(
                    pv_pred,
                    (0, cfg.horizon_steps - len(pv_pred)),
                )

        net_load = pred - pv_pred
        milp_plan = self._milp_plan(net_load, freq)

        steps = []
        soc = self._soc

        batt_kwh = cfg.battery_capacity_kwh
        batt_kw = cfg.battery_power_kw

        total_saving = 0.0
        total_charge = 0.0
        total_discharge = 0.0

        trajectory = np.zeros(cfg.horizon_steps + 1)
        trajectory[0] = soc

        dt = freq / 60.0

        for t in range(cfg.horizon_steps):
            load = net_load[t]
            hour = (t * freq / 60) % 24
            step_start_saving = total_saving

            is_peak, is_valley, price = self._tariff(hour)

            action = "idle"
            power = 0.0

            milp_ch, milp_dis = (
                milp_plan[t]
                if milp_plan and t < len(milp_plan)
                else (0, 0)
            )

            planned = milp_plan is not None and t < len(milp_plan)
            want_charge = milp_ch > 1e-8 if planned else is_valley
            want_discharge = milp_dis > 1e-8 if planned else is_peak
            threshold = 1e-8 if planned else batt_kw * 0.03

            if want_charge and soc < cfg.soc_max:
                max_charge = min(
                    batt_kw,
                    (cfg.soc_max - soc) * batt_kwh
                    / max(cfg.eta_ch * dt, 0.01),
                )

                pv_available = (
                    pv_pred[t] if t < len(pv_pred) else 0
                )
                # 贪心回退只吃光伏余电（与 greedy_dispatch_annual 的新能源消纳
                # 口径一致）；无光伏时它本来就不主动从电网充电（tests 锁定）。
                charge_power = min(
                    max_charge,
                    milp_ch if planned else pv_available,
                )

                if charge_power > threshold:
                    action = "charge"
                    power = float(charge_power)
                    energy = power * dt

                    soc += energy * cfg.eta_ch / batt_kwh
                    total_charge += energy
                    total_saving -= energy * price

            elif want_discharge and soc > cfg.soc_min:
                max_discharge = min(
                    batt_kw,
                    (soc - cfg.soc_min)
                    * batt_kwh * cfg.eta_dis
                    / max(dt, 0.01),
                )

                discharge_power = min(
                    load,
                    max_discharge,
                    milp_dis if planned else batt_kw * 0.3,
                )

                if discharge_power > threshold:
                    action = "discharge"
                    power = discharge_power
                    energy = power * dt

                    soc -= energy / max(
                        cfg.eta_dis * batt_kwh, 0.01
                    )

                    total_discharge += energy
                    total_saving += energy * price

            step_saving = total_saving - step_start_saving
            soc = max(cfg.soc_min, min(cfg.soc_max, soc))
            trajectory[t + 1] = soc

            steps.append(MPCStep(
                action=action,
                power_kw=power,
                energy_kwh=power * dt,
                soc_before=float(trajectory[t]),
                soc_after=soc,
                cost_saving=step_saving,
                predicted_load=load,
            ))

        recommendations = [
            f"充电: {total_charge:.0f}kWh | "
            f"放电: {total_discharge:.0f}kWh",
            f"预估节省: ¥{total_saving:.0f}",
            f"终态SOC: {soc * 100:.0f}%",
            f"策略: {'MILP+贪心' if milp_plan else '纯贪心'}",
        ]

        orig_peak: float = float(np.max(net_load))
        # 削峰 = 原峰值 − 执行/计划后净负荷峰值（旧式恒等于平均放电量，不是削峰）。
        _post_peak = float(orig_peak)
        if steps:
            _post_peak = max(
                max(0.0, float(_s.predicted_load)
                    - (float(_s.power_kw) if _s.action == "discharge" else 0.0)
                    + (float(_s.power_kw) if _s.action == "charge" else 0.0))
                for _s in steps
            )
        _peak_reduction = max(0.0, float(orig_peak) - _post_peak)

        if total_discharge > 0 and pv_array is not None and pv_array.size > 0 and float(np.sum(pv_pred)) > 0:
            recommendations.append(
                f"光伏消纳: {np.sum(pv_pred):.0f}kWh "
                "(充电优先用光伏)"
            )

        return MPCResult(
            steps=steps,
            total_saving=total_saving,
            total_charge_kwh=total_charge,
            total_discharge_kwh=total_discharge,
            peak_reduction_kw=_peak_reduction,
            soc_trajectory=trajectory,
            recommendations=recommendations,
        )

    def record_execution(self, step: MPCStep) -> int:
        """只记录已确认执行的步骤，不把未执行的预测计划写入历史。"""
        self._history.append(step)
        self._soc = step.soc_after
        return len(self._history) - 1

    def feedback(self, actual_load: float, step_idx: int = -1):
        # step_idx < 0 means "the latest recorded step" (the old default -1
        # never matched the guard and silently dropped every feedback call).
        if step_idx < 0:
            step_idx = len(self._history) + step_idx
        if 0 <= step_idx < len(self._history):
            self._history[step_idx].actual_load = actual_load

        if len(self._history) >= 24:
            actuals = np.asarray([
                step.actual_load for step in self._history[-24:]
            ])

            predictions = np.asarray([
                step.predicted_load for step in self._history[-24:]
            ])

            self._engine.online_update(actuals, predictions)
