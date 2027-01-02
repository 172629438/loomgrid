"""Ultra 负荷适配、需量计算及算法对比。"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from ._source import DEFAULT_API, UltraAPI
from core.advanced_params import get_param as _adv_param

log = logging.getLogger(__name__)


def load_array_to_series(
    load_array: np.ndarray,
    time_labels: list[str],
    date_labels: list[str],
    power_unit: str = "kW",
) -> pd.Series:
    """二维负荷数组 → DatetimeIndex Series（2026-12-30：整块构造，不再逐点建 Timestamp）。

    语义与旧实现一致：逐日拼接、按时间排序、重复时间戳保留；形状不符时显式报错。
    全年 365×96 由约 4.5 万次 Python 循环降为一次时间轴广播。
    """
    arr = np.asarray(load_array, dtype=float)
    if arr.ndim != 2:
        raise ValueError("load_array 必须是二维数组")
    if arr.shape[0] != len(date_labels) or arr.shape[1] != len(time_labels):
        raise ValueError("load_array 形状与日期/时间标签数量不一致")

    if power_unit == "MW":
        arr = arr * 1000.0

    dates = pd.to_datetime(pd.Index(date_labels), errors="raise")
    minutes = np.asarray(
        [_parse_time_min(str(t)) for t in time_labels], dtype=int
    )
    offsets = pd.to_timedelta(minutes, unit="m").to_numpy()
    index = pd.DatetimeIndex(
        (dates.to_numpy()[:, None] + offsets[None, :]).ravel(),
        name="timestamp",
    )

    series = pd.Series(arr.reshape(-1), index=index)
    return series.sort_index(kind="stable")


def load_dict_to_series(
    monthly_data: dict[str, dict],
    power_unit: str = "kW",
) -> pd.Series:
    all_series = []

    for month_str in sorted(monthly_data):
        data = monthly_data[month_str]
        raw = data.get("load_array")

        if raw is None:
            continue

        arr = np.asarray(raw)

        if arr.size == 0:
            continue

        times = data.get("time_labels", [])
        dates = data.get("date_labels", [])

        if arr.ndim == 1:
            if len(times) > 0 and len(arr) != len(times):
                log.warning(
                    "单日数据长度(%s)与时间标签数(%s)"
                    "不一致，跳过 month=%s",
                    len(arr),
                    len(times),
                    month_str,
                )
                continue

            arr = arr.reshape(1, -1)

        if not len(times) or not len(dates):
            continue

        all_series.append(
            load_array_to_series(
                arr,
                times,
                dates,
                power_unit,
            )
        )

    if not all_series:
        return pd.Series(dtype=float)

    result = pd.concat(all_series)
    result = result[~result.index.duplicated()]

    return result.sort_index()


def _parse_time_min(value: str) -> int:
    # v3.2.31fix: 校验范围——原实现把 24:15 / 08:75 这类非法时刻照单全收，
    # 偏移量滚到次日（25:00 → 1500 分）与 core/_common 的 INVALID 口径分叉。
    parts = str(value).strip().split(":")
    if len(parts) < 2:
        raise ValueError(f"非法时刻标签: {value!r}")
    h = int(parts[0])
    m = int(parts[1])
    if not (0 <= m < 60) or not (0 <= h < 24 or (h == 24 and m == 0)):
        raise ValueError(f"非法时刻标签: {value!r}")
    return h * 60 + m


def periods_to_price_series(
    time_labels: list[str],
    periods: dict[str, list[tuple[str, str]]],
    price_map: dict[str, float] | None = None,
    default_price: float = 0.0,
    date_str: str = "2025-01-01",
) -> tuple[pd.Series, pd.Series]:
    """时段 → 购电价格/类型序列（2026-12-30：委托 algorithms.periods 单一实现）。

    旧副本用 `pd.Timestamp(f'{date_str} {time}')`，遇到合法的 24:00 标签会抛
    DateParseError，且与算法层的 24:00 修复、向量化索引渐行渐远；保留同名函数
    以兼容既有导入路径，实现统一到 algorithms.periods.periods_to_price_series。
    """
    from algorithms.periods import periods_to_price_series as _canonical

    if price_map is None:
        price_map = {"充电": 0.3, "平时": 0.7, "放电": 1.2}
    return _canonical(
        time_labels, periods, price_map=price_map,
        default_price=default_price, date_str=date_str,
    )


@dataclass
class DemandConfig:
    # v3.2.31fix: 需量滑窗时长接高级模式（DEMAND_WINDOW_MINUTES，默认 15 分钟）。
    window_minutes: int = field(
        default_factory=lambda: int(_adv_param("DEMAND_WINDOW_MINUTES"))
    )
    window_type: str = "sliding"
    demand_price: float = 0.0
    power_unit: str = "kW"
    # K4 口径：None=旧行为（粗采样直接用自身当需量）；"strict"=粗采样不伪造细粒度需量（报错）；"estimate"=按旧行为估算
    demand_policy: str | None = None


@dataclass
class DemandResult:
    max_demand: float
    peak_timestamp: pd.Timestamp
    monthly_max: pd.Series
    daily_max: pd.Series
    window_series: pd.Series
    config: DemandConfig


@dataclass
class DemandReport:
    max_demand_kw: float
    peak_timestamp: str
    monthly_max: dict[str, float]
    daily_max: dict[str, float]
    window_series: list[float]
    demand_charge_monthly: float


def calc_fixed_window(
    power: pd.Series,
    window_minutes: int,
) -> pd.Series:
    return (
        power.resample(f"{window_minutes}min")
        .mean()
        .dropna()
    )


def calc_sliding_window(
    power: pd.Series,
    window_minutes: int,
    demand_policy: str | None = None,
) -> pd.Series:
    """滑动窗口需量（完整窗口才算）。

    v3.2.5fix: 原 rolling(min_periods=1) 让单个采样点单独成为 15 分钟需量
    （5 分钟数据 [90,0,0] → 90 kW 而不是 30）。现在要求窗口填满，且用时间轴判缺。
    """
    if len(power) == 0:
        return power

    if not isinstance(power.index, pd.DatetimeIndex):
        raise TypeError(
            "power series must have DatetimeIndex "
            "for demand calculation"
        )

    window = pd.Timedelta(minutes=window_minutes)
    if pd.isna(window) or window <= pd.Timedelta(0):
        raise ValueError("window_minutes 必须为正数")

    if len(power) < 2:
        return pd.Series(
            float("nan"),
            index=power.index,
            name=power.name,
            dtype=float,
        )

    gaps = power.index[1:] - power.index[:-1]
    if gaps.isna().any() or gaps.min() <= pd.Timedelta(0):
        raise ValueError("功率时间轴必须严格递增")

    dt = gaps.min()

    # 采样区间自身已覆盖整个需量窗。
    if dt >= window:
        if demand_policy == "strict":
            raise ValueError(
                f"数据采样粒度({dt})粗于需量窗口({window_minutes}分钟)；strict 口径下不计算需量"
            )
        return power.copy()

    full, remainder = divmod(window.value, dt.value)
    steps = full + int(remainder > 0)

    result = power.rolling(
        window=steps,
        min_periods=steps,
    ).sum()

    if remainder:
        # 最早一个采样区间只取实际覆盖的部分。
        fraction = remainder / dt.value
        result = result - power.shift(steps - 1) * (1.0 - fraction)

    result = result * (dt.value / window.value)

    # 缺时间戳不能被 rolling 当成相邻采样点。
    stamps = power.index.to_series()
    span = stamps - stamps.shift(steps - 1)
    result = result.where(span == dt * (steps - 1))

    return result


def calc_demand(
    power: pd.Series,
    config: DemandConfig | None = None,
) -> DemandResult:
    config = config or DemandConfig()
    series = power.copy()

    if config.power_unit == "MW":
        series = series * 1000.0

    if len(series) == 0:
        windows = series
    elif config.window_type == "fixed":
        windows = calc_fixed_window(
            series,
            config.window_minutes,
        )
    else:
        windows = calc_sliding_window(
            series,
            config.window_minutes,
            demand_policy=config.demand_policy,
        )

    if len(windows) == 0 or windows.isna().all():
        return DemandResult(
            max_demand=0.0,
            peak_timestamp=pd.NaT,
            monthly_max=pd.Series(dtype=float),
            daily_max=pd.Series(dtype=float),
            window_series=windows,
            config=config,
        )

    peak_idx = windows.idxmax()
    max_demand = float(windows.loc[peak_idx])

    monthly = windows.groupby(
        windows.index.to_period("M")
    ).max()

    daily = windows.groupby(
        windows.index.date
    ).max()

    daily.index = pd.to_datetime(daily.index)

    return DemandResult(
        max_demand=max_demand,
        peak_timestamp=pd.Timestamp(peak_idx),
        monthly_max=monthly,
        daily_max=daily,
        window_series=windows,
        config=config,
    )


def calc_demand_charge(
    result: DemandResult,
    demand_price: float | None = None,
) -> dict:
    """计费期基本电费（按需量）：逐月最大需量 × 单价，再求和。

    v0.7-fix（2026-12-30）：旧实现用「全局最大需量 × 单价」，跨月数据只算了峰值
    最高的那一个月，其它月份全被漏掉（年账单被低估）。单月数据两者相等，旧测试保持。
    月度最大需量为空时（空序列/全 NaN）回退 0。
    """
    price = (
        demand_price
        if demand_price is not None
        else result.config.demand_price
    )
    monthly = getattr(result, "monthly_max", None)
    if monthly is not None and len(monthly) > 0:
        monthly_sum = float(monthly.sum())
    else:
        monthly_sum = 0.0

    return {
        "max_demand_kw": result.max_demand,
        "demand_price": price,
        "monthly_max_sum_kw": monthly_sum,
        "demand_charge": monthly_sum * price,
    }


def to_demand_report(result: DemandResult) -> DemandReport:
    charge = calc_demand_charge(result)

    return DemandReport(
        max_demand_kw=result.max_demand,
        peak_timestamp=str(result.peak_timestamp),
        monthly_max={
            str(period): float(value)
            for period, value in result.monthly_max.items()
        },
        daily_max={
            str(day.date()): float(value)
            for day, value in result.daily_max.items()
        },
        window_series=result.window_series.tolist(),
        demand_charge_monthly=charge["demand_charge"],
    )


def compare_windows(
    power: pd.Series,
    window_minutes: int = 15,
) -> dict:
    fixed = calc_demand(
        power,
        DemandConfig(
            window_minutes=window_minutes,
            window_type="fixed",
        ),
    )

    sliding = calc_demand(
        power,
        DemandConfig(
            window_minutes=window_minutes,
            window_type="sliding",
        ),
    )

    delta = sliding.max_demand - fixed.max_demand

    return {
        "fixed_max": fixed.max_demand,
        "sliding_max": sliding.max_demand,
        "delta_kw": delta,
        "delta_pct": (
            delta / fixed.max_demand * 100
            if fixed.max_demand > 0 else 0
        ),
    }


def analyze_from_series(
    power: pd.Series,
    window_minutes: int = 15,
    demand_price: float = 40.0,
) -> dict:
    config = DemandConfig(
        window_minutes=window_minutes,
        window_type="sliding",
        demand_price=demand_price,
    )

    result = calc_demand(power, config)
    charge = calc_demand_charge(result)
    comparison = compare_windows(power, window_minutes)

    return {
        "demand_result": result,
        "charge": charge,
        "comparison": comparison,
        "summary": (
            f"最大需量: {result.max_demand:.1f} kW\n"
            f"发生时刻: {result.peak_timestamp}\n"
            f"基本电费(各月最大需量合计): ¥{charge['demand_charge']:,.0f} "
            f"(按 {demand_price} 元/kW/月)\n"
            "滑动 vs 固定: "
            f"+{comparison['delta_kw']:.1f} kW "
            f"({comparison['delta_pct']:.1f}%)"
        ),
    }


@dataclass
class DemandCompareResult:
    original_max_kw: float
    original_method: str = "numpy manual"
    ele_max_kw: float = 0.0
    ele_peak_time: str = ""
    ele_method: str = "pandas rolling (ele-trading)"
    delta_kw: float = 0.0
    delta_pct: float = 0.0
    agreement: str = ""
    monthly_max: dict[str, float] | None = None
    daily_max: dict[str, float] | None = None


def compare_demand(
    load_array: np.ndarray,
    time_labels: list[str],
    date_labels: list[str],
    window_minutes: int = 15,
    demand_price: float = 40.0,
    *,
    api: UltraAPI | None = None,
) -> DemandCompareResult:
    api = api or DEFAULT_API
    arr = np.asarray(load_array, dtype=float)

    result = DemandCompareResult(
        original_max_kw=0.0
    )

    if arr.size == 0:
        result.agreement = "无数据"
        return result

    n_days, n_points = arr.shape

    infer_dt = api.get("_infer_dt_minutes")

    if infer_dt is not None:
        dt_minutes = infer_dt(time_labels, n_points)
    elif len(time_labels) >= 2:
        dt_minutes = (
            _parse_time_min(time_labels[1])
            - _parse_time_min(time_labels[0])
        )
    else:
        dt_minutes = 1440 / n_points

    if dt_minutes <= 0:
        raise ValueError("时间分辨率必须大于 0")

    steps = max(
        1,
        int(round(window_minutes / dt_minutes)),
    )

    # v0.7-fix（2026-12-30）：逐日滑窗均值整块向量化（原为 n_days×n_points 次
    # np.mean 的 Python 双循环，全年 35k 次）；窗口定义与旧实现逐项一致。
    pad = steps // 2
    padded = np.pad(arr, ((0, 0), (pad, pad)), mode="edge")
    csum = np.concatenate(
        [np.zeros((n_days, 1)), np.cumsum(padded, axis=1)], axis=1,
    )
    means = (
        csum[:, steps:steps + n_points] - csum[:, :n_points]
    ) / float(steps)

    result.original_max_kw = float(np.max(means)) if means.size else 0.0

    series = load_array_to_series(
        arr,
        time_labels,
        date_labels,
    )

    if not series.empty:
        config = DemandConfig(
            window_minutes=window_minutes,
            window_type="sliding",
            demand_price=demand_price,
        )

        demand = calc_demand(series, config)
        report = to_demand_report(demand)

        result.ele_max_kw = demand.max_demand
        result.ele_peak_time = str(
            demand.peak_timestamp
        )

        result.monthly_max = report.monthly_max
        result.daily_max = report.daily_max

    if result.original_max_kw > 0 and result.ele_max_kw > 0:
        result.delta_kw = (
            result.ele_max_kw - result.original_max_kw
        )

        result.delta_pct = (
            result.delta_kw
            / result.original_max_kw
            * 100
        )

        if abs(result.delta_pct) < 0.5:
            result.agreement = "✓ 一致"
        elif abs(result.delta_pct) < 1.0:
            result.agreement = "偏差 < 1%"
        else:
            result.agreement = (
                f"偏差 {result.delta_pct:.1f}%"
            )

    elif result.ele_max_kw > 0:
        result.agreement = "原有算法无结果"
    elif result.original_max_kw > 0:
        result.agreement = "ele-trading 算法无结果(需 pandas)"
    else:
        result.agreement = "无数据"

    return result


def format_demand_comparison(
    result: DemandCompareResult,
) -> str:
    lines = [
        "═══ 需量算法对比 ═══",
        "",
        f"原有算法 (numpy): {result.original_max_kw:.1f} kW",
        f"ele-trading (pandas): {result.ele_max_kw:.1f} kW",
        (
            f"差值: {result.delta_kw:+.1f} kW "
            f"({result.delta_pct:+.1f}%)"
        ),
        f"结论: {result.agreement}",
    ]

    if result.ele_peak_time:
        lines.append(
            f"峰值时刻: {result.ele_peak_time}"
        )

    if result.monthly_max and len(result.monthly_max) <= 6:
        lines.extend([
            "",
            "月度最大需量 (ele-trading):",
        ])

        for month, value in list(
            result.monthly_max.items()
        )[:6]:
            lines.append(
                f"  {month}: {value:.1f} kW"
            )

    return "\n".join(lines)
