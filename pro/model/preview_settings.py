# -*- coding: utf-8 -*-
from __future__ import annotations

import copy
import html
import json
import math
import re
import time
from collections import OrderedDict


DEFAULT_TEMPLATE = "{table_no}_{year_month}_负荷曲线"

MODES = ("none", "weekend", "holiday", "grouped")

DISPLAY_DEFAULTS = {
    "show_daily": True,
    "show_avg": True,
    "show_max_demand": False,
    "highlight_mode": "none",
    "weekday_color": "#FFFFFF",
    "weekend_color": "#E8F4FF",
    "holiday_color": "#FFE8E8",
    "weekend_line_width": 1,
    "holiday_line_width": 1,
    "show_weekend_bg": False,
    "legend_position": "right",
    "mark_anomalies": False,
    "dark_theme": False,
}

INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*]')

# 倍率/容量的唯一合法区间（模板、预览输入、确认清单共用）。
MULTIPLIER_MIN = 0.01
MULTIPLIER_MAX = 10_000_000.0
CAPACITY_MIN = 0.0
CAPACITY_MAX = 10_000_000.0


def in_range_number(value, minimum, maximum):
    """返回落在闭区间内的有限 float；类型不对、NaN/Inf 或越界返回 None。"""
    try:
        if isinstance(value, bool):
            return None
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None

    if not math.isfinite(number):
        return None

    if number < minimum or number > maximum:
        return None

    return number


def valid_multiplier(value):
    return in_range_number(value, MULTIPLIER_MIN, MULTIPLIER_MAX)


def valid_capacity(value):
    return in_range_number(value, CAPACITY_MIN, CAPACITY_MAX)


def load_template_json(path):
    """读取模板 JSON；标准库 json 默认接受 NaN/Infinity，这里直接拒绝。"""
    def _reject_constant(token):
        raise ValueError(f"模板文件包含非法数值: {token}")

    with open(path, "r", encoding="utf-8") as stream:
        return json.load(stream, parse_constant=_reject_constant)


def sanitize_template_settings(settings):
    """保持 v2.3.40 对缺字段、坏类型的不同处理；非有限/越界数值回退默认。"""
    if not isinstance(settings, dict):
        return {}

    out = dict(settings)

    def num(key, default, minimum=None, maximum=None):
        value = out.get(key, default)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            out[key] = default
            return

        number = float(value)

        if not math.isfinite(number):
            out[key] = default
            return

        if minimum is not None and number < minimum:
            out[key] = default
            return

        if maximum is not None and number > maximum:
            out[key] = default
            return

    def boolean(key, default):
        if not isinstance(out.get(key, default), bool):
            out[key] = default

    def text(key, default):
        if not isinstance(out.get(key, default), str):
            out[key] = default

    num("multiplier", 1.0, MULTIPLIER_MIN, MULTIPLIER_MAX)
    num("capacity_value", 0.0, CAPACITY_MIN, CAPACITY_MAX)
    num("weekend_line_width", 1)
    num("holiday_line_width", 1)

    for key in (
        "show_daily", "show_avg", "show_max_demand",
        "mark_anomalies", "billing_enabled",
        "show_weekend_bg", "dark_theme",
    ):
        boolean(key, key == "show_daily")

    text("title_template", "")
    text("filename_template", DEFAULT_TEMPLATE)

    for key, default in (
        ("weekday_color", "#FFFFFF"),
        ("weekend_color", "#E8F4FF"),
        ("holiday_color", "#FFE8E8"),
    ):
        value = out.get(key, default)
        if not isinstance(value, str) or not value.startswith("#"):
            out[key] = default

    if out.get("highlight_mode") not in MODES:
        out["highlight_mode"] = "none"

    if out.get("legend_position") not in ("right", "bottom"):
        out["legend_position"] = "right"

    return out


_sanitize_template_settings = sanitize_template_settings


def bounded(value, minimum, maximum, decimals, default):
    try:
        if isinstance(value, bool):
            raise ValueError
        value = float(value)
        if not math.isfinite(value):
            raise ValueError
    except (ValueError, TypeError, OverflowError):
        value = default

    return round(min(maximum, max(minimum, value)), decimals)


def mult_input(value):
    return bounded(value, MULTIPLIER_MIN, MULTIPLIER_MAX, 4, 1.0)


def capacity_input(value):
    return bounded(value, CAPACITY_MIN, CAPACITY_MAX, 2, 0.0)


def line_input(value):
    return bounded(value, 0.5, 5.0, 2, 1.0)


def periods_fingerprint(periods):
    return tuple(
        (p["start"], p["end"], p["type"])
        for p in periods
    )


def freeze(value):
    """生成可比较、可哈希的参数快照。"""
    if isinstance(value, dict):
        return tuple(
            (key, freeze(item))
            for key, item in sorted(value.items(), key=lambda pair: str(pair[0]))
        )
    if isinstance(value, (list, tuple)):
        return tuple(freeze(item) for item in value)
    if isinstance(value, float) and math.isnan(value):
        return ("nan",)
    return value


def render_fingerprint(multiplier, billing, options, periods, title):
    return (
        freeze(multiplier),
        freeze(billing),
        freeze(options),
        freeze(periods),
        title,
    )


class GroupSelection:
    def __init__(self, summaries, no_data_indices=()):
        self.summaries = list(summaries)
        self.no_data = {
            i for i in no_data_indices
            if isinstance(i, int) and 0 <= i < len(self.summaries)
        }
        self.checked = set(range(len(self.summaries))) - self.no_data
        self.sort_key = "按表号"
        self.search = ""
        self.collapsed = set()
        self.status = {
            i: "无数据" for i in self.no_data
        }

        self._snapshot = None
        self._deadline = 0.0

    def valid(self, idx):
        return 0 <= idx < len(self.summaries)

    def assets(self):
        return sorted({
            s.asset_value for s in self.summaries if s.asset_value
        })

    def groups(self):
        items = list(enumerate(self.summaries))

        if self.sort_key == "按月份":
            items.sort(key=lambda pair: pair[1].month_str)
        else:
            items.sort(key=lambda pair: pair[1].asset_value or "")

        grouped = OrderedDict()

        for idx, summary in items:
            asset = summary.asset_value or "未命名"
            grouped.setdefault(asset, []).append(idx)

        return grouped

    def parent_state(self, indices):
        valid = [
            i for i in indices
            if i not in self.no_data
        ]

        # 与旧版 all([]) 为 True 的边界保持一致。
        if all(i in self.checked for i in valid):
            return 2
        if any(i in self.checked for i in valid):
            return 1
        return 0

    def rows(self):
        text = self.search.strip().lower()
        result = []

        for asset, indices in self.groups().items():
            visible = [
                i for i in indices
                if not text
                or text in asset.lower()
                or text in self.summaries[i].month_str.lower()
            ]

            if not visible:
                continue

            expanded = bool(text) or asset not in self.collapsed

            result.append({
                "parentRow": True,
                "groupIndex": -1,
                "assetName": asset,
                "labelText": asset,
                "checkValue": self.parent_state(indices),
                "canCheck": True,
                "expandedRow": expanded,
                "statusText": "",
            })

            if expanded:
                for idx in visible:
                    result.append({
                        "parentRow": False,
                        "groupIndex": idx,
                        "assetName": asset,
                        "labelText": self.summaries[idx].month_str,
                        "checkValue": 2 if idx in self.checked else 0,
                        "canCheck": idx not in self.no_data,
                        "expandedRow": False,
                        "statusText": self.status.get(idx, "等待加载..."),
                    })

        return result

    def toggle_expanded(self, asset):
        if asset in self.collapsed:
            self.collapsed.remove(asset)
        else:
            self.collapsed.add(asset)

    def set_group(self, idx, checked):
        if not self.valid(idx) or idx in self.no_data:
            return

        if checked:
            self.checked.add(idx)
        else:
            self.checked.discard(idx)

    def set_asset(self, asset, checked):
        for idx in self.groups().get(asset, []):
            self.set_group(idx, checked)

    def set_all(self, checked, now=None):
        if now is None:
            now = time.monotonic()

        self._snapshot = self.checked.copy()
        self._deadline = now + 2.0

        self.checked = (
            set(range(len(self.summaries))) - self.no_data
            if checked else set()
        )

    def undo_check(self, now=None):
        if now is None:
            now = time.monotonic()

        if self._snapshot is None or now >= self._deadline:
            self._snapshot = None
            return False

        self.checked = self._snapshot.copy() - self.no_data
        self._snapshot = None
        return True

    def select_assets(self, assets):
        targets = set(assets)
        for idx, summary in enumerate(self.summaries):
            if summary.asset_value in targets:
                self.set_group(idx, True)


class PerGroupSettings:
    """旧 _PerGroupSettings 的纯 Python 实现。"""

    def __init__(self, summaries, global_multiplier, billing_dict=None):
        self.summaries = list(summaries)
        self.global_multiplier = global_multiplier

        self._custom_mult = {}
        self._custom_billing = {}
        self._global_billing = copy.deepcopy(billing_dict or {})

        self._history_mult = {}
        self._history_billing = {}

    def effective_multiplier(self, idx):
        return self._custom_mult.get(idx, self.global_multiplier)

    def effective_billing(self, idx):
        if idx in self._custom_billing:
            return self._custom_billing[idx]

        return self._global_billing.get(
            self.summaries[idx].asset_value
        )

    def set_custom_multiplier(self, idx, value):
        self._history_mult[idx] = self.effective_multiplier(idx)
        self._custom_mult[idx] = value

    def clear_custom_multiplier(self, idx):
        self._history_mult[idx] = self.effective_multiplier(idx)
        self._custom_mult.pop(idx, None)

    def set_custom_billing(self, idx, billing):
        self._history_billing[idx] = copy.deepcopy(
            self._custom_billing.get(idx)
            or self._global_billing.get(
                self.summaries[idx].asset_value
            )
        )

        if billing is None:
            self._custom_billing.pop(idx, None)
        else:
            self._custom_billing[idx] = copy.deepcopy(billing)

    def clear_custom_billing(self, idx):
        self.set_custom_billing(idx, None)

    def has_custom_mult(self, idx):
        return idx in self._custom_mult

    def has_custom_bill(self, idx):
        return idx in self._custom_billing

    def set_global_multiplier(self, value):
        self.global_multiplier = value

    def set_global_billing(self, asset, billing):
        if billing is None:
            self._global_billing.pop(asset, None)
        else:
            self._global_billing[asset] = copy.deepcopy(billing)

    def get_custom_multipliers(self):
        return self._custom_mult.copy()

    def get_custom_billings(self):
        return copy.deepcopy(self._custom_billing)

    def undo_last_mult(self, idx):
        if idx not in self._history_mult:
            return False

        value = self._history_mult.pop(idx)

        if value == self.global_multiplier:
            self._custom_mult.pop(idx, None)
        else:
            self._custom_mult[idx] = value

        return True

    def undo_last_bill(self, idx):
        if idx not in self._history_billing:
            return False

        billing = self._history_billing.pop(idx)

        if billing is None:
            self._custom_billing.pop(idx, None)
        else:
            # 保留旧语义：撤销到资产容量时会形成专属容量。
            self._custom_billing[idx] = billing

        return True

    def apply_global_multiplier(self, value):
        self.set_global_multiplier(value)
        for idx in range(len(self.summaries)):
            self.clear_custom_multiplier(idx)

    def apply_global_billing(self, billing):
        for asset in {s.asset_value for s in self.summaries}:
            self.set_global_billing(asset, billing)

        for idx in range(len(self.summaries)):
            self.clear_custom_billing(idx)


class PreviewSession:
    def __init__(
        self,
        summaries,
        config,
        *,
        initial_multiplier=None,
        initial_show_max_demand=False,
        output_dir="",
        no_data_indices=(),
        defaults=None,
    ):
        self.summaries = list(summaries)
        self.config = config

        # 普通预览未显式给倍率时，恢复上次持久化的 last_multiplier。
        if initial_multiplier is None:
            initial_multiplier = config.app_set("last_multiplier", 1.0)

        initial_multiplier = mult_input(initial_multiplier)

        self.selection = GroupSelection(
            self.summaries, no_data_indices
        )

        self.current = 0 if self.summaries else -1

        self.defaults = dict(DISPLAY_DEFAULTS)
        self.defaults.update(defaults or {})

        self.options = {
            key: config.app_set(key, default)
            for key, default in self.defaults.items()
        }

        self.options["show_max_demand"] = (
            initial_show_max_demand
            if initial_show_max_demand is not None
            else False
        )

        if self.options["highlight_mode"] not in MODES:
            self.options["highlight_mode"] = "none"

        if self.options["legend_position"] not in ("right", "bottom"):
            self.options["legend_position"] = "right"

        for key in ("weekend_line_width", "holiday_line_width"):
            self.options[key] = line_input(self.options[key])

        self.settings = PerGroupSettings(
            self.summaries, initial_multiplier
        )

        self.mult_draft = mult_input(initial_multiplier)
        self.bill_enabled = False
        self.capacity_draft = 0.0

        self.output_dir = output_dir
        self.province = None

        self.classify = bool(
            config.app_set("classify_by_asset", False)
        )
        # 确认清单里改过的高亮勾选（resume 时由 PreviewBridge 回填）。
        # None 表示还没有经过确认页回传，result() 默认全选为 True。
        self.highlight_flags = None

        self.title = config.app_set(
            "last_title_template", DEFAULT_TEMPLATE
        )
        self.filename = config.app_set(
            "last_filename_template", DEFAULT_TEMPLATE
        )

        self.template_name = ""

        self.refresh_inputs()

    @property
    def valid(self):
        return 0 <= self.current < len(self.summaries)

    @property
    def current_summary(self):
        return self.summaries[self.current] if self.valid else None

    def refresh_inputs(self):
        if not self.valid:
            return

        self.mult_draft = mult_input(
            self.settings.effective_multiplier(self.current)
        )
        self.refresh_billing()

    def refresh_billing(self):
        billing = (
            self.settings.effective_billing(self.current)
            if self.valid else None
        )
        self.capacity_draft = capacity_input(
            billing.get("value", 0.0) if billing else 0.0
        )

    def navigate(self, idx):
        if not 0 <= idx < len(self.summaries):
            return False

        self.current = idx
        self.refresh_inputs()
        return True

    def scope_indices(self, scope):
        if scope == "current":
            return [self.current] if self.valid else []

        if scope == "selected":
            return sorted(self.selection.checked)

        if scope == "all":
            return list(range(len(self.summaries)))

        raise ValueError("未知应用范围")

    def apply_multiplier(self, scope):
        indices = self.scope_indices(scope)
        value = mult_input(self.mult_draft)

        if scope == "all":
            self.settings.apply_global_multiplier(value)
        else:
            for idx in indices:
                self.settings.set_custom_multiplier(idx, value)

        if self.current in indices:
            self.refresh_inputs()

        return indices

    def apply_billing(self, scope):
        indices = self.scope_indices(scope)

        billing = (
            {
                "type": "capacity",
                "value": capacity_input(self.capacity_draft),
            }
            if self.bill_enabled else None
        )

        if scope == "all":
            self.settings.apply_global_billing(billing)
        else:
            for idx in indices:
                self.settings.set_custom_billing(idx, billing)

        if self.current in indices:
            self.refresh_billing()

        return indices

    def apply_peak_values(self, values):
        for idx, value in values.items():
            self.settings.set_custom_billing(
                idx, {"type": "capacity", "value": value}
            )

        self.bill_enabled = True
        self.refresh_billing()

    def set_option(self, key, value):
        if key not in DISPLAY_DEFAULTS:
            raise KeyError(key)

        if key == "highlight_mode" and value not in MODES:
            return False

        if key == "legend_position" and value not in ("right", "bottom"):
            return False

        if key.endswith("_line_width"):
            value = line_input(value)

        if isinstance(DISPLAY_DEFAULTS[key], bool):
            value = bool(value)

        if self.options.get(key) == value:
            return False

        self.options[key] = value
        return True

    def periods_for(self, idx, parse_month):
        if not self.province:
            return []

        month = parse_month(self.summaries[idx].month_str)

        if month is None:
            return []

        return self.config.get_periods_for_month(
            self.province, month
        )

    def make_template(self):
        return {
            "multiplier": self.settings.global_multiplier,
            **copy.deepcopy(self.options),
            "billing_enabled": self.bill_enabled,
            "capacity_value": self.capacity_draft,
            "title_template": self.title,
            "filename_template": self.filename,
        }

    def load_template(self, raw):
        settings = sanitize_template_settings(raw)

        if not settings:
            return False

        opts = dict(self.defaults)

        # 注意旧加载器：show_max_demand 缺字段时是 True。
        opts["show_daily"] = settings.get("show_daily", True)
        opts["show_avg"] = settings.get("show_avg", True)
        opts["show_max_demand"] = settings.get(
            "show_max_demand", True
        )

        for key in self.defaults:
            if key in settings:
                opts[key] = settings[key]

        opts["weekend_line_width"] = line_input(
            opts["weekend_line_width"]
        )
        opts["holiday_line_width"] = line_input(
            opts["holiday_line_width"]
        )

        self.options = opts

        # 旧版模型使用模板原数值，输入框单独做范围约束。
        multiplier = settings.get("multiplier", 1.0)
        capacity = settings.get("capacity_value", 0.0)

        self.settings = PerGroupSettings(
            self.summaries, multiplier
        )

        self.bill_enabled = settings.get(
            "billing_enabled", False
        )

        if self.bill_enabled:
            for asset in {s.asset_value for s in self.summaries}:
                self.settings.set_global_billing(
                    asset,
                    {"type": "capacity", "value": capacity},
                )

        self.mult_draft = mult_input(multiplier)
        self.capacity_draft = capacity_input(capacity)

        self.title = settings.get("title_template", "")
        self.filename = settings.get(
            "filename_template", DEFAULT_TEMPLATE
        )

        return True

    def info_html(self):
        if not self.valid:
            return ""

        idx = self.current
        summary = self.current_summary
        multiplier = self.settings.effective_multiplier(idx)

        data_format = (summary.mapping or {}).get("format_type")

        if data_format == "accumulated":
            fmt = "正向有功示数表（已自动差分）"
        elif data_format in ("wide", "wide_transposed"):
            fmt = "宽表"
        else:
            fmt = "长表"

        asset = html.escape(str(summary.asset_value or "未命名"))
        month = html.escape(str(summary.month_str))

        return (
            f"<b>表号:</b> {asset}<br>"
            f"<b>月份:</b> {month}<br>"
            f"<b>日期数:</b> {summary.date_count}　"
            f"<b>时间点数:</b> {summary.time_points}<br>"
            f"<b>负荷范围:</b> "
            f"{summary.min_val * multiplier:.2f} ~ "
            f"{summary.max_val * multiplier:.2f}<br>"
            f"<b>数据格式:</b> {fmt}"
        )

    def scan_summary(self):
        lines = ["所有分组统计信息：", ""]

        for idx, summary in enumerate(self.summaries):
            fmt = (summary.mapping or {}).get("format_type")

            suffix = ""
            if fmt == "accumulated":
                suffix = " (示数转功率)"
            elif fmt in ("wide", "wide_transposed"):
                suffix = " (宽表)"

            lines.append(
                f"【{summary.asset_value or '未命名'}】"
                f"{summary.month_str} | 日期:{summary.date_count} | "
                f"点数:{summary.time_points} | "
                f"范围:{summary.min_val:.2f}~{summary.max_val:.2f} | "
                f"{self.selection.status.get(idx, '')}{suffix}"
            )

        return "\n".join(lines)

    def title_preview(self, parse_title):
        if not self.valid:
            return ""

        summary = self.current_summary
        template = self.title.strip()

        if not template:
            return "预览: (空)"

        ctx = {
            "year_month": summary.month_str,
            "table_no": summary.asset_value or "未命名",
            "asset": summary.asset_value or "未命名",
            "sheet": summary.sheet_name,
        }

        return "预览: " + parse_title(template, ctx)

    def filename_warning(self):
        if INVALID_FILENAME_RE.search(self.filename):
            return "⚠ 包含非法字符，将替换为下划线"
        return ""

    def result(self):
        checked = self.selection.checked.copy()

        if not checked:
            raise ValueError("请至少选择一个分组")

        billing_dict = {}

        for idx in checked:
            billing = self.settings.effective_billing(idx)
            if billing:
                billing_dict[idx] = copy.deepcopy(billing)

        periods = (
            self.config.get_periods_for_all_months(self.province)
            if self.province else {}
        )

        if self.highlight_flags is None:
            highlight = {idx: True for idx in checked}
        else:
            highlight = {
                idx: bool(self.highlight_flags.get(idx, True))
                for idx in checked
            }

        return {
            "selected_indices": list(checked),
            "global_multiplier": self.settings.global_multiplier,
            "per_group_multiplier": (
                self.settings.get_custom_multipliers()
            ),
            "per_group_billing": (
                self.settings.get_custom_billings()
            ),
            "output_dir": self.output_dir,
            "province_name": self.province,
            **copy.deepcopy(self.options),
            "title_template": self.title.strip(),
            "filename_template": self.filename.strip(),
            "billing_dict": billing_dict,
            "classify_by_asset": self.classify,
            "price_periods": copy.deepcopy(periods),
            "highlight_flags": highlight,
        }

    def persist(self):
        for key, value in self.options.items():
            self.config.set_app(key, value)

        values = {
            "last_province_name": self.province or "无",
            "last_billing_enabled": self.bill_enabled,
            "last_billing_value": str(self.capacity_draft),
            "last_title_template": self.title,
            "last_filename_template": self.filename,
            "classify_by_asset": self.classify,
            "last_multiplier": self.settings.global_multiplier,
        }

        for key, value in values.items():
            self.config.set_app(key, value)


def date_panel_html(dates, options, parse_date, get_day_type):
    if dates is None:
        return "<i>无法加载日期数据</i>"

    mode = options["highlight_mode"]
    enable_holiday = mode in ("holiday", "grouped")

    lines = []

    if mode == "none":
        lines.append(
            '<span style="color:gray;font-style:italic;">'
            "当前未启用日期突出，曲线颜色无特殊含义"
            "</span><br>"
        )

    weekdays = "一二三四五六日"

    for date in dates:
        parsed = parse_date(date)
        day = f" 周{weekdays[parsed.weekday()]}" if parsed else ""
        text = html.escape(str(date) + day)

        if mode == "none":
            lines.append(text)
            continue

        kind = get_day_type(date, enable_holiday=enable_holiday)

        if kind == "holiday":
            color = options["holiday_color"]
            tag = "节假日"
        elif kind == "weekend":
            color = options["weekend_color"]
            tag = "周末"
        else:
            color = options["weekday_color"]
            tag = "工作日"

        color = html.escape(str(color), quote=True)

        lines.append(
            f'<span style="color:{color};font-weight:bold;">'
            f"{text}</span> ({tag})"
        )

    return "<br>".join(lines)
