from __future__ import annotations

import logging
import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

import numpy as np

from core.models import PlotOptions
from . import professional_ports as ports
from .professional_simulation import SimulationDraft, simulate


log = logging.getLogger(__name__)

MERGE_CHARGE = "合并充电段"
MERGE_DISCHARGE = "合并放电段"

PLAN_MODES = ("two_two", "one_one")
EST_MODES = ("min_feasible", "full_load")


def settings_status(
    config,
    settings,
    summaries,
    province,
) -> dict:
    has_strategy = (
        bool(province)
        and province != "无"
        and province in config.provinces()
    )

    has_billing = False

    for summary in summaries:
        for idx, candidate in enumerate(settings.summaries):
            if candidate != summary:
                continue

            bill = settings.effective_billing(idx)

            if bill and bill.get("value"):
                has_billing = True
                break

        if has_billing:
            break

    groups = (
        len(config.get_province_groups(province))
        if has_strategy else 0
    )

    return {
        "province": province or "无",
        "hasStrategy": has_strategy,
        "groupCount": groups,
        "hasBilling": has_billing,
    }


def mode_errors(mode: str, status: dict) -> list[str]:
    if mode not in ("A", "B", "C"):
        return ["请选择分析场景。"]

    errors = []

    if mode == "A":
        if not status["hasStrategy"]:
            errors.append("需量管理/峰谷套利模式必须选择省份策略。")

        if not status["hasBilling"]:
            errors.append("未设置容量线（需量限制）。")

    elif mode == "C" and not status["hasStrategy"]:
        errors.append("混合模式建议选择省份策略以定义放电时段。")

    return errors


def build_segments(
    mode: str,
    periods: list,
) -> list[dict]:
    pt = ports.PeriodType

    def full_day(kind, label):
        return {
            "type": kind,
            "start": 0.0,
            "end": 24.0,
            "label": label,
            "sub_periods": [],
        }

    if mode == "B":
        return [
            full_day(pt.CHARGE, "光伏返送存电"),
            full_day(pt.DISCHARGE, "负荷放电"),
        ]

    strategy = ports._segment_periods(periods) if periods else []

    if mode == "C":
        discharge = [
            dict(segment)
            for segment in strategy
            if segment["type"] in (
                pt.DISCHARGE,
                pt.DISCHARGE_LABEL,
            )
        ]

        for i, segment in enumerate(discharge, 1):
            segment["label"] = f"放电{i}"

        if not discharge:
            discharge = [full_day(pt.DISCHARGE, "放电1")]

        return [
            full_day(pt.CHARGE, "光伏返送存电"),
            *discharge,
        ]

    return strategy


def normalize_plot_options(value):
    if isinstance(value, PlotOptions):
        return value

    if isinstance(value, dict):
        return PlotOptions.from_dict(value)

    return PlotOptions()


def nonzero(array) -> bool:
    return float(
        np.nansum(np.nan_to_num(array, nan=0.0))
    ) != 0.0


def drop_zero(arrays):
    return [a for a in arrays if nonzero(a)]


def select_segments(
    arrays: list[np.ndarray],
    labels: list[str],
    option: str,
    merge_label: str,
) -> list[np.ndarray]:
    if not arrays:
        return []

    if option == merge_label:
        merged = arrays[0].copy()

        for array in arrays[1:]:
            merged = merged + array

        return [merged]

    if option in labels:
        idx = labels.index(option)
        return [arrays[idx]] if idx < len(arrays) else []

    return [arrays[0]]


def unique_labels(labels: list[str]) -> list[str]:
    count = Counter(labels)
    seen: Counter[str] = Counter()
    result = []

    for label in labels:
        seen[label] += 1
        result.append(
            f"{label}{seen[label]}"
            if count[label] > 1 else label
        )

    return result


def combined_factor(dod: int, efficiency: int) -> float:
    # v3.2.31fix：口径共存 —— 系统效率按「往返 RTE（默认，单边=sqrt(eff)）」或旧「单次因子」
    # 由 app_settings.eff_convention 切换；可搬 = 容量 × DOD × 单边。
    from core.advanced_params import one_way_from_system
    return dod / 100.0 * one_way_from_system(max(efficiency, 0.0) / 100.0)


def effective_days(target: int, available: int) -> int:
    if available <= 0:
        return 0

    return int(target * available / 365.0)


def annualized_days(days: int, available: int) -> int:
    if available <= 0:
        return 0

    return int(days * 365.0 / available)


def system_scale(
    capacity: float,
    unit_power: float,
    unit_capacity: float,
    dod: int,
    efficiency: int,
) -> dict:
    k = combined_factor(dod, efficiency)
    movable = capacity * k

    suffix = (
        f" | DOD={dod}% × 效率={efficiency}%"
        f" = 综合{k * 100:.2f}%"
        f"（可搬{movable:.1f}kWh）"
    )

    units = 0

    if unit_capacity <= 0:
        text = "单柜容量必须大于0" + suffix
    elif capacity <= 0:
        text = (
            "单柜数量: 0 台（配置容量为 0，"
            "请先填写容量或点「计算配置容量」）"
            + suffix
        )
    else:
        units = int(math.ceil(capacity / unit_capacity))
        text = (
            f"单柜数量: {units} 台，"
            f"系统总功率: {units * unit_power:.1f} kW，"
            f"系统总容量: {units * unit_capacity:.1f} kWh"
            + suffix
        )

    return {
        "units": units,
        "totalPower": units * unit_power,
        "totalCapacity": units * unit_capacity,
        "movable": movable,
        "rte": f"{k * 100:.2f}%",
        "text": text,
    }


@dataclass
class Parameters:
    rated_power: float = 100.0
    need_capacity: bool = False
    ignore_negative: bool = False
    capacity_mode: str = "two_two"
    estimate: str = "min_feasible"
    charge_option: str = ""
    discharge_option: str = ""
    target_days: int = 330
    capacity: float = 100.0
    dod: int = 95
    efficiency: int = 93
    unit_power: float = 125.0
    unit_capacity: float = 261.248


@dataclass
class MonthSpaces:
    segments: list[dict]
    charge: list[np.ndarray]
    discharge: list[np.ndarray]
    charge_labels: list[str]
    discharge_labels: list[str]
    billing: dict | None
    multiplier: float
    columns: dict[str, np.ndarray] = field(default_factory=dict)

    @property
    def cap(self) -> float:
        return float((self.billing or {}).get("value") or 0.0)


class ProfessionalModel:
    SPACE_PARAMS = {"ratedPower", "ignoreNegative", "needCapacity"}

    PLAN_PARAMS = {
        "capacityMode",
        "estimate",
        "chargeOption",
        "dischargeOption",
    }

    LIMITS = {
        "ratedPower": ("rated_power", 0.1, 1_000_000.0, 2),
        "targetDays": ("target_days", 1, 365, 0),
        "capacity": ("capacity", 0.0, 1e9, 3),
        "dod": ("dod", 50, 100, 0),
        "efficiency": ("efficiency", 80, 100, 0),
        "unitPower": ("unit_power", 0.1, 10_000.0, 3),
        "unitCapacity": ("unit_capacity", 0.1, 10_000.0, 3),
    }

    def __init__(
        self,
        mode,
        summaries,
        provider,
        config_manager,
        settings_model,
        province_name,
        plot_options,
        global_multiplier,
    ):
        if mode not in ("A", "B", "C"):
            raise ValueError(f"未知分析模式：{mode}")

        self.mode = mode
        self.provider = provider
        self.config = config_manager
        self.settings = settings_model

        self.original = {}
        self.simulated = {}
        self.spaces: dict[str, MonthSpaces] = {}
        self.index = {}
        # 每个 summary 的唯一键：同月多工作表时带 index/sheet，避免互相覆盖。
        self._keys: list[str] = []

        self.charge_labels = []
        self.discharge_labels = []
        self.visible_columns = []

        self.daily_month = ""
        self.satisfied_days = 0
        self.has_days_result = False

        self.p = Parameters()
        self._restore_parameters()

        self.update_asset_summaries(
            summaries,
            province_name,
            plot_options,
            global_multiplier,
        )

        self.calculate_capacity(allow_empty=True)

    def _restore_parameters(self):
        default_dod, default_eff = ports.defaults()

        def saved(key, default):
            if self.config is None:
                return default
            value = self.config.app_set(key, default)
            return default if value is None else value

        self.p.dod = max(
            50, min(100, int(saved("pw_dod", default_dod)))
        )
        self.p.efficiency = max(
            80, min(100, int(saved("pw_sys_eff", default_eff)))
        )

        self.p.rated_power = max(
            0.1,
            min(
                1_000_000.0,
                float(saved("pw_rated_power", 100.0)),
            ),
        )

        plan = saved("pw_capacity_mode", "two_two")
        self.p.capacity_mode = plan if plan in PLAN_MODES else "two_two"

        self.p.ignore_negative = bool(
            saved("pw_ignore_negative", self.mode == "A")
        )

        if self.mode == "B":
            self.p.ignore_negative = False

    def save_parameters(self):
        if self.config is None:
            return

        if self.mode in ("B", "C"):
            self.config.set_app("pw_rated_power", self.p.rated_power)

        self.config.set_app("pw_dod", self.p.dod)
        self.config.set_app("pw_sys_eff", self.p.efficiency)
        self.config.set_app("pw_capacity_mode", self.p.capacity_mode)
        self.config.set_app(
            "pw_ignore_negative",
            self.p.ignore_negative,
        )

    @property
    def asset(self):
        return self.summaries[0].asset_value if self.summaries else "未知"

    @property
    def work(self):
        return self.simulated if self.simulated else self.original

    @property
    def months(self):
        return sorted(self.work)

    @property
    def available_days(self):
        return sum(
            data["load_array"].shape[0]
            for data in self.work.values()
            if data["load_array"].ndim == 2
        )

    @property
    def k(self):
        return combined_factor(self.p.dod, self.p.efficiency)

    @property
    def charge_options(self):
        result = list(self.charge_labels)

        if len(result) >= 2:
            result.append(MERGE_CHARGE)

        return result

    @property
    def discharge_options(self):
        result = list(self.discharge_labels)

        if len(result) >= 2:
            result.append(MERGE_DISCHARGE)

        return result

    def _build_index(self):
        """建立 work 键 -> settings 索引的映射。

        同资产同月可能来自不同工作表/文件；只按 (asset, month) 建索引会让
        后一张表覆盖前一张。月份唯一时仍沿用 month_str 作键（兼容旧接口），
        重复时用 `月份#序号:工作表` 的复合键。
        """
        settings_summaries = list(
            getattr(self.settings, "summaries", None) or []
        )
        by_id = {
            id(summary): i
            for i, summary in enumerate(settings_summaries)
        }
        counts = Counter(
            str(getattr(summary, "month_str", ""))
            for summary in self.summaries
        )

        self.index = {}
        self._keys = []

        for i, summary in enumerate(self.summaries):
            month = str(getattr(summary, "month_str", ""))

            if counts.get(month, 0) > 1:
                sheet = str(getattr(summary, "sheet_name", "") or "")
                key = f"{month}#{i}" + (f":{sheet}" if sheet else "")
            else:
                key = month

            self._keys.append(key)

            settings_idx = by_id.get(id(summary))

            if settings_idx is None:
                for j, candidate in enumerate(settings_summaries):
                    if candidate == summary:
                        settings_idx = j
                        break

            if settings_idx is not None:
                self.index[key] = settings_idx

    def _load(self):
        result = {}

        for position, summary in enumerate(self.summaries):
            raw = self.provider.get_group_data(summary)

            if not raw:
                log.warning(
                    "专业模式：无法加载数据 %s/%s/%s",
                    getattr(summary, "file_path", ""),
                    getattr(summary, "sheet_name", ""),
                    summary.month_str,
                )
                continue

            # 不能让统一分辨率改写 PreviewProvider 缓存。
            data = dict(raw)
            array = np.asarray(raw["load_array"], dtype=float)

            if array.ndim != 2:
                log.warning("跳过非二维负荷：%s", summary.month_str)
                continue

            labels = list(raw.get("time_labels", []))

            if len(labels) != array.shape[1]:
                log.warning("时间列与负荷列不匹配：%s", summary.month_str)
                continue

            data["load_array"] = array.copy()
            data["time_labels"] = labels
            data["date_labels"] = list(raw.get("date_labels", []))

            key = (
                self._keys[position]
                if position < len(self._keys)
                else str(summary.month_str)
            )
            result[key] = data

        return ports.unify(result)

    def update_asset_summaries(
        self,
        new_summaries,
        new_province_name,
        new_plot_options,
        new_global_multiplier,
        settings_model=None,
    ):
        # 模板切换会替换 PreviewSession.settings；已开的专业窗必须改用新对象。
        if settings_model is not None:
            self.settings = settings_model

        self.summaries = list(new_summaries)
        self.province = new_province_name
        self.plot_options = normalize_plot_options(new_plot_options)
        self.global_multiplier = float(new_global_multiplier)

        self._build_index()

        self.original = self._load()
        self.simulated = {}

        self.recalculate()

    def _billing(self, month):
        idx = self.index.get(month)

        if idx is None:
            return None

        bill = self.settings.effective_billing(idx)
        return bill if bill and bill.get("value") else None

    def _first_billing(self):
        for key in self._keys:
            bill = self._billing(key)

            if bill:
                return bill

        return None

    def multiplier(self, month):
        idx = self.index.get(month)

        if idx is None:
            return self.global_multiplier

        return float(self.settings.effective_multiplier(idx))

    def capacity_text(self):
        bill = self._billing(self.daily_month)

        if not bill:
            bill = self._first_billing()

        value = float((bill or {}).get("value") or 0.0)

        if value > 0:
            return f"容量线:{value:.2f}"

        return "容量线:未设置"

    def billing_signature(self):
        return tuple(
            (
                key,
                float(
                    (self._billing(key) or {}).get("value")
                    or 0.0
                ),
                self.multiplier(key),
            )
            for key in self._keys
        )

    def recalculate(self):
        periods = {}

        if self.province and self.province != "无":
            periods = self.config.get_periods_for_all_months(self.province)

        billing = self._first_billing()

        if self.mode == "C" and not self.p.need_capacity:
            billing = None

        new_spaces = {}
        c_labels = []
        d_labels = []
        column_names = []

        for month, data in self.work.items():
            number = ports.month_number(month)

            if number is None:
                log.error("月份无法识别，跳过该月测算：%r", month)
                continue

            mult = self.multiplier(month)
            load = np.asarray(data["load_array"], dtype=float) * mult

            # 保留旧版实际执行顺序：
            # C 模式取消全局 billing 后，仍允许当月 billing 覆盖。
            month_billing = self._billing(month) or billing

            segments = build_segments(
                self.mode,
                periods.get(str(number), []),
            )

            charge, discharge, cl, dl = ports.compute_segmented_spaces(
                load,
                data["time_labels"],
                segments,
                billing=month_billing,
                mode=self.mode,
                rated_power=(
                    self.p.rated_power
                    if self.mode in ("B", "C")
                    else None
                ),
                ignore_negative=self.p.ignore_negative,
            )

            charge = [np.asarray(a, dtype=float) for a in charge]
            discharge = [np.asarray(a, dtype=float) for a in discharge]

            cl = unique_labels(list(cl))
            dl = unique_labels(list(dl))

            item = MonthSpaces(
                segments=segments,
                charge=charge,
                discharge=discharge,
                charge_labels=cl,
                discharge_labels=dl,
                billing=month_billing,
                multiplier=mult,
            )

            for label in cl:
                if label not in c_labels:
                    c_labels.append(label)

            for label in dl:
                if label not in d_labels:
                    d_labels.append(label)

            # 一个段一列；同一段的正反方向占位数组相加。
            # 依照旧 compute_segmented_spaces 的四列表平行契约。
            for i in range(max(len(charge), len(discharge))):
                if i < len(cl):
                    label = cl[i]
                elif i < len(dl):
                    label = dl[i]
                else:
                    label = f"时段{i + 1}"

                a = (
                    charge[i]
                    if i < len(charge)
                    else np.zeros(load.shape[0])
                )
                b = (
                    discharge[i]
                    if i < len(discharge)
                    else np.zeros(load.shape[0])
                )

                item.columns[label] = a + b

                if label not in column_names:
                    column_names.append(label)

            new_spaces[month] = item

        self.spaces = new_spaces
        self.charge_labels = c_labels
        self.discharge_labels = d_labels

        self.visible_columns = [
            label
            for label in column_names
            if any(
                label in item.columns and nonzero(item.columns[label])
                for item in self.spaces.values()
            )
        ]

        if self.p.charge_option not in self.charge_options:
            self.p.charge_option = next(iter(self.charge_options), "")

        if self.p.discharge_option not in self.discharge_options:
            self.p.discharge_option = next(
                iter(self.discharge_options), ""
            )

        if self.daily_month not in self.work:
            self.daily_month = next(iter(self.months), "")

        self.has_days_result = False

    def relevant(self, month):
        item = self.spaces.get(month)

        if item is None:
            return [], []

        if self.p.capacity_mode == "two_two":
            c = item.charge
            d = item.discharge
        else:
            c = select_segments(
                item.charge,
                item.charge_labels,
                self.p.charge_option,
                MERGE_CHARGE,
            )
            d = select_segments(
                item.discharge,
                item.discharge_labels,
                self.p.discharge_option,
                MERGE_DISCHARGE,
            )

            # 某个月不存在全局所选段时，不回退到其他实际段。
            if (
                self.p.charge_option in self.charge_labels
                and self.p.charge_option not in item.charge_labels
            ):
                c = []

            if (
                self.p.discharge_option in self.discharge_labels
                and self.p.discharge_option not in item.discharge_labels
            ):
                d = []

        return drop_zero(c), drop_zero(d)

    def daily_demands(self):
        parts = []

        for month in self.work:
            c, d = self.relevant(month)

            if not c and not d:
                continue

            # 缺任一侧时 ports.daily_values 返回全 0（不可执行），不参与成容量。
            values = ports.daily_values(c, d, self.p.estimate)

            if values.size:
                parts.append(values)

        if not parts:
            return np.empty(0, dtype=float)

        return np.concatenate(parts)

    def calculate_capacity(self, allow_empty=False):
        target = effective_days(
            self.p.target_days,
            self.available_days,
        )

        if target < 1:
            self.p.capacity = 0.0
            self.has_days_result = False
            return 0.0

        demands = self.daily_demands()

        if demands.size == 0:
            if allow_empty:
                return self.p.capacity

            raise ValueError("无可用数据")

        usable = float(
            ports.calc_capacity_for_days(target, demands)
        )
        installed = usable / self.k if self.k > 0 else usable

        if not math.isfinite(installed):
            raise ValueError("容量计算结果异常")

        self.p.capacity = max(0.0, min(1e9, round(installed, 3)))
        self.has_days_result = False

        return self.p.capacity

    def calculate_days(self):
        usable = self.p.capacity * self.k
        count = 0

        # 零（或非法）容量没有任何一天能满足；否则 values >= 0 恒真。
        if not math.isfinite(usable) or usable <= 0:
            self.satisfied_days = 0
            self.has_days_result = True
            return 0

        for month in self.work:
            c, d = self.relevant(month)

            # 充、放两侧缺一不可；min_feasible / full_load 同一口径。
            if not c or not d:
                continue

            values = ports.daily_values(c, d, self.p.estimate)
            count += int(np.count_nonzero(values >= usable))

        self.satisfied_days = count
        self.has_days_result = True

        return count

    def set_param(self, name: str, value: Any):
        if name in self.LIMITS:
            attr, lower, upper, decimals = self.LIMITS[name]
            number = float(value)

            if not math.isfinite(number):
                raise ValueError("参数必须为有限数值")

            number = max(lower, min(upper, number))
            number = (
                int(round(number))
                if decimals == 0
                else round(number, decimals)
            )

            setattr(self.p, attr, number)

        elif name == "ignoreNegative":
            self.p.ignore_negative = (
                bool(value) if self.mode != "B" else False
            )
        elif name == "needCapacity":
            self.p.need_capacity = (
                bool(value) if self.mode == "C" else False
            )
        elif name == "capacityMode":
            if value not in PLAN_MODES:
                raise ValueError("无效的规划模式")
            self.p.capacity_mode = value
        elif name == "estimate":
            if value not in EST_MODES:
                raise ValueError("无效的评估策略")
            self.p.estimate = value
        elif name == "chargeOption":
            if value not in self.charge_options:
                raise ValueError("无效的充电段")
            self.p.charge_option = value
        elif name == "dischargeOption":
            if value not in self.discharge_options:
                raise ValueError("无效的放电段")
            self.p.discharge_option = value
        else:
            raise KeyError(name)

        if name not in ("unitPower", "unitCapacity", "targetDays"):
            self.has_days_result = False

    def monthly_table(self):
        headers = [
            "月份",
            *self.visible_columns,
            "月最小段总和(kWh)",
        ]
        rows = []

        for month in self.months:
            item = self.spaces.get(month)
            values = []

            for label in self.visible_columns:
                array = (
                    item.columns.get(label)
                    if item is not None else None
                )

                total = (
                    float(np.nansum(array))
                    if array is not None else 0.0
                )
                values.append(total)

            rows.append([
                month,
                *[f"{v:.2f}" for v in values],
                f"{min(values, default=0.0):.2f}",
            ])

        return {"headers": headers, "rows": rows}

    def daily_table(self):
        headers = [
            "日期",
            *self.visible_columns,
            "日最小值(kWh)",
        ]

        data = self.work.get(self.daily_month)

        if data is None:
            return {"headers": headers, "rows": []}

        item = self.spaces.get(self.daily_month)
        dates = data.get("date_labels", [])
        rows = []

        full_load = None

        if item is not None and self.p.estimate == "full_load":
            full_load = ports.daily_values(
                drop_zero(item.charge),
                drop_zero(item.discharge),
                "full_load",
            )

        for d, date in enumerate(dates):
            values = []

            for label in self.visible_columns:
                array = (
                    item.columns.get(label)
                    if item is not None else None
                )

                value = (
                    float(array[d])
                    if array is not None and d < len(array)
                    else 0.0
                )
                values.append(value)

            if self.p.estimate == "full_load":
                need = (
                    float(full_load[d])
                    if full_load is not None and d < len(full_load)
                    else 0.0
                )
            else:
                need = min(values, default=0.0)

            all_zero = (
                not values or all(abs(v) < 1e-12 for v in values)
            )

            rows.append([
                str(date),
                *[f"{v:.3f}" for v in values],
                "—" if all_zero else f"{need:.3f}",
            ])

        return {"headers": headers, "rows": rows}

    def simulation_draft(self):
        if not self.original:
            raise ValueError("无实际数据可供模拟")

        season_map = {}

        if self.province and self.province != "无":
            season_map = self.config.get_season_map(self.province)

        return SimulationDraft(self.original, season_map)

    def apply_simulation(self, draft: SimulationDraft):
        result = simulate(self.original, draft.configs())
        previous = self.simulated
        self.simulated = result

        try:
            self.recalculate()
        except Exception:
            self.simulated = previous
            self.recalculate()
            raise

    def restore_original(self):
        self.simulated = {}
        self.recalculate()

    def pv_table(self, month, multiplier):
        headers = ["日期", "返送电量 (kWh)", "最大返送功率 (kW)"]
        data = self.work.get(month)

        if data is None:
            return {
                "month": "",
                "months": self.months,
                "headers": headers,
                "rows": [],
                "summary": "",
            }

        result = ports.feedback(
            data["load_array"],
            data["time_labels"],
            data.get("date_labels", []),
            multiplier,
        )

        energy = float(np.sum(result.energy))
        power = float(np.max(result.power)) if len(result.power) else 0.0

        return {
            "month": month,
            "months": self.months,
            "headers": headers,
            "rows": [
                [date, f"{e:.3f}", f"{p:.3f}"]
                for date, e, p in zip(
                    result.dates,
                    result.energy,
                    result.power,
                )
            ],
            "summary": (
                f"本月总返送电量: {energy:.3f} kWh，"
                f"最大返送功率: {power:.3f} kW"
            ),
        }

    def snapshot(self):
        p = self.p
        days = self.available_days

        return {
            "asset": str(self.asset),
            "mode": self.mode,
            "province": self.province or "无",
            "months": self.months,
            "dailyMonth": self.daily_month,
            "availableDays": days,
            "simulated": bool(self.simulated),
            "capacityText": self.capacity_text(),
            "ratedPower": p.rated_power,
            "needCapacity": p.need_capacity,
            "ignoreNegative": p.ignore_negative,
            "capacityMode": p.capacity_mode,
            "estimate": p.estimate,
            "chargeOptions": self.charge_options,
            "dischargeOptions": self.discharge_options,
            "chargeOption": p.charge_option,
            "dischargeOption": p.discharge_option,
            "targetDays": p.target_days,
            "effectiveDays": effective_days(p.target_days, days),
            "capacity": p.capacity,
            "dod": p.dod,
            "efficiency": p.efficiency,
            "unitPower": p.unit_power,
            "unitCapacity": p.unit_capacity,
            "satisfiedDays": (
                self.satisfied_days if self.has_days_result else 0
            ),
            "annualizedDays": (
                annualized_days(self.satisfied_days, days)
                if self.has_days_result else 0
            ),
            "hasDaysResult": self.has_days_result,
            "scale": system_scale(
                p.capacity,
                p.unit_power,
                p.unit_capacity,
                p.dod,
                p.efficiency,
            ),
        }
