"""Ultra 离线光伏模型、PVGIS 在线模型和净负荷计算。"""

from __future__ import annotations

import json
import logging
import math
import urllib.request

import numpy as np

from ._shared import normalized_hours, source


log = logging.getLogger(__name__)


def compute_net_load(load_array, pv_profile) -> np.ndarray:
    """净负荷 = 原始负荷 - 光伏发电；负值表示余电反送。"""
    return (
        np.asarray(load_array, dtype=np.float64)
        - np.asarray(pv_profile, dtype=np.float64)
    )


def simulate_pv_profile(
    load_array,
    time_labels,
    capacity_kwp,
    city="杭州",
    system_efficiency=0.80,
    use_online=False,
    latitude=None,
    longitude=None,
    tilt_angle=None,
    temperature_coeff=-0.0035,
):
    n_days, n_points = load_array.shape
    hours = normalized_hours(time_labels)

    if use_online and latitude is not None and longitude is not None:
        return _simulate_pv_pvgis(
            load_array,
            time_labels,
            capacity_kwp,
            latitude,
            longitude,
            system_efficiency,
        )

    peak_hours = source("CITY_SUNSHINE_HOURS").get(city, 4.0)

    if tilt_angle is None:
        tilt_angle = (
            latitude * 0.76 + 3.1
            if latitude is not None else 25.0
        )

    lat_rad = math.radians(latitude if latitude else 30)
    tilt_rad = math.radians(tilt_angle)

    tilt_correction = (
        math.cos(lat_rad - tilt_rad)
        / max(math.cos(lat_rad), 0.1)
    )
    tilt_correction = max(0.85, min(tilt_correction, 1.15))
    peak_hours *= tilt_correction

    temp_derate = 1.0 + temperature_coeff * 25
    effective_efficiency = system_efficiency * temp_derate

    daylight_hours = max(6.0, min(peak_hours / 0.637, 16.0))
    sunrise = 12.0 - daylight_hours / 2
    sunset = 12.0 + daylight_hours / 2

    daily_template = np.zeros(n_points)

    for idx, hour in enumerate(hours):
        if sunrise <= hour <= sunset:
            frac = (hour - sunrise) / (sunset - sunrise)
            daily_template[idx] = np.sin(np.pi * frac)

    if n_points > 1:
        integrate = getattr(np, "trapezoid", None)
        if integrate is None:
            integrate = np.trapz
        integral = integrate(daily_template, hours)
    elif n_points == 1:
        integral = np.sum(daily_template) * 24 / n_points
    else:
        integral = 0.0

    scale = (
        capacity_kwp * peak_hours * effective_efficiency / integral
        if integral > 0 else 0
    )

    daily_template *= scale
    pv_profile = np.tile(daily_template, (n_days, 1))

    annual_kwh = capacity_kwp * peak_hours * effective_efficiency * 365

    metadata = {
        "city": city,
        "capacity_kwp": capacity_kwp,
        "peak_sunshine_hours": round(peak_hours, 2),
        "system_efficiency": system_efficiency,
        "tilt_angle": round(tilt_angle, 1),
        "tilt_correction": round(tilt_correction, 3),
        "temp_derate": round(temp_derate, 4),
        "daylight_hours": round(daylight_hours, 1),
        "annual_kwh_est": round(annual_kwh, 0),
        "model": "sine_simplified",
        "online": False,
    }

    return pv_profile, metadata


def _simulate_pv_pvgis(
    load_array,
    time_labels,
    capacity_kwp,
    latitude,
    longitude,
    system_efficiency=0.80,
):
    n_days, n_points = load_array.shape

    def fallback():
        # 保留旧版回退时默认使用杭州、默认倾角的行为。
        return simulate_pv_profile(
            load_array,
            time_labels,
            capacity_kwp,
            system_efficiency=system_efficiency,
        )

    try:
        url = (
            "https://re.jrc.ec.europa.eu/api/v5_2/seriescalc?"
            f"lat={latitude}&lon={longitude}&peakpower={capacity_kwp}"
            f"&loss={round((1-system_efficiency)*100)}"
            "&outputformat=json"
            "&startyear=2020&endyear=2020"
            "&pvtechchoice=crystSi"
            "&mountingplace=free&trackingtype=0"
        )

        request = urllib.request.Request(
            url,
            headers={"User-Agent": "LoadCurveTool/2.17"},
        )

        with urllib.request.urlopen(request, timeout=15) as response:
            data = json.loads(response.read())

        hourly_power = np.asarray(
            [item.get("P", 0) for item in data["outputs"]["hourly"]]
        )

        if len(hourly_power) < n_days * 24:
            log.warning("PVGIS返回数据不足,回退到离线模型")
            return fallback()

        daily_hours = hourly_power[:n_days * 24].reshape(n_days, 24)

        if n_points == 24:
            pv_profile = daily_hours.astype(np.float64)
        else:
            hours_24 = np.arange(0.5, 24, 1.0)
            target_hours = normalized_hours(time_labels)
            pv_profile = np.zeros((n_days, n_points))

            for day in range(n_days):
                pv_profile[day, :] = np.interp(
                    target_hours,
                    hours_24,
                    daily_hours[day, :],
                    left=0,
                    right=0,
                )

        # 保留旧源码口径：曲线使用原 P，年电量除以 1000。
        annual_kwh = float(np.sum(hourly_power[:8760])) / 1000.0

        metadata = {
            "city": f"PVGIS({latitude:.2f},{longitude:.2f})",
            "capacity_kwp": capacity_kwp,
            "system_efficiency": system_efficiency,
            "annual_kwh_est": round(annual_kwh, 0),
            "model": "PVGIS_v5.2",
            "online": True,
        }
        return pv_profile, metadata

    except Exception as exc:
        log.warning("PVGIS API调用失败(%s),回退到离线模型", exc)
        return fallback()
