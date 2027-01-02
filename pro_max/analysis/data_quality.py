"""Ultra v3.2.10 数据质量筛查、异常日清洗及负荷诊断。"""

from __future__ import annotations

import logging

import numpy as np


log = logging.getLogger(__name__)


def _screen_load_data_quality(data_dict):
    """逐时刻 IQR 筛查；IQR=0 时回退 MAD 和绝对偏差保护。"""
    if data_dict is None or "load_array" not in data_dict:
        return data_dict

    arr = np.array(
        data_dict["load_array"],
        dtype=np.float64,
        copy=True,
    )

    if arr.ndim != 2 or arr.shape[0] < 3:
        return data_dict

    anomaly_count = 0

    for j in range(arr.shape[1]):
        col = arr[:, j]
        valid = ~np.isnan(col)

        if valid.sum() < 3:
            continue

        values = col[valid]
        q1 = np.percentile(values, 25)
        q3 = np.percentile(values, 75)
        iqr = q3 - q1

        if iqr <= 0:
            med = np.median(values)
            mad = np.median(np.abs(values - med))

            if mad <= 0:
                diff = np.abs(col - med)
                med_abs = max(abs(med), 1.0)
                outlier_mask = (diff / med_abs > 3.0) & (diff > 1.0)

                if outlier_mask.any():
                    col[outlier_mask] = med
                    anomaly_count += int(outlier_mask.sum())

                continue

            lower = med - 10.0 * mad
            upper = med + 10.0 * mad
        else:
            lower = q1 - 3.0 * iqr
            upper = q3 + 3.0 * iqr

        outlier_mask = (col < lower) | (col > upper)

        if outlier_mask.any():
            col[outlier_mask] = np.median(values)
            anomaly_count += int(outlier_mask.sum())

    if anomaly_count > 0:
        data_dict["load_array"] = arr
        log.warning(
            "数据质量筛查: 检测到 %d 个极端异常值,已用中位数替换",
            anomaly_count,
        )

    return data_dict


def _clean_asset_data_mad(
    monthly_data,
    mad_threshold=3.0,
    mode="replace",
):
    """全资产中位典型日 + RMS 距离 + MAD 整日异常检测。"""
    empty_stats = {
        "total_days": 0,
        "removed_days": 0,
        "removed_per_month": {},
    }

    if not monthly_data:
        return {}, empty_stats

    max_points = max(
        np.asarray(data["load_array"]).shape[1]
        for data in monthly_data.values()
    )

    all_curves = []
    curve_registry = {}

    for month, data in monthly_data.items():
        arr = np.asarray(data["load_array"])

        if arr.ndim != 2 or arr.shape[0] == 0:
            continue

        if arr.shape[1] < max_points:
            old_hours = np.linspace(0, 24, arr.shape[1])
            new_hours = np.linspace(0, 24, max_points)

            padded = np.zeros((arr.shape[0], max_points))

            for i in range(arr.shape[0]):
                padded[i] = np.interp(
                    new_hours,
                    old_hours,
                    arr[i],
                    left=arr[i, 0],
                    right=arr[i, -1],
                )

            arr = padded

        start = len(all_curves)
        curve_registry[month] = range(start, start + len(arr))
        all_curves.extend(arr)

    total_days = len(all_curves)
    empty_stats["total_days"] = total_days

    if total_days < 5:
        log.warning(
            "数据清洗: 仅 %d 天数据,不足以进行可靠的异常检测(至少需 5 天)",
            total_days,
        )
        return dict(monthly_data), empty_stats

    matrix = np.asarray(all_curves)
    median_curve = np.nanmedian(matrix, axis=0)

    distances = np.zeros(total_days)

    for i in range(total_days):
        diff = matrix[i] - median_curve
        distances[i] = np.sqrt(np.nanmean(diff * diff))

    med_dist = np.median(distances)
    mad_dist = np.median(np.abs(distances - med_dist))

    if mad_dist <= 0:
        mad_dist = np.std(distances) * 0.6745

    if mad_dist <= 0:
        return dict(monthly_data), empty_stats

    threshold = med_dist + mad_threshold * mad_dist
    outlier_mask = distances > threshold
    removed_days = int(outlier_mask.sum())

    if removed_days == 0:
        return dict(monthly_data), empty_stats

    cleaned_data = {}
    removed_per_month = {}

    for month, data in monthly_data.items():
        arr = np.asarray(data["load_array"])
        indices = curve_registry.get(month)

        if arr.ndim != 2 or not len(arr) or not indices:
            cleaned_data[month] = data
            continue

        clean_arr = []
        clean_dates = []
        month_removed = 0

        for local_d, global_idx in enumerate(indices):
            if outlier_mask[global_idx]:
                month_removed += 1

                if mode != "replace":
                    continue

                # v3.2.31fix: median_curve 是 max_points 曲线；低分辨率月不能截前 n 点
                # （24 点月拿到 00:00–06:00 的上升段 → 日均 +49% 的假曲线），按 0..24 插值。
                n_pts = arr.shape[1]
                if n_pts == len(median_curve):
                    fill_curve = median_curve
                else:
                    fill_curve = np.interp(
                        np.linspace(0, 24, n_pts),
                        np.linspace(0, 24, len(median_curve)),
                        median_curve,
                    )
                clean_arr.append(fill_curve)
            else:
                clean_arr.append(arr[local_d])

            clean_dates.append(
                data["date_labels"][local_d]
                if "date_labels" in data
                else f"day_{local_d}"
            )

        removed_per_month[month] = month_removed

        if clean_arr:
            new_data = dict(data)
            new_data["load_array"] = np.asarray(clean_arr)
            new_data["date_labels"] = clean_dates
            cleaned_data[month] = new_data
        else:
            # Ultra 旧行为：整个月全部被排除时保留原月。
            cleaned_data[month] = data

    stats = {
        "total_days": total_days,
        "removed_days": removed_days,
        "removed_per_month": removed_per_month,
        "threshold": float(threshold),
        "median_distance": float(med_dist),
        "mad": float(mad_dist),
    }

    log.info(
        "数据清洗完成: %d/%d 天被标记为异常 "
        "(MAD阈值=%s, 距离阈值=%.2f)",
        removed_days,
        total_days,
        mad_threshold,
        threshold,
    )

    return cleaned_data, stats


def _assess_data_completeness(monthly_data):
    """Ultra 完整性口径：固定 365 天分母，不按自然年去重。"""
    if not monthly_data:
        return {
            "total_days": 0,
            "missing_days": 0,
            "coverage": 0,
            "resolution": "未知",
            "issues": [],
        }

    all_dates = []
    resolution = None

    for data in monthly_data.values():
        labels = data.get("time_labels", [])

        if labels:
            try:
                pts = len(labels)
                res = 1440 / pts if pts > 0 else 0
                resolution = f"{int(res)}分钟 ({pts}点/天)"
            except (ZeroDivisionError, ValueError, TypeError):
                log.debug("无法计算时间分辨率", exc_info=True)

        all_dates.extend(data.get("date_labels", []))

    total = len(all_dates)

    if total == 0:
        return {
            "total_days": 0,
            "missing_days": 0,
            "coverage": 0,
            "resolution": resolution or "未知",
            "issues": ["无日期数据"],
        }

    issues = []

    if total < 30:
        issues.append(f"数据仅{total}天,建议>=180天")

    if resolution and "60" in str(resolution):
        issues.append("采样间隔60分钟,15分钟级峰值可能被低估15~25%")

    coverage = min(total / 365.0 * 100, 100.0)

    return {
        "total_days": total,
        "missing_days": max(365 - total, 0),
        "coverage": round(coverage, 1),
        "resolution": resolution or "未知",
        "issues": issues,
    }


def _iter_valid_days(monthly_data, min_points=1):
    for month, data in monthly_data.items():
        arr = np.asarray(data.get("load_array", []))

        if arr.ndim != 2 or not len(arr):
            continue

        dates = data.get("date_labels", [])

        for i, row in enumerate(arr):
            valid = row[~np.isnan(row)]

            if len(valid) < min_points:
                continue

            yield month, i, dates, valid


def _classify_consumer_type(monthly_data):
    """基于日负荷率分型，峰谷差率作为辅助输出。"""
    unknown = {
        "type": "未知",
        "load_factor": 0,
        "peak_valley_ratio": 0,
        "confidence": "低",
    }

    if not monthly_data:
        return unknown

    all_lf = []
    all_pvr = []

    for _, _, _, valid in _iter_valid_days(monthly_data, 3):
        peak = np.max(valid)

        if peak <= 0:
            continue

        all_lf.append(np.mean(valid) / peak)
        all_pvr.append((peak - np.min(valid)) / peak)

    if not all_lf:
        return unknown

    avg_lf = float(np.mean(all_lf))
    avg_pvr = float(np.mean(all_pvr))

    if avg_lf > 0.85:
        ctype = "连续生产型"
    elif avg_lf > 0.60:
        ctype = "双班制"
    elif avg_lf > 0.35:
        ctype = "单班制/商业型"
    else:
        ctype = "间歇型/低负载率"

    n_days = len(all_lf)
    confidence = "高" if n_days >= 30 else "中" if n_days >= 10 else "低"

    return {
        "type": ctype,
        "load_factor": round(avg_lf, 3),
        "peak_valley_ratio": round(avg_pvr, 3),
        "sample_days": n_days,
        "confidence": confidence,
    }


def _extreme_day_analysis(monthly_data):
    """Top-5 高负荷日、低谷日。"""
    high = []
    low = []

    for month, i, dates, valid in _iter_valid_days(monthly_data, 3):
        date_str = str(dates[i]) if i < len(dates) else f"{month}_d{i}"

        high.append((float(np.max(valid)), date_str))
        low.append((float(np.min(valid)), date_str))

    high.sort(key=lambda item: -item[0])
    low.sort(key=lambda item: item[0])

    return {
        "top_high": high[:5],
        "top_low": low[:5],
    }


def _analyze_demand_characteristics(
    monthly_data,
    transformer_capacity=None,
):
    """日峰值序列的最大值、P95 及削减潜力。"""
    all_peaks = [
        float(np.max(valid))
        for _, _, _, valid in _iter_valid_days(monthly_data)
    ]

    if not all_peaks:
        return {
            "max_demand": 0,
            "p95_demand": 0,
            "reducible": 0,
        }

    max_demand = float(np.max(all_peaks))
    p95_demand = float(np.percentile(all_peaks, 95))

    result = {
        "max_demand": round(max_demand, 1),
        "p95_demand": round(p95_demand, 1),
        "reducible": round(max(0, max_demand - p95_demand), 1),
    }

    if transformer_capacity:
        result["utilization"] = round(
            max_demand / transformer_capacity * 100,
            1,
        )

    return result


def _decompose_load_trend(monthly_data):
    """月最大值线性趋势；按月份排序后等间距拟合。"""
    monthly_max = {}

    for month, data in monthly_data.items():
        arr = np.asarray(data.get("load_array", []))

        if arr.ndim != 2 or not len(arr):
            continue

        monthly_max[month] = float(
            np.max([float(np.nanmax(row)) for row in arr])
        )

    months = sorted(monthly_max)

    if len(months) < 3:
        return {"growth_rate": 0, "r_squared": 0}

    x = np.arange(len(months))
    y = np.array([monthly_max[m] for m in months])

    slope, intercept = np.polyfit(x, y, 1)
    y_pred = slope * x + intercept

    ss_res = np.sum((y - y_pred) ** 2)
    ss_tot = np.sum((y - np.mean(y)) ** 2)

    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else 0
    growth = slope / np.mean(y) * 12 * 100 if np.mean(y) > 0 else 0

    return {
        "growth_rate": round(growth, 1),
        "r_squared": round(r2, 3),
    }
