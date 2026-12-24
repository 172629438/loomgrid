from __future__ import annotations

from collections.abc import Sequence
from typing import Any


DEFAULT_TITLE_TEMPLATE = "{table_no}_{year_month}_负荷曲线"

DEFAULT_FILENAME_TEMPLATE = "{table_no}_{year_month}_负荷曲线"


def build_quick_settings(
    config_manager: Any,
    summaries: Sequence[Any],
    output_dir: str,
    defaults: Any,
) -> dict[str, Any]:
    """
    对应旧 MainWindow._handle_preview_request 中的快速模式分支。

    defaults 使用项目已有的图表默认常量，不在这里重新定义颜色和线宽。
    """
    get = config_manager.app_set

    indices = list(range(len(summaries)))

    highlight_default = get(
        "highlight_enabled_default",
        True,
    )

    settings: dict[str, Any] = {
        "selected_indices": indices,
        "global_multiplier": get("last_multiplier", 1.0),
        "output_dir": output_dir,

        "show_daily": get("show_daily", True),
        "show_avg": get("show_avg", True),
        "show_max_demand": get("show_max_demand", False),

        "highlight_mode": get("highlight_mode", "none"),

        "weekday_color": get(
            "weekday_color",
            defaults.DEFAULT_WEEKDAY_COLOR,
        ),
        "weekend_color": get(
            "weekend_color",
            defaults.DEFAULT_WEEKEND_COLOR,
        ),
        "holiday_color": get(
            "holiday_color",
            defaults.DEFAULT_HOLIDAY_COLOR,
        ),

        "weekend_line_width": get(
            "weekend_line_width",
            defaults.DEFAULT_WEEKEND_LINE_WIDTH,
        ),
        "holiday_line_width": get(
            "holiday_line_width",
            defaults.DEFAULT_HOLIDAY_LINE_WIDTH,
        ),

        "show_weekend_bg": get("show_weekend_bg", False),
        "legend_position": get("legend_position", "right"),
        "mark_anomalies": get("mark_anomalies", False),

        # 图表背景与 UI 暗色主题使用不同配置键。
        "dark_theme": get("dark_theme", False),

        "province_name": get("last_province_name"),

        "title_template": get(
            "last_title_template",
            DEFAULT_TITLE_TEMPLATE,
        ),
        "filename_template": get(
            "last_filename_template",
            DEFAULT_FILENAME_TEMPLATE,
        ),

        "classify_by_asset": get("classify_by_asset", False),

        "billing_dict": {},
        "per_group_multiplier": {},
        "per_group_billing": {},
        "price_periods": {},

        "highlight_flags": {
            index: highlight_default
            for index in indices
        },
    }

    province = settings["province_name"]

    if province and province != "无":
        settings["price_periods"] = (
            config_manager.get_periods_for_all_months(province)
        )

    return settings


def persist_preview_preferences(
    config_manager: Any,
    settings: dict[str, Any],
    current_output_dir: str,
) -> str:
    """
    对应普通预览接受后的主窗持久化部分。

    不替代 PreviewBridge 自己已有的参数保存逻辑。
    """
    output_dir = settings.get(
        "output_dir",
        current_output_dir,
    )

    config_manager.set_app(
        "last_output_dir",
        output_dir,
    )

    config_manager.set_app(
        "last_multiplier",
        settings.get("global_multiplier", 1.0),
    )

    highlight_flags = settings.get(
        "highlight_flags",
        {},
    )

    if highlight_flags:
        config_manager.set_app(
            "highlight_enabled_default",
            any(highlight_flags.values()),
        )

    return output_dir


def build_regeneration_settings(
    preview_settings: dict[str, Any],
    last_highlight_flags: dict[int, bool] | None,
    current_output_dir: str,
    defaults: Any,
) -> dict[str, Any]:
    """
    对应旧 MainWindow._return_to_preview 的重新生成参数。

    保留旧版语义：
    有上次确认高亮标记时沿用；
    否则本次选中分组默认开启高亮。

    不重新做映射、扫描、预加载或导出确认。
    """
    settings = preview_settings
    indices = list(settings["selected_indices"])

    if last_highlight_flags:
        highlight_flags = dict(last_highlight_flags)
    else:
        highlight_flags = {
            index: True
            for index in indices
        }

    return {
        "selected_indices": indices,
        "global_multiplier": settings.get(
            "global_multiplier",
            1.0,
        ),
        "output_dir": settings.get(
            "output_dir",
            current_output_dir,
        ),

        "show_daily": settings["show_daily"],
        "show_avg": settings["show_avg"],
        "show_max_demand": settings.get(
            "show_max_demand",
            False,
        ),

        "highlight_mode": settings.get(
            "highlight_mode",
            "none",
        ),

        "weekday_color": settings.get(
            "weekday_color",
            defaults.DEFAULT_WEEKDAY_COLOR,
        ),
        "weekend_color": settings.get(
            "weekend_color",
            defaults.DEFAULT_WEEKEND_COLOR,
        ),
        "holiday_color": settings.get(
            "holiday_color",
            defaults.DEFAULT_HOLIDAY_COLOR,
        ),

        "weekend_line_width": settings.get(
            "weekend_line_width",
            defaults.DEFAULT_WEEKEND_LINE_WIDTH,
        ),
        "holiday_line_width": settings.get(
            "holiday_line_width",
            defaults.DEFAULT_HOLIDAY_LINE_WIDTH,
        ),

        "show_weekend_bg": settings.get(
            "show_weekend_bg",
            False,
        ),
        "legend_position": settings.get(
            "legend_position",
            "right",
        ),
        "mark_anomalies": settings.get(
            "mark_anomalies",
            False,
        ),
        "dark_theme": settings.get(
            "dark_theme",
            False,
        ),

        "province_name": settings.get("province_name"),

        "title_template": settings["title_template"],
        "filename_template": settings["filename_template"],

        "classify_by_asset": settings.get(
            "classify_by_asset",
            False,
        ),

        "billing_dict": dict(
            settings.get("billing_dict", {})
        ),
        "per_group_multiplier": dict(
            settings.get("per_group_multiplier", {})
        ),
        "per_group_billing": dict(
            settings.get("per_group_billing", {})
        ),
        "price_periods": dict(
            settings.get("price_periods", {})
        ),

        "highlight_flags": highlight_flags,
    }
