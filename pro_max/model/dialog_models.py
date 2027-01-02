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

        total_energy: float = float(np.sum(daily_neg_energy))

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
        pattern = re.compile(
            rf"{re.escape(str(year))}-(0[1-9]|1[0-2])"
        )

        # 保留 monthly_data 的插入顺序，供等距离源月份择优使用。
        for key in self.monthly_data:
            if not isinstance(key, str):
                continue

            match = pattern.fullmatch(key)
            if match is not None:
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
        # P1-8：工作数据键可能是 'A-1|2025-01'（资产名含 '-'）或 '2025/01'；
        # 旧 split('-')[1] 会把 '1|2025' 丢给 int()。走统一月份解析。
        from pro_max.analysis.month_keys import month_from_value

        return int(month_from_value(value))

    @staticmethod
    def _pv_number(value: Any) -> int:
        from pro_max.analysis.month_keys import month_from_value

        return int(month_from_value(value))

    def auto_match(self) -> None:
        self._match_map.clear()

        # 按需解析 PV 月份，保留精确匹配时提前终止的行为。
        pending = iter(self.pv_months)
        first_by_number: dict[int, Any] = {}
        resolved: dict[int, Any] = {}

        for load_month in self.load_months:
            load_number = self._load_number(load_month)

            if load_number not in resolved:
                if load_number not in first_by_number:
                    for pv_month in pending:
                        pv_number = self._pv_number(pv_month)
                        first_by_number.setdefault(pv_number, pv_month)

                        if pv_number == load_number:
                            break

                if load_number in first_by_number:
                    resolved[load_number] = first_by_number[load_number]
                else:
                    # 此时 PV 候选已全部解析。
                    # dict 插入顺序保留原先等距离时的首次命中规则。
                    nearest = min(
                        first_by_number,
                        key=lambda n: abs(n - load_number),
                        default=None,
                    )

                    if (
                        nearest is not None
                        and abs(nearest - load_number) < 999
                    ):
                        resolved[load_number] = first_by_number[nearest]

            if load_number in resolved:
                self._match_map[load_month] = resolved[load_number]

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
