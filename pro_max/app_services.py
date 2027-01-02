# -*- coding: utf-8 -*-
"""Pro Max 启动装配：把已有算法/服务组一份 preview_services 字典（capabilities 的来源）。

背景（2026-12-25 查实）：`pro_max/preview_services.py::preview_services(...)` 工厂一直
没有调用方，`pro_max/app.py` 的 `AppBridge()` 也没传 services → 预览侧
`capabilities`（clean / demand / resample / provinces / price_periods / holidays …）
全 False，对应按钮全是 disabled。

这里**只注册仓库里确有实现**的服务，没有实现的不传（能力位保持 False，不虚标）。

策略/电价口径：调用方传入 `config_manager`（services.config.Config）时，
省份列表与分月时段全部走该 Config（内置价区 + 用户自定义策略），
保证策略编辑器保存后，预览、专业分析、导出能看到同一份结果。
"""

from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from pro_max.model.preview_services import curve_fit_metadata, preview_services

log = logging.getLogger(__name__)


def _parse_title(template, ctx):
    from plotting.naming import parse_title_template

    return parse_title_template(template, ctx)


def _default_title(ctx):
    from plotting.naming import generate_default_title

    return generate_default_title(ctx)


def _day_type(date_str, enable_holiday=False):
    from core.timegrid import _get_day_type

    return _get_day_type(date_str, enable_holiday=enable_holiday)


def _parse_date(label):
    from core.timegrid import _parse_date_flexible

    return _parse_date_flexible(label)


def _holiday_available():
    from core.timegrid import _is_holiday_available

    return _is_holiday_available()


def _provinces(config_manager=None):
    if config_manager is not None and callable(getattr(config_manager, "provinces", None)):
        return list(config_manager.provinces())
    from services.tou import list_provinces

    return list_provinces()


def _price_periods(province, config_manager=None):
    if config_manager is not None and callable(
        getattr(config_manager, "get_periods_for_all_months", None)
    ):
        return config_manager.get_periods_for_all_months(province)
    from services.tou import periods_for

    return {m: periods_for(province, m) for m in range(1, 13)}


def _clean_mad(monthly, mad_threshold=3.0, mode="replace"):
    from pro_max.analysis.data_quality import _clean_asset_data_mad

    return _clean_asset_data_mad(monthly, mad_threshold=mad_threshold, mode=mode)


def _resample(array, time_labels, target_minutes):
    from pro_max.analysis.curve_fusion import resample_load_data

    return resample_load_data(array, time_labels, target_minutes)


def _demand(array, time_labels, demand_policy=None):
    """`preview_jobs.calculate_demand` 的 calculate 钩子：返回 (值, 附加)。

    入参没有日期列，就按 2000-01-01 起拼一个等间隔 DatetimeIndex（只用于 rolling
    窗口的时长语义）；`demand_policy=None` 即旧行为（K4：strict 才校验粒度）。

    C2-6（GPT 裁定）：虚拟日期轴只用来算「时长→窗口」；**任何依赖日历的策略都不接受**：
    固定 window_type="sliding"（fixed 按日历切窗口，不适用无日期数据），
    且只取全局 max_demand（不消费 monthly_max / daily_max 这类按日历分组的字段）。
    """
    from pro_max.analysis.demand import DemandConfig, calc_demand

    arr = np.asarray(array, dtype=float)

    if arr.ndim != 2 or not arr.size or arr.shape[1] == 0:
        return 0.0, None

    n_days, n_points = arr.shape
    step_minutes = 1440.0 / n_points

    index = pd.date_range(
        "2000-01-01",
        periods=n_days * n_points,
        freq=pd.Timedelta(minutes=step_minutes),
    )
    series = pd.Series(arr.reshape(-1), index=index)

    result = calc_demand(
        series,
        DemandConfig(window_type="sliding", demand_policy=demand_policy),
    )

    return float(result.max_demand), None


def _commit_overrides(runner, overrides):
    """预览「生成图表」前提交清洗/重采样后的数据覆盖（全验过才写，原子）。

    对应 preview.py 里 `preview_commit_overrides` 的约定：没有它时，会话带
    数据覆盖会直接报「尚未接入数据覆盖提交接口」。校验维度后写入 Runner，
    `_generate_charts` 优先用覆盖数据。
    """
    validated = {}
    summaries = list(getattr(runner, "summaries", []) or [])

    for key, data in (overrides or {}).items():
        idx = int(key)

        if not 0 <= idx < len(summaries):
            raise ValueError(f"数据覆盖索引越界: {idx}")

        arr = np.asarray(data["load_array"], dtype=float)
        times = list(data.get("time_labels") or [])
        dates = list(data.get("date_labels") or [])

        if arr.ndim != 2 or arr.shape != (len(dates), len(times)):
            raise ValueError(f"数据覆盖维度不一致: 分组 {idx}")

        item = dict(data)
        item["load_array"] = arr
        item["time_labels"] = times
        item["date_labels"] = dates
        validated[idx] = item

    setter = getattr(runner, "set_data_overrides", None)

    if callable(setter):
        setter(validated)
    else:
        runner.data_overrides = dict(validated)

    # 数据被覆盖后，基于旧数据算出的诊断缓存必须失效。
    try:
        from pro_max.analysis.compute_cache import _invalidate_compute_cache
        _invalidate_compute_cache()
    except Exception as exc:
        log.warning("数据覆写后清理诊断缓存失败（可能显示旧诊断）：%s", exc)

    return True


def _scan_health(path):
    """单文件数据健康评分（供主窗「健康评分」入口调用）。

    走与正常导入相同的自动映射 + 扫描 + DataProvider 取数链路，再调用
    ``_compute_data_health_score``；多个分组取最低分作为该文件的风险提示。
    返回 ``{grade, score, detail, warnings}``；无法读取/识别时抛异常。
    """
    from pathlib import Path

    from pro_max.analysis.legacy_symbols import _compute_data_health_score
    from pro_max.pipeline import stages
    from services.pipeline.cache import ThreadSafeCache
    from pro_max.pipeline.ultra_provider import get_parser as _ultra_parser
    from services.provider import DataProvider

    fp = str(path or "")
    if not fp or not Path(fp).is_file():
        raise FileNotFoundError(f"文件不存在：{fp}")

    mappings, notes = stages.build_mappings([fp])
    if not mappings:
        detail = "；".join(n for n in notes if n) or "无法自动识别列映射"
        raise ValueError(detail)

    cache = ThreadSafeCache()
    summaries, _scan_notes = stages.scan_all(
        mappings, shared_cache=cache, workers=1,
    )
    if not summaries:
        raise ValueError("扫描未得到有效分组，请检查文件内容或列映射")

    provider = DataProvider(long_parser=_ultra_parser())
    for (file_path, sheet), df in cache.items():
        provider.inject_raw_file(file_path, sheet, df)

    scored = []
    for summary in summaries:
        data = provider.get_group_data(summary)
        if not data:
            continue
        health = _compute_data_health_score(data)
        scored.append((summary, health))

    if not scored:
        raise ValueError("没有可用于健康评分的数据分组")

    worst_summary, worst = min(
        scored, key=lambda item: float(item[1].get("score", 0) or 0),
    )
    warnings = list(worst.get("warnings") or [])
    detail_parts = [
        f"{len(scored)} 个分组",
        f"最低分：{worst_summary.asset_value} / {worst_summary.month_str}",
    ]
    detail_parts.extend(str(w) for w in warnings[:3])
    return {
        "grade": str(worst.get("grade", "F")),
        "score": worst.get("score", 0),
        "warnings": warnings,
        "detail": "；".join(detail_parts),
    }


def _ensure_render_worker():
    """把 Ultra 的渲染 worker 在本进程初始化一次（C1 fullRender）。

    `_process_render_in_subprocess` 依赖模块级 `_SPEC`（原本只在进程池的
    initializer 里设）；预览队列在 QThreadPool 线程里调它，所以这里先补上。
    """
    from pro_max.imaging import render_worker as rw

    if rw._SPEC is None:
        from pro_max.plot import ultra_plot as up

        spec = rw.RenderWorkerSpec(
            draw_module="pro_max.plot.ultra_plot",
            figsize=tuple(getattr(up, "EXPORT_FIGSIZE", (16, 8))),
            dpi=int(getattr(up, "EXPORT_DPI", 150)),
        )
        rw._init_render_worker(spec)

    return rw


def cjk_font_missing() -> bool:
    """启动时探测中文字体是否缺失（幂等，只读字体表，不绘图）。

    `plotting.fonts.CJK_FONT_MISSING` 只有在 `_find_cjk_font()` 调过之后才会置位；
    Pro Max 启动时还没有开始绘图，所以这里主动探测一次再读标记（不改 plotting/fonts.py）。
    """
    try:
        from plotting import fonts as _fonts

        if not getattr(_fonts, "CJK_FONT_MISSING", False):
            _fonts._find_cjk_font()

        return bool(getattr(_fonts, "CJK_FONT_MISSING", False))
    except Exception:
        return False


def _process_render(*args):
    """`preview_render_full` 用的 Ultra 渲染函数（签名同 `_process_render_in_subprocess`）。"""
    rw = _ensure_render_worker()
    return rw._process_render_in_subprocess(*args)


def _vector_renderer(plan, data, path, fmt):
    """C1 vector：用 ultra_plot._plot_curves 的 svg/pdf 输出写矢量图。

    `export_vector(plan, path, fmt, renderer)` 会以 `renderer(plan, data, path, fmt)` 调。
    """
    from pro_max.plot import ultra_plot as up

    options = dict(getattr(plan, "plot_options", {}) or {})
    context = {
        "year_month": data.get("month_str", ""),
        "table_no": data.get("table_no", ""),
        "asset": data.get("asset", ""),
        "sheet": data.get("sheet", ""),
    }

    if getattr(plan, "title_template", ""):
        title = _parse_title(plan.title_template, context)
    else:
        title = _default_title(context)

    array = np.asarray(data["load_array"], dtype=float) * float(
        getattr(plan, "multiplier", 1.0) or 1.0
    )

    up._plot_curves(
        data["date_labels"],
        array,
        data["time_labels"],
        title,
        path,
        options,
        getattr(plan, "billing", None) or {},
        list(getattr(plan, "periods", []) or []),
        output_format=str(fmt),
    )

    return path


def build_app_services(config_manager=None):
    """返回可直接 `AppBridge(services=build_app_services())` 的字典。"""
    meta = curve_fit_metadata() or {}

    def provinces():
        return _provinces(config_manager)

    def price_periods(province):
        return _price_periods(province, config_manager)

    services = preview_services(
        fit_names=meta.get("preview_fit_names"),
        fit_guides=meta.get("preview_fit_guides"),
        parse_title=_parse_title,
        default_title=_default_title,
        day_type=_day_type,
        parse_date=_parse_date,
        holiday_available=_holiday_available,
        clean_mad=_clean_mad,
        demand=_demand,
        resample=_resample,
        provinces=provinces,
        price_periods=price_periods,
        commit_overrides=_commit_overrides,
        # C1 fullRender：process_render + parse_title/default_title/day_type
        # → preview_services 合成 preview_render_full（ultra_render_adapter）
        process_render=_process_render,
        # C1 vector：export_vector 的 renderer(plan, data, path, fmt)
        vector=_vector_renderer,
    )
    if config_manager is not None:
        services["config_manager"] = config_manager
    services["health"] = _scan_health

    # 电价快照时效：主窗启动时据此提示「电价数据已 N 个月未更新」。
    try:
        from pro_max.analysis.tariff_data import (
            TARIFF_DB_LAST_UPDATED,
            TARIFF_DB_STALE_DAYS,
        )
        services["price_data_version"] = str(TARIFF_DB_LAST_UPDATED)[:7]
        services["price_check_months"] = max(
            1, int(round(float(TARIFF_DB_STALE_DAYS) / 30.0))
        )
    except Exception as exc:
        log.debug("读取电价快照时效失败：%s", exc)
    return services
