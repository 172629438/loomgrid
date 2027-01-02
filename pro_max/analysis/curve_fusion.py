"""负荷曲线精度转换、源数据读取、日期补年与双曲线融合。"""

from __future__ import annotations

import re

import numpy as np


STANDARD_RESOLUTIONS = (5, 15, 30, 60)


def _parse_min(value) -> int:
    """解析 HH:MM 时间标签，兼容 HH:MM:SS。"""
    parts = str(value).strip().split(":")

    if len(parts) < 2:
        raise ValueError(f"无法解析时间标签: {value!r}")

    return int(parts[0]) * 60 + int(parts[1])


def _infer_data_resolution(time_labels):
    """根据正时间差的中位数推断数据精度，单位分钟。"""
    if len(time_labels) < 2:
        return 60

    hours = np.array([
        _parse_min(t) / 60.0
        for t in time_labels
    ])

    diffs = np.diff(hours)

    if not np.any(diffs > 0):
        return 60

    minutes = float(
        np.median(diffs[diffs > 0]) * 60.0
    )

    return min(
        STANDARD_RESOLUTIONS,
        key=lambda r: abs(r - minutes),
    )


def resample_load_data(
    load_array,
    time_labels,
    target_minutes,
    method="auto",
):
    """负荷精度转换，保留 Ultra v3.2.10 的返回及边界口径。

    降采样：
        auto / mean / max / min / first

    升采样：
        auto / linear / cubic / forward

    返回：
        (new_load_array, new_time_labels)
    """
    arr = np.asarray(load_array, dtype=np.float64)
    n_days, n_points = arr.shape

    if n_points < 2:
        return arr, time_labels

    current_minutes = _infer_data_resolution(time_labels)

    if abs(current_minutes - target_minutes) < 0.5:
        return arr, time_labels

    n_target = int(24 * 60 / target_minutes)

    new_hours = np.linspace(
        0,
        24,
        n_target,
        endpoint=False,
    )

    # v3.2.31fix: 原式用 int((h-int(h))*60) 截断浮点，5 分钟分辨率出现 00:24/00:34。
    # 改按整数分钟生成标签（与 _uniform_time_labels 对齐）。
    new_labels = [
        f"{int(round(i * target_minutes)) // 60:02d}:{int(round(i * target_minutes)) % 60:02d}"
        for i in range(n_target)
    ]

    if target_minutes > current_minutes:
        # 降采样。
        ratio = int(
            target_minutes / current_minutes + 0.5
        )

        reducers = {
            "auto": np.nanmean,
            "mean": np.nanmean,
            "max": np.nanmax,
            "min": np.nanmin,
        }

        reducer = reducers.get(method)

        if reducer is not None:
            new_arr = np.zeros((n_days, n_target))

            for i in range(n_target):
                start = i * ratio
                end = min(
                    (i + 1) * ratio,
                    n_points,
                )

                if end > start:
                    new_arr[:, i] = reducer(
                        arr[:, start:end],
                        axis=1,
                    )
                elif start < n_points:
                    new_arr[:, i] = arr[:, start]

            return new_arr, new_labels

        if method == "first":
            indices = np.arange(
                0,
                n_points,
                ratio,
            )[:n_target]

            return (
                arr[:, indices],
                new_labels[:len(indices)],
            )

    else:
        # 升采样。
        old_hours = np.array([
            _parse_min(t) / 60.0
            for t in time_labels
        ])

        if method in ("auto", "linear"):
            new_arr = np.zeros((n_days, n_target))

            for d in range(n_days):
                new_arr[d, :] = np.interp(
                    new_hours,
                    old_hours,
                    arr[d, :],
                    left=arr[d, 0],
                    right=arr[d, -1],
                )

            return new_arr, new_labels

        if method == "cubic":
            try:
                from scipy.interpolate import CubicSpline

                new_arr = np.zeros((n_days, n_target))

                for d in range(n_days):
                    valid = ~np.isnan(arr[d, :])

                    if valid.sum() >= 4:
                        cs = CubicSpline(
                            old_hours[valid],
                            arr[d, valid],
                            bc_type="natural",
                            extrapolate=True,
                        )
                        new_arr[d, :] = cs(new_hours)
                    else:
                        new_arr[d, :] = np.interp(
                            new_hours,
                            old_hours,
                            arr[d, :],
                            left=arr[d, 0],
                            right=arr[d, -1],
                        )

                return np.clip(new_arr, 0, None), new_labels

            except ImportError:
                # Ultra 实际行为：继续落入函数末尾，返回原数据。
                pass

        elif method == "forward":
            new_arr = np.zeros((n_days, n_target))

            for d in range(n_days):
                for i, h in enumerate(new_hours):
                    idx = np.searchsorted(
                        old_hours,
                        h,
                        side="right",
                    ) - 1

                    idx = max(
                        0,
                        min(idx, n_points - 1),
                    )

                    new_arr[d, i] = arr[d, idx]

            return new_arr, new_labels

    return arr, time_labels


def _date_has_year(sample: str) -> bool:
    """旧年份识别正则：匹配独立的 19xx、20xx 数字段。"""
    year_patterns = [
        r"\b(20\d{2})\b",
        r"\b(19\d{2})\b",
    ]

    for pat in year_patterns:
        if re.search(pat, str(sample)):
            return True

    return False


def _extract_year(sample: str) -> int:
    """旧提取口径：仅提取独立 20xx，失败返回 0。"""
    m = re.search(
        r"\b(20\d{2})\b",
        str(sample),
    )

    return int(m.group(1)) if m else 0


def _patch_date_year(labels: list, year: int) -> list:
    """给 MM-DD、MM/DD、M月D日 等日期补年份。"""
    patched = []

    for label in labels:
        s = str(label).strip()

        if _date_has_year(s):
            patched.append(s)
            continue

        m = re.match(
            r"(\d{1,2})[-/](\d{1,2})",
            s,
        )

        if m:
            patched.append(
                f"{year}-{m.group(1).zfill(2)}"
                f"-{m.group(2).zfill(2)}"
            )
            continue

        m2 = re.match(
            r"(\d{1,2})月(\d{1,2})日?",
            s,
        )

        if m2:
            patched.append(
                f"{year}-{m2.group(1).zfill(2)}"
                f"-{m2.group(2).zfill(2)}"
            )
        else:
            patched.append(s)

    return patched


def _uniform_time_labels(n_points: int) -> list[str]:
    """源 B 全量加载的标准时间标签口径。"""
    return [
        (
            f"{i * 24 * 60 // n_points // 60:02d}:"
            f"{i * 24 * 60 // n_points % 60:02d}"
        )
        for i in range(n_points)
    ]


def _load_raw_for_fusion(
    fp,
    sheet,
    mapping,
    is_csv,
    enc,
    time_points,
    month_hint,
):
    """直接加载源 B 全量数据，不依赖 GroupSummary 或月份匹配。

    返回：
        (data_dict, None)
        (None, error_message)

    month_hint 保留旧接口参数；原算法不使用该值。
    """
    import pandas as pd

    delimiter = mapping.get("delimiter", ",")
    hrow = mapping.get("header_row", 0)

    if is_csv:
        df = pd.read_csv(
            fp,
            header=hrow,
            encoding=enc or "utf-8",
            delimiter=(
                delimiter
                if delimiter != "auto"
                else None
            ),
            keep_default_na=False,
        )
    else:
        df = pd.read_excel(
            fp,
            sheet_name=sheet,
            header=hrow,
        )

    date_col = str(mapping.get("date_col", ""))
    time_col = mapping.get("time_col")
    asset_col = mapping.get("asset_col")

    load_col_raw = mapping.get("load_col", "")
    fmt = mapping.get("format_type", "long")

    # 原 load_col 支持列名列表、逗号分隔列名、
    # 逗号分隔的纯数字列索引。
    if isinstance(load_col_raw, list):
        load_cols = [
            str(c)
            for c in load_col_raw
            if str(c) not in ("", "nan")
        ]

    elif isinstance(load_col_raw, str):
        parts = [
            c.strip()
            for c in load_col_raw.split(",")
            if c.strip()
        ]

        if parts and all(p.isdigit() for p in parts):
            idxs = [
                int(p)
                for p in parts
                if 0 <= int(p) < len(df.columns)
            ]

            load_cols = (
                [df.columns[i] for i in idxs]
                if idxs
                else []
            )
        else:
            load_cols = [
                c
                for c in parts
                if c in df.columns
            ]
    else:
        load_cols = []

    if not load_cols:
        # 回退：取所有数值列，排除日期、时间和资产列。
        num_cols = (
            df.select_dtypes(include=np.number)
            .columns
            .tolist()
        )

        skip = {
            str(date_col),
            str(time_col) if time_col else "",
            str(asset_col) if asset_col else "",
        }

        load_cols = [
            c
            for c in num_cols
            if str(c) not in skip
        ]

        if time_points and len(load_cols) > time_points:
            load_cols = load_cols[:time_points]

    if not load_cols:
        return None, "未找到有效负荷数据列"

    arr = (
        df[load_cols]
        .apply(pd.to_numeric, errors="coerce")
        .values
        .astype(np.float64)
    )

    if fmt in ("wide", "wide_transposed", "accumulated"):
        if date_col and date_col in df.columns:
            date_labels = df[date_col].astype(str).tolist()
        else:
            date_labels = [
                str(i)
                for i in range(len(arr))
            ]

        n_pts = arr.shape[1]

        return {
            "load_array": arr,
            "time_labels": _uniform_time_labels(n_pts),
            "date_labels": date_labels,
        }, None

    # 长表：首个负荷列按日期分组，组内保持源行顺序。
    if arr.ndim == 1:
        arr = arr.reshape(-1, 1)

    if not date_col or date_col not in df.columns:
        return None, f"未找到日期列 '{date_col}'"

    date_series = df[date_col].astype(str)

    sample = (
        str(date_series.iloc[0])
        if len(date_series) > 0
        else ""
    )

    has_time = bool(
        re.search(r"\d{1,2}:\d{2}", sample)
    )

    if has_time:
        date_keys = date_series.str.replace(
            r"\s+\d{1,2}:\d{2}.*$",
            "",
            regex=True,
        )
    else:
        date_keys = date_series

    groups = date_keys.groupby(date_keys)
    all_dates = list(groups.groups.keys())

    max_pts = max(
        len(groups.get_group(d).index)
        for d in all_dates
    )

    result = np.full(
        (len(all_dates), max_pts),
        np.nan,
    )

    for i, d in enumerate(all_dates):
        idx = groups.groups[d]
        vals = arr[idx, 0][:max_pts]
        result[i, :len(vals)] = vals

    return {
        "load_array": result,
        "time_labels": _uniform_time_labels(max_pts),
        "date_labels": all_dates,
    }, None


def _slice_to_month(
    data,
    month_str,
    is_raw_b=False,
):
    """切片指定月份。

    目标月份没有匹配行时返回空结果（0 行），不再回退为全量数据——
    回退全量会让下游把别的月份（B 的第 1 行起）当成目标月去融合。
    is_raw_b 仅为兼容旧签名保留：带年份（YYYY-MM-DD）与无年份（MM-DD）
    的标签都由 _month_of 统一解析，不再用 d[:2] 硬截。
    """
    if data is None or "date_labels" not in data:
        return data

    date_labels = data.get("date_labels", [])
    load_array = np.asarray(
        data.get("load_array", [])
    )

    if len(date_labels) == 0 or load_array.size == 0:
        return data

    match = re.search(r"(\d{1,2})\s*$", str(month_str).strip())

    if match is None:
        target_month = None
    else:
        target_month = int(match.group(1))

    def _month_of(label):
        text = str(label).strip()
        m = re.match(r"^\d{4}[\-/.]?(\d{1,2})", text) or re.match(
            r"^(\d{1,2})[\-/.]", text
        )
        if m is None:
            return None
        try:
            return int(m.group(1))
        except ValueError:
            return None

    indices = [
        i
        for i, label in enumerate(date_labels)
        if target_month is not None and _month_of(label) == target_month
    ]

    result = dict(data)
    result["load_array"] = load_array[indices]
    result["date_labels"] = [
        date_labels[i]
        for i in indices
    ]

    return result


def fuse_load_curves(
    curve_a,
    labels_a,
    curve_b,
    labels_b,
    mode="add",
    weight=0.5,
):
    """负荷曲线融合：叠加、相减、加权。

    当精度不同，统一升采样到两者中更高的精度。
    不裁剪负值，不根据日期自动对齐。
    """
    a_arr = np.asarray(curve_a, dtype=np.float64)
    b_arr = np.asarray(curve_b, dtype=np.float64)

    res_a = _infer_data_resolution(labels_a)
    res_b = _infer_data_resolution(labels_b)

    if res_a != res_b:
        target = min(res_a, res_b)

        a_arr, labels_a = resample_load_data(
            a_arr,
            labels_a,
            target,
        )

        b_arr, labels_b = resample_load_data(
            b_arr,
            labels_b,
            target,
        )

    n_pts = min(
        a_arr.shape[1],
        b_arr.shape[1],
    )

    n_days = min(
        a_arr.shape[0],
        b_arr.shape[0],
    )

    a = a_arr[:n_days, :n_pts]
    b = b_arr[:n_days, :n_pts]

    labels = (
        labels_a[:n_pts]
        if len(labels_a) >= n_pts
        else labels_a
    )

    if mode == "add":
        result = a + b
        label = "叠加"

    elif mode == "subtract":
        result = a - b
        label = "相减"

    elif mode == "weighted":
        w = max(0.0, min(1.0, weight))
        result = a * w + b * (1.0 - w)
        label = f"加权({w:.0%}/{1 - w:.0%})"

    else:
        return None, None, {
            "error": f"未知融合模式: {mode}",
        }

    if mode == "subtract" and np.allclose(result, 0):
        label = "相减(全零—A=B)"

    meta = {
        "mode": mode,
        "label": label,
        "n_days": n_days,
        "n_points": n_pts,
        # 旧口径：记录源 A 原始精度，而非实际目标精度。
        "resolution": res_a,
        "source_days_a": a_arr.shape[0],
        "source_days_b": b_arr.shape[0],
    }

    return result, labels, meta


# 无下划线入口供新 UI、服务调用；原函数名继续保留。
infer_data_resolution = _infer_data_resolution
date_has_year = _date_has_year
extract_year = _extract_year
patch_date_year = _patch_date_year
load_raw_for_fusion = _load_raw_for_fusion
slice_to_month = _slice_to_month


__all__ = [
    "STANDARD_RESOLUTIONS",
    "resample_load_data",
    "fuse_load_curves",
    "infer_data_resolution",
    "date_has_year",
    "extract_year",
    "patch_date_year",
    "load_raw_for_fusion",
    "slice_to_month",
    "_infer_data_resolution",
    "_date_has_year",
    "_extract_year",
    "_patch_date_year",
    "_load_raw_for_fusion",
    "_slice_to_month",
]
