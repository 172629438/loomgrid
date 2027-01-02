"""Ultra 四目标储能配置优化器。"""

from __future__ import annotations

import logging

import numpy as np

from ._source import DEFAULT_API, UltraAPI

log = logging.getLogger(__name__)


class StorageOptimizer:
    """代表日调度 + 功率时长网格 + 四目标方案比较。"""

    def __init__(
        self,
        load_array,
        time_labels,
        date_labels,
        peak_price=1.0,
        valley_price=0.3,
        flat_price=0.6,
        demand_charge=30.0,
        system_cost_per_kwh=750.0,
        pv_array=None,
        peak_start=8,
        peak_end=22,
        consume_first=False,
        cost_scenarios=None,
        *,
        api: UltraAPI | None = None,
    ):
        self.load = np.asarray(
            load_array,
            dtype=np.float64,
        )

        if self.load.ndim != 2:
            raise ValueError("负荷必须是二维数组")

        self.times = time_labels
        self.dates = (
            list(date_labels)
            if date_labels is not None
            else []
        )

        self.peak_p = peak_price
        self.valley_p = valley_price
        self.flat_p = flat_price
        self.demand_c = demand_charge
        self.cost_kwh = system_cost_per_kwh

        self.pv = (
            np.asarray(pv_array)
            if pv_array is not None
            else None
        )

        self.peak_start = peak_start
        self.peak_end = peak_end
        self.consume_first = consume_first
        self.cost_scenarios = cost_scenarios or []

        self.api = api or DEFAULT_API
        self._cache: dict[tuple, dict] = {}

    def _ranges(self, power_range, duration_range):
        if power_range is None:
            if self.load.size == 0:
                raise ValueError("无有效负荷数据")

            pmax = min(
                int(np.max(self.load) * 0.8),
                2000,
            )

            power_range = np.linspace(
                100,
                max(pmax, 200),
                8,
            ).astype(int)

        if duration_range is None:
            duration_range = [
                1.0, 1.5, 2.0,
                2.5, 3.0, 4.0,
            ]

        return list(power_range), list(duration_range)

    def optimize(
        self,
        power_range=None,
        duration_range=None,
    ):
        # 保留旧 optimize 的单结果协议。
        # 原实现存在多成本循环缩进问题，实际最后一个成本生效。
        cost = (
            self.cost_scenarios[-1][1]
            if self.cost_scenarios
            else self.cost_kwh
        )

        return self._optimize_cost(
            cost,
            power_range,
            duration_range,
        )

    def optimize_scenarios(
        self,
        power_range=None,
        duration_range=None,
    ):
        """显式多成本比较，各场景独立计算。"""

        powers, durations = self._ranges(
            power_range, duration_range
        )

        scenarios = self.cost_scenarios or [
            ("默认", self.cost_kwh)
        ]

        return {
            label: self._optimize_cost(
                cost,
                powers,
                durations,
            )
            for label, cost in scenarios
        }

    def _optimize_cost(
        self,
        cost,
        power_range,
        duration_range,
    ):
        powers, durations = self._ranges(
            power_range,
            duration_range,
        )

        previous_cost = self.cost_kwh

        self.cost_kwh = cost
        self._cache.clear()

        try:
            best = {
                "best_npv": None,
                "best_payback": None,
                "best_profit": None,
                "best_pv": None,
            }

            for power in powers:
                for duration in durations:
                    capacity = int(power * duration)
                    key = (power, capacity)

                    if key not in self._cache:
                        self._cache[key] = self._evaluate(
                            power,
                            capacity,
                        )

                    metrics = self._cache[key]

                    candidate = {
                        "power": power,
                        "capacity": capacity,
                        **metrics,
                    }

                    for target, score in (
                        ("best_npv", "npv"),
                        ("best_payback", "payback"),
                        ("best_profit", "total_profit"),
                        ("best_pv", "pv_utilization"),
                    ):
                        current = best[target]

                        if current is None:
                            best[target] = candidate.copy()
                            continue

                        value = metrics[score]
                        previous = current[score]

                        if target == "best_payback":
                            better = (
                                value > 0
                                and (
                                    previous is None
                                    or value < previous
                                )
                            )
                        else:
                            better = value > previous

                        if better:
                            best[target] = candidate.copy()

            return best

        finally:
            self.cost_kwh = previous_cost
            self._cache.clear()

    def compare_devices(
        self,
        devices,
        power_range=None,
        duration_range=None,
    ):
        """devices: [{'label': '品牌A', 'cost': 750}, ...]"""

        powers, durations = self._ranges(
            power_range,
            duration_range,
        )

        return {
            device["label"]: self._optimize_cost(
                device["cost"],
                powers,
                durations,
            )
            for device in devices
        }

    def _evaluate(self, p_kw, c_kwh):
        dc, dd, dpv = self._dispatch(
            p_kw, c_kwh
        )

        dc = min(dc, c_kwh * 0.9)
        dd = min(dd, c_kwh * 0.9)

        annual_charge = dc * 365
        annual_discharge = dd * 365
        annual_pv_charge = dpv * 365

        if self.consume_first:
            grid_charge = max(
                0,
                annual_charge - annual_pv_charge,
            )
        else:
            grid_charge = annual_charge

        revenue = sum(
            annual_discharge
            * self.peak_p
            * 1.02 ** year
            - grid_charge
            * self.valley_p
            * 1.02 ** year
            for year in range(10)
        ) / 10

        peaks = (
            np.max(self.load, axis=1)
            if self.load.shape[1] > 0
            else np.zeros(self.load.shape[0])
        )

        months = {}

        for index, date in enumerate(self.dates):
            text = str(date)

            month = (
                text[5:7]
                if len(text) >= 7
                else "01"
            )

            months[month] = max(
                months.get(month, 0),
                peaks[index],
            )

        # v3.2.31fix: demand_c 是 元/kW·月；months 是逐月峰值的合计，年节省 = Σ(月可削需量×月价)，
        # 不能再 /12（原式把年节省缩小 12 倍，直接进 NPV/回本）。
        demand_saving = sum(
            min(peak, p_kw)
            * self.demand_c
            for peak in months.values()
        )

        investment = c_kwh * self.cost_kwh
        om = investment * 0.015
        net = revenue + demand_saving - om

        # v3.2.31fix: 四指标统一到同一条 10 年现金流（末年残值 10%）：
        #   第 0 年 -investment；第 1..10 年 net；末年 + investment*0.1。
        #   NPV / IRR / 回收期 / 总利润 全由同一条现金流派生。
        #   原：NPV 10 年+残值（FinanceEngine.npv 默认）、折现回收期 20 年无残值、
        #   利润 10 年无残值、irr 名义上是 IRR 实为 net/investment 简单年收益率。
        life = 10
        discount = 0.06
        salvage = investment * 0.1
        nets = [float(net)] * life
        nets[-1] += salvage
        cashflows = [-float(investment)] + nets
        npv = sum(cf / ((1.0 + discount) ** i) for i, cf in enumerate(cashflows))

        def _npv_at(rate):
            return sum(cf / ((1.0 + rate) ** i) for i, cf in enumerate(cashflows))

        irr_pct = None
        lo_r, hi_r = -0.9, 10.0
        f_lo, f_hi = _npv_at(lo_r), _npv_at(hi_r)
        if f_lo * f_hi < 0:
            for _ in range(200):
                mid = (lo_r + hi_r) / 2.0
                f_mid = _npv_at(mid)
                if abs(f_mid) < 1e-6 or hi_r - lo_r < 1e-9:
                    break
                if f_lo * f_mid <= 0:
                    hi_r = mid
                else:
                    lo_r, f_lo = mid, f_mid
            irr_pct = round((lo_r + hi_r) / 2.0 * 100.0, 1)

        # 静态回收期（同一条现金流：累计首次 ≥ 0；含末年残值）。
        payback = 99.0
        acc = -float(investment)
        for year_i, cf in enumerate(nets, 1):
            prev = acc
            acc += cf
            if acc >= 0:
                payback = (year_i - 1 + (-prev) / cf) if cf > 0 else float(year_i)
                break

        profit = sum(nets) - investment

        total_pv = (
            float(np.sum(np.maximum(self.pv, 0)))
            if self.pv is not None
            else 0
        )

        pv_utilization = (
            annual_pv_charge / max(total_pv, 1) * 100
            if total_pv > 0
            else 0
        )

        return {
            "npv": round(npv),
            # v3.2.31fix: 真 IRR（同一 10 年现金流、含残值）；无解 → None。
            "irr": irr_pct,
            # 保留原「简单年净收益率」作为独立字段（原被叫作 irr）。
            "simple_roi": round(net / max(investment, 1) * 100, 1),
            "payback": round(payback, 1),
            "total_profit": round(profit),
            "pv_utilization": round(
                pv_utilization, 1
            ),
            "annual_net": round(net),
            "annual_revenue": round(revenue),
            "demand_saving": round(demand_saving),
            "investment": round(investment),
        }

    def _dispatch(self, p_kw, c_kwh):
        try:
            return self._dispatch_milp(
                p_kw, c_kwh
            )
        except Exception as exc:
            log.debug(
                "代表日 MILP 降级贪心: %s",
                exc,
                exc_info=True,
            )
            return self._dispatch_greedy(
                p_kw, c_kwh
            )

    def _sample_days(self):
        n_days = self.load.shape[0]
        sample_days = []

        for month in range(1, 13):
            indices = [
                i
                for i, date in enumerate(self.dates)
                if len(str(date)) >= 7
                and int(str(date)[5:7]) == month
            ]

            if indices:
                sample_days.append(
                    indices[len(indices) // 2]
                )

        if not sample_days:
            sample_days = list(
                range(
                    0,
                    n_days,
                    max(1, n_days // 12),
                )
            )[:12]

        return sample_days[:12]

    def _dispatch_milp(self, p_kw, c_kwh):
        n_points = self.load.shape[1]

        if n_points < 2:
            return 0, 0, 0

        dc_total = 0.0
        dd_total = 0.0
        dpv_total = 0.0
        valid_count = 0

        for day_idx in self._sample_days():
            dc, dd, dpv = self._solve_milp_one_day(
                day_idx,
                p_kw,
                c_kwh,
                n_points,
            )

            if dc >= 0:
                dc_total += dc
                dd_total += dd
                dpv_total += dpv
                valid_count += 1

        if valid_count == 0:
            return self._dispatch_greedy(
                p_kw, c_kwh
            )

        return (
            dc_total / valid_count,
            dd_total / valid_count,
            dpv_total / valid_count,
        )

    def _solve_milp_one_day(
        self,
        day_idx,
        p_kw,
        c_kwh,
        n_points,
    ):
        # Ultra 独立的代表日模型；与 8760h 容量规划不是同一模型。
        from ortools.linear_solver import pywraplp

        row = self.load[
            min(day_idx, self.load.shape[0] - 1)
        ]

        if self.pv is not None and self.pv.shape[0] > 0:
            pv_row = self.pv[
                min(day_idx, self.pv.shape[0] - 1)
            ]
        else:
            pv_row = np.zeros(n_points)

        times = np.linspace(
            0, 24, n_points, endpoint=False
        )

        peak = (
            (times >= self.peak_start)
            & (times <= self.peak_end)
        )

        valley = ~peak
        # v3.2.31fix: BESS_EFF_RT 是「往返效率」；充/放各用一次单边，取平方根
        # （与 algorithms.dispatch.greedy_dispatch_annual 的 eta_roundtrip**0.5 同口径）。
        efficiency = self.api.BESS_EFF_RT ** 0.5

        solver = pywraplp.Solver.CreateSolver("SCIP")

        if not solver:
            return -1, -1, -1

        solver.SuppressOutput()

        charge = [
            solver.NumVar(
                0, float(p_kw), f"yc_{day_idx}_{i}"
            )
            for i in range(n_points)
        ]

        discharge = [
            solver.NumVar(
                0, float(p_kw), f"yd_{day_idx}_{i}"
            )
            for i in range(n_points)
        ]

        pv_charge = [
            solver.NumVar(
                0, float(p_kw), f"ypv_{day_idx}_{i}"
            )
            for i in range(n_points)
        ]

        soc = [
            solver.NumVar(
                0, float(c_kwh), f"s_{day_idx}_{i}"
            )
            for i in range(n_points)
        ]

        dt = 24.0 / max(n_points, 1)
        initial_soc = c_kwh * 0.1

        for i in range(n_points):
            demand = (
                row[i]
                if not np.isnan(row[i])
                else 0
            )

            pv = (
                pv_row[i]
                if i < len(pv_row) else 0
            )

            solver.Add(
                discharge[i] <= max(0, demand)
            )
            solver.Add(
                pv_charge[i] <= max(0, pv)
            )

            transformer = getattr(
                self,
                "transformer_capacity",
                None,
            )

            if transformer:
                solver.Add(
                    charge[i] + pv_charge[i]
                    <= transformer * 0.9
                    - max(0, demand - pv)
                )

            prev_soc = initial_soc if i == 0 else soc[i - 1]
            solver.Add(
                soc[i]
                == prev_soc
                + (charge[i] + pv_charge[i]) * efficiency * dt
                - discharge[i] * dt / efficiency
            )

            if valley[i]:
                solver.Add(discharge[i] == 0)

            if peak[i]:
                solver.Add(charge[i] == 0)

        # 日循环守恒：日末 SOC 不得低于初始 0.1*C（旧模型每天白拿 10% 容量的电量，
        # 代表日成本/收益被高估；v0.6.1）。
        solver.Add(soc[n_points - 1] >= initial_soc)

        objective = solver.Sum(
            discharge[i] * self.peak_p
            - charge[i] * self.valley_p
            for i in range(n_points)
        )

        solver.Maximize(objective * dt)

        if solver.Solve() != pywraplp.Solver.OPTIMAL:
            return -1, -1, -1

        dc = sum(
            charge[i].solution_value()
            + pv_charge[i].solution_value()
            for i in range(n_points)
        ) * dt

        dd = sum(
            discharge[i].solution_value()
            for i in range(n_points)
        ) * dt

        dpv = sum(
            pv_charge[i].solution_value()
            for i in range(n_points)
        ) * dt

        return dc, dd, dpv

    def _dispatch_greedy(self, p_kw, c_kwh):
        n_points = self.load.shape[1]

        if n_points < 2:
            return 0, 0, 0

        if p_kw <= 0 or c_kwh <= 0:
            return 0, 0, 0

        if self.peak_p <= 0 and self.valley_p <= 0:
            return 0, 0, 0

        dt = 24.0 / n_points

        times = np.linspace(
            0, 24, n_points, endpoint=False
        )

        peak = (
            (times >= self.peak_start)
            & (times <= self.peak_end)
        )

        n_days = self.load.shape[0]

        efficiency = self.api.BESS_EFF_RT ** 0.5   # v3.2.31fix: 往返效率开根号作单边
        soc_min = c_kwh * 0.05
        soc_max = c_kwh * self.api.BESS_SOC_MAX

        dc = 0.0
        dd = 0.0
        dpv = 0.0

        for day in range(n_days):
            row = self.load[day]
            soc = c_kwh * 0.1

            for point in range(n_points):
                demand = (
                    row[point]
                    if not np.isnan(row[point])
                    else 0
                )

                pv = (
                    self.pv[day, point]
                    if self.pv is not None
                    and day < self.pv.shape[0]
                    and point < self.pv.shape[1]
                    else 0
                )

                if peak[point]:
                    discharge = min(
                        p_kw * dt,
                        max(0, soc - soc_min) * efficiency,
                        max(0, demand) * dt,
                    )

                    soc -= discharge / efficiency
                    dd += discharge

                else:
                    charge = min(
                        p_kw * dt,
                        (soc_max - soc) / efficiency,
                    )

                    if pv > 0 and charge > 0:
                        dpv += min(charge, pv * dt)

                    soc += charge * efficiency
                    dc += charge

        divisor = max(n_days, 1)

        # v3.2.14: 返回真正的日均光伏充电量（旧实现恒返 0.0 使
        # pv_utilization 与 pv 优先口径失真）。
        return dc / divisor, dd / divisor, dpv / divisor
