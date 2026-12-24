# -*- coding: utf-8 -*-
from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from pathlib import Path

from pro.model.preview_settings import DISPLAY_DEFAULTS


class PreviewServices:
    def __init__(self, api, config_manager):
        self.api = api
        self.cfg = config_manager

    @classmethod
    def from_environment(cls):
        source = os.environ.get("LOOMGRID_LEGACY", "").strip()

        if not source:
            raise RuntimeError(
                "未配置 LoomGrid 业务适配器。\n"
                "请设置 LOOMGRID_LEGACY 为旧版 Python 源文件路径，"
                "或在启动时注入 PreviewServices。"
            )

        path = Path(source).expanduser().resolve()

        if not path.is_file():
            raise FileNotFoundError(f"找不到旧版业务模块：{path}")

        module_name = "_loomgrid_preview_legacy_api"

        if module_name in sys.modules:
            api = sys.modules[module_name]
        else:
            spec = importlib.util.spec_from_file_location(
                module_name, path
            )

            if spec is None or spec.loader is None:
                raise ImportError(str(path))

            api = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = api

            try:
                spec.loader.exec_module(api)
            except Exception:
                sys.modules.pop(module_name, None)
                raise

        factory_spec = os.environ.get(
            "LOOMGRID_CONFIG_FACTORY", ""
        ).strip()

        if factory_spec:
            module, separator, name = factory_spec.partition(":")

            if not separator:
                raise ValueError(
                    "LOOMGRID_CONFIG_FACTORY 格式应为 module:function"
                )

            factory = getattr(importlib.import_module(module), name)
            cfg = factory()
        else:
            cfg = api.ConfigManager()

        return cls(api, cfg)

    @property
    def defaults(self):
        values = dict(DISPLAY_DEFAULTS)

        mapping = {
            "weekday_color": "DEFAULT_WEEKDAY_COLOR",
            "weekend_color": "DEFAULT_WEEKEND_COLOR",
            "holiday_color": "DEFAULT_HOLIDAY_COLOR",
            "weekend_line_width": "DEFAULT_WEEKEND_LINE_WIDTH",
            "holiday_line_width": "DEFAULT_HOLIDAY_LINE_WIDTH",
        }

        for key, constant in mapping.items():
            values[key] = getattr(
                self.api, constant, values[key]
            )

        return values

    @property
    def cache_size(self):
        return int(getattr(
            self.api, "PREVIEW_CACHE_MAXSIZE", 100
        ))

    def holiday_available(self):
        return bool(self.api._is_holiday_available())

    def reload_holiday(self):
        importlib.invalidate_caches()

        calendar = importlib.import_module("chinese_calendar")

        self.api.is_holiday = calendar.is_holiday
        self.api.is_workday = calendar.is_workday

        self.api._set_holiday_available(True)
        self.api.invalidate_day_type_cache()

    def parse_month(self, month):
        return self.api._parse_month_num(month)

    def parse_title(self, template, context):
        return self.api.parse_title_template(template, context)

    def parse_date(self, value):
        return self.api._parse_date_flexible(value)

    def day_type(self, value, *, enable_holiday):
        return self.api._get_day_type(
            value, enable_holiday=enable_holiday
        )

    def manage_strategies(self):
        from PySide6.QtWidgets import QDialog

        dialog = self.api.ChargeDischargeManagerDialog(
            None, self.cfg
        )

        if dialog.exec() != QDialog.Accepted:
            return False, None

        return True, getattr(dialog, "result", None)

    def choose_professional(
        self, settings, summaries, province, current_idx
    ):
        from PySide6.QtWidgets import QDialog

        dialog = self.api.ProfessionalModeDialog(
            None,
            config_manager=self.cfg,
            settings_model=settings,
            summaries=summaries,
            current_province=province or "无",
            current_idx=current_idx,
        )

        if dialog.exec() != QDialog.Accepted:
            return None

        return dialog.selected_mode

    def professional_window(
        self, mode, settings, summaries,
        provider, province, options, global_multiplier,
    ):
        from PySide6.QtCore import Qt

        plot_options = self.api.PlotOptions(
            fit_types=[], **options
        )

        window = self.api.ProfessionalWindow(
            mode=mode,
            summaries=summaries,
            provider=provider,
            config_manager=self.cfg,
            settings_model=settings,
            province_name=province,
            plot_options=plot_options.to_dict(),
            global_multiplier=global_multiplier,
            parent=None,
        )

        window.setAttribute(Qt.WA_DeleteOnClose)
        return window
