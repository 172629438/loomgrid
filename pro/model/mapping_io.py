"""列名读取、样本读取和示例数据。无 Qt 依赖。"""

from __future__ import annotations

import logging
import os

from pro.model.mapping import (
    MappingError,
    normalized_options,
)


log = logging.getLogger(__name__)


SAMPLE_SPECS = {
    "long": {
        "name": "示例_长表.xlsx",
        "desc": (
            "一行一个时刻；日期与时间合并在「采集时间」一列；"
            "负荷列是功率（kW）"
        ),
    },
    "wide": {
        "name": "示例_宽表.xlsx",
        "desc": (
            "一行一天；列名是 00:00 / 00:15 … 23:45；"
            "单元格是功率（kW）"
        ),
    },
    "accumulated": {
        "name": "示例_正向有功示数表.xlsx",
        "desc": (
            "日期与时间分两列；负荷列是累计电度（kWh），"
            "程序自动差分为功率"
        ),
    },
    "wide_transposed": {
        "name": "示例_转置宽表.xlsx",
        "desc": (
            "第一列是时刻 00:00 / 00:15 … 23:45；列名是日期，"
            "单元格是功率（kW）"
        ),
    },
}


def _read_sample(fp, sheet, options):
    import pandas as pd
    from core import ingest

    hrow = options["header_row"]
    encoding = options["encoding"]
    delimiter = options["delimiter"]

    if fp.lower().endswith(".csv"):
        if encoding == "auto":
            encoding = ingest._detect_enc(fp)

        df = pd.read_csv(
            fp,
            encoding=encoding,
            sep=delimiter,
            nrows=100,
            header=hrow,
        )
    else:
        actual_sheet = (
            0 if sheet in (None, "", "CSV文件") else sheet
        )

        df = ingest._safe_read_excel(
            fp,
            sheet=actual_sheet,
            nrows=100,
            header=hrow,
        )

    df.columns = [str(c) for c in df.columns]

    return df


def _display_value(value):
    import pandas as pd

    if value is None:
        return ""

    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass

    return str(value)


def _type_name(series):
    from pandas.api import types as pt

    dtype = series.dtype

    if pt.is_bool_dtype(dtype):
        return "布尔"

    if pt.is_datetime64_any_dtype(dtype):
        return "日期时间"

    if pt.is_integer_dtype(dtype):
        return "整数"

    if pt.is_float_dtype(dtype):
        return "数值"

    if pt.is_timedelta64_dtype(dtype):
        return "时间间隔"

    if series.dropna().empty:
        return "空"

    inferred = pt.infer_dtype(series, skipna=True)

    return {
        "date": "日期",
        "datetime": "日期时间",
        "datetime64": "日期时间",
        "time": "时间",
        "integer": "整数",
        "floating": "数值",
        "mixed-integer-float": "数值",
        "boolean": "布尔",
        "string": "文本",
        "unicode": "文本",
        "empty": "空",
    }.get(inferred, "混合")


def preview_rows(columns, sample):
    rows = []

    for index, name in enumerate(columns):
        values = ["", "", ""]
        dtype = "未知"

        if sample is not None and name in sample.columns:
            try:
                series = sample[name]

                if getattr(series, "ndim", 1) == 2:
                    series = series.iloc[:, 0]

                dtype = _type_name(series)

                for i in range(min(3, len(series))):
                    values[i] = _display_value(series.iloc[i])

            except Exception:
                log.debug(
                    "构建列样例失败：%s",
                    name,
                    exc_info=True,
                )

        rows.append({
            "number": index + 1,
            "name": name,
            "sample1": values[0],
            "sample2": values[1],
            "sample3": values[2],
            "dtype": dtype,
        })

    return rows


def _plain(value):
    """将 numpy 标量等转换为 Qt 可接受的基本类型。"""

    if value is None:
        return None

    if isinstance(value, dict):
        return {
            str(k): _plain(v)
            for k, v in value.items()
        }

    if isinstance(value, (tuple, list, set)):
        return [_plain(v) for v in value]

    if isinstance(value, (str, bool, int, float)):
        return value

    if hasattr(value, "tolist"):
        return _plain(value.tolist())

    if hasattr(value, "item"):
        return _plain(value.item())

    return str(value)


def read_mapping_page(fp, sheet, options):
    """供后台线程调用；不返回 DataFrame 到 QML。"""

    from core import ingest

    options = normalized_options(**options)

    is_csv = fp.lower().endswith(".csv")

    actual_sheet = (
        None if is_csv or sheet == "CSV文件" else sheet
    )

    columns = ingest.get_columns_fast(
        fp,
        actual_sheet,
        options["header_row"],
        options["encoding"],
        options["delimiter"],
    )

    columns = [
        str(c) for c in (
            columns if columns is not None else []
        )
    ]

    if not columns:
        raise MappingError("未能识别任何列名。")

    sample = None
    sample_warning = ""

    try:
        sample = _read_sample(fp, sheet, options)
    except Exception:
        log.debug("读取映射样本失败", exc_info=True)
        sample_warning = "样本读取失败，智能识别已降级为列名识别。"

    try:
        smart = ingest._smart_classify_columns(
            columns,
            sample,
        )
    except Exception:
        log.debug("智能分类失败", exc_info=True)
        smart = {}

    return {
        "columns": columns,
        "rows": preview_rows(columns, sample),
        "smart": _plain(smart or {}),
        "sample_warning": sample_warning,
        "options": options,
        "sample_count": len(sample) if sample is not None else 0,
    }


def build_sample_frame(kind):
    """与旧版 _build_sample_frame 的数据口径保持一致。"""

    import numpy as np
    import pandas as pd

    if kind not in SAMPLE_SPECS:
        raise MappingError("未知示例格式。")

    base = np.array([
        180
        + 40 * np.exp(-((h - 3) ** 2) / 2)
        + 320 * np.exp(-((h - 10) ** 2) / 6)
        + 300 * np.exp(-((h - 15) ** 2) / 6)
        + 60 * np.sin(h / 2.0)
        for h in np.arange(0, 24, 0.25)
    ])

    days = ["2026-07-01", "2026-07-02"]

    if kind == "long":
        rows = []

        for day in days:
            for i, value in enumerate(base):
                minute = i * 15

                rows.append({
                    "采集时间": (
                        f"{day} "
                        f"{minute // 60:02d}:{minute % 60:02d}"
                    ),
                    "赵钢1#线十总降213#总有功": round(
                        float(value),
                        2,
                    ),
                })

        return pd.DataFrame(rows)

    if kind == "wide":
        cols = {
            f"{(i * 15) // 60:02d}:{(i * 15) % 60:02d}":
                round(float(value), 2)
            for i, value in enumerate(base)
        }

        df = pd.DataFrame([cols, cols])
        df.insert(0, "日期", days)

        return df

    if kind == "wide_transposed":
        # 转置宽表：第一列是时刻，列名是日期（walkthrough #19 示例）
        df = pd.DataFrame({
            "时刻": [
                f"{(i * 15) // 60:02d}:{(i * 15) % 60:02d}"
                for i in range(len(base))
            ],
        })

        for day in days:
            df[day] = [round(float(value), 2) for value in base]

        return df

    rows = []

    for day in days:
        acc = 0.0

        for i, value in enumerate(base):
            minute = i * 15

            rows.append({
                "采集日期": day,
                "采集时间": (
                    f"{minute // 60:02d}:{minute % 60:02d}"
                ),
                "正向有功电度": round(acc, 3),
            })

            acc += float(value) * 0.25

    return pd.DataFrame(rows)


def write_sample(kind, sample_dir):
    if kind not in SAMPLE_SPECS:
        raise MappingError("未知示例格式。")

    spec = SAMPLE_SPECS[kind]

    os.makedirs(sample_dir, exist_ok=True)

    path = os.path.join(sample_dir, spec["name"])

    frame = build_sample_frame(kind)
    frame.to_excel(path, index=False)

    return {
        "path": os.path.abspath(path),
        "description": spec["desc"],
        "rows": len(frame),
        "columns": len(frame.columns),
    }
