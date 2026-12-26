# LoomGrid 模块深度进化 · 批 4：pro_max 的对话框模型 / 会话 / UI 逻辑

你是 LoomGrid Pro Max（PySide6+QML 的负荷曲线 + 储能分析平台）的资深工程师。
下面 3 个文件属于 Pro Max 的对话框/会话/UI 逻辑层（Qt 无关的纯逻辑）：
- pro_max/dialog_models.py   对话框数据模型（ProfessionalModeModel / SimulationConfigModel / PVMonthMatchModel / PVFeedbackModel…）
- pro_max/dialog_sessions.py  对话框会话与状态
- pro_max/ui_logic.py         UI 纯逻辑（文件扫描、路径、去重…）

仓库有 1336 条 pytest + e2e（8 场景）+ 对拍；改动必须保持公开签名/协议，不引入新依赖。

## 任务：全面深度进化这 3 个文件
逐维度找「真问题 + 可落地代码级改进」：
1. 正确性 / 边界（空数据、异常值、边界条件）
2. 性能（O(n²)、重复拷贝、重复构造）
3. 健壮性 / 错误信息
4. 可维护性

## 输出格式
每一条：
- 【编号】APM-01 之类
- 【为什么】现状（文件名 + 函数）
- 【改动】「旧代码 → 新代码」精确替换（旧文须与下文逐字一致、唯一）
- 【风险】改坏了测什么能兜住
最多 8 条，按价值/风险排序。不要重写整个文件、不要改公开签名。

---


## pro_max/dialog_models.py（680 行）

```python
"""B8-07 auxiliary dialog models.

Pure Python presentation/business state.
No PySide6 imports.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np


# ----------------------------------------------------------------------
# PV feedback
# ----------------------------------------------------------------------


@dataclass(slots=True)
class PVFeedbackModel:
    monthly_data: Mapping[str, Any]
    global_multiplier: float
    minute_of: Callable[[Any], float]

    @property
    def months(self) -> list[str]:
        return sorted(self.monthly_data.keys())

    def refresh(self, month: str) -> dict[str, Any]:
        if not month or month not in self.monthly_data:
            return {
                "summary": "",
                "rows": [],
            }

        data = self.monthly_data[month]

        load_array = (
            np.asarray(data["load_array"]) * self.global_multiplier
        )

        dates = data.get("date_labels", [])
        time_labels = data.get("time_labels", [])
        n_days = load_array.shape[0]

        # Reuse the application's existing time-column parser.
        hours = np.array([
            self.minute_of(t) / 60.0
            for t in time_labels
        ])

        dt = np.zeros_like(hours)

        if len(hours) > 1:
            dt[0] = hours[1] - hours[0]
            dt[-1] = hours[-1] - hours[-2]

            for i in range(1, len(hours) - 1):
                dt[i] = (hours[i + 1] - hours[i - 1]) / 2.0

        dt = np.maximum(dt, 0.0)

        daily_neg_energy = []
        daily_neg_max_power = []

        for d in range(n_days):
            neg_mask = load_array[d] < 0

            if not np.any(neg_mask):
                daily_neg_energy.append(0.0)
                daily_neg_max_power.append(0.0)
                continue

            neg_power = np.abs(load_array[d][neg_mask])

            daily_neg_energy.append(
                np.sum(neg_power * dt[neg_mask])
            )
            daily_neg_max_power.append(
                np.max(neg_power)
            )

        rows = [
            {
                "date": str(dates[d]),
                "energy": f"{daily_neg_energy[d]:.3f}",
                "power": f"{daily_neg_max_power[d]:.3f}",
            }
            for d in range(n_days)
        ]

        total_energy = np.sum(daily_neg_energy)

        max_power = (
            max(daily_neg_max_power)
            if daily_neg_max_power
            else 0.0
        )

        return {
            "summary": (
                f"本月总返送电量: {total_energy:.3f} kWh,"
                f"最大返送功率: {max_power:.3f} kW"
            ),
            "rows": rows,
        }


# ----------------------------------------------------------------------
# Professional mode
# ----------------------------------------------------------------------


@dataclass(slots=True)
class ProfessionalModeModel:
    config_manager: Any
    settings_model: Any
    summaries: Sequence[Any]
    current_province: str
    current_idx: int

    def has_strategy(self) -> bool:
        return (
            self.current_province != "无"
            and self.current_province
            in self.config_manager.provinces()
        )

    def has_billing(self) -> bool:
        """是否有分组设置了计费容量线。

        2026-12-26 UI 审查：原实现枚举 settings_model.summaries 再和 self.summaries
        逐个比较——预览侧的 settings_model 是 GroupSettings（只有 groups /
        effective_billing，没有 summaries 属性）→ openMode() 时 status() 抛
        AttributeError，auxiliary ProfessionalModeDialog 打不开
        （AuxiliaryBridge._report_error 只发 errorOccurred 信号，界面没反应）。
        改为：settings_model 有 summaries 走旧口径；没有则按索引直接
        effective_billing（GroupSettings 的索引与 PreviewSession.summaries 同序）。
        """
        model_summaries = getattr(self.settings_model, "summaries", None)
        if model_summaries is not None:
            for summary in self.summaries:
                for index, candidate in enumerate(model_summaries):
                    if candidate == summary:
                        bill = self.settings_model.effective_billing(index)
                        if bill and bill.get("value"):
                            return True
            return False

        for index in range(len(self.summaries)):
            try:
                bill = self.settings_model.effective_billing(index)
            except Exception:
                continue
            if bill and bill.get("value"):
                return True
        return False

    def status(self) -> dict[str, Any]:
        has_strategy = self.has_strategy()

        group_count = (
            str(len(
                self.config_manager.get_province_groups(
                    self.current_province
                )
            ))
            if has_strategy
            else "无"
        )

        return {
            "province": self.current_province,
            "groupCount": group_count,
            "hasBilling": self.has_billing(),
        }

    def validate(self, mode: str) -> str:
        if mode not in ("A", "B", "C"):
            raise ValueError(f"Unknown professional mode: {mode}")

        # Deliberately recompute the current settings on entry.
        any_bill = self.has_billing()
        has_strategy = self.has_strategy()

        errors: list[str] = []

        if mode == "A":
            if not has_strategy:
                errors.append(
                    "需量管理/峰谷套利模式必须选择省份策略."
                )

            if not any_bill:
                errors.append("未设置容量线(需量限制).")

        elif mode == "C":
            if not has_strategy:
                errors.append(
                    "混合模式建议选择省份策略以定义放电时段."
                )

        return "\n".join(errors)


# ----------------------------------------------------------------------
# Simulation configuration
# ----------------------------------------------------------------------


ALL_YEARS = "补全所有年份"

SIMULATION_STRATEGIES = (
    "不模拟",
    "循环复制",
    "平均曲线",
    "最大需量日保留",
)

SIMULATION_ALL_HINT = (
    "请先选择一个具体年份查看/设置配置.\n"
    "确认时将按相同配置补全所有年份."
)

SIMULATION_EMPTY_WARNING = (
    "没有配置任何模拟月份,请检查设置."
)


@dataclass(slots=True)
class SimulationMonth:
    month: int
    existing: bool
    strategy: str
    source: str


class SimulationConfigModel:
    """Ultra SimulationConfigDialog state.

    The different int/str year keys are intentionally retained for
    v3.2.10 compatibility. See the B8-07 migration notes.
    """

    def __init__(
        self,
        available_years: Sequence[int],
        monthly_data: Mapping[str, Any],
        season_map: Mapping[Any, Sequence[int]] | None,
    ) -> None:
        self.available_years = list(available_years)
        self.monthly_data = monthly_data
        self.season_map = season_map

        self.year_labels = [
            str(y) for y in self.available_years
        ] + [ALL_YEARS]

        self.year_text = self.year_labels[0]
        self.average_all = False

        self._grids: dict[
            int | str, dict[int, SimulationMonth]
        ] = {}

        self._visible_key: int | str | None = None
        self._source_options: list[str] = []
        self._warning = ""
        self._hint = ""

        self._refresh_grid(self.current_year())

    def current_year(self) -> int | None:
        if self.year_text == ALL_YEARS:
            return None

        try:
            return int(self.year_text)
        except ValueError:
            return None

    def existing_months(self, year: int | str) -> list[int]:
        result: list[int] = []

        for key in self.monthly_data:
            match = re.match(
                rf"^{year}-(\d{{2}})$",
                key,
            )

            if match:
                result.append(int(match.group(1)))

        return result

    def _refresh_grid(self, year: int | str | None) -> None:
        # 年份键统一成 int：change_year 传的是 QComboBox 的文本（"2025"），
        # current_year() 传 int；不归一会同时存在 _grids["2025"] 与 _grids[2025]，
        # collect_configs / auto_fill 按 int 查不到 → 切年后返回空配置（verify-11-14-p1 #03）。
        if isinstance(year, str):
            _text = year.strip()
            year = int(_text) if _text.isdigit() else None

        self._visible_key = None
        self._source_options = []
        self._warning = ""
        self._hint = ""

        if year is None:
            self._hint = SIMULATION_ALL_HINT
            return

        existing = self.existing_months(year)

        self._source_options = [
            f"{month:02d}月"
            for month in sorted(existing)
        ]

        if not self._source_options:
            self._warning = (
                f"{year}年没有可用数据,无法模拟."
            )
            return

        self._visible_key = year

        grid: dict[int, SimulationMonth] = {}
        self._grids[year] = grid

        for month in range(1, 13):
            is_existing = month in existing

            if is_existing:
                strategy = SIMULATION_STRATEGIES[0]
            elif self.average_all:
                strategy = SIMULATION_STRATEGIES[2]
            else:
                strategy = SIMULATION_STRATEGIES[1]

            # Preserve insertion-order tie breaking from monthly_data.
            nearest = min(
                existing,
                key=lambda x: abs(x - month),
            )

            grid[month] = SimulationMonth(
                month=month,
                existing=is_existing,
                strategy=strategy,
                source=f"{nearest:02d}月",
            )

    def grid_snapshot(self) -> dict[str, Any]:
        grid = (
            self._grids.get(self._visible_key, {})
            if self._visible_key is not None
            else {}
        )

        rows = []

        for row in grid.values():
            rows.append({
                "month": row.month,
                "existing": row.existing,
                "strategyIndex": (
                    SIMULATION_STRATEGIES.index(row.strategy)
                ),
                "sourceIndex": (
                    self._source_options.index(row.source)
                ),
            })

        return {
            "rows": rows,
            "sources": list(self._source_options),
            "hint": self._hint,
            "warning": self._warning,
        }

    def initial_snapshot(self) -> dict[str, Any]:
        return {
            "years": list(self.year_labels),
            "strategies": list(SIMULATION_STRATEGIES),
            "grid": self.grid_snapshot(),
        }

    def change_year(self, text: str) -> dict[str, Any]:
        if text not in self.year_labels:
            raise ValueError(f"Unknown simulation year: {text}")

        # QComboBox.currentTextChanged only emits on actual change.
        if text == self.year_text:
            return self.grid_snapshot()

        self.year_text = text

        # Ultra _on_year_changed passes the text, not int(text).
        self._refresh_grid(
            text if text != ALL_YEARS else None
        )

        return self.grid_snapshot()

    def set_average_all(self, checked: bool) -> dict[str, Any]:
        checked = bool(checked)

        if checked == self.average_all:
            return self.grid_snapshot()

        self.average_all = checked

        # Ultra checkbox handler uses _get_current_year() -> int.
        self._refresh_grid(self.current_year())

        return self.grid_snapshot()

    def _visible_row(self, month: int) -> SimulationMonth:
        if self._visible_key is None:
            raise ValueError("No visible simulation grid")

        return self._grids[self._visible_key][month]

    def set_strategy(self, month: int, index: int) -> None:
        if not 0 <= index < len(SIMULATION_STRATEGIES):
            raise ValueError(f"Invalid strategy index: {index}")

        row = self._visible_row(month)

        # The corresponding QComboBox is disabled in Ultra.
        if row.existing:
            return

        row.strategy = SIMULATION_STRATEGIES[index]

    def set_source(self, month: int, index: int) -> None:
        if not 0 <= index < len(self._source_options):
            raise ValueError(f"Invalid source index: {index}")

        row = self._visible_row(month)

        # Ultra does not disable the source selector on existing rows.
        row.source = self._source_options[index]

    def find_best_source(
        self,
        target_month: int,
        available_months: Sequence[int],
    ) -> int:
        if self.season_map:
            for _season, months in self.season_map.items():
                if target_month in months:
                    candidates = [
                        month
                        for month in available_months
                        if month in months
                    ]

                    if candidates:
                        return min(
                            candidates,
                            key=lambda x: abs(x - target_month),
                        )

        return min(
            available_months,
            key=lambda x: abs(x - target_month),
        )

    def auto_fill(self) -> dict[str, Any]:
        year = self.current_year()

        if year is None:
            return {
                "title": "提示",
                "message": "请先选择一个具体年份,再使用自动推荐.",
                "grid": self.grid_snapshot(),
            }

        existing = self.existing_months(year)

        if not existing:
            return {
                "title": "警告",
                "message": f"{year}年没有可用数据,无法推荐.",
                "grid": self.grid_snapshot(),
            }

        # Preserve the original integer-year lookup.
        grid = self._grids.get(year, {})

        for month in range(1, 13):
            if month in existing:
                continue

            if month not in grid:
                continue

            best_source = self.find_best_source(
                month,
                existing,
            )

            grid[month].source = f"{best_source:02d}月"

        return {
            "title": "完成",
            "message": "已按季节映射自动推荐源月份.",
            "grid": self.grid_snapshot(),
        }

    def collect_configs(
        self,
    ) -> dict[int, dict[int, dict[str, str]]]:
        target_years = (
            self.available_years[:]
            if self.year_text == ALL_YEARS
            else [int(self.year_text)]
        )

        configs: dict[
            int, dict[int, dict[str, str]]
        ] = {}

        for year in target_years:
            grid = self._grids.get(year, {})

            if not grid:
                continue

            year_config = {}

            for month, row in grid.items():
                if row.strategy == "不模拟":
                    continue

                if not row.source:
                    continue

                year_config[month] = {
                    "src": row.source,
                    "strategy": row.strategy,
                }

            if year_config:
                configs[year] = year_config

        return configs


# ----------------------------------------------------------------------
# PV month matching
# ----------------------------------------------------------------------


class PVMonthMatchModel:
    def __init__(
        self,
        load_months: Iterable[str],
        pv_months: Iterable[Any],
    ) -> None:
        self.load_months = sorted(load_months)
        self.pv_months = sorted(pv_months)

        self._match_map: dict[str, Any] = {}

        self.auto_match()

    @staticmethod
    def _load_number(value: str) -> int:
        return (
            int(value.split("-")[1])
            if "-" in value
            else int(value)
        )

    @staticmethod
    def _pv_number(value: Any) -> int:
        text = str(value)

        return (
            int(text.split("-")[1])
            if "-" in text
            else int(value)
        )

    def auto_match(self) -> None:
        self._match_map.clear()

        for load_month in self.load_months:
            load_number = self._load_number(load_month)

            best = None

            for index, pv_month in enumerate(self.pv_months):
                pv_number = self._pv_number(pv_month)

                if pv_number == load_number:
                    best = index
                    break

            if best is None:
                best_distance = 999

                for index, pv_month in enumerate(
                    self.pv_months
                ):
                    pv_number = self._pv_number(pv_month)
                    distance = abs(pv_number - load_number)

                    if distance < best_distance:
                        best_distance = distance
                        best = index

            if best is not None:
                self._match_map[load_month] = (
                    self.pv_months[best]
                )

    def apply_match(
        self,
        selected_indexes: Iterable[int],
        pv_index: int,
    ) -> None:
        if not 0 <= pv_index < len(self.pv_months):
            return

        # Ultra uses QComboBox.currentText() for manual matching.
        pv_text = str(self.pv_months[pv_index])

        for index in selected_indexes:
            if not 0 <= index < len(self.load_months):
                continue

            load_month = self.load_months[index]

            if load_month and pv_text:
                self._match_map[load_month] = pv_text

    def rows(self) -> list[dict[str, str]]:
        return [
            {
                "loadMonth": str(month),
                "matched": str(
                    self._match_map.get(month, "?")
                ),
            }
            for month in self.load_months
        ]

    def initial_snapshot(self) -> dict[str, Any]:
        return {
            "rows": self.rows(),
            "pvMonths": [
                str(month)
                for month in self.pv_months
            ],
        }

    def confirm(
        self,
        checked: Sequence[bool],
    ) -> dict[str, Any]:
        if len(checked) != len(self.load_months):
            raise ValueError(
                "PV month checkbox count does not match load months"
            )

        result = {}

        for index, month in enumerate(self.load_months):
            if checked[index] and month in self._match_map:
                result[month] = self._match_map[month]

        return result

```

## pro_max/dialog_sessions.py（1078 行）

```python
from __future__ import annotations

import logging
import math
import os
import re
from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any

log = logging.getLogger(__name__)

FORMATS = ("long", "wide", "wide_transposed", "accumulated")

ENCODINGS = (
    "auto", "utf-8", "utf-8-sig", "gb18030",
    "gbk", "gb2312", "latin1",
)

DELIMITERS = (",", ";", "\t", "|", " ")


@dataclass(frozen=True, slots=True)
class DialogTools:
    """绑定 Pro Max 已有实现。这里不复制分析算法。"""

    generate_filename: Callable
    sanitize_name: Callable
    get_columns_fast: Callable
    get_pd: Callable
    detect_enc: Callable
    smart_classify_columns: Callable
    detect_wide_matrix: Callable
    normalize_time_column_name: Callable
    parse_min: Callable
    invalid_minutes: int
    looks_like_date: Callable


def _int_keys(data: Mapping | None) -> dict:
    return {int(k): deepcopy(v) for k, v in (data or {}).items()}


def _attr(obj: Any, name: str, default: Any = "") -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _as_columns(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value] if value else []
    return [str(v) for v in value if v is not None and str(v)]


@dataclass(slots=True)
class ExportRow:
    index: int
    asset: str
    month: str
    preview: str
    mult_text: str
    bill_text: str
    checked: bool = True
    overwrite: bool = False


class ExportSession:
    """一次确认窗口的独立草稿。取消不修改调用方的数据。"""

    def __init__(
        self,
        tools: DialogTools,
        all_summaries: Sequence | Mapping,
        selected_indices: Sequence[int],
        filename_tpl: str,
        title_tpl: str,
        output_dir: str,
        classify: bool,
        per_group_multiplier: Mapping | None = None,
        per_group_billing: Mapping | None = None,
        billing_dict: Mapping | None = None,
        global_multiplier: float = 1.0,
        highlight_flags: Mapping | None = None,
        config_manager: Any = None,
        quick_mode: bool = False,
    ):
        self.tools = tools
        self.all_summaries = all_summaries
        self.order = [int(i) for i in selected_indices]
        self.filename_tpl = filename_tpl
        self.title_tpl = title_tpl
        self.output_dir = str(output_dir)
        self.classify = bool(classify)
        self.config_manager = config_manager
        self.quick_mode = bool(quick_mode)

        self.mult = _int_keys(per_group_multiplier)
        self.bill = _int_keys(per_group_billing)
        self.billing_dict = _int_keys(billing_dict)
        self.global_multiplier = float(global_multiplier)

        self.highlight_flags = (
            _int_keys(highlight_flags)
            if highlight_flags is not None
            else {i: True for i in self.order}
        )

        self.rows: dict[int, ExportRow] = {}
        self.marked: set[int] = set()
        self.anchor: int | None = None
        self.custom_only = False

        for i in self.order:
            summary = self._summary(i)
            asset = str(_attr(summary, "asset_value") or "未命名")
            month = str(_attr(summary, "month_str"))
            self.rows[i] = ExportRow(
                index=i,
                asset=asset,
                month=month,
                preview=self._preview(i),
                mult_text=f"{self.effective_multiplier(i):.4f}",
                bill_text=self._effective_bill_text(i),
            )

        self.refresh_paths()

    def _summary(self, i: int) -> Any:
        source = self.all_summaries
        if isinstance(source, Mapping):
            if i in source:
                return source[i]
            return source[str(i)]
        return source[i]

    def _preview(self, i: int) -> str:
        s = self._summary(i)
        asset = _attr(s, "asset_value")
        ctx = {
            "year_month": _attr(s, "month_str"),
            "table_no": asset or "未命名",
            "asset": asset or "未命名",
            "sheet": _attr(s, "sheet_name"),
        }
        name = self.tools.generate_filename(self.filename_tpl, ctx)
        if not self.classify:
            return name

        folder = self.tools.sanitize_name(asset) if asset else "其他"
        return os.path.join(folder, name)

    def effective_multiplier(self, i: int) -> float:
        return self.mult.get(i, self.global_multiplier)

    def effective_billing(self, i: int) -> dict | None:
        if i in self.bill:
            return self.bill[i]
        return self.billing_dict.get(i)

    def _effective_bill_text(self, i: int) -> str:
        value = self.effective_billing(i)
        return f"{value['value']:.2f}" if value else ""

    def custom(self, i: int) -> bool:
        return i in self.mult or i in self.bill

    def visible_indices(self) -> list[int]:
        if not self.custom_only:
            return self.order.copy()
        return [i for i in self.order if self.custom(i)]

    def view(self, i: int) -> dict:
        r = self.rows[i]
        return {
            "groupIndex": i,
            "asset": r.asset,
            "month": r.month,
            "preview": r.preview,
            "multText": r.mult_text,
            "billText": r.bill_text,
            "customMult": i in self.mult,
            "customBill": i in self.bill,
            "selected": i in self.marked,
            "checked": r.checked,
            "highlight": bool(self.highlight_flags.get(i, True)),
            "overwrite": r.overwrite,
        }

    def stats(self) -> dict:
        return {
            "total": len(self.order),
            "checked": sum(self.rows[i].checked for i in self.order),
            "overwrite": sum(
                self.rows[i].checked and self.rows[i].overwrite
                for i in self.order
            ),
            "customMult": sum(i in self.mult for i in self.order),
            "customBill": sum(i in self.bill for i in self.order),
        }

    def mark(self, i: int, ctrl: bool = False, shift: bool = False):
        visible = self.visible_indices()
        if i not in visible:
            return

        if shift and self.anchor in visible:
            a = visible.index(self.anchor)
            b = visible.index(i)
            group = set(visible[min(a, b):max(a, b) + 1])
            self.marked = self.marked | group if ctrl else group
            return

        if ctrl:
            if i in self.marked:
                self.marked.remove(i)
            else:
                self.marked.add(i)
        else:
            self.marked = {i}

        self.anchor = i

    def set_filter(self, value: bool):
        self.custom_only = bool(value)
        self.prune_marks()

    def prune_marks(self):
        self.marked.intersection_update(self.visible_indices())
        if self.anchor not in self.marked:
            self.anchor = None

    def select(self, value: bool | None):
        for i in self.order:
            row = self.rows[i]
            row.checked = not row.checked if value is None else value

    def refresh_paths(self):
        for i in self.order:
            row = self.rows[i]
            row.preview = self._preview(i)
            path = os.path.join(
                self.output_dir, row.preview.replace("/", os.sep)
            )
            row.overwrite = os.path.exists(path)

    def edit(self, i: int, field: str, text: str) -> str:
        row = self.rows[i]

        if field == "mult":
            try:
                value = float(text)
                if not math.isfinite(value):
                    raise ValueError("倍率必须是有限数值")
            except (TypeError, ValueError):
                row.mult_text = f"{self.effective_multiplier(i):.4f}"
            else:
                self.mult[i] = value
                row.mult_text = text
            return row.mult_text

        if field == "bill":
            text = text.strip()
            if not text:
                self.bill.pop(i, None)
                row.bill_text = ""
                return ""

            try:
                value = float(text)
                if not math.isfinite(value):
                    raise ValueError("容量必须是有限数值")
            except (TypeError, ValueError):
                row.bill_text = self._effective_bill_text(i)
            else:
                self.bill[i] = {"type": "capacity", "value": value}
                row.bill_text = text
            return row.bill_text

        raise ValueError(f"未知编辑字段: {field}")

    def require_marked(self) -> list[int]:
        if not self.marked:
            raise ValueError("请先选中要修改的行")
        return [i for i in self.order if i in self.marked]

    def batch_multiplier(self, text: str):
        indices = self.require_marked()
        try:
            value = float(text)
        except (TypeError, ValueError):
            raise ValueError(f"无法解析为数字: '{text}'") from None

        if not 0.01 <= value <= 10000000.0:
            raise ValueError("倍率应在 0.01 至 10000000 之间")

        # Ultra 的批量倍率控件为默认两位精度 QDoubleSpinBox。
        value = float(f"{value:.2f}")

        for i in indices:
            self.mult[i] = value
            self.rows[i].mult_text = f"{value:.4f}"

    def batch_billing(self, text: str):
        indices = self.require_marked()
        text = text.strip()

        if not text:
            for i in indices:
                self.bill.pop(i, None)
                self.rows[i].bill_text = ""
            return

        try:
            value = float(text)
        except ValueError:
            raise ValueError(f"无法解析为数字: '{text}'") from None

        if not math.isfinite(value):
            raise ValueError("容量必须是有限数值")

        if value < 0:
            raise ValueError("容量值不能为负数")

        for i in indices:
            self.bill[i] = {"type": "capacity", "value": value}
            self.rows[i].bill_text = f"{value:.2f}"

    def reset_custom(self):
        for i in self.require_marked():
            row = self.rows[i]
            if i in self.mult:
                del self.mult[i]
                row.mult_text = f"{self.global_multiplier:.4f}"
            if i in self.bill:
                del self.bill[i]
                row.bill_text = ""

    def make_folder(self, name: str):
        if not name:
            raise ValueError("请输入文件夹名称")
        path = os.path.join(self.output_dir, name)
        os.makedirs(path, exist_ok=True)
        self.output_dir = path

    def result(self) -> dict:
        indices = []
        multipliers = {}
        billings = {}

        for i in self.order:
            row = self.rows[i]
            if not row.checked:
                continue

            indices.append(i)
            try:
                multipliers[i] = float(row.mult_text)
            except (TypeError, ValueError):
                multipliers[i] = self.global_multiplier

            if row.bill_text.strip():
                try:
                    value = float(row.bill_text)
                except (TypeError, ValueError):
                    pass
                else:
                    billings[i] = {
                        "type": "capacity",
                        "value": value,
                    }

        if not indices:
            raise ValueError("请至少勾选一项")

        if not os.path.isdir(self.output_dir):
            os.makedirs(self.output_dir, exist_ok=True)

        return {
            "indices": indices,
            "multipliers": multipliers,
            "billings": billings,
            "output_dir": self.output_dir,
            "highlight_flags": self.highlight_flags.copy(),
        }

    def preview_result(self) -> dict:
        return {"highlight_flags": self.highlight_flags.copy()}


@dataclass(frozen=True, slots=True)
class ReadRequest:
    fp: str
    sheet: str
    header: int
    encoding: str
    delimiter: str


@dataclass(slots=True)
class ReadResult:
    columns: list[str]
    sample: Any
    sample_error: str = ""


def read_columns_and_sample(
    tools: DialogTools,
    request: ReadRequest,
) -> ReadResult:
    """可在线程池执行。除文件读操作外，不修改任何会话或 Qt 对象。"""

    fp = request.fp
    sheet = None if request.sheet == "CSV文件" else request.sheet

    cols = tools.get_columns_fast(
        fp, sheet, request.header,
        request.encoding, request.delimiter,
    )
    cols = [str(c) for c in cols]

    if not cols:
        return ReadResult([], None)

    try:
        pd = tools.get_pd()
        if os.path.splitext(fp)[1].lower() == ".csv":
            enc = request.encoding
            if enc == "auto":
                enc = tools.detect_enc(fp)
            df = pd.read_csv(
                fp,
                encoding=enc,
                sep=request.delimiter,
                header=request.header,
                nrows=200,
            )
        else:
            df = pd.read_excel(
                fp,
                sheet_name=sheet if sheet is not None else 0,
                header=request.header,
                nrows=200,
            )

        # 以现有 get_columns_fast 为列名真源。
        # pandas 自行去重可能生成 .1，而分析层使用 _1。
        if len(df.columns) == len(cols):
            df.columns = cols
        else:
            seen = {}
            names = []
            for value in df.columns:
                name = str(value)
                n = seen.get(name, 0)
                names.append(f"{name}_{n}" if n else name)
                seen[name] = n + 1
            df.columns = names

        return ReadResult(cols, df)

    except Exception as exc:
        log.exception("读取样本数据失败，智能识别将降级")
        return ReadResult(cols, None, str(exc))


class MappingSession:
    """一次字段映射窗口的完整状态。"""

    def __init__(
        self,
        tools: DialogTools,
        fp: str,
        sheet: str,
        cfg: Any = None,
        hrow: int = 0,
        multi_sheet: bool = False,
        enc: str | None = None,
        delimiter: str = ",",
        batch_multi_file: bool = False,
        initial_format_type: str | None = None,
        initial_mapping: Mapping | None = None,
    ):
        self.tools = tools
        self.fp = fp
        self.sheet = sheet
        self.cfg = cfg
        self.multi_sheet = bool(multi_sheet)
        self.batch_multi_file = bool(batch_multi_file)
        self.is_csv = os.path.splitext(fp)[1].lower() == ".csv"

        self.header = max(0, min(19, int(hrow)))
        self.encoding = enc if enc in ENCODINGS else "auto"
        self.delimiter = delimiter if delimiter in DELIMITERS else ","

        self.initial_mapping = deepcopy(dict(initial_mapping or {}))
        self.fmt = (
            initial_format_type
            if initial_format_type in FORMATS
            else "long"
        )

        self.cols: list[str] = []
        self.sample = None
        self.sample_error = ""

        self.date = ""
        self.time = ""
        self.asset = ""
        self.load = ""
        self.loads: list[str] = []

        self.save = True
        self.all_sheets = False
        self.all_files = False

        self.confidence = ""
        self.warnings: list[str] = []
        self.errors: dict[str, str] = {}
        self.pre_auto: dict | None = None
        self.wide_detected = False
        self._previews: dict[str, str] = {}

    @property
    def transposed(self) -> bool:
        return self.fmt == "wide_transposed"

    @property
    def multi(self) -> bool:
        return self.fmt != "long"

    @property
    def time_enabled(self) -> bool:
        return self.fmt in ("long", "wide_transposed")

    def request(self) -> ReadRequest:
        return ReadRequest(
            self.fp,
            self.sheet,
            self.header,
            self.encoding if self.is_csv else "auto",
            self.delimiter if self.is_csv else ",",
        )

    def populate(self, result: ReadResult, initial: bool):
        self.cols = list(result.columns)
        self.sample = result.sample
        self.sample_error = result.sample_error
        self.errors.clear()
        self._previews.clear()

        first = self.cols[0] if self.cols else ""

        if self.date not in self.cols:
            self.date = first
        if self.time not in self.cols:
            self.time = ""
        if self.asset not in self.cols:
            self.asset = ""
        if self.load not in self.cols:
            self.load = first

        previous = set(self.loads)
        self.loads = [c for c in self.cols if c in previous]

        self.wide_detected = False
        if self.sample is not None and not self.sample.empty:
            try:
                wd, wl = self.tools.detect_wide_matrix(
                    self.sample, list(self.sample.columns)
                )
                self.wide_detected = wd is not None and wl is not None
            except Exception:
                log.exception("宽表预判失败")

        if not self.time_enabled:
            self.time = ""

        if initial and self.cols:
            self.initial_recommend()
        elif not initial:
            # 不让旧样本的撤销快照重新引入已消失的列名。
            self.pre_auto = None

    def preview(self, col: str) -> str:
        if not col:
            return ""
        if col in self._previews:
            return self._previews[col]

        df = self.sample
        if df is None or df.empty or col not in df.columns:
            return ""

        try:
            values = df[col].dropna().head(3).astype(str).tolist()
            text = " · ".join(v[:30] for v in values)
            result = f"↳ {text}" if text else "(空)"
        except Exception:
            result = ""

        self._previews[col] = result
        return result

    def transpose_preview(self) -> str:
        if not self.transposed or not self.time:
            return ""

        df = self.sample
        if df is None or self.time not in df.columns:
            return ""

        try:
            names = [str(c) for c in df.columns if c != self.time]
            examples = ", ".join(c[:10] for c in names[:3])
            return (
                f"转置预览: {len(names)} 列(日期) × "
                f"{len(df.index)} 行(时间点) | 示例列: {examples}"
            )
        except Exception:
            return "无法生成转置预览"

    def set_format(self, fmt: str):
        if fmt not in FORMATS:
            raise ValueError(f"未知格式: {fmt}")

        self.fmt = fmt
        self.errors.clear()

        if not self.time_enabled:
            self.time = ""

        if fmt == "long":
            self.loads.clear()

        if self.transposed and not self.time:
            self._suggest_transposed_time()

    def _suggest_transposed_time(self):
        # Ultra time_combo 第一个选项为空，所以最多检查前四列。
        for c in self.cols[:4]:
            try:
                minutes = self.tools.parse_min(
                    self.tools.normalize_time_column_name(c)
                )
            except Exception:
                continue

            if minutes != self.tools.invalid_minutes:
                self.time = c
                break

    def set_field(self, field: str, value: str):
        if field not in ("date", "time", "asset", "load"):
            raise ValueError("未知映射字段")

        if value and value not in self.cols:
            raise ValueError(f"当前列名不存在: {value}")

        if field == "time" and not self.time_enabled:
            value = ""

        setattr(self, field, value)
        self.errors.pop(field, None)

    def toggle_load(self, col: str, checked: bool):
        if col not in self.cols:
            return

        selected = set(self.loads)
        if checked:
            selected.add(col)
        else:
            selected.discard(col)

        self.loads = [c for c in self.cols if c in selected]
        self.errors.pop("load", None)

    def set_option(self, name: str, value: Any):
        if name == "header":
            self.header = max(0, min(19, int(value)))
        elif name == "encoding":
            if value in ENCODINGS:
                self.encoding = value
        elif name == "delimiter":
            if value in DELIMITERS:
                self.delimiter = value
        elif name == "save":
            self.save = bool(value)
        elif name == "allSheets":
            self.all_sheets = self.multi_sheet and bool(value)
        elif name == "allFiles":
            self.all_files = self.batch_multi_file and bool(value)
        else:
            raise ValueError(f"未知选项: {name}")

    def snapshot(self) -> dict:
        return {
            "date": self.date,
            "time": self.time,
            "asset": self.asset,
            "load": self.load,
            "loads": self.loads.copy(),
            "fmt": self.fmt,
        }

    def save_snapshot(self):
        self.pre_auto = self.snapshot()

    def undo(self):
        if self.pre_auto is None:
            return

        state = self.pre_auto
        self.date = state["date"]
        self.time = state["time"]
        self.asset = state["asset"]
        self.load = state["load"]
        self.loads = state["loads"].copy()
        self.fmt = state["fmt"]
        self.pre_auto = None
        self.errors.clear()
        self.warnings.clear()
        self.confidence = "已撤销智能识别"

    def smart(self) -> dict:
        try:
            return self.tools.smart_classify_columns(
                self.cols, self.sample
            ) or {}
        except Exception:
            log.exception("智能识别失败")
            return {}

    def initial_recommend(self):
        rec = self.smart()

        if "date_col" in rec:
            self.save_snapshot()
            self.apply_smart(rec)
            self.confidence = "已自动推荐（智能识别）"
            return

        history = None
        if self.cfg:
            history = self.cfg.recommend(self.fp, self.sheet, self.cols)

        if history:
            self.apply_history(history)
            if not self.warnings:
                self.confidence = "已自动推荐（历史配置匹配）"
            return

        missing = []
        if "date_col" not in rec:
            missing.append("日期列")
        if "load_col" not in rec:
            missing.append("负荷列")

        hint = "；".join(missing) or "日期列/负荷列"
        self.confidence = f"未找到推荐配置，请手动选择（缺少: {hint}）"

    def apply_smart(self, rec: Mapping):
        self.errors.clear()
        self.warnings.clear()

        fmt = rec.get("format_type", self.fmt)
        if fmt == "wide" and rec.get("transpose"):
            fmt = "wide_transposed"

        if fmt in FORMATS:
            self.set_format(fmt)

        for key, field in (
            ("date_col", "date"),
            ("time_col", "time"),
            ("asset_col", "asset"),
        ):
            value = rec.get(key)
            if value in self.cols:
                self.set_field(field, value)
            elif key in rec and not value and field != "date":
                self.set_field(field, "")

        if "load_col" in rec:
            loads = _as_columns(rec.get("load_col"))
            if self.multi:
                wanted = set(loads)
                self.loads = [c for c in self.cols if c in wanted]
            elif loads and loads[0] in self.cols:
                self.load = loads[0]

        if not self.time_enabled:
            self.time = ""

    def auto_recognize(self) -> bool:
        self.save_snapshot()
        rec = self.smart()

        if "date_col" in rec:
            self.apply_smart(rec)

            detail = {
                "long": "长表格式",
                "wide": "检测到多列时间点负荷，宽表格式",
                "wide_transposed": "检测到转置宽表，日期列已自动勾选为负荷数据",
                "accumulated": "检测到正向有功示数特征，将自动差分计算功率",
            }.get(self.fmt, "长表格式")

            self.confidence = (
                f"已自动推荐（智能识别）: 根据列名与数据样本推断（{detail}）"
            )
            return True

        self.date = next(
            (c for c in self.cols if "日期" in c or "date" in c.lower()),
            self.cols[0] if self.cols else "",
        )
        self.asset = next(
            (
                c for c in self.cols
                if "资产" in c or "户号" in c or "表号" in c
            ),
            "",
        )
        self.load = self.cols[1] if len(self.cols) > 1 else ""
        self.warnings.clear()
        self.confidence = "无法自动识别，已选常用字段，请核对。"
        return False

    def find_best_match(self, target: str) -> tuple[str, float]:
        if target in self.cols:
            return target, 1.0

        best = target
        score = 0.0

        for c in self.cols:
            ratio = SequenceMatcher(
                None, str(target).lower(), str(c).lower()
            ).ratio()
            if ratio > score:
                score = ratio
                best = c

        return (best, score) if score >= 0.90 else (target, 0.0)

    def _suggest(self, label: str, target: str):
        best, score = self.find_best_match(target)
        if score >= 0.90:
            self.warnings.append(
                f"{label} '{target}' → '{best}'（相似度 {score:.0%}）"
            )

    def apply_history(self, mapping: Mapping):
        self.errors.clear()
        self.warnings.clear()

        fmt = mapping.get("format_type", "long")
        if fmt == "wide" and mapping.get("transpose"):
            fmt = "wide_transposed"
        self.set_format(fmt if fmt in FORMATS else "long")

        for key, field, label in (
            ("date_col", "date", "日期列"),
            ("time_col", "time", "时间列"),
            ("asset_col", "asset", "资产列"),
        ):
            value = mapping.get(key)

            if value in self.cols:
                self.set_field(field, value)
            elif value:
                self._suggest(label, str(value))
            elif field != "date":
                self.set_field(field, "")

        loads = _as_columns(mapping.get("load_col"))

        if self.multi:
            valid = set()
            for col in loads:
                if col in self.cols:
                    valid.add(col)
                else:
                    self._suggest("负荷列", col)

            self.loads = [c for c in self.cols if c in valid]

        elif loads:
            col = loads[0]
            if col in self.cols:
                self.load = col
            else:
                self._suggest("负荷列", col)

        if "header_row" in mapping:
            self.set_option("header", mapping["header_row"])

        if self.is_csv and "delimiter" in mapping:
            self.set_option("delimiter", mapping["delimiter"])

        if self.warnings:
            self.confidence = (
                "以下列未精确匹配，请手动确认: "
                + "；".join(self.warnings)
            )

    def last(self) -> bool:
        if not self.cfg:
            return False

        mapping = self.cfg.last_map()
        if not mapping:
            return False

        self.save_snapshot()
        self.apply_history(mapping)
        if not self.warnings:
            self.confidence = "已应用上次配置"
        return True

    def apply_visual(self, mapping: Mapping):
        self.save_snapshot()
        self.apply_smart(mapping)

        # Ultra v3.2: 文件记忆映射覆盖可视化识别结果。
        if self.initial_mapping:
            self.apply_smart(self.initial_mapping)

        self.confidence = "已应用可视化选列结果"

    def validate(self) -> dict[str, str]:
        errors = {}

        if not self.date.strip():
            errors["date"] = "日期列（必填）"

        if self.multi:
            if not self.loads:
                errors["load"] = "负荷列: 请至少勾选一列"
        elif not self.load.strip():
            errors["load"] = "负荷列（必填）"

        if self.transposed and not self.time.strip():
            errors["time"] = "时间列（转置宽表必填，作为转置索引列）"

        self.errors = errors
        return errors

    def warn_date(self):
        df = self.sample
        name = self.date.strip()

        if df is None or name not in df.columns:
            return

        try:
            values = df[name].dropna().head(20)
            if not len(values):
                return

            hits = sum(
                1 for v in values if self.tools.looks_like_date(str(v))
            )
            ratio = hits / len(values)
            if ratio < 0.3:
                log.warning(
                    "日期列「%s」仅%d%%匹配日期格式，可能选错但允许继续",
                    name, int(ratio * 100),
                )
        except Exception:
            log.exception("日期列样本校验失败，继续处理")

    def result(self) -> dict:
        errors = self.validate()
        if errors:
            raise ValueError(
                "以下字段尚未填写:\n\n"
                + "\n".join(f"• {v}" for v in errors.values())
                + "\n\n（已用红色边框标出）"
            )

        self.warn_date()

        result = {
            "date_col": self.date.strip(),
            "time_col": self.time.strip() or None,
            "asset_col": self.asset.strip() or None,
            "load_col": (
                self.loads.copy()
                if self.multi
                else [self.load.strip()]
            ),
            "format_type": self.fmt,
            "header_row": self.header,
            "delimiter": self.delimiter if self.is_csv else ",",
            "convert_accumulated": self.fmt == "accumulated",
            "transpose": self.transposed,
        }

        if self.multi_sheet and self.all_sheets:
            result["__apply_to_all_sheets"] = True
            result["__base_mapping"] = deepcopy({
                k: v for k, v in result.items()
                if not k.startswith("__")
            })

        if self.batch_multi_file and self.all_files:
            result["__apply_to_all_files"] = True

        return result

    def persist(self, result: dict) -> str:
        if not self.cfg:
            return ""

        try:
            self.cfg.set_last_map(deepcopy(result))

            if self.save:
                pattern = re.sub(r"\d+", "*", os.path.basename(self.fp))
                if "*" not in pattern:
                    pattern = "*" + pattern + "*"

                if not self.cfg.add_map(
                    pattern, self.sheet, deepcopy(result)
                ):
                    return "配置保存失败，请检查磁盘空间或权限。"

        except Exception as exc:
            log.exception("保存字段映射失败")
            return f"配置保存失败: {exc}"

        return ""

    def view(self) -> dict:
        return {
            "filename": os.path.basename(self.fp),
            "sheet": self.sheet,
            "isCsv": self.is_csv,
            "multiSheet": self.multi_sheet,
            "batchMultiFile": self.batch_multi_file,
            "header": self.header,
            "encoding": self.encoding,
            "delimiter": self.delimiter,
            "columns": self.cols.copy(),
            "optionalColumns": [""] + self.cols,
            "format": self.fmt,
            "transposed": self.transposed,
            "multi": self.multi,
            "timeEnabled": self.time_enabled,
            "date": self.date,
            "time": self.time,
            "asset": self.asset,
            "load": self.load,
            "loads": self.loads.copy(),
            "datePreview": self.preview(self.date),
            "timePreview": self.preview(self.time),
            "assetPreview": self.preview(self.asset),
            "loadPreview": self.preview(self.load),
            "transposePreview": self.transpose_preview(),
            "confidence": self.confidence,
            "warnings": self.warnings.copy(),
            "errors": self.errors.copy(),
            "canUndo": self.pre_auto is not None,
            "save": self.save,
            "allSheets": self.all_sheets,
            "allFiles": self.all_files,
            "wideDetected": self.wide_detected,
            "hasSample": self.sample is not None and not self.sample.empty,
            "sampleError": self.sample_error,
        }

```

## pro_max/ui_logic.py（786 行）

```python
"""LoomGrid Pro Max 工作台纯逻辑。

不得导入 PySide6。
不得导入旧应用包。
不得在模块加载阶段导入 pandas / numpy / matplotlib。
"""
from __future__ import annotations

import html
import json
import math
import os
import tempfile
import threading
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Any

from core.conventions import conventions_snapshot


def _generation_conventions_snapshot(settings):
    """从 preview_settings 筛出口径字段 → conventions_snapshot（P1-4）。

    不能直接 conventions_snapshot(settings)：cfg 里的 transformer_kva=0.0 是「未设」语义，
    而 Conventions 的校验是「None 或 >0」。
    """
    preview = settings.get("preview_settings") or {}
    source = {}

    basis = preview.get("capacity_basis")
    if basis in ("active_kw", "transformer_kva"):
        source["capacity_basis"] = basis

    pf = preview.get("power_factor")
    if isinstance(pf, (int, float)) and not isinstance(pf, bool) and 0 < pf <= 1:
        source["power_factor"] = float(pf)

    if basis == "transformer_kva":
        kva = preview.get("transformer_kva")
        if isinstance(kva, (int, float)) and not isinstance(kva, bool) and kva > 0:
            source["transformer_kva"] = float(kva)

    try:
        return conventions_snapshot(source)
    except ValueError as exc:
        return {"error": str(exc)}


SUPPORTED_SUFFIXES = frozenset({".xlsx", ".xls", ".csv"})
MAX_BATCH_FILES = 200
LOG_LEVELS = ("info", "warning", "error", "title", "success")
ENCODINGS = (
    "auto", "utf-8", "utf-8-sig", "gb18030",
    "gbk", "gb2312", "latin1",
)
PROJECT_FORMAT = "loomgrid-pro-max-workbench"
PROJECT_VERSION = 1

OPTIONAL_PACKAGES = {
    "scipy": "scipy",
    "chardet": "chardet",
    "chinese_calendar": "chinesecalendar",
    "psutil": "psutil",
    "openpyxl": "openpyxl",
}


def defaults() -> dict[str, Any]:
    return {
        "quick_mode": False,
        "dark_theme": True,
        "chart_dark_theme": False,
        "engine_mode": "basic",
        "scan_workers": 4,
        "plot_processes": 2,
        "enable_particles": True,
        "skip_animation": False,
        "show_welcome": True,
        "debug": False,
        "auto_open_dir": True,
        "last_output_dir": "",
        "last_csv_encoding": "auto",
        "last_multiplier": 1.0,
        # 预览结束写回的容量线默认值（preview_model.persisted_settings）；
        # 旧 defaults 没这两个键 → validated_settings 白名单丢弃 → 快速模式拿不到（verify-11-14-p1 #02）。
        "last_billing_enabled": False,
        "last_billing_value": "",
        # K8 容量线单位（共存 P1-6）：active_kw | transformer_kva
        "capacity_basis": "active_kw",
        "transformer_kva": 0.0,
        "power_factor": 0.9,
        # 口径共存（P0-3）：用户显式覆盖的口径字典（键同 Conventions 字段名）；空 = 全默认/旧行为
        "conventions": {},
        "last_province_name": "",
        "highlight_enabled_default": True,
        "show_daily": True,
        "show_avg": True,
        "show_max_demand": False,
        "highlight_mode": "none",
        "weekday_color": "#4A7FB5",
        "weekend_color": "#D57363",
        "holiday_color": "#5A9E6F",
        "weekend_line_width": 0.8,
        "holiday_line_width": 1.2,
        "show_weekend_bg": False,
        "legend_position": "right",
        "mark_anomalies": False,
        "classify_by_asset": False,
        "last_title_template": "{table_no}_{year_month}_负荷曲线",
        "last_filename_template": "{table_no}_{year_month}_负荷曲线",
        "recent_files": [],
        "recent_output_dirs": [],
        "log_dir": "",
        "window_geometry": {},
        "last_session": {},
    }


def normalize_path(path: str) -> str:
    if not path:
        return ""
    return os.path.abspath(os.path.normpath(os.path.expanduser(path)))


def path_key(path: str) -> str:
    return os.path.normcase(normalize_path(path))


def supported_file(path: str) -> bool:
    p = Path(path)
    return (
        not p.name.startswith("~$")
        and p.suffix.lower() in SUPPORTED_SUFFIXES
        and p.is_file()
    )


def human_size(size: int | None) -> str:
    if size is None or size < 0:
        return "未知"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def file_row(path: str) -> dict[str, Any]:
    try:
        size = os.path.getsize(path)
    except OSError:
        size = -1
    return {
        "path": path,
        "name": os.path.basename(path),
        "size": size,
        "sizeText": human_size(size),
        "status": "pending",
        "health": "",
        "healthDetail": "",
    }


def scan_paths(
    paths: list[str],
    existing: list[str] | None = None,
    *,
    limit: int = MAX_BATCH_FILES,
    huge_bytes: int | None = None,
    stop: threading.Event | None = None,
) -> dict[str, Any]:
    """递归扫描。

    只为前 limit 个候选保留明细，避免巨型目录造成列表内存膨胀。
    文件数量警告按候选数计算；去重在截取后执行。
    """
    seen = {path_key(p) for p in existing or []}
    rows: list[dict[str, Any]] = []
    huge: list[str] = []
    duplicates = 0
    total = 0
    errors: list[str] = []

    def stopped() -> bool:
        return stop is not None and stop.is_set()

    def on_error(exc: OSError) -> None:
        if len(errors) < 20:
            errors.append(str(exc))

    def accept(path: str) -> None:
        nonlocal duplicates, total

        if not supported_file(path):
            return

        total += 1
        if total > limit:
            return

        fp = normalize_path(path)
        key = path_key(fp)
        if key in seen:
            duplicates += 1
            return

        seen.add(key)
        row = file_row(fp)
        rows.append(row)

        if huge_bytes is not None and row["size"] > huge_bytes:
            huge.append(fp)

    for raw in paths:
        if stopped():
            break

        path = normalize_path(str(raw))
        if not path:
            continue

        if os.path.isdir(path):
            for root, dirs, names in os.walk(
                path, followlinks=False, onerror=on_error,
            ):
                if stopped():
                    break

                dirs.sort()
                names.sort()

                for name in names:
                    if stopped():
                        break
                    accept(os.path.join(root, name))
        else:
            accept(path)

    return {
        "rows": rows,
        "total": total,
        "duplicates": duplicates,
        "huge": huge,
        "overflow": total > limit,
        "errors": errors,
        "cancelled": stopped(),
    }


def update_recent(
    previous: list[str],
    additions: list[str],
    limit: int = 10,
) -> list[str]:
    result = list(previous)
    for path in additions:
        if not path:
            continue
        key = path_key(path)
        result = [p for p in result if path_key(p) != key]
        result.insert(0, path)
    return result[:limit]


def positive_float(value: Any, fallback: float = 1.0) -> float:
    try:
        n = float(value)
        return n if math.isfinite(n) and n > 0 else fallback
    except (TypeError, ValueError, OverflowError):
        return fallback


def memory_estimate(
    total_bytes: int,
    available_bytes: int,
) -> dict[str, Any]:
    estimated = max(0, total_bytes) * 3.5
    return {
        "estimated": estimated,
        "available": max(0, available_bytes),
        "warn": available_bytes > 0 and estimated > available_bytes * 0.7,
    }


def price_age_months(version: str, now: datetime | None = None) -> int:
    current = now or datetime.now()
    try:
        stamp = datetime.strptime(version, "%Y-%m")
    except (ValueError, TypeError):
        return -1
    return (current.year - stamp.year) * 12 + current.month - stamp.month


def default_preview_settings(
    count: int,
    output_dir: str,
    settings: dict[str, Any],
    price_periods: dict | None = None,
) -> dict[str, Any]:
    """快速模式：使用保存的默认参数，不改变 UI 主题。"""
    cfg = defaults()
    cfg.update(settings or {})

    indices = list(range(max(0, count)))
    enabled = bool(cfg["highlight_enabled_default"])

    # 快速模式恢复保存的容量线（只在启用且值 > 0 时给分组兜底容量线）。
    billing_value = 0.0
    try:
        billing_value = float(str(cfg.get("last_billing_value") or "").strip() or 0)
    except (TypeError, ValueError):
        billing_value = 0.0
    # K8：保存的是 kVA 口径 → 先用同一套 helper 折成 kW 再给分组建容量线
    # （否则快速模式会把 kVA 数当 kW 当（GPT 复审 #02））。
    if cfg.get("capacity_basis") == "transformer_kva":
        try:
            from services.capacity import resolve_capacity_kw

            kva = float(cfg.get("transformer_kva") or 0)
            if kva > 0:
                billing_value = resolve_capacity_kw(
                    "transformer_kva", transformer_kva=kva,
                    power_factor=float(cfg.get("power_factor") or 0.9),
                ) or 0.0
        except (TypeError, ValueError):
            pass
    billing_on = bool(cfg.get("last_billing_enabled", False)) and billing_value > 0
    bill = {"type": "capacity", "value": round(billing_value, 2)} if billing_on else None

    return {
        "selected_indices": indices,
        "global_multiplier": positive_float(cfg["last_multiplier"]),
        "output_dir": output_dir,
        "show_daily": bool(cfg["show_daily"]),
        "show_avg": bool(cfg["show_avg"]),
        "show_max_demand": bool(cfg["show_max_demand"]),
        "highlight_mode": cfg["highlight_mode"],
        "weekday_color": cfg["weekday_color"],
        "weekend_color": cfg["weekend_color"],
        "holiday_color": cfg["holiday_color"],
        "weekend_line_width": cfg["weekend_line_width"],
        "holiday_line_width": cfg["holiday_line_width"],
        "show_weekend_bg": bool(cfg["show_weekend_bg"]),
        "legend_position": cfg["legend_position"],
        "mark_anomalies": bool(cfg["mark_anomalies"]),
        "dark_theme": bool(cfg["chart_dark_theme"]),
        "province_name": cfg["last_province_name"],
        "title_template": cfg["last_title_template"],
        "filename_template": cfg["last_filename_template"],
        "classify_by_asset": bool(cfg["classify_by_asset"]),
        "billing_dict": ({i: dict(bill) for i in indices} if bill else {}),
        "per_group_multiplier": {},
        "per_group_billing": {},
        "price_periods": dict(price_periods or {}),
        "highlight_flags": {i: enabled for i in indices},
        "fit_algorithm": "none",
        "enable_fit_overlay": False,
        "replace_with_fit": False,
    }


def validated_settings(raw: dict) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ValueError("配置根节点必须是对象")

    result = defaults()

    for key, base in result.items():
        if key not in raw:
            continue

        value = raw[key]

        if isinstance(base, bool):
            if type(value) is not bool:
                raise ValueError(f"{key} 必须是布尔值")
        elif isinstance(base, int):
            if type(value) is not int:
                raise ValueError(f"{key} 必须是整数")
        elif isinstance(base, float):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(f"{key} 必须是有效数值")
        elif isinstance(base, str):
            if not isinstance(value, str):
                raise ValueError(f"{key} 必须是字符串")
        elif isinstance(base, list):
            if not isinstance(value, list) or not all(
                isinstance(p, str) for p in value
            ):
                raise ValueError(f"{key} 必须是路径列表")
        elif isinstance(base, dict) and not isinstance(value, dict):
            raise ValueError(f"{key} 必须是对象")

        result[key] = value

    if not 1 <= result["scan_workers"] <= 32:
        raise ValueError("并行处理线程数必须在 1~32 之间")

    if not 1 <= result["plot_processes"] <= 8:
        raise ValueError("绘图进程数必须在 1~8 之间")

    if result["engine_mode"] not in ("basic", "professional"):
        raise ValueError("无效的引擎模式")

    if result["last_csv_encoding"] not in ENCODINGS:
        raise ValueError("无效的 CSV 编码")

    if result["last_multiplier"] <= 0:
        raise ValueError("倍率必须大于 0")

    if result["highlight_mode"] not in (
        "none", "weekend", "holiday", "grouped",
    ):
        raise ValueError("无效的高亮模式")

    result["recent_files"] = result["recent_files"][:10]
    result["recent_output_dirs"] = result["recent_output_dirs"][:10]

    session = result["last_session"]
    if session:
        paths = session.get("files", [])
        if not isinstance(paths, list) or not all(
            isinstance(p, str) for p in paths
        ):
            raise ValueError("会话文件列表无效")

    return result


def atomic_write_text(path: str | Path, text: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp = tempfile.mkstemp(
        prefix=".loomgrid-",
        suffix=".tmp",
        dir=target.parent,
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(text)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp, target)
    finally:
        try:
            os.unlink(tmp)
        except FileNotFoundError:
            pass


def write_json(path: str | Path, data: Any) -> None:
    atomic_write_text(
        path,
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ),
    )


def read_json(path: str | Path) -> dict:
    with open(path, encoding="utf-8-sig") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError("JSON 根节点必须是对象")
    return value


def session_state(
    files: list[str],
    output_dir: str,
    settings: dict,
) -> dict:
    return {
        "files": list(files),
        "output_dir": output_dir,
        "quick_mode": bool(settings.get("quick_mode", False)),
        "province": settings.get("last_province_name", ""),
        "strategy": settings.get("strategy"),
        "saved_at": datetime.now().isoformat(timespec="seconds"),
    }


def restorable_files(state: dict) -> list[str]:
    seen = set()
    result = []

    for path in state.get("files", []):
        if not isinstance(path, str) or not supported_file(path):
            continue
        key = path_key(path)
        if key not in seen:
            seen.add(key)
            result.append(normalize_path(path))

    return result


def project_document(
    files: list[str],
    output_dir: str,
    settings: dict,
    mappings: dict,
) -> dict:
    """Pro Max 工作台项目格式，不冒充 Ultra 的未提供格式。"""
    excluded = {
        "window_geometry", "last_session",
        "recent_files", "recent_output_dirs", "log_dir",
    }
    return {
        "format": PROJECT_FORMAT,
        "version": PROJECT_VERSION,
        "files": list(files),
        "output_dir": output_dir,
        "settings": {
            k: v for k, v in settings.items() if k not in excluded
        },
        "mappings": dict(mappings),
    }


def validate_project(doc: dict) -> dict:
    if (
        doc.get("format") != PROJECT_FORMAT
        or doc.get("version") != PROJECT_VERSION
    ):
        raise ValueError("不是受支持的 Pro Max 工作台项目格式")

    files = doc.get("files")
    if not isinstance(files, list) or not all(
        isinstance(p, str) for p in files
    ):
        raise ValueError("项目文件列表无效")

    if not isinstance(doc.get("output_dir", ""), str):
        raise ValueError("项目输出目录无效")

    if not isinstance(doc.get("mappings", {}), dict):
        raise ValueError("项目映射配置无效")

    validated_settings(doc.get("settings", {}))
    return doc


class LogBuffer:
    """有界日志队列。过滤只作用于展示，不影响磁盘记录。"""

    def __init__(self):
        self._pending = deque()
        self._history = deque(maxlen=2000)
        self._lock = threading.Lock()
        self._idle = 0
        self.dropped = 0

    def append(self, message: str, level: str = "info") -> None:
        if level not in LOG_LEVELS:
            level = "info"

        stamp = datetime.now().strftime("%H:%M:%S")
        lines = str(message).splitlines() or [""]

        with self._lock:
            for line in lines:
                self._pending.append({
                    "time": stamp,
                    "level": level,
                    "message": line,
                })

            if len(self._pending) > 5000:
                while len(self._pending) > 3000:
                    self._pending.popleft()
                    self.dropped += 1

    def flush(self, limit: int = 50) -> list[dict]:
        batch = []
        with self._lock:
            for _ in range(min(limit, len(self._pending))):
                batch.append(self._pending.popleft())

            self._history.extend(batch)
            self._idle = 0 if batch else self._idle + 1

        return batch

    @property
    def interval(self) -> int:
        return 100 if self._idle <= 5 else 500

    def history(self, level: str = "全部") -> list[dict]:
        with self._lock:
            return [
                dict(item)
                for item in self._history
                if level == "全部" or item["level"] == level
            ]

    @property
    def pending(self) -> int:
        with self._lock:
            return len(self._pending)


def write_generation_reports(
    result: dict,
    settings: dict,
    source_files: list[str],
    *,
    summaries=None,
    provider=None,
    version: str = "",
) -> dict:
    """生成报告。三个文件独立失败，不阻止已成功生成的图表。"""
    output = Path(result["output_dir"])
    output.mkdir(parents=True, exist_ok=True)

    paths = list(result.get("paths") or [])
    failed = list(result.get("failed") or [])
    summaries = list(summaries or [])

    now = datetime.now().isoformat(timespec="seconds")
    response = {"report": "", "meta": "", "excel": "", "errors": []}

    def esc(value):
        return html.escape(str(value), quote=True)

    try:
        report = output / "生成报告.html"
        parts = [
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8">',
            "<title>负荷曲线生成报告</title>",
            "<style>",
            "body{font-family:sans-serif;margin:36px}",
            "table{border-collapse:collapse;width:100%}",
            "td,th{padding:8px;border:1px solid #aaa;text-align:left}",
            "</style><body>",
            "<h1>负荷曲线批量生成报告</h1>",
            f"<p>生成时间：{esc(now)}</p>",
            f"<p>输出目录：{esc(output)}</p>",
            f"<p>成功 {len(paths)} 张，失败 {len(failed)} 张，"
            f"总计 {len(paths) + len(failed)} 张。</p>",
        ]

        if paths:
            parts.append(
                "<h2>成功列表</h2><table>"
                "<tr><th>序号</th><th>文件名</th></tr>"
            )
            for index, path in enumerate(paths, 1):
                parts.append(
                    f"<tr><td>{index}</td>"
                    f"<td>{esc(os.path.basename(str(path)))}</td></tr>"
                )
            parts.append("</table>")

        if failed:
            parts.append("<h2>失败列表</h2><ul>")
            parts.extend(f"<li>{esc(item)}</li>" for item in failed)
            parts.append("</ul>")

        parts.append("</body></html>")
        atomic_write_text(report, "".join(parts))
        response["report"] = str(report)
    except Exception as exc:
        response["errors"].append(f"HTML 报告失败：{exc}")

    try:
        meta = output / ".测算参数.json"
        preview = settings.get("preview_settings") or {}

        write_json(meta, {
            "version": version,
            "generated_at": now,
            "output_dir": str(output),
            "total_charts": len(paths),
            "failed": len(failed),
            "province": settings.get("last_province_name", ""),
            "strategy": settings.get("strategy", ""),
            "quick_mode": bool(settings.get("quick_mode")),
            "multiplier": preview.get("global_multiplier", 1.0),
            "source_files": [
                os.path.basename(p) for p in source_files
            ],
            "preview_settings": {
                key: preview[key]
                for key in (
                    "highlight_mode", "show_daily", "show_avg",
                    "show_max_demand", "dark_theme",
                    "title_template", "filename_template",
                    "classify_by_asset", "fit_algorithm",
                    "enable_fit_overlay", "replace_with_fit",
                    # K8 容量线单位（共存 P1-6）
                    "capacity_basis", "transformer_kva", "power_factor",
                )
                if key in preview
            },
            # P1-4：口径快照（version / effective）
            "conventions": _generation_conventions_snapshot(settings),
        })
        response["meta"] = str(meta)
    except Exception as exc:
        response["errors"].append(f"参数 sidecar 失败：{exc}")

    if provider is None or not summaries:
        return response

    try:
        import numpy as np
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill

        def safe_cell(value):
            text = str(value)
            if text.startswith(("=", "+", "-", "@")):
                return "'" + text
            return text

        book = Workbook()
        monthly = book.active
        monthly.title = "月度汇总"
        monthly.append([
            "月份", "天数", "日均负荷(kW)", "峰值(kW)", "谷值(kW)",
        ])

        for summary in summaries:
            data = provider.get_group_data(summary)
            if not data:
                continue

            array = np.asarray(data["load_array"], dtype=float)
            if not array.size or not np.isfinite(array).any():
                continue

            monthly.append([
                safe_cell(getattr(summary, "month_str", "")),
                int(array.shape[0]) if array.ndim == 2 else 1,
                round(float(np.nanmean(array)), 1),
                round(float(np.nanmax(array)), 1),
                round(float(np.nanmin(array)), 1),
            ])

        exported = book.create_sheet("导出清单")
        exported.append(["文件名", "表号", "月份", "源文件"])

        for path in paths:
            exported.append([
                safe_cell(os.path.basename(str(path))), "", "", "",
            ])
        for item in failed:
            exported.append([safe_cell(f"(失败){item}"), "", "", ""])

        for sheet in (monthly, exported):
            for cell in sheet[1]:
                cell.font = Font(bold=True)
                cell.fill = PatternFill("solid", fgColor="E8EDF2")
            sheet.column_dimensions["A"].width = 24

        target = output / "储能分析明细表.xlsx"

        fd, tmp = tempfile.mkstemp(
            dir=output, prefix=".loomgrid-", suffix=".xlsx",
        )
        os.close(fd)
        try:
            book.save(tmp)
            os.replace(tmp, target)
        finally:
            try:
                os.unlink(tmp)
            except FileNotFoundError:
                pass
            book.close()

        response["excel"] = str(target)
    except Exception as exc:
        response["errors"].append(f"Excel 明细失败：{exc}")

    return response

```
