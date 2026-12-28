"""逐日充放电调度仿真。"""

from __future__ import annotations

import numpy as np

from . import dispatch as _dispatch
from ._shared import normalized_hours, segment_codes, soc_limits


def _simulate_daily_dispatch(
    load_array: np.ndarray,
    time_labels: list,
    periods: list,
    capacity_kwh: float,
    power_kw: float,
    efficiency: float = 0.9,
    initial_soc: float = 0.2,
    soc_min: float | None = None,
    soc_max: float | None = None,
    transformer_capacity: float | None = None,
) -> dict:
    n_days, n_points = load_array.shape

    if capacity_kwh <= 0 or power_kw <= 0 or n_points < 2:
        return {
            "soc_trajectory": np.zeros((n_days, max(n_points, 2))),
            "charge_kwh": np.zeros(n_days),
            "discharge_kwh": np.zeros(n_days),
            "final_soc": 0.0,
            "transformer_limit_events": 0,
        }

    if soc_min is None or soc_max is None:
        low, high = soc_limits()
        if soc_min is None:
            soc_min = low
        if soc_max is None:
            soc_max = high

    hours = normalized_hours(time_labels)
    codes = segment_codes(hours, periods)

    trajectory = np.zeros((n_days, n_points + 1))
    charge_kwh = np.zeros(n_days)
    discharge_kwh = np.zeros(n_days)

    soc = initial_soc * capacity_kwh
    soc_low = soc_min * capacity_kwh
    soc_high = soc_max * capacity_kwh
    dt = 1.0 / n_points * 24

    xfmr_limit = (
        transformer_capacity * 0.9
        if transformer_capacity and transformer_capacity > 0
        else None
    )
    xfmr_events = 0

    for day in range(n_days):
        trajectory[day, 0] = soc / capacity_kwh * 100

        for t in range(n_points):
            load = load_array[day, t]

            # NaN 时刻不动作；SOC 轨迹要沿用当前值（旧版 continue 让该点停在初始化的 0%）。
            if np.isnan(load):
                trajectory[day, t + 1] = soc / capacity_kwh * 100
                continue

            code = codes[t]

            if code == 1:
                power = (
                    min(power_kw, (soc_high - soc) / dt)
                    if soc < soc_high else 0
                )

                if xfmr_limit is not None and power > 0:
                    headroom = max(0, xfmr_limit - load)
                    if power > headroom:
                        power = (
                            0.0 if headroom <= 0.01
                            else min(power, headroom)
                        )
                        xfmr_events += 1

                soc += power * dt * efficiency
                charge_kwh[day] += power * dt

            elif code == 2:
                power = (
                    min(power_kw, (soc - soc_low) / dt)
                    if soc > soc_low else 0
                )
                soc -= power * dt / efficiency
                discharge_kwh[day] += power * dt

            soc = max(soc_low, min(soc_high, soc))
            trajectory[day, t + 1] = soc / capacity_kwh * 100

    return {
        "soc_trajectory": trajectory,
        "charge_kwh": charge_kwh,
        "discharge_kwh": discharge_kwh,
        "final_soc": soc / capacity_kwh * 100,
        "transformer_limit_events": xfmr_events,
    }


simulate_daily_dispatch = getattr(
    _dispatch,
    "simulate_daily_dispatch",
    _simulate_daily_dispatch,
)
