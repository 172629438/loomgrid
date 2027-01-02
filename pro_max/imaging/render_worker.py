"""LoomGrid Pro Max — reusable Agg rendering worker."""

from __future__ import annotations

import gc
import importlib
import io
import logging
import traceback

from concurrent.futures import ProcessPoolExecutor
from contextlib import suppress
from dataclasses import dataclass, field
from multiprocessing import cpu_count

from .performance import (
    CpuPerformanceOptions,
    _win_boost_process_performance,
    limit_math_threads,
)


log = logging.getLogger(__name__)


FONT_FAMILIES = (
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "DejaVu Sans",
)


@dataclass(frozen=True, slots=True)
class RenderWorkerSpec:
    """Only pickle-safe values may be stored in this configuration."""

    draw_module: str
    figsize: tuple[float, float]
    dpi: int

    draw_name: str = "_draw_curves_core"

    cpu: CpuPerformanceOptions = field(
        default_factory=CpuPerformanceOptions
    )


# The following state is process-local.
_SPEC: RenderWorkerSpec | None = None
_PLT = None
_DRAW = None
_FIG = None
_AX = None


def render_worker_count() -> int:
    try:
        count = cpu_count()
    except NotImplementedError:
        count = 1

    return min(4, max(2, count // 2))


def create_render_pool(
    spec: RenderWorkerSpec,
) -> ProcessPoolExecutor:
    return ProcessPoolExecutor(  # type: ignore[call-overload]
        max_workers=render_worker_count(),
        initializer=_init_render_worker,
        initargs=(spec,),
        max_tasks_per_child=50,
    )


def _setup_rcparams(plt) -> None:
    plt.rcParams["font.sans-serif"] = list(FONT_FAMILIES)
    plt.rcParams["axes.unicode_minus"] = False


def _ensure_pyplot():
    global _PLT

    if _PLT is None:
        import matplotlib

        matplotlib.use("Agg")

        import matplotlib.pyplot as plt

        _setup_rcparams(plt)
        _PLT = plt

    return _PLT


def _ensure_draw_core():
    global _DRAW

    if _DRAW is None:
        if _SPEC is None:
            raise RuntimeError("渲染 Worker 尚未初始化")

        module = importlib.import_module(_SPEC.draw_module)
        draw = getattr(module, _SPEC.draw_name)

        if not callable(draw):
            raise TypeError(
                f"{_SPEC.draw_module}.{_SPEC.draw_name} 不可调用"
            )

        _DRAW = draw

    return _DRAW


def _close_render_figure() -> None:
    global _FIG
    global _AX

    if _FIG is not None and _PLT is not None:
        with suppress(Exception):
            _PLT.close(_FIG)

    _FIG = None
    _AX = None


def _init_render_worker(spec: RenderWorkerSpec) -> None:
    """ProcessPoolExecutor initializer.

    Limit math-library threads before importing the drawing module,
    NumPy or matplotlib through this module.
    """
    global _SPEC
    global _DRAW

    limit_math_threads()

    with suppress(Exception):
        _win_boost_process_performance(spec.cpu)

    _close_render_figure()

    _SPEC = spec
    _DRAW = None

    _ensure_pyplot()


def _acquire_figure():
    global _FIG
    global _AX

    if _SPEC is None:
        raise RuntimeError("渲染 Worker 尚未初始化")

    plt = _ensure_pyplot()

    if _FIG is None:
        _FIG, _AX = plt.subplots(
            figsize=_SPEC.figsize,
            dpi=_SPEC.dpi,
        )
    else:
        plt.rcdefaults()
        _setup_rcparams(plt)

        # Reuse the main Figure/Axes while removing auxiliary axes
        # created by a previous drawing operation.
        for extra_ax in list(_FIG.axes):
            if extra_ax is not _AX:
                extra_ax.remove()

        for legend in list(_FIG.legends):
            legend.remove()

        for text in list(_FIG.texts):
            text.remove()

        _AX.clear()

    return _FIG, _AX


def _process_render_in_subprocess(
    idx,
    load_array,
    time_labels,
    date_labels,
    title,
    opts_dict,
    billing_dict,
    periods_list,
    precomputed_day_types,
):
    """Render one chart and return Ultra-compatible result tuples.

    Success:
        (idx, png_bytes)

    Failure:
        (idx, None, error_message)
    """
    try:
        import numpy as np

        arr = np.asarray(load_array)

        if arr.ndim != 2 or arr.size == 0:
            return idx, None, "数据形状异常"

        if _SPEC is None:
            raise RuntimeError("渲染 Worker 尚未初始化")

        plt = _ensure_pyplot()
        draw_core = _ensure_draw_core()

        fig, ax = _acquire_figure()

        with plt.rc_context():
            if opts_dict.get("dark_theme", False):
                fig.patch.set_facecolor("#1e1e1e")
                ax.set_facecolor("#2e2e2e")
            else:
                fig.patch.set_facecolor("white")
                ax.set_facecolor("white")

            billing = (
                billing_dict
                if billing_dict and billing_dict.get("value")
                else None
            )

            try:
                draw_core(
                    ax,
                    date_labels,
                    arr,
                    time_labels,
                    title,
                    opts_dict,
                    billing,
                    periods_list,
                    precomputed_day_types=precomputed_day_types,
                )

            except ValueError as exc:
                raise ValueError(
                    f"绘图数据形状异常: arr.shape={arr.shape}, "
                    f"n_dates={arr.shape[0]}, "
                    f"n_times={arr.shape[1]}, "
                    f"{exc}"
                ) from exc

            fig.subplots_adjust(
                left=0.05,
                right=0.75,
                top=0.93,
                bottom=0.08,
            )

            with io.BytesIO() as buf:
                fig.savefig(
                    buf,
                    format="png",
                    dpi=_SPEC.dpi,
                )
                png_bytes = buf.getvalue()

        gc.collect()

        return idx, png_bytes

    except MemoryError:
        _close_render_figure()
        gc.collect()

        return (
            idx,
            None,
            "内存不足,建议减少并行进程数",
        )

    except Exception as exc:
        detail = traceback.format_exc()

        log.error(
            "子进程渲染失败: idx=%s\n%s",
            idx,
            detail,
        )

        # Do not reuse a potentially corrupted Matplotlib state.
        _close_render_figure()

        return (
            idx,
            None,
            f"{exc}\n{detail[-500:]}",
        )
