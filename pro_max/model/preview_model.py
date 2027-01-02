"""B8-02 预览纯逻辑。

禁止在本模块导入 PySide6。
所有分组索引均对应 Runner.summaries 原始索引。
"""

from __future__ import annotations

import copy
import math
import re
import time

from collections import OrderedDict
from dataclasses import dataclass
from typing import Any

from services.capacity import resolve_capacity_kw


DEFAULT_TEMPLATE = "{table_no}_{year_month}_负荷曲线"

HIGHLIGHT_MODES = (
    "none",
    "weekend",
    "holiday",
    "grouped",
)

LEGEND_POSITIONS = (
    "right",
    "bottom",
)

FIT_CLUSTER_ALGORITHMS = frozenset({
    "kmedoids",
    "gmm",
    "dtw_kmedoids",
    "ahc_dtw",
})

DEFAULT_FIT_NAMES = OrderedDict([
    ("none", "不拟合"),
    ("percentile", "分位数包络"),
    ("kmedoids", "K-medoids"),
    ("gmm", "GMM"),
    ("svd", "SVD"),
    ("dtw_kmedoids", "DTW-KM"),
    ("ahc_dtw", "AHC-DTW"),
])

BOOL_FIELDS = frozenset({
    "show_daily",
    "show_avg",
    "show_max_demand",
    "show_weekend_bg",
    "mark_anomalies",
    "dark_theme",
    "fit_enabled",
    "replace_with_fit",
    "show_fit_clusters",
    "auto_k",
    "clean_enabled",
    "billing_enabled",
    "classify_by_asset",
})

COLOR_FIELDS = frozenset({
    "weekday_color",
    "weekend_color",
    "holiday_color",
})

DISPLAY_FIELDS = frozenset({
    "show_daily",
    "show_avg",
    "show_max_demand",
    "highlight_mode",
    "weekday_color",
    "weekend_color",
    "holiday_color",
    "weekend_line_width",
    "holiday_line_width",
    "show_weekend_bg",
    "legend_position",
    "mark_anomalies",
    "dark_theme",
})

RENDER_FIELDS = DISPLAY_FIELDS | frozenset({
    "fit_enabled",
    "fit_algorithm",
    "fit_param",
    "replace_with_fit",
    "show_fit_clusters",
    "auto_k",
    "title_template",
})

TEMPLATE_FIELDS = DISPLAY_FIELDS | frozenset({
    "billing_enabled",
    "capacity_value",
    "title_template",
    "filename_template",
})

INVALID_FILENAME = re.compile(r'[<>:"/\\|?*]')

_MISSING = object()


def value_of(obj, key, default=None):
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def bounded_number(value, lower, upper, name):
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name}必须是数字") from exc

    if not math.isfinite(number):
        raise ValueError(f"{name}必须是有限数字")

    if not lower <= number <= upper:
        raise ValueError(
            f"{name}必须在 {lower:g}～{upper:g} 之间"
        )

    return number


def multiplier_value(value):
    return round(
        bounded_number(value, 0.01, 10000000.0, "倍率"),
        4,
    )


def capacity_value(value):
    return round(
        bounded_number(value, 0.0, 10000000.0, "容量"),
        2,
    )


def make_billing(
    value=None,
    *,
    capacity_basis="active_kw",
    transformer_kva=None,
    power_factor=0.9,
):
    """容量线（K8）：默认 active_kw 走原 capacity_value() 校验/舍入（旧行为）；
    transformer_kva 时用 transformer_kva × power_factor 折成 kW（resolve_capacity_kw）。
    返回值永远是 kW 单位的 {"type": "capacity", "value": kW}，下游不感知口径。
    """
    active = capacity_basis == "active_kw"

    kw = resolve_capacity_kw(
        capacity_basis=capacity_basis,
        capacity_kw=capacity_value(value) if active else None,
        transformer_kva=transformer_kva,
        power_factor=power_factor,
    )

    if kw is None:
        raise ValueError("请提供变压器容量(kVA)")

    return {
        "type": "capacity",
        "value": kw if active else capacity_value(kw),
    }


def month_number(month_str):
    text = str(month_str or "")

    try:
        part = text.split("-")[1] if "-" in text else text
        value = int(part)
        return value if 1 <= value <= 12 else 1
    except (TypeError, ValueError, IndexError):
        return 1


def freeze(value):
    """构造按内容比较的指纹，不使用 id(periods)。"""
    if isinstance(value, dict):
        return tuple(sorted(
            (str(k), freeze(v))
            for k, v in value.items()
        ))

    if isinstance(value, (list, tuple)):
        return tuple(freeze(v) for v in value)

    if isinstance(value, set):
        return tuple(sorted(
            (freeze(v) for v in value),
            key=repr,
        ))

    if hasattr(value, "value"):
        return freeze(value.value)

    return value


@dataclass(frozen=True)
class GroupInfo:
    index: int
    asset: Any
    month: str
    sheet: str
    date_count: int
    time_points: int
    min_val: float
    max_val: float
    format_type: str
    dropped_ratio: float
    conversion_failed: bool

    @classmethod
    def from_summary(cls, index, summary):
        mapping = value_of(summary, "mapping", None) or {}

        return cls(
            index=index,
            asset=value_of(summary, "asset_value"),
            month=str(value_of(summary, "month_str", "") or ""),
            sheet=str(value_of(summary, "sheet_name", "") or ""),
            date_count=int(value_of(summary, "date_count", 0) or 0),
            time_points=int(value_of(summary, "time_points", 0) or 0),
            min_val=float(value_of(summary, "min_val", 0.0) or 0.0),
            max_val=float(value_of(summary, "max_val", 0.0) or 0.0),
            format_type=str(mapping.get("format_type", "long")),
            dropped_ratio=float(
                value_of(summary, "dropped_ratio", 0.0) or 0.0
            ),
            conversion_failed=bool(
                value_of(summary, "conversion_failed", False)
            ),
        )

    @property
    def asset_label(self):
        return str(self.asset or "未命名")

    @property
    def format_label(self):
        if self.format_type == "accumulated":
            return "正向有功示数表（已自动差分）"

        if self.format_type in ("wide", "wide_transposed"):
            return "宽表"

        return "长表"

    @property
    def precision(self):
        if self.time_points <= 0:
            return "未知"

        return f"{1440 / self.time_points:.0f} 分钟"


class GroupSelection:
    """分组树、父子勾选、排序、过滤及两秒恢复。"""

    def __init__(self, groups, no_data=None, clock=None):
        self.groups = list(groups)
        self.no_data = set(no_data or ())
        self.clock = clock or time.monotonic

        self.selected = set(range(len(self.groups))) - self.no_data

        self.sort_key = "按表号"
        self.filter_text = ""
        self.collapsed = set()
        self.status = {}

        self._undo = None
        self._redo = None
        self._deadline = 0.0

    def valid(self, idx):
        return (
            0 <= idx < len(self.groups)
            and idx not in self.no_data
        )

    def selectable(self):
        return set(range(len(self.groups))) - self.no_data

    def set_all(self, checked):
        self._undo = self.selected.copy()
        self._redo = None
        self._deadline = self.clock() + 2.0

        self.selected = self.selectable() if checked else set()

    def undo(self):
        if self._undo is None or self.clock() > self._deadline:
            self._undo = None
            return False

        self._redo = self.selected.copy()
        self.selected = self._undo & self.selectable()
        self._undo = None
        self._deadline = self.clock() + 2.0
        return True

    def redo(self):
        if self._redo is None or self.clock() > self._deadline:
            self._redo = None
            return False

        self._undo = self.selected.copy()
        self.selected = self._redo & self.selectable()
        self._redo = None
        self._deadline = self.clock() + 2.0
        return True

    def set_index(self, idx, checked):
        if not self.valid(idx):
            return

        if checked:
            self.selected.add(idx)
        else:
            self.selected.discard(idx)

        self._redo = None

    def asset_indices(self, asset_label):
        return {
            group.index
            for group in self.groups
            if (
                group.asset_label == asset_label
                and self.valid(group.index)
            )
        }

    def set_asset(self, asset_label, checked):
        indices = self.asset_indices(asset_label)

        if checked:
            self.selected.update(indices)
        else:
            self.selected.difference_update(indices)

        self._redo = None

    def add_assets(self, assets):
        targets = set(assets)

        self.selected.update(
            g.index for g in self.groups
            if (
                g.asset
                and g.asset_label in targets
                and self.valid(g.index)
            )
        )

        self._redo = None

    def assets(self):
        return sorted({
            g.asset_label for g in self.groups if g.asset
        })

    def set_no_data(self, idx, unavailable=True):
        if unavailable:
            self.no_data.add(idx)
            self.selected.discard(idx)
        else:
            self.no_data.discard(idx)

    def toggle_expanded(self, asset_label):
        if asset_label in self.collapsed:
            self.collapsed.remove(asset_label)
        else:
            self.collapsed.add(asset_label)

    def parent_state(self, indices):
        available = set(indices) - self.no_data

        if not available:
            return 0

        checked = len(available & self.selected)

        if checked == 0:
            return 0

        if checked == len(available):
            return 2

        return 1

    def rows(self):
        groups = list(self.groups)

        if self.sort_key == "按月份":
            groups.sort(key=lambda g: g.month)
        else:
            groups.sort(
                key=lambda g: str(g.asset or "")
            )

        grouped = OrderedDict()

        for group in groups:
            grouped.setdefault(
                group.asset_label, []
            ).append(group)

        query = self.filter_text.strip().casefold()
        result = []

        for asset, children in grouped.items():
            matches = [
                g for g in children
                if (
                    not query
                    or query in asset.casefold()
                    or query in g.month.casefold()
                )
            ]

            if not matches:
                continue

            expanded = bool(query) or asset not in self.collapsed

            child_indices = [g.index for g in children]
            available = set(child_indices) - self.no_data

            result.append({
                "kind": "asset",
                "groupIndex": -1,
                "asset": asset,
                "label": asset,
                "checkState": self.parent_state(child_indices),
                "checkable": bool(available),
                "expanded": expanded,
                "status": (
                    f"{len(available & self.selected)}"
                    f" / {len(available)}"
                ),
            })

            if not expanded:
                continue

            for group in matches:
                idx = group.index
                disabled = idx in self.no_data

                result.append({
                    "kind": "month",
                    "groupIndex": idx,
                    "asset": asset,
                    "label": group.month,
                    "checkState": 2 if idx in self.selected else 0,
                    "checkable": not disabled,
                    "expanded": False,
                    "status": (
                        "无数据" if disabled
                        else self.status.get(idx, "等待加载…")
                    ),
                })

        return result


@dataclass
class SettingChange:
    indices: tuple
    before: dict
    after: dict
    global_before: Any = None
    global_after: Any = None
    global_changed: bool = False
    # K8 undo/redo 原子恢复（GPT 复审 C2-3）：basis / kVA / PF 三元组的前后快照
    form_before: dict | None = None
    form_after: dict | None = None


class GroupSettings:
    """保留全局值、专属覆盖及按修改批次撤销/重做。"""

    def __init__(
        self,
        groups,
        global_multiplier=1.0,
        global_billing=None,
    ):
        self.groups = groups

        self.global_multiplier = multiplier_value(global_multiplier)
        self.global_billing = copy.deepcopy(global_billing or {})

        self.custom_multiplier = {}
        self.custom_billing = {}

        self._undo = {"mult": [], "bill": []}
        self._redo = {"mult": [], "bill": []}

    def effective_multiplier(self, idx):
        return self.custom_multiplier.get(
            idx,
            self.global_multiplier,
        )

    def effective_billing(self, idx):
        if idx in self.custom_billing:
            return copy.deepcopy(self.custom_billing[idx])

        asset = self.groups[idx].asset

        return copy.deepcopy(
            self.global_billing.get(asset)
        )

    def _target(self, kind):
        if kind == "mult":
            return self.custom_multiplier

        if kind == "bill":
            return self.custom_billing

        raise ValueError("未知设置类型")

    def _snapshot(self, kind, indices):
        target = self._target(kind)

        return {
            idx: (
                copy.deepcopy(target[idx])
                if idx in target else _MISSING
            )
            for idx in indices
        }

    def _global(self, kind):
        if kind == "mult":
            return self.global_multiplier

        return copy.deepcopy(self.global_billing)

    def _restore(self, kind, snapshot, global_value, global_changed):
        target = self._target(kind)

        for idx, value in snapshot.items():
            if value is _MISSING:
                target.pop(idx, None)
            else:
                target[idx] = copy.deepcopy(value)

        if global_changed:
            if kind == "mult":
                self.global_multiplier = global_value
            else:
                self.global_billing = copy.deepcopy(global_value)

    def _record(self, kind, change):
        stack = self._undo[kind]
        stack.append(change)

        # 限制历史快照，防止大量分组反复全局修改导致内存增长。
        if len(stack) > 30:
            del stack[:-30]

        self._redo[kind].clear()

    def apply(self, kind, indices, value, *, as_global=False,
              capacity_basis="active_kw", transformer_kva=None, power_factor=0.9,
              form_before=None, form_after=None):
        indices = tuple(sorted(set(int(i) for i in indices)))

        if not indices:
            raise ValueError("没有可应用的分组")

        if any(i < 0 or i >= len(self.groups) for i in indices):
            raise ValueError("存在无效的分组索引")

        if kind == "mult":
            normalized = multiplier_value(value)
        elif kind == "bill":
            if value is None and not (
                capacity_basis == "transformer_kva" and transformer_kva is not None
            ):
                normalized = None
            else:
                normalized = make_billing(
                    value,
                    capacity_basis=capacity_basis,
                    transformer_kva=transformer_kva,
                    power_factor=power_factor,
                )
        else:
            raise ValueError("未知设置类型")

        if as_global:
            indices = tuple(range(len(self.groups)))

        target = self._target(kind)
        before = self._snapshot(kind, indices)
        old_global = self._global(kind)

        if as_global:
            target.clear()

            if kind == "mult":
                self.global_multiplier = normalized
            else:
                self.global_billing.clear()

                if normalized is not None:
                    for group in self.groups:
                        self.global_billing[group.asset] = (
                            copy.deepcopy(normalized)
                        )
        else:
            for idx in indices:
                if normalized is None:
                    # 与旧版 set_custom_billing(idx, None) 一致：
                    # 清除专属覆盖，回退全局容量。
                    target.pop(idx, None)
                else:
                    target[idx] = copy.deepcopy(normalized)

        self._record(kind, SettingChange(
            indices=indices,
            before=before,
            after=self._snapshot(kind, indices),
            global_before=old_global,
            global_after=self._global(kind),
            global_changed=as_global,
            form_before=form_before,
            form_after=form_after,
        ))

        return set(indices)

    def apply_demand(self, values):
        normalized = {}

        for idx, value in values.items():
            idx = int(idx)

            if not 0 <= idx < len(self.groups):
                raise ValueError("无效的最大需量分组")

            number = float(value)

            # v3.2.31fix（F-JOBS-02）：容量线必须是非负有限值（全负负荷 fallback 曾写入 -5）。
            if not math.isfinite(number) or number < 0 or number > 1e7:
                continue

            normalized[idx] = {
                "type": "capacity",
                "value": number,
            }

        if not normalized:
            raise ValueError("未计算出有效的最大需量")

        indices = tuple(sorted(normalized))
        before = self._snapshot("bill", indices)

        self.custom_billing.update(normalized)

        self._record("bill", SettingChange(
            indices=indices,
            before=before,
            after=self._snapshot("bill", indices),
        ))

        return set(indices)

    def undo(self, kind):
        if not self._undo[kind]:
            return set()

        change = self._undo[kind].pop()

        self._restore(
            kind,
            change.before,
            change.global_before,
            change.global_changed,
        )

        self._redo[kind].append(change)
        return set(change.indices)

    def redo(self, kind):
        if not self._redo[kind]:
            return set()

        change = self._redo[kind].pop()

        self._restore(
            kind,
            change.after,
            change.global_after,
            change.global_changed,
        )

        self._undo[kind].append(change)
        return set(change.indices)

    def can_undo(self, kind):
        return bool(self._undo[kind])

    def can_redo(self, kind):
        return bool(self._redo[kind])


def initial_form(defaults, constants=None):
    defaults = dict(defaults or {})
    constants = dict(constants or {})

    form = {
        "show_daily": True,
        "show_avg": True,
        "show_max_demand": False,
        "highlight_mode": "none",
        "weekday_color": constants.get(
            "weekday_color", "#4472C4"
        ),
        "weekend_color": constants.get(
            "weekend_color", "#ED7D31"
        ),
        "holiday_color": constants.get(
            "holiday_color", "#C00000"
        ),
        "weekend_line_width": constants.get(
            "weekend_line_width", 1.5
        ),
        "holiday_line_width": constants.get(
            "holiday_line_width", 2.0
        ),
        "show_weekend_bg": False,
        "legend_position": "right",
        "mark_anomalies": False,
        "dark_theme": False,
        "fit_enabled": False,
        "fit_algorithm": "none",
        "fit_param": 90.0,
        "replace_with_fit": False,
        "show_fit_clusters": True,
        "auto_k": False,
        "clean_enabled": False,
        "clean_mode": "replace",
        "clean_threshold": 3.0,
        "billing_enabled": False,
        "capacity_value": 0.0,
        # K8 容量线单位（共存优化 · P1-6）：active_kw（旧行为）| transformer_kva
        "capacity_basis": "active_kw",
        "transformer_kva": 0.0,
        "power_factor": 0.9,
        "province_name": "",
        "output_dir": "",
        "title_template": DEFAULT_TEMPLATE,
        "filename_template": DEFAULT_TEMPLATE,
        "classify_by_asset": False,
    }

    for key in tuple(form):
        if key in defaults and defaults[key] is not None:
            form[key] = defaults[key]

    province = form["province_name"]
    form["province_name"] = (
        "" if province in ("", "无", None) else str(province)
    )

    form["fit_enabled"] = bool(
        defaults.get(
            "enable_fit_overlay",
            form["fit_enabled"],
        )
    )

    algo = form["fit_algorithm"]

    if algo == "percentile":
        form["fit_param"] = defaults.get("fit_percentile", 90.0)
    elif algo == "svd":
        form["fit_param"] = (
            float(defaults.get("fit_n_components", 0.9)) * 100
        )
    elif algo in FIT_CLUSTER_ALGORITHMS:
        form["fit_param"] = defaults.get("fit_n_clusters", 3)

    return form


class PreviewSession:
    def __init__(
        self,
        summaries,
        defaults=None,
        *,
        no_data=None,
        fit_names=None,
        fit_guides=None,
        constants=None,
        title_parser=None,
    ):
        self.summaries = list(summaries)
        self.groups = [
            GroupInfo.from_summary(i, summary)
            for i, summary in enumerate(self.summaries)
        ]

        if not self.groups:
            raise ValueError("没有可预览的分组")

        defaults = dict(defaults or {})

        self.form = initial_form(defaults, constants)
        self.initial_output_dir = self.form["output_dir"]

        self.selection = GroupSelection(self.groups, no_data)

        if "selected_indices" in defaults:
            self.selection.selected = {
                int(i) for i in defaults["selected_indices"]
                if self.selection.valid(int(i))
            }

        self.settings = GroupSettings(
            self.groups,
            defaults.get("global_multiplier", 1.0),
        )

        for key, value in (
            defaults.get("per_group_multiplier") or {}
        ).items():
            idx = int(key)

            if 0 <= idx < len(self.groups):
                self.settings.custom_multiplier[idx] = (
                    multiplier_value(value)
                )

        initial_billing = dict(
            defaults.get("billing_dict") or {}
        )
        initial_billing.update(
            defaults.get("per_group_billing") or {}
        )

        for key, bill in initial_billing.items():
            idx = int(key)

            if (
                0 <= idx < len(self.groups)
                and isinstance(bill, dict)
                and "value" in bill
            ):
                self.settings.custom_billing[idx] = (
                    copy.deepcopy(bill)
                )

        self.fit_names = OrderedDict(
            fit_names or DEFAULT_FIT_NAMES
        )
        self.fit_guides = dict(fit_guides or {})
        self.title_parser = title_parser

        if self.form["fit_algorithm"] not in self.fit_names:
            self.form["fit_algorithm"] = "none"
            self.form["fit_enabled"] = False

        self.current = 0
        self.periods = copy.deepcopy(
            defaults.get("price_periods") or {}
        )

        self.cleaned = {}
        self.clean_stats = {}
        self.resampled = {}

        self.data_revision = {
            i: 0 for i in range(len(self.groups))
        }

        self.sync_editor()

    @property
    def count(self):
        return len(self.groups)

    @property
    def current_group(self):
        return self.groups[self.current]

    def navigate(self, idx):
        idx = int(idx)

        if not 0 <= idx < self.count:
            return False

        self.current = idx
        self.sync_editor()
        return True

    def sync_editor(self):
        self.multiplier_editor = (
            self.settings.effective_multiplier(self.current)
        )

        billing = self.settings.effective_billing(self.current)

        self.form["capacity_value"] = (
            float(billing.get("value", 0.0))
            if billing else 0.0
        )

    def scope_indices(self, scope):
        if scope == "current":
            return {self.current}

        if scope == "selected":
            return self.selection.selected.copy()

        if scope == "all":
            return set(range(self.count))

        if scope == "same_asset":
            asset = self.current_group.asset

            return {
                g.index for g in self.groups
                if (
                    g.asset == asset
                    and g.index not in self.selection.no_data
                )
            }

        raise ValueError("未知的应用范围")

    def apply_setting(self, kind, scope, value=None):
        indices = self.scope_indices(scope)

        if not indices:
            raise ValueError("没有选中任何分组")

        # K8 undo/redo 原子：apply 前记录 form 三元组（basis / kVA / PF）
        before_form = {
            "capacity_basis": self.form.get("capacity_basis", "active_kw"),
            "transformer_kva": float(self.form.get("transformer_kva", 0.0) or 0.0),
            "power_factor": float(self.form.get("power_factor", 0.9) or 0.9),
        }
        after_form = before_form

        extra = {}

        if (kind == "bill" and value is not None
                and self.form.get("capacity_basis") == "transformer_kva"):
            # K8：容量线单位=变压器容量（kVA）时，调用方传进来的 value 当 kVA 数
            # → GroupSettings.apply 里用 transformer_kva × power_factor 折成 kW 存 billing。
            # value is None = 清除分支，必须不经过这里（GPT 复审 2026-12-25）。
            extra = {
                "capacity_basis": "transformer_kva",
                "transformer_kva": value,
                "power_factor": float(self.form.get("power_factor") or 0.9),
            }
            value = None
            # 把 apply 用到的三元组落回 form（之后 undo 时一并还原）
            self.form.update(extra)
            after_form = {
                "capacity_basis": "transformer_kva",
                "transformer_kva": float(extra["transformer_kva"]),
                "power_factor": float(extra["power_factor"]),
            }

        changed = self.settings.apply(
            kind,
            indices,
            value,
            as_global=(scope == "all"),
            form_before=before_form,
            form_after=after_form,
            **extra,
        )

        self.sync_editor()
        return changed

    def history(self, kind, redo=False):
        if kind not in ("mult", "bill"):
            raise ValueError("未知设置类型")

        # K8 undo/redo 原子恢复（GPT 复审 C2-3）：先看即将弹出/重做的 change
        stack = self.settings._redo[kind] if redo else self.settings._undo[kind]
        change = stack[-1] if stack else None

        changed = (
            self.settings.redo(kind)
            if redo else self.settings.undo(kind)
        )

        if change is not None:
            form = change.form_after if redo else change.form_before
            if form:
                self.form.update(form)

        self.sync_editor()
        return changed

    def set_field(self, key, value):
        if key not in self.form:
            raise ValueError(f"未知预览参数：{key}")

        if key in BOOL_FIELDS:
            if not isinstance(value, bool):
                raise ValueError(f"{key} 必须为布尔值")

        elif key in COLOR_FIELDS:
            value = str(value)

            if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                raise ValueError("颜色必须为 #RRGGBB")

        elif key in ("weekend_line_width", "holiday_line_width"):
            value = round(
                bounded_number(value, 0.5, 5.0, "线宽"),
                2,
            )

        elif key == "clean_threshold":
            value = round(
                bounded_number(value, 1.5, 10.0, "清洗阈值"),
                1,
            )

        elif key == "capacity_value":
            value = capacity_value(value)

        elif key == "capacity_basis":
            if value not in ("active_kw", "transformer_kva"):
                raise ValueError("无效的容量线单位")

        elif key == "transformer_kva":
            value = round(
                bounded_number(value, 0.0, 10000000.0, "变压器容量"),
                2,
            )

        elif key == "power_factor":
            value = round(
                bounded_number(value, 0.01, 1.0, "功率因数"),
                3,
            )

        elif key == "highlight_mode":
            if value not in HIGHLIGHT_MODES:
                raise ValueError("无效的日期突出模式")

        elif key == "legend_position":
            if value not in LEGEND_POSITIONS:
                raise ValueError("无效的图例位置")

        elif key == "clean_mode":
            if value not in ("replace", "exclude"):
                raise ValueError("无效的数据清洗模式")

        elif key == "fit_algorithm":
            if value not in self.fit_names:
                raise ValueError("未知拟合算法")

        elif key == "fit_param":
            spec = self.fit_spec()

            value = bounded_number(
                value,
                spec["min"],
                spec["max"],
                spec["label"],
            )

            if spec["integer"]:
                value = int(value)

        elif key in (
            "title_template",
            "filename_template",
            "output_dir",
            "province_name",
        ):
            value = str(value or "")

        if self.form[key] == value:
            return False

        self.form[key] = value

        if key == "show_max_demand" and value:
            self.form["billing_enabled"] = True

        if key == "fit_algorithm":
            self.form["fit_param"] = self.fit_spec()["default"]

        if key == "clean_enabled" and not value:
            self.clear_cleaned()

        return True

    def fit_spec(self):
        algo = self.form["fit_algorithm"]

        if algo == "percentile":
            return {
                "label": "分位数",
                "min": 10,
                "max": 99,
                "default": 90,
                "step": 5,
                "suffix": "%",
                "integer": False,
            }

        if algo == "svd":
            return {
                "label": "方差比",
                "min": 50,
                "max": 99,
                "default": 90,
                "step": 1,
                "suffix": "%",
                "integer": False,
            }

        if algo in FIT_CLUSTER_ALGORITHMS:
            return {
                "label": "聚类数",
                "min": 2,
                "max": 10,
                "default": 3,
                "step": 1,
                "suffix": "",
                "integer": True,
            }

        return {
            "label": "",
            "min": 0,
            "max": 100,
            "default": 90,
            "step": 1,
            "suffix": "",
            "integer": False,
        }

    def plot_options(self):
        form = self.form
        algo = form["fit_algorithm"]

        enabled = (
            form["fit_enabled"]
            and algo != "none"
        )

        param = form["fit_param"]

        result = {
            key: form[key]
            for key in DISPLAY_FIELDS
        }

        result.update({
            "fit_types": [],
            "fit_algorithm": algo,
            "enable_fit_overlay": enabled,
            "replace_with_fit": (
                bool(form["replace_with_fit"]) if enabled else False
            ),
            "show_fit_clusters": (
                bool(form["show_fit_clusters"]) if enabled else False
            ),
            "fit_percentile": (
                float(param) if algo == "percentile" else 90.0
            ),
            "fit_n_clusters": (
                int(param)
                if algo in FIT_CLUSTER_ALGORITHMS else 3
            ),
            "fit_n_components": (
                float(param) / 100.0 if algo == "svd" else 0.90
            ),
        })

        # 旧版存在 auto_k 控件，但没有传入 PlotOptions。
        # 由已落地算法适配器决定是否消费，不能猜测构造器签名。
        return result

    def set_periods(self, province, periods):
        before = [
            freeze(self.periods_for(i))
            for i in range(self.count)
        ]

        self.form["province_name"] = (
            "" if not province or province == "无"
            else str(province)
        )

        self.periods = copy.deepcopy(periods or {})

        return {
            i for i in range(self.count)
            if freeze(self.periods_for(i)) != before[i]
        }

    def periods_for(self, idx):
        if not self.form["province_name"]:
            return []

        number = month_number(self.groups[idx].month)

        periods = self.periods.get(number)

        if periods is None:
            periods = self.periods.get(str(number))

        if periods is None:
            periods = self.periods.get(f"{number:02d}", [])

        return copy.deepcopy(list(periods or []))

    def data_override(self, idx):
        if self.form["clean_enabled"] and idx in self.cleaned:
            return self.cleaned[idx]

        return self.resampled.get(idx)

    def override_by_key(self):
        """预览有效数据覆盖，按「asset|month」键（专业模型的 set_cleaned_data / SourceGroup.key）。

        以前 _professional_context 直接传 self.cleaned（int 索引）→ 专业模型用 asset|month 查，永远
        miss；而且 resampled 根本没传。这里统一用与 data_override 同口径的覆盖（cleaned 启用时优先，
        否则 resampled）。（verify-11-14 P0 #2/#4）
        """
        out = {}

        for idx, summary in enumerate(self.summaries):
            data = self.data_override(idx)
            if data:
                out[f"{summary.asset_value}|{summary.month_str}"] = data

        return out or None

    def set_resampled(self, idx, data):
        self.resampled[idx] = data
        self.cleaned.pop(idx, None)
        self.data_revision[idx] += 1

    def set_cleaned(self, indexed_data, stats):
        # v3.2.31fix（F-CLEAN-01）：清洗按同一资产范围执行 → 只覆盖本次涉及的索引，
        # 保留其它资产已清洗结果（原 self.cleaned = dict(indexed_data) 会整表替换丢掉别的资产）。
        old = set(self.cleaned)
        incoming = dict(indexed_data)

        for idx, data in incoming.items():
            self.cleaned[idx] = data
        self.clean_stats = copy.deepcopy(stats or {})

        changed = old | set(self.cleaned)

        for idx in changed:
            self.data_revision[idx] += 1

        return changed

    def clear_cleaned(self):
        changed = set(self.cleaned)

        self.cleaned.clear()
        self.clean_stats.clear()

        for idx in changed:
            self.data_revision[idx] += 1

        return changed

    def fingerprint(self, idx):
        return freeze({
            "index": idx,
            "multiplier": self.settings.effective_multiplier(idx),
            "billing": self.settings.effective_billing(idx),
            "plot": self.plot_options(),
            "auto_k": self.form["auto_k"],
            "title": self.form["title_template"],
            "periods": self.periods_for(idx),
            "revision": self.data_revision[idx],
        })

    def title_preview(self):
        template = self.form["title_template"].strip()

        if not template:
            return "预览：（空）"

        group = self.current_group

        context = {
            "year_month": group.month,
            "table_no": group.asset_label,
            "asset": group.asset_label,
            "sheet": group.sheet,
        }

        if self.title_parser:
            return "预览：" + str(
                self.title_parser(template, context)
            )

        # 仅用于 UI 即时预览，正式渲染仍由原渲染器解析。
        for key, value in context.items():
            template = template.replace(
                "{" + key + "}",
                str(value),
            )

        return "预览：" + template

    def filename_warning(self):
        if INVALID_FILENAME.search(
            self.form["filename_template"]
        ):
            return "⚠ 包含非法字符，将替换为下划线"

        return ""

    def info_text(self):
        group = self.current_group
        multiplier = self.settings.effective_multiplier(
            self.current
        )

        parts = [
            f"表号：{group.asset_label}",
            f"月份：{group.month}",
            f"日期数：{group.date_count}",
            f"时间点数：{group.time_points}",
            (
                f"负荷范围：{group.min_val * multiplier:.2f}"
                f" ～ {group.max_val * multiplier:.2f}"
            ),
            f"数据格式：{group.format_label}",
        ]

        if group.dropped_ratio > 0.2:
            parts.append(
                f"⚠ 丢弃率 {group.dropped_ratio:.1%}，"
                "请检查日期格式 → logs/audit/"
            )
        elif group.dropped_ratio > 0:
            parts.append(
                f"丢弃 {group.dropped_ratio:.1%} 行 "
                "→ logs/audit/dropped_data.csv"
            )

        if group.conversion_failed:
            parts.append("⚠ 累积示数转换可能失真")

        return "\n".join(parts)

    def scan_summary(self):
        lines = ["所有分组统计信息：", ""]

        for group in self.groups:
            idx = group.index

            label = (
                f"【{group.asset_label}】{group.month}"
                f" | 日期:{group.date_count}"
                f" | 点数:{group.time_points}"
                f" | 范围:{group.min_val:.2f}～{group.max_val:.2f}"
                f" | {self.selection.status.get(idx, '')}"
            )

            if group.format_type == "accumulated":
                label += "（示数转功率）"
            elif group.format_type in ("wide", "wide_transposed"):
                label += "（宽表）"

            if group.dropped_ratio > 0.2:
                label += f" ⚠丢弃率{group.dropped_ratio:.0%}"

            if group.conversion_failed:
                label += " ⚠示数转换失败"

            lines.append(label)

        return "\n".join(lines)

    def template(self):
        result = {
            key: copy.deepcopy(self.form[key])
            for key in TEMPLATE_FIELDS
        }

        result["multiplier"] = self.settings.global_multiplier
        return result

    def load_template(self, template):
        if not isinstance(template, dict):
            raise ValueError("模板必须是 JSON 对象")

        if "show_daily" not in template:
            raise ValueError("无效的模板文件格式")

        candidate = initial_form(template)
        new_multiplier = multiplier_value(
            template.get("multiplier", 1.0)
        )

        old_form = self.form.copy()

        try:
            for key in sorted(TEMPLATE_FIELDS):
                self.set_field(key, candidate[key])

            # 模板的 billing_enabled 优先于最大需量联动。
            self.form["billing_enabled"] = bool(
                candidate["billing_enabled"]
            )
        except Exception:
            self.form = old_form
            raise

        self.settings.global_multiplier = new_multiplier
        self.multiplier_editor = (
            self.settings.effective_multiplier(self.current)
        )

    def precision_label(self):
        override = self.data_override(self.current)

        if override:
            labels = override.get("time_labels")

            if labels is not None and len(labels):
                return f"{1440 / len(labels):.0f} 分钟"

        return self.current_group.precision

    def validate(self):
        if not self.selection.selected:
            raise ValueError("请至少选择一个分组")

        if not self.form["output_dir"].strip():
            raise ValueError("请设置输出目录")

        if not self.selection.selected.issubset(
            self.selection.selectable()
        ):
            raise ValueError("勾选列表中存在无效分组")

    def result(self):
        self.validate()

        selection = sorted(self.selection.selected)
        form = self.form

        billing_dict = {}

        for idx in selection:
            billing = self.settings.effective_billing(idx)

            if billing:
                billing_dict[idx] = billing

        result = {
            "selected_indices": selection,
            "global_multiplier": self.settings.global_multiplier,
            "per_group_multiplier": copy.deepcopy(
                self.settings.custom_multiplier
            ),
            "per_group_billing": copy.deepcopy(
                self.settings.custom_billing
            ),
            "billing_dict": billing_dict,
            "output_dir": form["output_dir"].strip(),
            "province_name": form["province_name"] or None,
            "title_template": form["title_template"].strip(),
            "filename_template": form["filename_template"].strip(),
            "classify_by_asset": form["classify_by_asset"],
            "price_periods": (
                copy.deepcopy(self.periods)
                if form["province_name"] else {}
            ),
            "highlight_flags": {
                idx: True for idx in selection
            },
        }

        result.update(self.plot_options())

        # K8 容量线单位（共存 P1-6）：随预览结果带出去，write_generation_reports 的
        # .测算参数.json 会留底（capacity_basis / transformer_kva / power_factor）。
        result.update({
            "capacity_basis": form["capacity_basis"],
            "transformer_kva": float(form["transformer_kva"]),
            "power_factor": float(form["power_factor"]),
        })

        return result

    def persisted_settings(self):
        form = self.form

        settings = {
            key: form[key]
            for key in DISPLAY_FIELDS
            if key != "dark_theme"
        }

        settings.update({
            "chart_dark_theme": form["dark_theme"],
            "last_province_name": form["province_name"] or None,
            "last_billing_enabled": form["billing_enabled"],
            "last_billing_value": str(form["capacity_value"]),
            "capacity_basis": form["capacity_basis"],
            "transformer_kva": float(form["transformer_kva"]),
            "power_factor": float(form["power_factor"]),
            "last_title_template": form["title_template"],
            "last_filename_template": form["filename_template"],
            "last_multiplier": self.settings.global_multiplier,
            "last_output_dir": form["output_dir"].strip(),
            "classify_by_asset": form["classify_by_asset"],
        })

        return settings

    def ui_state(self):
        group = self.current_group
        idx = self.current

        return {
            "current": idx,
            "count": self.count,
            "asset": group.asset_label,
            "month": group.month,
            "selectedCount": len(self.selection.selected),
            "validCount": len(self.selection.selectable()),
            # 筛选生效时「全选」含筛选隐藏的分组（walkthrough #26/#34 提示）
            "filterText": str(getattr(self.selection, "filter_text", "") or ""),
            "multiplier": self.multiplier_editor,
            "globalMultiplier": self.settings.global_multiplier,
            "customMult": idx in self.settings.custom_multiplier,
            "customBill": idx in self.settings.custom_billing,
            "canUndoMult": self.settings.can_undo("mult"),
            "canRedoMult": self.settings.can_redo("mult"),
            "canUndoBill": self.settings.can_undo("bill"),
            "canRedoBill": self.settings.can_redo("bill"),
            "info": self.info_text(),
            "precision": self.precision_label(),
            "titlePreview": self.title_preview(),
            "filenameWarning": self.filename_warning(),
            "fitSpec": self.fit_spec(),
            "fitGuide": self.fit_guides.get(
                self.form["fit_algorithm"],
                "",
            ),
            "assets": self.selection.assets(),
            "fitAlgorithms": [
                {"key": key, "label": label}
                for key, label in self.fit_names.items()
            ],
            "form": dict(self.form),
        }
