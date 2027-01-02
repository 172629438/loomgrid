
from __future__ import annotations

import copy
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

import numpy as np

from .services import ProfessionalServices, ServiceUnavailable


def month_number(key: str) -> int:
    text = str(key).rsplit("|", 1)[-1].strip()
    match = re.fullmatch(r"(?:\d{4}[-/])?(\d{1,2})", text)

    if not match:
        raise ValueError(f"无效月份：{key}")

    value = int(match.group(1))

    if not 1 <= value <= 12:
        raise ValueError(f"月份超出范围：{key}")

    return value


def month_year(key: str) -> int | None:
    text = str(key).rsplit("|", 1)[-1].strip()
    match = re.fullmatch(r"(\d{4})[-/]\d{1,2}", text)
    return int(match.group(1)) if match else None


def parse_minutes(label: Any) -> float:
    if hasattr(label, "hour") and hasattr(label, "minute"):
        return float(label.hour * 60 + label.minute)

    text = str(label).strip()
    match = re.fullmatch(
        r"(\d{1,2}):(\d{2})(?::(\d{2}))?",
        text,
    )

    if not match:
        raise ValueError(f"无法解析时间标签：{text}")

    hour = int(match.group(1))
    minute = int(match.group(2))
    second = int(match.group(3) or "0")

    if (
        hour > 24
        or minute >= 60
        or second >= 60
        or (hour == 24 and (minute or second))
    ):
        raise ValueError(f"无效时间标签：{text}")

    return hour * 60 + minute + second / 60.0


def resample_load(
    load_array: np.ndarray,
    old_labels: list[str],
    new_labels: list[str],
) -> np.ndarray:
    """
    Ultra 精度转换口径：
    升采样线性插值，降采样 max-pooling。
    """

    arr = np.asarray(load_array, dtype=np.float64)

    if arr.ndim != 2:
        raise ValueError("负荷矩阵必须是二维数组")

    old_n = arr.shape[1]
    new_n = len(new_labels)

    if old_n != len(old_labels):
        raise ValueError("原始时间标签与负荷列数不一致")

    if old_n == 0 or new_n == 0:
        raise ValueError("时间分辨率不能为空")

    if old_n == new_n and list(old_labels) == list(new_labels):
        return arr.copy()

    result = np.zeros((arr.shape[0], new_n), dtype=np.float64)

    if new_n < old_n:
        ratio = old_n / new_n

        for i in range(new_n):
            start = int(i * ratio)
            end = max(int((i + 1) * ratio), start + 1)
            result[:, i] = np.max(arr[:, start:end], axis=1)

        return result

    old_hours = np.array([parse_minutes(t) / 60 for t in old_labels])
    new_hours = np.array([parse_minutes(t) / 60 for t in new_labels])

    if np.any(np.diff(old_hours) <= 0):
        raise ValueError("原始时间标签必须严格递增")

    for i, row in enumerate(arr):
        result[i] = np.interp(
            new_hours,
            old_hours,
            row,
            left=row[0],
            right=row[-1],
        )

    return result


@dataclass(slots=True)
class SourceGroup:
    """从 Preview 获取的普通 Python 快照。"""

    index: int
    asset: str
    month: str
    data: dict[str, Any] | None
    billing: dict[str, Any] | None = None
    multiplier: float | None = None
    source_file: str = ""

    @property
    def key(self) -> str:
        return f"{self.asset}|{self.month}"


@dataclass(slots=True)
class MonthData:
    index: int
    asset: str
    month: str

    load_array: np.ndarray

    time_labels: list[str]
    date_labels: list[str]

    billing: dict[str, Any] | None = None
    multiplier: float | None = None

    simulated: bool = False
    original_load: np.ndarray | None = None

    @property
    def key(self) -> str:
        return f"{self.asset}|{self.month}"

    @property
    def days(self) -> int:
        return self.load_array.shape[0]

    @property
    def points(self) -> int:
        return self.load_array.shape[1]

    def as_data(self) -> dict[str, Any]:
        data = {
            "load_array": self.load_array,
            "time_labels": list(self.time_labels),
            "date_labels": list(self.date_labels),
            "month_str": self.month,
            "asset": self.asset,
            "simulated": self.simulated,
        }

        if self.original_load is not None:
            data["_original_load"] = self.original_load

        return data


@dataclass(slots=True)
class SpaceResult:
    charge: list[np.ndarray] = field(default_factory=list)
    discharge: list[np.ndarray] = field(default_factory=list)

    charge_labels: list[str] = field(default_factory=list)
    discharge_labels: list[str] = field(default_factory=list)

    segments: list[dict[str, Any]] = field(default_factory=list)

    soc_needs: np.ndarray | None = None

    @property
    def days(self) -> int:
        arrays = self.charge or self.discharge
        return len(arrays[0]) if arrays else 0


@dataclass(slots=True)
class ProfessionalOptions:
    mode: str = "A"
    engine: str = "professional"

    rated_power: float = 100.0
    need_capacity: bool = False
    ignore_negative: bool = True

    transformer_capacity: float = 0.0
    initial_soc_kwh: float = 0.0

    demand_reduce: bool = False
    demand_reduce_pct: int = 20
    net_demand: bool = False

    dod: int = 95

    capacity_mode: str = "two_two"
    estimate: str = "minimum"

    charge_option: str = ""
    discharge_option: str = ""

    target_days: int = 330
    config_capacity: float = 100.0

    unit_power: float = 125.0
    unit_capacity: float = 261.248

    pv_capacity: float = 0.0
    pv_city: str = "杭州"
    pv_efficiency: float = 80.0
    pv_algorithm: int = 0

    sensitivity_peak: float | None = None
    sensitivity_valley: float | None = None
    system_cost_per_kwh: float = 750.0
    degradation: float = 0.015

    storage_type: str = "user_side"

    @classmethod
    def create(cls, mode: str) -> ProfessionalOptions:
        if mode not in {"A", "B", "C"}:
            raise ValueError(f"未知专业模式：{mode}")

        return cls(
            mode=mode,
            ignore_negative=mode == "A",
            need_capacity=mode == "C",
        )

    def update(self, values: dict[str, Any]) -> None:
        ranges = {
            "rated_power": (0.1, 1_000_000.0),
            "transformer_capacity": (0.0, 1_000_000_000.0),
            "initial_soc_kwh": (0.0, 1_000_000_000.0),
            "demand_reduce_pct": (5, 50),
            "dod": (50, 100),
            "target_days": (1, 365),
            "config_capacity": (0.0, 1_000_000_000.0),
            "unit_power": (0.1, 10_000.0),
            "unit_capacity": (0.1, 10_000.0),
            "pv_capacity": (0.0, 50_000.0),
            "pv_efficiency": (50.0, 95.0),
            "pv_algorithm": (0, 4),
            "system_cost_per_kwh": (0.0, 1_000_000.0),
            "degradation": (0.0, 0.04),
        }

        enums = {
            "engine": {"basic", "professional"},
            "capacity_mode": {"two_two", "one_one"},
            "estimate": {"minimum", "full", "soc"},
            "storage_type": {"user_side", "grid_side"},
        }

        integer_fields = {
            "demand_reduce_pct",
            "dod",
            "target_days",
            "pv_algorithm",
        }

        boolean_fields = {
            "need_capacity",
            "ignore_negative",
            "demand_reduce",
            "net_demand",
        }

        nullable_prices = {
            "sensitivity_peak",
            "sensitivity_valley",
        }

        changes: dict[str, Any] = {}

        for key, value in values.items():
            if key == "mode" or key not in self.__dataclass_fields__:
                raise ValueError(f"不允许修改参数：{key}")

            if key in ranges:
                number = float(value)
                low, high = ranges[key]

                if not math.isfinite(number) or not low <= number <= high:
                    raise ValueError(
                        f"{key} 必须在 {low} 到 {high} 之间"
                    )

                if key in integer_fields:
                    if not number.is_integer():
                        raise ValueError(f"{key} 必须是整数")
                    number = int(number)

                changes[key] = number

            elif key in enums:
                if value not in enums[key]:
                    raise ValueError(f"{key} 取值非法：{value}")
                changes[key] = value

            elif key in boolean_fields:
                if not isinstance(value, bool):
                    raise ValueError(f"{key} 必须是布尔值")
                changes[key] = value

            elif key in nullable_prices:
                price = None if value is None else float(value)

                if price is not None and not math.isfinite(price):
                    raise ValueError(f"{key} 不是有效数字")

                changes[key] = price

            else:
                changes[key] = str(value)

        if changes.get("engine", self.engine) == "basic":
            if changes.get("estimate", self.estimate) == "soc":
                changes["estimate"] = "minimum"

        for key, value in changes.items():
            setattr(self, key, value)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ProfessionalModel:
    """
    普通 Python 模型。

    Worker 在独立的模型副本上计算，成功后由 Bridge 整体替换。
    不在 worker 中访问 SettingsModel、ConfigManager 或 UI 对象。
    """

    def __init__(
        self,
        mode: str,
        services: ProfessionalServices,
    ) -> None:
        self.services = services
        self.options = ProfessionalOptions.create(mode)

        self.province = ""
        self.global_multiplier = 1.0

        self.plot_options: dict[str, Any] = {}
        self.strategy_periods: dict[str, list] = {}

        self.monthly_data: dict[str, MonthData] = {}
        self.scenarios: dict[str, dict[str, MonthData]] = {}
        self.active_scenario = ""

        self.pv_profile: dict[str, np.ndarray] = {}
        self.pv_metadata: dict[str, Any] = {}

        self.spaces: dict[str, SpaceResult] = {}

        self.charge_labels: list[str] = []
        self.discharge_labels: list[str] = []

        self.enabled_months: set[int] | None = None

        self.load_warnings: list[str] = []
        self.warnings: list[str] = []

        self.economics: dict[str, Any] = {}
        self.diagnostics: dict[str, Any] = {}
        self.demand: dict[str, Any] = {}

        self.satisfied_days = 0
        self.effective_satisfied_days = 0

        self.report_generated = False
        self.configured = False

        self._work: dict[str, MonthData] = {}

    def fork(self) -> ProfessionalModel:
        """
        共享只读原始负荷和计算结果数组，复制可变状态。

        约定：所有模型操作均替换 MonthData / ndarray，
        不对共享数组执行原位修改。
        """
        obj = copy.copy(self)

        obj.options = copy.copy(self.options)

        obj.monthly_data = dict(self.monthly_data)
        obj.scenarios = {
            name: dict(data)
            for name, data in self.scenarios.items()
        }

        obj.pv_profile = dict(self.pv_profile)
        obj.pv_metadata = copy.deepcopy(self.pv_metadata)

        obj.spaces = dict(self.spaces)

        obj.charge_labels = list(self.charge_labels)
        obj.discharge_labels = list(self.discharge_labels)

        obj.enabled_months = (
            None
            if self.enabled_months is None
            else set(self.enabled_months)
        )

        obj.load_warnings = list(self.load_warnings)
        obj.warnings = list(self.warnings)

        obj.economics = copy.deepcopy(self.economics)
        obj.diagnostics = copy.deepcopy(self.diagnostics)
        obj.demand = copy.deepcopy(self.demand)

        obj.plot_options = copy.deepcopy(self.plot_options)
        obj.strategy_periods = copy.deepcopy(self.strategy_periods)

        obj._work = dict(self._work)

        return obj

    @property
    def asset(self) -> str:
        assets = list(
            dict.fromkeys(m.asset for m in self.monthly_data.values())
        )
        return "、".join(assets) if assets else "未知"

    @property
    def available_years(self) -> list[int]:
        years = {
            year
            for key in self.monthly_data
            if (year := month_year(key)) is not None
        }
        return sorted(years) or [datetime.now().year]

    @property
    def available_months(self) -> list[int]:
        return sorted(
            {month_number(k) for k in self.base_data()}
        )

    @property
    def available_days(self) -> int:
        return sum(m.days for m in self.work_data().values())

    @property
    def raw_days(self) -> int:
        return sum(m.days for m in self.monthly_data.values())

    @property
    def effective_days(self) -> int:
        return int(self.options.target_days * self.available_days / 365.0)

    @property
    def rated_power(self) -> float | None:
        if self.options.mode == "A":
            return None

        rated = self.options.rated_power

        if (
            self.options.engine == "professional"
            and self.options.transformer_capacity > 0
        ):
            factor = self.services.transformer_power_factor

            if factor is None:
                raise ServiceUnavailable("尚未接入变压器功率因数")

            rated = min(
                rated,
                self.options.transformer_capacity * factor,
            )

        return rated

    def load(
        self,
        groups: list[SourceGroup],
        *,
        province: str = "",
        periods: dict[str, list] | None = None,
        plot_options: dict[str, Any] | None = None,
        global_multiplier: float = 1.0,
        cleaned_data: dict[str, Any] | None = None,
    ) -> None:
        self.monthly_data = {}
        self.scenarios = {}
        self.active_scenario = ""

        self.enabled_months = None

        self.pv_profile = {}
        self.pv_metadata = {}

        self.load_warnings = []
        self.warnings = []

        self.province = province or ""
        self.global_multiplier = float(global_multiplier)

        self.plot_options = copy.deepcopy(plot_options or {})
        self.strategy_periods = {
            str(k): copy.deepcopy(v)
            for k, v in (periods or {}).items()
        }

        if not math.isfinite(self.global_multiplier):
            raise ValueError("全局倍率无效")

        for group in groups:
            key = group.key

            if not group.data:
                self.load_warnings.append(f"{key}：无法加载数据")
                continue

            try:
                month_number(key)

                arr = np.array(
                    group.data["load_array"],
                    dtype=np.float64,
                    copy=True,
                )

                if arr.ndim != 2 or not arr.size:
                    raise ValueError("无有效二维负荷数据")

                times = [
                    str(t)
                    for t in group.data.get("time_labels", [])
                ]

                if len(times) != arr.shape[1]:
                    raise ValueError("时间标签与负荷列数不一致")

                dates = [
                    str(d)
                    for d in group.data.get("date_labels", [])
                ]

                if dates and len(dates) != arr.shape[0]:
                    raise ValueError("日期标签与负荷行数不一致")

                if not dates:
                    dates = [
                        f"第{i + 1}天"
                        for i in range(arr.shape[0])
                    ]

            except (ValueError, TypeError, KeyError) as exc:
                self.load_warnings.append(f"{key}：{exc}")
                continue

            if key in self.monthly_data:
                old = self.monthly_data[key]

                if old.points != arr.shape[1]:
                    self.load_warnings.append(
                        f"{key}：同月分辨率不一致，跳过合并"
                    )
                    continue

                if old.time_labels != times:
                    self.load_warnings.append(
                        f"{key}：同月时间标签不一致，跳过合并"
                    )
                    continue

                # 与旧 _summary_idx_map 相同，重复键使用最后索引。
                merged = copy.copy(old)
                merged.index = group.index
                merged.load_array = np.vstack([old.load_array, arr])
                merged.date_labels = old.date_labels + dates
                merged.billing = copy.deepcopy(group.billing)
                merged.multiplier = group.multiplier

                self.monthly_data[key] = merged
                continue

            self.monthly_data[key] = MonthData(
                index=group.index,
                asset=str(group.asset),
                month=str(group.month),
                load_array=arr,
                time_labels=times,
                date_labels=dates,
                billing=copy.deepcopy(group.billing),
                multiplier=group.multiplier,
            )

        if cleaned_data:
            self.set_cleaned_data(cleaned_data)

        self.unify_resolution()
        self.invalidate()

    def unify_resolution(self) -> None:
        if not self.monthly_data:
            return

        reference = max(
            self.monthly_data.values(),
            key=lambda item: item.points,
        )

        if reference.points < 2:
            return

        for key, item in list(self.monthly_data.items()):
            if item.points == reference.points:
                continue

            updated = copy.copy(item)

            updated.load_array = resample_load(
                item.load_array,
                item.time_labels,
                reference.time_labels,
            )

            updated.time_labels = list(reference.time_labels)

            self.monthly_data[key] = updated

    def set_cleaned_data(self, cleaned: dict[str, Any]) -> None:
        for key, item in list(self.monthly_data.items()):
            value = cleaned.get(key)

            if value is None:
                value = cleaned.get(item.month)

            if not value or "load_array" not in value:
                continue

            arr = np.array(
                value["load_array"],
                dtype=np.float64,
                copy=True,
            )

            times = [
                str(v)
                for v in value.get("time_labels", item.time_labels)
            ]

            dates = [
                str(v)
                for v in value.get("date_labels", item.date_labels)
            ]

            if arr.ndim != 2 or not arr.size:
                raise ValueError(f"{key}：清洗结果必须为非空二维数据")

            if arr.shape != (len(dates), len(times)):
                raise ValueError(f"{key}：清洗结果维度不一致")

            changed = copy.copy(item)
            changed.load_array = arr
            changed.time_labels = times
            changed.date_labels = dates

            self.monthly_data[key] = changed

        self.unify_resolution()

        # 清洗后的原始数据不能继续使用旧场景。
        self.scenarios = {}
        self.active_scenario = ""

        self.invalidate()

    def set_settings(
        self,
        settings: dict[int, dict[str, Any]],
    ) -> None:
        def update_table(
            table: dict[str, MonthData],
        ) -> dict[str, MonthData]:
            result = {}

            for key, item in table.items():
                values = settings.get(item.index)

                if values is None:
                    result[key] = item
                    continue

                changed = copy.copy(item)
                changed.billing = copy.deepcopy(values.get("billing"))
                changed.multiplier = values.get("multiplier")

                result[key] = changed

            return result

        self.monthly_data = update_table(self.monthly_data)

        self.scenarios = {
            name: update_table(table)
            for name, table in self.scenarios.items()
        }

        self.invalidate()

    def invalidate(self) -> None:
        self._work = {}

        self.spaces = {}
        self.charge_labels = []
        self.discharge_labels = []

        self.economics = {}
        self.diagnostics = {}
        self.demand = {}

        self.satisfied_days = 0
        self.effective_satisfied_days = 0

        self.report_generated = False
        self.configured = False

    def base_data(self) -> dict[str, MonthData]:
        if self.active_scenario:
            return self.scenarios[self.active_scenario]
        return self.monthly_data

    @staticmethod
    def align_pv(
        pv_array: np.ndarray,
        days: int,
        points: int,
    ) -> np.ndarray:
        pv = np.asarray(pv_array, dtype=np.float64)

        if pv.ndim == 1:
            pv = pv.reshape(1, -1)

        if pv.ndim != 2 or not pv.size:
            raise ValueError("光伏曲线为空或维度错误")

        if pv.shape[1] != points:
            source = np.linspace(0.0, 24.0, pv.shape[1])
            target = np.linspace(0.0, 24.0, points)

            pv = np.vstack([
                np.interp(target, source, row, left=0.0, right=0.0)
                for row in pv
            ])

        if pv.shape[0] < days:
            padding = np.repeat(
                pv[-1:, :],
                days - pv.shape[0],
                axis=0,
            )
            pv = np.vstack([pv, padding])

        return pv[:days, :]

    def work_data(self) -> dict[str, MonthData]:
        if self._work:
            return self._work

        work = {}

        for key, item in self.base_data().items():
            if (
                self.enabled_months is not None
                and month_number(key) not in self.enabled_months
            ):
                continue

            pv = self.pv_profile.get(key)

            if pv is None:
                pv = self.pv_profile.get(item.month)

            if pv is None:
                work[key] = item
                continue

            aligned = self.align_pv(
                pv,
                item.days,
                item.points,
            )

            net = copy.copy(item)
            net.original_load = item.load_array
            net.load_array = item.load_array - aligned

            work[key] = net

        self._work = work
        return work

    def work_dict(self) -> dict[str, dict[str, Any]]:
        return {
            key: item.as_data()
            for key, item in self.work_data().items()
        }

    def full_load(
        self,
    ) -> tuple[np.ndarray, list[str], list[str]]:
        work = self.work_data()

        if not work:
            raise ValueError("无可用负荷数据")

        items = [work[key] for key in sorted(work)]

        reference = items[0].time_labels

        arrays = []
        dates = []

        for item in items:
            arr = item.load_array

            if item.time_labels != reference:
                arr = resample_load(
                    arr,
                    item.time_labels,
                    reference,
                )

            arrays.append(arr)
            dates.extend(item.date_labels)

        return np.vstack(arrays), list(reference), dates

    def set_months(self, months: list[int]) -> None:
        available = set(self.available_months)
        selected = {int(value) for value in months}

        if not selected.issubset(available):
            raise ValueError("包含不存在的测算月份")

        self.enabled_months = selected
        self.invalidate()

    def save_scenario(
        self,
        name: str,
        data: dict[str, MonthData],
    ) -> None:
        name = name.strip()

        if not name or name == "原始数据":
            raise ValueError("场景名称无效")

        if name in self.scenarios:
            raise ValueError(f"场景已经存在：{name}")

        if not data:
            raise ValueError("模拟结果为空")

        for key, item in data.items():
            month_number(key)

            if not isinstance(item, MonthData):
                raise TypeError("场景数据必须为 MonthData")

            if item.load_array.shape != (
                len(item.date_labels),
                len(item.time_labels),
            ):
                raise ValueError(f"{key}：场景数组维度不一致")

        self.scenarios[name] = dict(data)
        self.switch_scenario(name)

    def switch_scenario(self, name: str) -> None:
        if name == "原始数据":
            name = ""

        if name and name not in self.scenarios:
            raise ValueError(f"不存在场景：{name}")

        self.active_scenario = name
        self.enabled_months = None

        self.invalidate()

    def set_pv_profile(
        self,
        profile: dict[str, np.ndarray],
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.pv_profile = {
            str(key): np.array(value, dtype=float, copy=True)
            for key, value in profile.items()
        }

        self.pv_metadata = dict(metadata or {})
        self.invalidate()

    def apply_pv(self) -> None:
        p = self.options

        if p.pv_capacity <= 0:
            self.set_pv_profile({}, {})
            return

        fn = self.services.require(
            self.services.pv_output,
            "calc_pv_hourly_output",
        )

        base = self.base_data()

        if not base:
            raise ValueError("无可用负荷数据")

        profile = {}
        results = {}

        for month in range(1, 13):
            results[month] = fn(
                p.pv_city,
                month,
                p.pv_capacity,
                p.pv_efficiency / 100.0,
                p.pv_algorithm,
            )

        total = 0.0
        consumed = 0.0

        for key, item in base.items():
            result = results[month_number(key)]

            hourly = np.asarray(
                result["power_kw"],
                dtype=np.float64,
            ).reshape(-1)

            if len(hourly) >= item.points:
                curve = hourly[:item.points]
            else:
                curve = np.interp(
                    np.linspace(0, 24, item.points),
                    np.linspace(0, 24, len(hourly)),
                    hourly,
                )

            pv = np.tile(curve, (item.days, 1))
            profile[key] = pv

            # COMPAT: 保留 Ultra 光伏汇总的数组求和方式。
            total += float(np.nansum(pv))
            consumed += float(
                np.nansum(np.minimum(pv, item.load_array))
            )

        annual = sum(
            float(result["daily_kwh"])
            for result in results.values()
        ) * 30.42

        self.set_pv_profile(
            profile,
            {
                "city": p.pv_city,
                "capacity_kwp": p.pv_capacity,
                "efficiency": p.pv_efficiency / 100.0,
                "algorithm": results[1].get("algorithm", ""),
                "months": len(profile),
                "total_kwh": total,
                "annual_kwh": round(annual),
                "self_use_rate": (
                    round(consumed / max(total, 1.0) * 100, 1)
                    if total > 0
                    else 0.0
                ),
            },
        )

    def price_params(self) -> tuple[float, float]:
        p = self.options

        if (
            p.sensitivity_peak is not None
            and p.sensitivity_valley is not None
        ):
            return p.sensitivity_peak, p.sensitivity_valley

        if self.province and self.services.tariff_prices:
            value = self.services.tariff_prices(self.province)

            if value is not None:
                return float(value[0]), float(value[1])

            # P1-1：兼容只按短名精确匹配的 tariff_prices 实现（“浙江省”→“浙江”）。
            try:
                from pro_max.analysis.province_names import canonical_tariff_name

                key = canonical_tariff_name(self.province)
            except Exception:
                key = ""

            if key and key != self.province:
                value = self.services.tariff_prices(key)
                if value is not None:
                    return float(value[0]), float(value[1])

        return 1.0, 0.3

    def _fitted_load(
        self,
        arr: np.ndarray,
    ) -> tuple[np.ndarray, Any]:
        po = self.plot_options

        if self.options.engine == "basic":
            return arr, None

        if not po.get("enable_fit_overlay", False):
            return arr, None

        algorithm = po.get("fit_algorithm", "none")

        if algorithm == "none":
            return arr, None

        fn = self.services.require(
            self.services.fitted_curves,
            "compute_fitted_curves",
        )

        fitted, meta = fn(
            arr,
            algorithm=algorithm,
            fit_percentile=po.get("fit_percentile", 90.0),
            fit_n_clusters=po.get("fit_n_clusters", 3),
            fit_n_components=po.get("fit_n_components", 0.90),
        )

        if not fitted:
            return arr, None

        points = arr.shape[1]
        rows = []

        for curve, _ in fitted:
            curve = np.asarray(curve, dtype=np.float64).reshape(-1)

            row = np.full(points, np.nan)
            size = min(points, len(curve))
            row[:size] = curve[:size]

            rows.append(row)

        return np.vstack(rows), (meta or {}).get("weights")

    @staticmethod
    def _space_arrays(
        arrays: Any,
        days: int,
    ) -> list[np.ndarray]:
        result = []

        for value in arrays:
            arr = np.asarray(value, dtype=np.float64)

            if arr.ndim != 1 or arr.shape[0] != days:
                raise ValueError(
                    f"空间段维度错误：{arr.shape}，应为 ({days},)"
                )

            result.append(arr.copy())

        return result

    def recalculate(self) -> None:
        self.services.validate_core()

        p = self.options
        work = self.work_data()

        self.spaces = {}
        self.charge_labels = []
        self.discharge_labels = []

        self.warnings = list(self.load_warnings)
        self.economics = {}
        self.diagnostics = {}
        self.demand = {}

        self.report_generated = False
        self.configured = False

        self.satisfied_days = 0
        self.effective_satisfied_days = 0

        if not work:
            self.warnings.append("无已选测算月份")
            return

        first_billing = next(
            (
                item.billing
                for item in work.values()
                if item.billing and item.billing.get("value")
            ),
            None,
        )

        if p.mode == "A" and not first_billing:
            self.warnings.append(
                "模式A未设置需量线，充电空间可能为零"
            )

        if self.available_days < 10:
            self.warnings.append(
                f"仅 {self.available_days} 天数据，"
                "容量推荐统计不可靠，建议不少于30天"
            )

        rated = self.rated_power

        if (
            rated is not None
            and rated < p.rated_power
        ):
            self.warnings.append(
                f"额定充电功率受变压器限制：{rated:.2f} kW"
            )

        prev_soc: dict[str, float] = {}

        for key in sorted(work):
            item = work[key]

            multiplier = (
                item.multiplier
                if item.multiplier is not None
                else self.global_multiplier
            )

            multiplier = float(multiplier)

            if not math.isfinite(multiplier):
                raise ValueError(f"{key}：倍率无效")

            raw = item.load_array * multiplier
            arr, weights = self._fitted_load(raw)

            month = month_number(key)

            periods = self.strategy_periods.get(str(month), [])

            if not periods:
                self.warnings.append(
                    f"{key}：未配置充放电策略"
                )

            segments = self.services.require(self.services.segment_periods, "segment_periods")(periods)

            billing = (
                item.billing
                if item.billing and item.billing.get("value")
                else first_billing
            )

            if p.mode == "C" and not p.need_capacity:
                billing = None

            try:
                charge, discharge, c_labels, d_labels = (
                    self.services.require(self.services.segmented_spaces, "compute_segmented_spaces")(
                        arr,
                        item.time_labels,
                        segments,
                        billing=billing,
                        mode=p.mode,
                        rated_power=rated,
                        ignore_negative=p.ignore_negative,
                    )
                )

                result = SpaceResult(
                    charge=self._space_arrays(
                        charge,
                        arr.shape[0],
                    ),
                    discharge=self._space_arrays(
                        discharge,
                        arr.shape[0],
                    ),
                    charge_labels=[str(v) for v in c_labels],
                    discharge_labels=[str(v) for v in d_labels],
                    segments=list(segments),
                )

            except ValueError as exc:
                self.warnings.append(f"{key}：空间计算失败：{exc}")
                prev_soc[item.asset] = p.initial_soc_kwh
                self.spaces[key] = SpaceResult(
                    soc_needs=np.zeros(max(1, arr.shape[0])),
                )
                continue

            self.spaces[key] = result

            for label in result.charge_labels:
                if label not in self.charge_labels:
                    self.charge_labels.append(label)

            for label in result.discharge_labels:
                if label not in self.discharge_labels:
                    self.discharge_labels.append(label)

            if p.engine == "basic":
                continue

            if (
                not arr.size
                or np.all(np.isnan(arr))
                or np.nanmax(np.abs(arr)) < 1e-6
            ):
                result.soc_needs = np.zeros(max(1, arr.shape[0]))

                self.warnings.append(
                    f"{key}：全零或全NaN负荷"
                )
                continue

            if self.services.soc_needs is not None:
                needs, end_soc = self.services.soc_needs(
                    charge=result.charge,
                    discharge=result.discharge,
                    segments=result.segments,
                    initial_soc=prev_soc.get(
                        item.asset,
                        p.initial_soc_kwh,
                    ),
                    dod=p.dod / 100.0,
                    weights=weights,
                    charge_efficiency=(
                        self.services.charge_efficiency
                    ),
                    discharge_efficiency=(
                        self.services.discharge_efficiency
                    ),
                )

                result.soc_needs = np.asarray(
                    needs,
                    dtype=np.float64,
                ).reshape(-1)

                prev_soc[item.asset] = float(end_soc)

        if (
            p.engine == "professional"
            and self.services.soc_needs is None
        ):
            self.warnings.append(
                "SOC容量评估服务尚未接入；静态容量评估仍可使用"
            )

        if self.services.diagnostic_summary:
            self.diagnostics = (
                self.services.diagnostic_summary(self) or {}
            )

    def relevant_segments(
        self,
        key: str,
    ) -> tuple[list[np.ndarray], list[np.ndarray]]:
        result = self.spaces.get(key)

        if result is None:
            return [], []

        if (
            self.options.capacity_mode == "one_one"
            and self.services.relevant_segments is not None
        ):
            return self.services.relevant_segments(
                result,
                self.options.charge_option,
                self.options.discharge_option,
            )

        # COMPAT：旧 _get_relevant_segments_for_month 实际返回全部段。
        return result.charge, result.discharge

    def _direction_arrays(
        self, key: str
    ) -> tuple[list[np.ndarray], list[np.ndarray]]:
        """按方向取真实充/放段数组，剔除 N4 双向占位补零数组。

        生产 compute_segmented_spaces 返回的 charge/discharge 列表与 segments
        同长，反向段是补零数组；若直接拿它们做 min/配对，结果恒为 0。
        仅当 segments 与两侧数组同长且每段方向可识别时过滤，否则原样返回。
        """
        charge, discharge = self.relevant_segments(key)
        result = self.spaces.get(key)
        segments = getattr(result, "segments", None) or []

        if not (
            result is not None
            and segments
            and len(segments) == len(charge) == len(discharge)
        ):
            return charge, discharge

        charge_parts: list[np.ndarray] = []
        discharge_parts: list[np.ndarray] = []

        for index, seg in enumerate(segments):
            raw_type = seg.get("type") if isinstance(seg, dict) else None
            text = str(getattr(raw_type, "value", raw_type)).strip().lower()

            if "discharge" in text or "放电" in text or "peak" in text:
                discharge_parts.append(discharge[index])
            elif (
                "charge" in text or "充电" in text
                or "valley" in text or "低谷" in text or "深谷" in text
            ):
                charge_parts.append(charge[index])
            else:
                return charge, discharge

        return charge_parts, discharge_parts

    def static_daily_needs(self, key: str) -> list[float]:
        charge, discharge = self._direction_arrays(key)

        if not charge and not discharge:
            return []

        arrays = charge or discharge
        n_days = len(arrays[0])

        needs = []

        for day in range(n_days):
            if self.options.estimate == "minimum":
                # 最小可行容量：当日总充电空间与总放电空间取小；缺任一侧为 0。
                charge_day = sum(
                    float(arr[day])
                    for arr in charge
                    if day < len(arr) and math.isfinite(float(arr[day]))
                )
                discharge_day = sum(
                    float(arr[day])
                    for arr in discharge
                    if day < len(arr) and math.isfinite(float(arr[day]))
                )
                value = min(charge_day, discharge_day)

            else:
                value = 0.0

                for i in range(min(len(charge), len(discharge))):
                    # PM-P2-1(full)：两侧都有该段才是有效配对。旧实现缺侧补 inf，
                    # min(c, inf) 会把单侧有限值当配对值（缺侧被误判为满足）。
                    if day >= len(charge[i]) or day >= len(discharge[i]):
                        continue

                    c = float(charge[i][day])
                    d = float(discharge[i][day])

                    if not (math.isfinite(c) and math.isfinite(d)):
                        continue

                    paired = min(c, d)
                    if paired > value:
                        value = paired

            needs.append(value)

        return needs

    def daily_needs(self) -> list[float]:
        needs = []

        if self.options.estimate == "soc":
            if self.options.engine == "basic":
                raise ValueError("基础引擎不支持SOC容量评估")

            self.services.require(
                self.services.soc_needs,
                "SOC容量评估",
            )

            for key in self.work_data():
                result = self.spaces.get(key)

                if result is not None and result.soc_needs is not None:
                    needs.extend(result.soc_needs.tolist())

        else:
            for key in self.work_data():
                needs.extend(self.static_daily_needs(key))

        return needs

    def calculate_capacity(self) -> float:
        target = self.effective_days

        if target < 1:
            self.options.config_capacity = 0.0
            self.configured = False
            self.report_generated = False
            return 0.0

        needs = self.daily_needs()

        if not needs:
            raise ValueError("无可用每日容量需求")

        sorted_needs = np.sort(
            np.array(needs, dtype=np.float64)
        )

        index = max(0, len(sorted_needs) - target)

        capacity = (
            float(sorted_needs[index])
            if index < len(sorted_needs)
            else 0.0
        )

        # COMPAT：包括 SOC 策略在内，按 Ultra 反推时再次折算 DOD。
        installed = capacity / (self.options.dod / 100.0)

        if not math.isfinite(installed):
            raise ValueError("容量结果无效，请检查NaN或缺失负荷")

        self.options.config_capacity = min(
            max(round(installed, 3), 0.0),
            1_000_000_000.0,
        )

        self.configured = self.options.config_capacity > 0
        self.report_generated = False

        return self.options.config_capacity

    def calculate_days(self) -> tuple[int, int]:
        needs = np.asarray(self.daily_needs(), dtype=float)
        # v3.2.31fix: daily_needs 是「可用侧」需求；config_capacity 是装机容量
        # （calculate_capacity 已除以 dod）。比较前必须乘回 dod 折成可用容量，否则满足天数虚高。
        usable = self.options.config_capacity * self.options.dod / 100.0
        self.satisfied_days = int(
            np.sum(needs <= usable)
        ) if usable > 0 else 0

        self.effective_satisfied_days = (
            int(self.satisfied_days * 365.0 / self.available_days)
            if self.available_days > 0
            else 0
        )

        return self.satisfied_days, self.effective_satisfied_days

    def system_scale(self) -> dict[str, Any]:
        p = self.options

        if p.unit_capacity <= 0:
            raise ValueError("单柜容量必须大于0")

        units = max(
            1,
            math.ceil(p.config_capacity / p.unit_capacity),
        )

        return {
            "units": units,
            "total_power": units * p.unit_power,
            "total_capacity": units * p.unit_capacity,
            "usable_capacity": p.config_capacity * p.dod / 100.0,
            "dod": p.dod,
        }

    def update_economics(
        self,
        **overrides: Any,
    ) -> dict[str, Any]:
        fn = self.services.require(
            self.services.economic_summary,
            "经济分析",
        )

        result = fn(self, **overrides)

        if not isinstance(result, dict):
            raise TypeError("经济分析服务必须返回字典")

        self.economics = result
        self.report_generated = False

        return result
