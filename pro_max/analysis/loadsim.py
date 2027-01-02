"""负荷模拟计算入口。

保留 Ultra v3.2.10 的两套独立负荷引擎：

1. generate_load_profile(config, seed)
   参数化行业模板引擎，直接复用 services.loadsim。

2. _generate_load_profile(industry, daily_kwh, ...)
   省份基线 + 班制 + 设备 Markov + 日间噪声三层引擎。

本模块不依赖 Qt，不创建临时文件，不修改全局随机种子。
"""

from __future__ import annotations

import csv
from collections import deque
from datetime import datetime, timedelta
from importlib import import_module
from inspect import signature
from types import ModuleType

import numpy as np


def _import_source(name: str) -> ModuleType | None:
    """兼容仓库根包及 pro_max 子包布局。

    只忽略目标模块自身不存在的情况，不吞掉模块内部依赖错误。
    """
    for path in (name, f"pro_max.{name}"):
        try:
            return import_module(path)
        except ModuleNotFoundError as exc:
            parts = path.split(".")
            candidates = {
                ".".join(parts[:i])
                for i in range(1, len(parts) + 1)
            }
            if exc.name not in candidates:
                raise
    return None


_service = _import_source("services.loadsim")
_loadgen = _import_source("algorithms.loadgen")

if _service is None:
    raise ImportError(
        "未找到 services.loadsim 或 pro_max.services.loadsim"
    )


# 已确认存在的服务层接口：直接复用，不复制参数化负荷引擎。
generate_load_profile = _service.generate_load_profile
_add_pv_to_load = _service._add_pv_to_load


def _table(name: str):
    """获取既有行业、班制、省份、季节参数表，不制造替代数据。"""
    for module in (_loadgen, _service):
        if module is not None and hasattr(module, name):
            return getattr(module, name)

    raise ImportError(
        f"未找到旧模拟参数表 {name}；"
        "请在 pro_max.analysis.loadsim._table 中绑定仓库实际常量来源"
    )


def industry_templates() -> dict:
    """返回既有行业模板表。调用方不得原地修改。"""
    return _table("INDUSTRY_TEMPLATES")


def province_baselines() -> dict:
    """返回既有省份典型负荷基线表。"""
    return _table("PROVINCE_BASELINES")


_LAYERED_ARGUMENTS = (
    "industry",
    "daily_kwh",
    "peak_kw",
    "n_days",
    "n_points",
    "shift_start_h",
    "shift_end_h",
    "lunch_start_h",
    "lunch_end_h",
    "weekend_atten",
    "cv",
    "equipment",
    "seed",
    "province",
    "use_season",
)


def _find_layered_engine():
    """寻找已有三层引擎，避免误选 config 型参数化引擎。"""
    for module in (_loadgen, _service):
        if module is None:
            continue

        for name in ("_generate_load_profile", "generate_load_profile"):
            fn = getattr(module, name, None)
            if not callable(fn) or fn is generate_load_profile:
                continue

            try:
                sig = signature(fn)
                if not all(k in sig.parameters for k in _LAYERED_ARGUMENTS):
                    continue
                sig.bind(**dict.fromkeys(_LAYERED_ARGUMENTS))
            except (TypeError, ValueError):
                continue

            return fn

    return None


_existing_layered_engine = _find_layered_engine()


def _generate_load_profile(
    industry: str,
    daily_kwh: float,
    peak_kw: float,
    n_days: int,
    n_points: int,
    shift_start_h: int = 8,
    shift_end_h: int = 17,
    lunch_start_h: int = 12,
    lunch_end_h: int = 13,
    weekend_atten: float = 0.40,
    cv: float = 0.12,
    equipment: list | None = None,
    seed: int | None = None,
    province: str | None = None,
    use_season: bool = True,
) -> tuple[np.ndarray, list, list]:
    """Ultra 三层模拟引擎兼容入口。

    返回 (load_array, date_labels, time_labels)。
    """
    if _existing_layered_engine is not None:
        return _existing_layered_engine(
            industry=industry,
            daily_kwh=daily_kwh,
            peak_kw=peak_kw,
            n_days=n_days,
            n_points=n_points,
            shift_start_h=shift_start_h,
            shift_end_h=shift_end_h,
            lunch_start_h=lunch_start_h,
            lunch_end_h=lunch_end_h,
            weekend_atten=weekend_atten,
            cv=cv,
            equipment=equipment,
            seed=seed,
            province=province,
            use_season=use_season,
        )

    return _layered_profile_impl(
        industry,
        daily_kwh,
        peak_kw,
        n_days,
        n_points,
        shift_start_h,
        shift_end_h,
        lunch_start_h,
        lunch_end_h,
        weekend_atten,
        cv,
        equipment,
        seed,
        province,
        use_season,
    )


def _layered_profile_impl(
    industry: str,
    daily_kwh: float,
    peak_kw: float,
    n_days: int,
    n_points: int,
    shift_start_h: int = 8,
    shift_end_h: int = 17,
    lunch_start_h: int = 12,
    lunch_end_h: int = 13,
    weekend_atten: float = 0.40,
    cv: float = 0.12,
    equipment: list | None = None,
    seed: int | None = None,
    province: str | None = None,
    use_season: bool = True,
) -> tuple[np.ndarray, list, list]:
    """Ultra v3.2.10 三层模拟算法原口径实现。"""
    industry_params = _table("INDUSTRY_PARAMS")
    shift_profiles = _table("SHIFT_PROFILES_24H")

    rng = (
        np.random.RandomState(seed)
        if seed is not None
        else np.random
    )

    params = industry_params.get(
        industry,
        industry_params["机械加工"],
    )

    # 第一层：省份基线与班制叠加。
    hours_24 = np.arange(0.5, 24.0, 1.0)
    target_hours = np.linspace(0, 24, n_points, endpoint=False)

    if province:
        baselines = province_baselines()
    else:
        baselines = {}

    if province and province in baselines:
        province_base = np.array(
            baselines[province],
            dtype=np.float64,
        )
    else:
        province_base = np.ones(24, dtype=np.float64)

    shift_24 = np.array(
        shift_profiles.get(
            params["shift"],
            shift_profiles["两班倒"],
        ),
        dtype=np.float64,
    )

    for h in range(24):
        if lunch_start_h <= h < lunch_end_h:
            shift_24[h] *= 0.30

    for h in range(24):
        if h < shift_start_h or h >= shift_end_h:
            shift_24[h] = (
                shift_24[h] * 0.08
                + params["base_load"] * 0.08 * 24
            )

    base_24 = province_base * shift_24
    base_24 = base_24 / max(np.mean(base_24), 1e-9)

    base_profile = np.interp(
        target_hours,
        hours_24,
        base_24,
        left=base_24[0],
        right=base_24[-1],
    )
    base_profile = base_profile / max(
        np.mean(base_profile),
        1e-9,
    )

    # 第二层：设备 Markov 叠加。
    # 旧口径：设备曲线只生成一次，各日共用。
    equipment_profile = np.zeros(n_points)

    if equipment:
        for eq in equipment:
            eq_power = eq.get("power", 0) * eq.get("count", 0)
            if eq_power <= 0:
                continue

            state = 2
            p_fault = 1.0 - eq.get("run_prob", 0.85)
            p_restart = 0.3
            p_off = 0.05

            for t in range(n_points):
                hour = t / n_points * 24
                in_shift = shift_start_h <= hour < shift_end_h

                if in_shift:
                    r = rng.random()

                    if state == 2:
                        equipment_profile[t] += (
                            eq_power * eq.get("simul", 0.8)
                        )
                        if r < p_fault:
                            state = 1

                    elif state == 1:
                        equipment_profile[t] += eq_power * 0.15

                        # 保留旧代码分支顺序，不调整转移概率。
                        if r < p_restart:
                            state = 2
                        elif r < p_off:
                            state = 0

                    else:
                        if r < p_restart * 0.5:
                            state = 1

                else:
                    equipment_profile[t] += eq_power * 0.03

    # 第三层：日间随机噪声及平滑。
    daily_noise = rng.normal(1.0, cv, size=n_days)
    daily_noise = np.clip(daily_noise, 0.5, 1.5)

    try:
        from scipy.ndimage import gaussian_filter1d

        smoothed = gaussian_filter1d(daily_noise, sigma=2.0)
    except ImportError:
        smoothed = np.zeros(n_days)
        window: deque[float] = deque(maxlen=5)

        for i in range(n_days):
            window.append(daily_noise[i])
            smoothed[i] = np.mean(window)

    # 合成与逐日能量缩放。
    load_array = np.zeros((n_days, n_points))
    dt_hours = 24.0 / n_points
    start_date = datetime(2025, 1, 1)
    date_labels = []

    season_factors = (
        _table("SEASON_FACTORS")
        if use_season
        else None
    )

    for d in range(n_days):
        current_date = start_date + timedelta(days=d)
        date_labels.append(current_date.strftime("%Y-%m-%d"))

        is_weekend = current_date.weekday() >= 5
        atten = weekend_atten if is_weekend else 1.0

        if use_season and season_factors:
            month = current_date.month

            if month in (6, 7, 8):
                season_factor = season_factors["summer"]
            elif month in (12, 1, 2):
                season_factor = season_factors["winter"]
            elif month in (9, 10, 11):
                season_factor = season_factors["autumn"]
            else:
                season_factor = season_factors["spring"]
        else:
            season_factor = 1.0

        profile = (
            base_profile * smoothed[d] * atten * season_factor
            + equipment_profile / max(peak_kw, 1)
        )

        actual_daily = (
            np.sum(np.maximum(profile, 0)) * dt_hours
        )
        scale = daily_kwh / max(actual_daily, 1e-9)
        load_array[d] = profile * scale

    time_labels = [
        f"{int(h):02d}:{int((h % 1) * 60):02d}"
        for h in target_hours
    ]

    return load_array, date_labels, time_labels


# 提供非下划线新入口，原函数名继续兼容旧调用。
generate_layered_load_profile = _generate_load_profile


def write_load_csv(
    output_path,
    load_array,
    date_labels,
    time_labels,
):
    """标准宽表 CSV：UTF-8 BOM、日期首列、负荷保留两位小数。"""
    with open(
        output_path,
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as f:
        writer = csv.writer(f)
        writer.writerow(["日期"] + list(time_labels))

        for i, d in enumerate(date_labels):
            writer.writerow(
                [d] + [f"{v:.2f}" for v in load_array[i]]
            )

    return output_path


def simulate_to_csv(
    output_path,
    industry,
    daily_kwh,
    peak_kw,
    n_days=365,
    n_points=96,
    shift_start_h=8,
    shift_end_h=17,
    lunch_start_h=12,
    lunch_end_h=13,
    weekend_atten=0.40,
    cv=0.12,
    equipment=None,
    seed=None,
    province=None,
    use_season=True,
):
    """使用三层引擎生成标准宽表 CSV，兼容旧签名。"""
    arr, dates, times = _generate_load_profile(
        industry,
        daily_kwh,
        peak_kw,
        n_days,
        n_points,
        shift_start_h,
        shift_end_h,
        lunch_start_h,
        lunch_end_h,
        weekend_atten,
        cv,
        equipment,
        seed,
        province,
        use_season,
    )

    return write_load_csv(
        output_path,
        arr,
        dates,
        times,
    )


def _extract_load_features_impl(load_array, date_labels):
    """从已有负荷提取模拟配置，保留 Ultra 的统计口径。"""
    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2 or arr.size == 0:
        return None

    daily_peak = np.max(arr, axis=1)
    daily_avg = np.mean(arr, axis=1)
    daily_min = np.min(arr, axis=1)

    avg_power = float(np.mean(daily_avg))
    peak_power = float(np.max(daily_peak))
    valley_power = float(np.min(daily_min))

    daily_load_factor = float(
        np.mean(daily_avg) / max(np.mean(daily_peak), 1.0)
    )
    peak_valley_ratio = float(
        (peak_power - valley_power) / max(peak_power, 1.0)
    )

    month_factors = [1.0] * 12

    try:
        for m in range(1, 13):
            idx = [
                i
                for i, d in enumerate(date_labels)
                if len(str(d)) >= 7
                and int(str(d)[5:7]) == m
            ]

            if idx:
                month_factors[m - 1] = float(
                    np.mean(daily_peak[idx])
                    / max(peak_power, 1.0)
                )
    except Exception:
        # 兼容旧数据：日期无法识别时保留已有月份结果。
        pass

    # 注意：这是旧特征提取口径，并非按日期判断星期。
    weekdays_avg = float(np.mean(daily_avg[:5]))

    weekends_avg = (
        float(np.mean(daily_avg[5:7]))
        if len(daily_avg) >= 7
        else weekdays_avg
    )

    weekend_factor = weekends_avg / max(weekdays_avg, 1.0)

    return {
        "avg_power_kw": round(avg_power, 1),
        "daily_load_factor": round(daily_load_factor, 3),
        "peak_valley_ratio": round(peak_valley_ratio, 3),
        "weekend_factor": round(weekend_factor, 3),
        "month_factors": [
            round(f, 3)
            for f in month_factors
        ],
    }


def _find_feature_extractor():
    for module in (_loadgen, _service):
        if module is None:
            continue

        fn = getattr(module, "extract_load_features", None)

        if callable(fn):
            try:
                signature(fn).bind(None, None)
            except (TypeError, ValueError):
                continue
            return fn

    return None


extract_load_features = (
    _find_feature_extractor()
    or _extract_load_features_impl
)


__all__ = [
    "generate_load_profile",
    "generate_layered_load_profile",
    "_generate_load_profile",
    "_add_pv_to_load",
    "extract_load_features",
    "simulate_to_csv",
    "write_load_csv",
    "industry_templates",
    "province_baselines",
]
