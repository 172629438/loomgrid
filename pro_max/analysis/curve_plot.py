"""Pro Max B3 绘图门面；实际渲染交由已有 Ultra 绘图栈。"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field, fields
from functools import lru_cache
from importlib import import_module


log = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _plot_backend():
    return import_module("pro_max.plot.ultra_plot")


def _plot_default(name):
    backend = _plot_backend()

    if not hasattr(backend, name):
        raise AttributeError(
            f"Ultra 绘图栈未提供默认样式常量 {name}"
        )

    return getattr(backend, name)


@dataclass
class _CompatiblePlotOptions:
    show_daily: bool = True
    show_avg: bool = True
    show_max_demand: bool = False

    fit_types: list[str] = field(default_factory=list)

    fit_algorithm: str = "none"
    enable_fit_overlay: bool = False
    replace_with_fit: bool = False
    show_fit_clusters: bool = True
    fit_percentile: float = 90.0
    fit_n_clusters: int = 3
    fit_n_components: float = 0.90
    fit_auto_k: bool = False

    highlight_mode: str = "none"

    weekday_color: str = field(
        default_factory=lambda: _plot_default(
            "DEFAULT_WEEKDAY_COLOR"
        )
    )
    weekend_color: str = field(
        default_factory=lambda: _plot_default(
            "DEFAULT_WEEKEND_COLOR"
        )
    )
    holiday_color: str = field(
        default_factory=lambda: _plot_default(
            "DEFAULT_HOLIDAY_COLOR"
        )
    )

    weekend_line_width: float = field(
        default_factory=lambda: _plot_default(
            "DEFAULT_WEEKEND_LINE_WIDTH"
        )
    )
    holiday_line_width: float = field(
        default_factory=lambda: _plot_default(
            "DEFAULT_HOLIDAY_LINE_WIDTH"
        )
    )

    show_weekend_bg: bool = False
    legend_position: str = "right"
    mark_anomalies: bool = False
    dark_theme: bool = False

    def to_dict(self):
        return {
            item.name: getattr(self, item.name)
            for item in fields(self)
        }

    @classmethod
    def from_dict(cls, d):
        known = {item.name for item in fields(cls)}
        unknown = set(d) - known

        if unknown:
            log.debug(
                "PlotOptions.from_dict 忽略未知字段: %s",
                unknown,
            )

        return cls(
            **{
                key: value
                for key, value in d.items()
                if key in known
            }
        )


def __getattr__(name):
    if name == "PlotOptions":
        backend = _plot_backend()

        cls = getattr(
            backend,
            "PlotOptions",
            _CompatiblePlotOptions,
        )

        globals()["PlotOptions"] = cls
        return cls

    raise AttributeError(name)


def _options_dict(opts):
    if opts is None or isinstance(opts, dict):
        return opts

    converter = getattr(opts, "to_dict", None)

    if callable(converter):
        return converter()

    raise TypeError("opts 必须为 dict、PlotOptions 或 None")


def _draw_curves_core(
    ax,
    dates,
    load_array,
    time_labels,
    title,
    opts=None,
    bill=None,
    periods=None,
    precomputed_day_types=None,
    cancel_event=None,
):
    return _plot_backend()._draw_curves_core(
        ax,
        dates,
        load_array,
        time_labels,
        title,
        opts=_options_dict(opts),
        bill=bill,
        periods=periods,
        precomputed_day_types=precomputed_day_types,
        cancel_event=cancel_event,
    )


def _plot_curves(
    dates,
    load,
    time_labels,
    title,
    outpath,
    opts=None,
    bill=None,
    periods=None,
    ctitle=None,
    cancel_event=None,
    output_format="png",
):
    return _plot_backend()._plot_curves(
        dates,
        load,
        time_labels,
        title,
        outpath,
        opts=_options_dict(opts),
        bill=bill,
        periods=periods,
        ctitle=ctitle,
        cancel_event=cancel_event,
        output_format=output_format,
    )


__all__ = [
    "PlotOptions",  # noqa: F822  # 由模块 __getattr__ 惰性解析
    "_draw_curves_core",
    "_plot_curves",
]
