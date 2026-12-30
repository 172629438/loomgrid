# -*- coding: utf-8 -*-
from __future__ import annotations

import io
import threading


# v0.6.1 P-opt-5：旧实现对每张图 mpl.rc_context(...)（改全局 rcParams）外加一把全局
# _DRAW_LOCK，把 2 线程池串行化。现在改成进程内一次性设全局 rcParams（不再还原），
# 去掉锁后两个槽能真正并行。matplotlib 的 font_manager / Figure+Agg 读路径是线程安全的。
_RC_LOCK = threading.Lock()
_RC_READY = False


def _ensure_rc(font_name: str) -> None:
    global _RC_READY
    if _RC_READY:
        return
    with _RC_LOCK:
        if _RC_READY:
            return
        import matplotlib as mpl

        mpl.rcParams["font.sans-serif"] = [font_name]
        mpl.rcParams["axes.unicode_minus"] = False
        _RC_READY = True


def render_group(
    *,
    api,
    summary,
    provider,
    options,
    multiplier,
    billing,
    periods,
    title,
    cancelled,
    provider_lock,
):
    import numpy as np
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg

    if cancelled.is_set():
        return None

    with provider_lock:
        data = provider.get_group_data(summary)

        if not data:
            message = provider.get_load_error(summary)
            raise ValueError(
                f"无法加载数据: {message}\n"
                f"文件:{summary.file_path}\n"
                f"工作表:{summary.sheet_name}\n"
                f"月份:{summary.month_str}"
            )

        dates = list(data.get("date_labels", []))
        times = list(data["time_labels"])
        load_array = np.array(data["load_array"]) * multiplier

        ctx = {
            "year_month": data.get("month_str", ""),
            "table_no": data.get("table_no", ""),
            "asset": data.get("asset", ""),
            "sheet": data.get("sheet", ""),
        }

    if cancelled.is_set():
        return None

    if load_array.ndim != 2 or load_array.size == 0:
        raise ValueError(f"数据形状异常 {load_array.shape}")

    _ensure_rc(api._get_cached_font())

    if cancelled.is_set():
        return None

    opts = api.PlotOptions(
        fit_types=[],
        **options,
    )

    fig = Figure(figsize=(10, 6), dpi=100)
    FigureCanvasAgg(fig)

    try:
        ax = fig.add_subplot(111)

        if options["dark_theme"]:
            fig.patch.set_facecolor("#1e1e1e")
            ax.set_facecolor("#2e2e2e")

        plot_title = (
            api.parse_title_template(title, ctx)
            if title else api.generate_default_title(ctx)
        )

        api._draw_curves_core(
            ax,
            dates,
            load_array,
            times,
            plot_title,
            opts.to_dict(),
            billing,
            periods,
        )

        if cancelled.is_set():
            return None

        fig.tight_layout()

        with io.BytesIO() as buffer:
            fig.savefig(buffer, format="png", dpi=100)
            png = buffer.getvalue()

        if cancelled.is_set():
            return None

        return png, dates

    finally:
        fig.clear()

def calculate_peaks(summaries, provider, multipliers, provider_lock):
    import numpy as np

    result = {}

    for idx, multiplier in multipliers.items():
        with provider_lock:
            data = provider.get_group_data(summaries[idx])

            if not data:
                continue

            array = np.array(data["load_array"]) * multiplier

        if array.size == 0:
            continue

        # 不改为 max(0, ...)，也不擅自取绝对值。
        result[idx] = float(np.nanmax(array))

    return result


def export_midwide(summary, provider, output_dir, provider_lock):
    import os
    import pandas as pd

    from plotting.curves import _reserve_output_path
    from plotting.naming import _sanitize_name

    with provider_lock:
        data = provider.get_group_data(summary)

        if not data:
            raise ValueError("当前分组无有效数据")

        frame = pd.DataFrame(
            data["load_array"],
            index=data["date_labels"],
            columns=data["time_labels"],
        ).copy()

    os.makedirs(output_dir, exist_ok=True)

    # 与 services.export.export_midwide 同款：资产名消毒 + 原子占位防覆盖。
    month = str(summary.month_str or "").replace("-", "")
    asset = _sanitize_name(summary.asset_value or "未命名")

    path = os.path.join(
        output_dir,
        f"中间宽表_{asset}_{month}.xlsx",
    )
    path, reserve_error = _reserve_output_path(path)

    if reserve_error or path is None:
        raise OSError(reserve_error or "无法占用中间宽表文件名")

    frame.index.name = "日期"

    try:
        frame.to_excel(path)
    except Exception:
        try:
            os.remove(path)
        except OSError:
            pass
        raise

    return path
