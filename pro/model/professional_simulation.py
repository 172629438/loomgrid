from __future__ import annotations

import calendar
import re
from dataclasses import dataclass

import numpy as np


MONTH_KEY = re.compile(r"^(\d{4})-(\d{2})(?:#.*)?$")

STRATEGIES = ("不模拟", "循环复制", "平均曲线")
ALL_YEARS = "补全所有年份"


def available_years(monthly_data: dict) -> list[int]:
    result = set()

    for key in monthly_data:
        m = MONTH_KEY.fullmatch(str(key))
        if m and 1 <= int(m[2]) <= 12:
            result.add(int(m[1]))

    return sorted(result)


def existing_months(monthly_data: dict, year: int) -> list[int]:
    result = []

    for key in monthly_data:
        match = MONTH_KEY.fullmatch(str(key))
        if not match:
            continue

        y, m = int(match[1]), int(match[2])

        if y == year and 1 <= m <= 12:
            result.append(m)

    return sorted(set(result))


def month_distance(a: int, b: int) -> int:
    d = abs(int(a) - int(b)) % 12
    return min(d, 12 - d)


def best_source(
    target: int,
    available: list[int],
    season_map: dict,
) -> int | None:
    if not available:
        return None

    for months in (season_map or {}).values():
        normalized = {int(m) for m in months}

        if target not in normalized:
            continue

        candidates = [m for m in available if m in normalized]

        if candidates:
            return min(
                candidates,
                key=lambda m: month_distance(m, target),
            )

    return min(
        available,
        key=lambda m: month_distance(m, target),
    )


@dataclass
class MonthChoice:
    existing: bool
    strategy: int
    source: int


class SimulationDraft:
    def __init__(self, monthly_data: dict, season_map: dict):
        self.original = monthly_data
        self.season_map = season_map or {}
        self.years = available_years(monthly_data)

        if not self.years:
            raise ValueError("无法从现有数据中提取年份，无法模拟。")

        self.year: int | None = self.years[0]
        self.average_all = False
        self.choices: dict[int, dict[int, MonthChoice]] = {}

        for year in self.years:
            sources = existing_months(monthly_data, year)
            year_choices = {}

            for m in range(1, 13):
                present = m in sources

                # 与旧版初始下拉一致：初次按线性距离；
                # “自动推荐”才使用季节与环形距离。
                src = min(sources, key=lambda x: abs(x - m))

                year_choices[m] = MonthChoice(
                    existing=present,
                    strategy=0 if present else 1,
                    source=src,
                )

            self.choices[year] = year_choices

    def select_year(self, text: str) -> None:
        if text == ALL_YEARS:
            self.year = None
            return

        year = int(text)

        if year not in self.choices:
            raise ValueError("无效的目标年份")

        self.year = year

    def set_average(self, checked: bool) -> None:
        self.average_all = bool(checked)

        years = self.years if self.year is None else [self.year]

        for year in years:
            for choice in self.choices[year].values():
                if not choice.existing:
                    choice.strategy = 2 if checked else 1

    def edit(
        self,
        month: int,
        strategy: int,
        source_index: int,
    ) -> None:
        if self.year is None:
            return

        if not 1 <= month <= 12:
            raise ValueError("月份超出范围")

        if strategy not in (0, 1, 2):
            raise ValueError("无效的模拟策略")

        sources = existing_months(self.original, self.year)

        if not 0 <= source_index < len(sources):
            raise ValueError("无效的源月份")

        choice = self.choices[self.year][month]

        if choice.existing:
            return

        choice.strategy = strategy
        choice.source = sources[source_index]

    def recommend(self) -> None:
        if self.year is None:
            raise ValueError("请先选择一个具体年份，再使用自动推荐。")

        sources = existing_months(self.original, self.year)

        if not sources:
            raise ValueError(f"{self.year}年没有可用数据，无法推荐。")

        for month, choice in self.choices[self.year].items():
            if choice.existing:
                continue

            src = best_source(month, sources, self.season_map)

            if src is not None:
                choice.source = src

    def configs(self) -> dict:
        years = self.years if self.year is None else [self.year]
        configs = {}

        for year in years:
            year_cfg = {}

            for month, choice in self.choices[year].items():
                if choice.existing or choice.strategy == 0:
                    continue

                year_cfg[month] = {
                    "src": f"{choice.source:02d}月",
                    "strategy": STRATEGIES[choice.strategy],
                }

            if year_cfg:
                configs[year] = year_cfg

        if not configs:
            raise ValueError("没有配置任何模拟月份，请检查设置。")

        return configs

    def snapshot(self) -> dict:
        rows = []

        if self.year is not None:
            sources = existing_months(self.original, self.year)

            for month, choice in self.choices[self.year].items():
                rows.append({
                    "month": month,
                    "existing": choice.existing,
                    "strategy": choice.strategy,
                    "sources": [f"{m:02d}月" for m in sources],
                    "sourceIndex": sources.index(choice.source),
                })

        return {
            "years": [str(y) for y in self.years] + [ALL_YEARS],
            "year": ALL_YEARS if self.year is None else str(self.year),
            "allYears": self.year is None,
            "averageAll": self.average_all,
            "strategies": list(STRATEGIES),
            "rows": rows,
        }


def find_month_key(monthly_data: dict, year: int, month: int) -> str | None:
    """按年月找键：优先普通 `YYYY-MM`，否则匹配同月多工作表的复合键。"""
    plain = f"{year}-{month:02d}"

    if plain in monthly_data:
        return plain

    for key in sorted(monthly_data, key=lambda value: str(value)):
        match = MONTH_KEY.fullmatch(str(key))

        if (
            match
            and int(match[1]) == int(year)
            and int(match[2]) == int(month)
        ):
            return str(key)

    return None


def simulate(monthly_data: dict, configs: dict) -> dict:
    result = dict(monthly_data)

    for year, year_cfg in configs.items():
        year = int(year)

        for month, cfg in year_cfg.items():
            month = int(month)

            if not 1 <= month <= 12:
                raise ValueError(f"模拟月份无效：{month}")

            target = f"{year}-{month:02d}"

            if find_month_key(monthly_data, year, month) is not None:
                continue

            source = int(str(cfg["src"]).removesuffix("月"))
            source_key = find_month_key(monthly_data, year, source)

            if source_key is None:
                raise ValueError(f"源月份不存在：{year}-{source:02d}")

            src = monthly_data[source_key]

            load = np.asarray(src["load_array"], dtype=float)

            if load.ndim != 2 or load.shape[0] == 0:
                raise ValueError(f"源月份没有可用负荷：{source_key}")

            days = calendar.monthrange(year, month)[1]
            strategy = cfg["strategy"]

            if strategy == "平均曲线":
                avg = np.nanmean(load, axis=0)
                new_load = np.tile(avg, (days, 1))
            elif strategy == "循环复制":
                new_load = load[np.arange(days) % len(load)].copy()
            elif strategy == "不模拟":
                continue
            else:
                raise ValueError(f"未知模拟策略：{strategy}")

            result[target] = {
                "load_array": new_load,
                "time_labels": list(src["time_labels"]),
                "date_labels": [
                    f"{year}-{month:02d}-{d:02d}"
                    for d in range(1, days + 1)
                ],
                "month_str": target,
                "table_no": src.get("table_no", "未命名"),
                "asset": src.get("asset", "未命名"),
                "sheet": src.get("sheet", ""),
                "simulated": True,
            }

    return result
