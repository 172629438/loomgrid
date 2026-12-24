# -*- coding: utf-8 -*-
"""NativePreviewServices —— Pro 原生预览服务（替代 LOOMGRID_LEGACY 旧模块加载）。

PreviewBridge（pro/bridge/preview.py）要的 13 个能力，落到仓库现有模块：

    parse_title      ← plotting.naming.parse_title_template
    parse_date       ← core.timegrid._parse_date_flexible
    day_type         ← core.timegrid._get_day_type
    parse_month      ← 旧 Fusion _parse_month_num（本文件内复制，口径一致）
    defaults         ← pro.model.preview_settings.DISPLAY_DEFAULTS + core.models 常量
    cache_size       ← 旧 PREVIEW_CACHE_MAXSIZE = 100
    holiday_available / reload_holiday ← core.timegrid
    cfg              ← services.config.Config（省份/策略/模板/偏好）
    api              ← PlotOptions / _draw_curves_core / _get_cached_font / parse_title_template

尚未迁入 Pro 的三项给显式降级（不静默假成功）：
    manage_strategies()    → (False, None)   Pro 的策略编辑走 app.strategy（StrategyManager.qml）
    choose_professional()  → None            专业模式选择对话框（第 5 单）
    professional_window()  → NotImplementedError（ProfessionalWindow，第 5 单）
"""
from __future__ import annotations

import importlib

from core import models as _models
from core import timegrid as _timegrid
from plotting import curves as _curves
from plotting import fonts as _fonts
from plotting import naming as _naming

from pro.model.preview_settings import DISPLAY_DEFAULTS

LEGACY_PREVIEW_CACHE_MAXSIZE = 100


def _parse_month_num(month_str):
    """从分组月份标识提取 1..12 的月份号；无法识别返回 None。

    与 Fusion v2.3.40 `_parse_month_num`（300-321）逐一对应：不再兜成 1 月。
    """
    if not month_str:
        return None
    s = str(month_str).strip()
    if '-' in s:
        parts = s.split('-')
        if len(parts) < 2:
            return None
        s = parts[1]
    try:
        m = int(s)
    except (TypeError, ValueError):
        return None
    return m if 1 <= m <= 12 else None


class _NativeApi:
    """旧模块里被 preview 用到的那几个符号的替身（group_render 用 api.xxx 调用）。"""

    PlotOptions = _models.PlotOptions
    parse_title_template = staticmethod(_naming.parse_title_template)
    generate_default_title = staticmethod(_naming.generate_default_title)
    _get_cached_font = staticmethod(_fonts._get_cached_font)
    _draw_curves_core = staticmethod(_curves._draw_curves_core)


class NativePreviewServices:
    """与 PreviewServices 同形（属性/方法名一致），实现落在 repo 现有模块。"""

    def __init__(self, cfg=None):
        if cfg is None:
            from services.config import Config
            cfg = Config()
        self.cfg = cfg
        self.api = _NativeApi

    @property
    def defaults(self):
        values = dict(DISPLAY_DEFAULTS)
        values["weekday_color"] = _models.DEFAULT_WEEKDAY_COLOR
        values["weekend_color"] = _models.DEFAULT_WEEKEND_COLOR
        values["holiday_color"] = _models.DEFAULT_HOLIDAY_COLOR
        values["weekend_line_width"] = _models.DEFAULT_WEEKEND_LINE_WIDTH
        values["holiday_line_width"] = _models.DEFAULT_HOLIDAY_LINE_WIDTH
        return values

    @property
    def cache_size(self):
        return LEGACY_PREVIEW_CACHE_MAXSIZE

    def holiday_available(self):
        return bool(_timegrid._is_holiday_available())

    def reload_holiday(self):
        importlib.invalidate_caches()
        calendar = importlib.import_module("chinese_calendar")
        _timegrid.is_holiday = calendar.is_holiday
        _timegrid.is_workday = calendar.is_workday
        _timegrid._set_holiday_available(True)
        _timegrid.invalidate_day_type_cache()

    def parse_month(self, month):
        return _parse_month_num(month)

    def parse_title(self, template, context):
        return _naming.parse_title_template(template, context)

    def parse_date(self, value):
        return _timegrid._parse_date_flexible(value)

    def day_type(self, value, *, enable_holiday):
        return _timegrid._get_day_type(value, enable_holiday=enable_holiday)

    # ---- 专业分析（第 5 单：ProfessionalFlow → ProfessionalModeDialog + ProfessionalWindow） ----
    def bind_professional_flow(self, flow):
        self._professional_flow = flow

    def _require_professional_flow(self):
        flow = getattr(self, "_professional_flow", None)
        if flow is None:
            raise RuntimeError("专业分析窗口服务尚未初始化")
        return flow

    def choose_professional(
        self,
        config_manager,
        settings_model,
        summaries,
        current_province,
        current_idx=None,
        parent=None,
    ):
        return self._require_professional_flow().choose(
            config_manager=config_manager,
            settings_model=settings_model,
            summaries=summaries,
            current_province=current_province,
            current_idx=current_idx,
        )

    def professional_window(
        self,
        mode,
        summaries,
        provider,
        config_manager,
        settings_model,
        province_name,
        plot_options,
        global_multiplier,
        parent=None,
    ):
        return self._require_professional_flow().create_window(
            mode=mode,
            summaries=summaries,
            provider=provider,
            config_manager=config_manager,
            settings_model=settings_model,
            province_name=province_name,
            plot_options=plot_options,
            global_multiplier=global_multiplier,
        )

    # ---- 策略管理（Pro 走 app.strategy 的 StrategyManager.qml，不在预览服务里） ----
    def manage_strategies(self):
        return False, None
