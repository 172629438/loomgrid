"""预览后台任务。不依赖 Qt。"""

from __future__ import annotations

import copy
import csv
import inspect
import json
import os
import threading

from dataclasses import dataclass
from pathlib import Path

import numpy as np


# matplotlib 线程后端默认串行。
# 接入原来的进程渲染服务后，可以由该服务管理进程池。
_MPL_LOCK = threading.RLock()


class NoPreviewData(ValueError):
    pass


@dataclass(frozen=True)
class RenderPlan:
    index: int
    summary: object
    provider: object
    multiplier: float
    billing: dict | None
    periods: list
    title_template: str
    plot_options: dict
    auto_k: bool
    override: dict | None
    fingerprint: tuple


@dataclass(frozen=True)
class RenderOutput:
    png: bytes
    date_labels: tuple
    time_points: int


def build_plan(session, provider, index):
    return RenderPlan(
        index=index,
        summary=session.summaries[index],
        provider=provider,
        multiplier=session.settings.effective_multiplier(index),
        billing=session.settings.effective_billing(index),
        periods=session.periods_for(index),
        title_template=session.form["title_template"],
        plot_options=copy.deepcopy(session.plot_options()),
        auto_k=bool(session.form["auto_k"]),
        override=session.data_override(index),
        fingerprint=session.fingerprint(index),
    )


def read_group(provider, summary, override=None):
    data = provider.get_group_data(summary)

    if not data:
        get_error = getattr(provider, "get_load_error", None)

        message = (
            get_error(summary)
            if callable(get_error) else ""
        )

        raise NoPreviewData(
            message or "当前分组无有效数据"
        )

    # 不修改 provider 缓存对象。
    result = dict(data)

    if override:
        for key in (
            "load_array",
            "date_labels",
            "time_labels",
            "month_str",
            "asset",
            "table_no",
            "sheet",
        ):
            if key in override:
                result[key] = override[key]

    array = np.asarray(result["load_array"])

    if array.ndim != 2 or not array.size:
        raise NoPreviewData("负荷数组为空或维度不正确")

    dates = result.get("date_labels")
    times = result.get("time_labels")

    if dates is None or times is None:
        raise ValueError("负荷数据缺少日期或时间标签")

    if array.shape != (len(dates), len(times)):
        raise ValueError(
            f"负荷数组维度 {array.shape} 与标签数 "
            f"({len(dates)}, {len(times)}) 不一致"
        )

    result["load_array"] = array

    return result


class SnapshotProvider:
    """将单次渲染固定到已读取的数据快照。"""

    def __init__(self, original, summary, data):
        self._original = original
        self._summary = summary
        self._data = data

    def get_group_data(self, summary):
        if summary is self._summary:
            return dict(self._data)

        return self._original.get_group_data(summary)

    def __getattr__(self, name):
        return getattr(self._original, name)


def checked_plot_options(values):
    """只允许已落地 PlotOptions 明确支持的参数。"""
    from core.models import PlotOptions

    signature = inspect.signature(PlotOptions)

    accepts_kwargs = any(
        p.kind == inspect.Parameter.VAR_KEYWORD
        for p in signature.parameters.values()
    )

    if accepts_kwargs:
        return PlotOptions(**values)

    supported = set(signature.parameters)

    missing = set(values) - supported

    if missing:
        raise RuntimeError(
            "当前 core.models.PlotOptions 尚未接入以下预览参数："
            + "、".join(sorted(missing))
        )

    return PlotOptions(**values)


def render_plan(plan, full_renderer=None):
    data = read_group(
        plan.provider,
        plan.summary,
        plan.override,
    )

    provider = SnapshotProvider(
        plan.provider,
        plan.summary,
        data,
    )

    if full_renderer is not None:
        # 适配器应消费完整 plan。
        # 若适配器自行维护进程池，不在这里持有 matplotlib 全局锁。
        png = full_renderer(plan, data)
    else:
        from pro_max.imaging.render import render_preview_png

        if plan.billing or plan.periods:
            raise RuntimeError(
                "当前渲染入口未提供容量线/策略时段参数，"
                "请接入 preview_render_full。"
            )

        if (
            plan.auto_k
            and plan.plot_options.get("enable_fit_overlay")
        ):
            raise RuntimeError(
                "当前渲染入口未接入自动聚类数。"
            )

        # v3.2.31fix（F-JOBS-01）：PreviewSession.plot_options() 必带 7 个 fit_* 键，
        # PlotOptions 不认 → checked_plot_options 必抛 → 无 full_renderer 时预览永远不可用。
        # 降级路径只取 PlotOptions 支持的键。
        from core.models import PlotOptions as _PlotOptions
        _supported = set(inspect.signature(_PlotOptions).parameters)
        _base = {k: v for k, v in (plan.plot_options or {}).items() if k in _supported}
        options = checked_plot_options(_base)

        with _MPL_LOCK:
            png = render_preview_png(
                plan.summary,
                provider,
                options,
                multiplier=plan.multiplier,
                title_tpl=plan.title_template,
            )

    if isinstance(png, tuple):
        if len(png) < 2 or png[1] is None:
            message = png[2] if len(png) >= 3 else "未知渲染错误"
            raise RuntimeError(str(message))

        png = png[1]

    if not isinstance(png, (bytes, bytearray, memoryview)):
        raise RuntimeError("渲染器必须返回 PNG 字节数据")

    png = bytes(png)

    if not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError("渲染结果不是有效 PNG 文件")

    return RenderOutput(
        png=png,
        date_labels=tuple(
            str(d) for d in data["date_labels"]
        ),
        time_points=len(data["time_labels"]),
    )


def ultra_render_adapter(
    process_render,
    parse_title,
    default_title,
    day_type,
):
    """将已迁移的 Ultra 原渲染函数接入 RenderPlan。

    process_render 的参数顺序与给定的
    _process_render_in_subprocess 完全一致。

    若 process_render 直接使用 matplotlib，本适配器串行执行。
    若已有进程池，建议在外层自行封装 submit/result。
    """

    def render(plan, data):
        options = dict(plan.plot_options)

        if plan.auto_k and options.get("enable_fit_overlay"):
            raise RuntimeError(
                "原 Ultra 渲染参数未定义 auto_k，请先接入分析模块适配。"
            )

        enable_holiday = (
            options.get("highlight_mode")
            in ("holiday", "grouped")
        )

        day_types = [
            day_type(d, enable_holiday=enable_holiday)
            for d in data["date_labels"]
        ]

        context = {
            "year_month": data.get("month_str", ""),
            "table_no": data.get("table_no", ""),
            "asset": data.get("asset", ""),
            "sheet": data.get("sheet", ""),
        }

        title = (
            parse_title(plan.title_template, context)
            if plan.title_template else default_title(context)
        )

        array = np.asarray(data["load_array"]) * plan.multiplier

        with _MPL_LOCK:
            return process_render(
                plan.index,
                array,
                data["time_labels"],
                data["date_labels"],
                title,
                options,
                plan.billing or {},
                list(plan.periods),
                day_types,
            )

    return render


def calculate_demand(plans, calculate):
    """复用原滑动窗口需量算法。"""
    result = {}

    for plan in plans:
        try:
            data = read_group(
                plan.provider,
                plan.summary,
                plan.override,
            )
        except NoPreviewData:
            continue

        array = (
            np.asarray(data["load_array"])
            * plan.multiplier
        )

        if not array.size:
            continue

        demand, _ = calculate(
            array,
            data["time_labels"],
        )

        if demand > 0:
            value = demand
        else:
            # v3.2.31fix（F-JOBS-02）：全负/非正负荷时 nanmax 可能是负值；容量线不能为负。
            _fallback = float(np.nanmax(array)) if array.size else 0.0
            value = max(0.0, _fallback) if np.isfinite(_fallback) else 0.0

        if np.isfinite(value) and value >= 0:
            result[plan.index] = float(value)

    return result


def clean_asset(plans, cleaner, mode, threshold):
    """将原算法的月份字典映射回当前资产的原始分组索引。"""
    monthly = {}
    indices = {}

    for plan in plans:
        month = str(
            getattr(plan.summary, "month_str", "")
            if not isinstance(plan.summary, dict)
            else plan.summary.get("month_str", "")
        )

        if month in indices:
            raise ValueError(
                f"同一表号存在重复月份 {month}，"
                "无法安全使用旧版月度清洗接口。"
            )

        try:
            data = read_group(
                plan.provider,
                plan.summary,
                plan.override,
            )
        except NoPreviewData:
            continue

        # 防止原算法就地修改 provider 或会话中的数组。
        data["load_array"] = np.array(
            data["load_array"], copy=True
        )
        data["date_labels"] = list(data["date_labels"])
        data["time_labels"] = list(data["time_labels"])

        monthly[month] = data
        indices[month] = plan.index

    if not monthly:
        raise NoPreviewData("无法加载数据，请检查文件")

    cleaned, stats = cleaner(
        monthly,
        mad_threshold=threshold,
        mode=mode,
    )

    indexed = {}

    for month, updated in cleaned.items():
        if month not in indices:
            continue

        merged = dict(monthly[month])
        merged.update(updated)

        array = np.asarray(merged["load_array"])

        if array.shape != (
            len(merged["date_labels"]),
            len(merged["time_labels"]),
        ):
            raise ValueError(f"{month} 清洗后数据维度不一致")

        indexed[indices[month]] = merged

    return indexed, stats


def cleaning_status(stats, threshold):
    removed = int(stats.get("removed_days", 0))
    total = int(stats.get("total_days", 0))
    pct = removed / total * 100 if total else 0.0

    text = (
        f"清洗完成：{removed}/{total} 天标记为异常 "
        f"({pct:.1f}%) | 阈值：{threshold:g} MAD"
    )

    details = [
        f"{month}:{days}天"
        for month, days in (
            stats.get("removed_per_month") or {}
        ).items()
        if days > 0
    ]

    if details:
        text += " | " + "，".join(details)

    return text


def resample_group(plan, resample, target):
    if target not in (5, 15, 30, 60):
        raise ValueError("不支持的数据精度")

    data = read_group(
        plan.provider,
        plan.summary,
        plan.override,
    )

    new_array, new_labels = resample(
        np.array(data["load_array"], copy=True),
        list(data["time_labels"]),
        target,
    )

    new_array = np.asarray(new_array)

    if new_array.shape != (
        len(data["date_labels"]),
        len(new_labels),
    ):
        raise ValueError("精度转换后数据维度不一致")

    return {
        **data,
        "load_array": new_array,
        "time_labels": list(new_labels),
    }


def export_chart_csv(plan, path):
    data = read_group(
        plan.provider,
        plan.summary,
        plan.override,
    )

    array = np.asarray(data["load_array"])

    # Ultra CSV 口径：不额外乘倍率。
    with open(path, "w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["日期", *data["time_labels"]])

        for i, date in enumerate(data["date_labels"]):
            writer.writerow([
                date,
                *(f"{v:.3f}" for v in array[i]),
            ])

    return str(path)


def export_midwide(plan, path):
    import pandas as pd

    data = read_group(
        plan.provider,
        plan.summary,
        plan.override,
    )

    frame = pd.DataFrame(
        data["load_array"],
        index=data["date_labels"],
        columns=data["time_labels"],
    )

    frame.index.name = "日期"
    frame.to_excel(path)

    return str(path)


def export_vector(plan, path, fmt, renderer):
    if fmt not in ("svg", "pdf"):
        raise ValueError("只支持 SVG 和 PDF")

    data = read_group(
        plan.provider,
        plan.summary,
        plan.override,
    )

    with _MPL_LOCK:
        renderer(plan, data, path, fmt)

    target = Path(path)

    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError("矢量导出未产生有效文件")

    return str(target)


def export_template(settings, path):
    with open(path, "w", encoding="utf-8") as stream:
        json.dump(
            settings,
            stream,
            ensure_ascii=False,
            indent=2,
        )

    return str(path)


def import_template(path):
    with open(path, encoding="utf-8") as stream:
        settings = json.load(stream)

    if not isinstance(settings, dict) or "show_daily" not in settings:
        raise ValueError("无效的模板文件格式")

    return settings


def create_child_directory(base, name):
    name = str(name or "").strip()

    if (
        not name
        or name in (".", "..")
        or "/" in name
        or "\\" in name
        or os.path.isabs(name)
        or Path(name).drive
    ):
        raise ValueError("请输入有效的文件夹名称")

    folder = Path(base or Path.home()) / name
    folder.mkdir(parents=True, exist_ok=True)

    return str(folder)
