"""负荷模拟参数、状态、统计、批量场景及敏感性计算模型。"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass, field, fields
from datetime import datetime

import numpy as np

from .loadsim import (
    generate_load_profile,
    industry_templates,
)


RESOLUTION_MAP = {
    "15分钟(96点)": 96,
    "30分钟(48点)": 48,
    "1小时(24点)": 24,
}

DEFAULT_RESOLUTION = "15分钟(96点)"

SENSITIVITY_PARAMS = {
    "日均用电量(kWh)": "avg_power_kw",
    "峰值功率(kW)": "peak_kw",
    "周末降幅(%)": "weekend",
    "日间波动CV(%)": "noise",
    "模拟天数": "n_days",
}


def _default_industry() -> str:
    """大窗口旧行为：默认使用行业模板表中的第一项。"""
    return next(iter(industry_templates()))


@dataclass(slots=True)
class LoadSimulationParams:
    """LoadSimulationDialog 的参数状态。

    为兼容原预设，字段名沿用 _get_current_params()。

    注意：
    - weekend、cv 为百分数，不是小数。
    - end_h 为旧下拉框索引，不是显示小时。
    - resolution 保存旧界面的分辨率文本。
    """

    industry: str = field(default_factory=_default_industry)
    province: str = "不使用"

    daily_kwh: float = 5000.0
    peak_kw: float = 800.0

    days: int = 365
    resolution: str = DEFAULT_RESOLUTION

    start_h: int = 8
    end_h: int = 17
    lunch_start: int = 12
    lunch_end: int = 13

    weekend: int = 40
    cv: int = 12
    season: bool = True

    @property
    def n_points(self) -> int:
        return RESOLUTION_MAP.get(self.resolution, 96)

    @property
    def displayed_end_hour(self) -> int:
        """旧下班下拉框由 01:00 开始，显示值为索引 + 1。"""
        return self.end_h + 1

    def to_dict(self) -> dict:
        """导出原预设字段，不额外引入设备或模拟结果。"""
        return asdict(self)

    @classmethod
    def from_dict(cls, params: dict) -> LoadSimulationParams:
        """恢复预设，兼容分辨率名称及旧索引表示。"""
        known = {f.name for f in fields(cls)}

        values = {
            k: v
            for k, v in params.items()
            if k in known
        }

        resolution = values.get("resolution")

        if isinstance(resolution, int):
            names = tuple(RESOLUTION_MAP)

            if 0 <= resolution < len(names):
                values["resolution"] = names[resolution]
            else:
                values.pop("resolution")

        return cls(**values)

    def validate(self) -> None:
        """原生成按钮的三项显式验证。"""
        if self.daily_kwh <= 0:
            raise ValueError("日均用电量必须大于0")

        if self.peak_kw <= 0:
            raise ValueError("峰值功率必须大于0")

        if self.end_h <= self.start_h:
            raise ValueError("下班时间必须晚于上班时间")

    def validate_ui_ranges(self) -> None:
        """原控件取值范围，供非 Qt 调用方显式校验。

        不在算法入口自动执行，以免改变底层引擎的可用范围。
        """
        self.validate()

        ranges = {
            "daily_kwh": (100, 500000),
            "peak_kw": (10, 100000),
            "days": (7, 1095),
            "start_h": (0, 23),
            "end_h": (0, 23),
            "lunch_start": (0, 23),
            "lunch_end": (0, 24),
            "weekend": (0, 90),
            "cv": (0, 50),
        }

        for key, (lower, upper) in ranges.items():
            value = getattr(self, key)

            if not lower <= value <= upper:
                raise ValueError(
                    f"{key} 必须在 {lower}~{upper} 之间"
                )

        if self.resolution not in RESOLUTION_MAP:
            raise ValueError("不支持的模拟分辨率")

    def set_years(self, years: int) -> None:
        """2025 起连续模拟 1~3 年，对应原 1095 天上限。"""
        if isinstance(years, bool) or years not in (1, 2, 3):
            raise ValueError("模拟年份数必须为1、2或3")

        self.days = (
            datetime(2025 + int(years), 1, 1)
            - datetime(2025, 1, 1)
        ).days

    def to_config(self) -> dict:
        """严格对应 Ultra LoadSimulationDialog._do_simulate。

        旧主窗口虽然存在省份、班制、峰值、设备等控件，
        但实际没有将它们传给参数化模拟引擎。
        """
        return {
            "industry": self.industry,
            "avg_power_kw": self.daily_kwh / 24.0,
            "n_days": self.days,
            "n_points": self.n_points,
            "noise_std": self.cv / 100.0,
            "pv_kw": 0,
        }

    def estimate_peak(self) -> int:
        """旧 _auto_update_peak 公式。"""
        template = industry_templates().get(self.industry, {})
        lf = template.get("daily_load_factor", 0.5)

        estimated = self.daily_kwh / 24 / max(lf, 0.1)

        return max(10, int(estimated))

    def update_peak(self) -> None:
        """对应写回旧峰值输入框，包括其最大值限制。"""
        self.peak_kw = min(100000, self.estimate_peak())

    def apply_industry_preset(self, industry: str) -> None:
        """旧行业默认预设：只设置行业、周末降幅、波动。"""
        template = industry_templates().get(industry)

        if template is None:
            return

        changed = self.industry != industry
        self.industry = industry

        self.weekend = max(
            0,
            min(
                90,
                int(
                    (1.0 - template.get("weekend_factor", 0.6))
                    * 100
                ),
            ),
        )

        self.cv = max(
            0,
            min(
                50,
                int(
                    template.get("peak_valley_ratio", 0.35)
                    * 100
                ),
            ),
        )

        if changed:
            self.update_peak()


@dataclass(slots=True)
class Equipment:
    """三层引擎设备参数。"""

    name: str = "设备"
    power: float = 30.0
    count: int = 1
    simul: float = 0.8
    run_prob: float = 0.85

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(slots=True)
class BatchScenario:
    """对应原批量表格的五列。"""

    industry: str = "电子制造"
    daily_kwh: float = 5000.0
    peak_kw: float = 800.0
    days: int = 365
    resolution: str = DEFAULT_RESOLUTION

    @classmethod
    def from_params(
        cls,
        params: LoadSimulationParams,
    ) -> BatchScenario:
        return cls(
            industry=params.industry,
            daily_kwh=int(params.daily_kwh),
            peak_kw=int(params.peak_kw),
            days=params.days,
            resolution=params.resolution,
        )

    @classmethod
    def from_row(cls, row) -> BatchScenario:
        """支持原五列表格行、字典及已有场景。"""
        if isinstance(row, cls):
            return deepcopy(row)

        if isinstance(row, dict):
            return cls(
                industry=row.get("industry", "电子制造"),
                daily_kwh=float(row.get("daily_kwh", 5000)),
                peak_kw=float(row.get("peak_kw", 800)),
                days=int(float(row.get("days", 365))),
                resolution=row.get(
                    "resolution",
                    DEFAULT_RESOLUTION,
                ),
            )

        def value(index, default):
            if index >= len(row) or row[index] is None:
                return default
            return row[index]

        return cls(
            industry=value(0, "电子制造"),
            daily_kwh=float(value(1, 5000)),
            peak_kw=float(value(2, 800)),
            days=int(float(value(3, 365))),
            resolution=value(4, DEFAULT_RESOLUTION),
        )

    def to_config(self) -> dict:
        """峰值列保留，但旧批量算法不向引擎传递该字段。"""
        return {
            "industry": self.industry,
            "avg_power_kw": self.daily_kwh / 24.0,
            "n_days": self.days,
            "n_points": RESOLUTION_MAP.get(
                self.resolution,
                96,
            ),
        }


def simulate_from_params(
    params: LoadSimulationParams,
    seed: int | None = None,
) -> dict:
    """主模拟窗口计算，不执行生成按钮的额外验证。"""
    return generate_load_profile(
        params.to_config(),
        seed=seed,
    )


def load_statistics(load_array) -> dict:
    """原实时统计条的数值结果。

    par = 峰值 / 均值，旧界面显示为“峰谷比”。
    lf 为比例，cv 为百分数。
    """
    arr = np.asarray(load_array)

    daily = (
        np.sum(np.maximum(arr, 0), axis=1)
        * 24.0
        / arr.shape[1]
    )

    peak: float = float(np.max(arr))
    avg: float = float(np.mean(arr))

    par = peak / max(avg, 1e-9)
    lf = avg / max(peak, 1e-9)

    daily_mean = np.mean(daily)
    daily_std = np.std(daily)
    cv = daily_std / max(daily_mean, 1e-9) * 100

    return {
        "peak": float(peak),
        "avg": float(avg),
        "par": float(par),
        "lf": float(lf),
        "cv": float(cv),
        "daily_mean": float(daily_mean),
        "daily_std": float(daily_std),
    }


def simulation_summary(load_array, date_labels) -> dict:
    """生成完成的统计摘要，按真实日期区分工作日和周末。"""
    arr = np.asarray(load_array)

    daily_energy = (
        np.sum(np.maximum(arr, 0), axis=1)
        * 24.0
        / arr.shape[1]
    )
    peak_per_day = np.max(arr, axis=1)

    weekdays = [
        datetime.strptime(d, "%Y-%m-%d").weekday() < 5
        for d in date_labels
    ]

    wd_energy = np.mean([
        e
        for e, w in zip(daily_energy, weekdays, strict=True)
        if w
    ])

    we_energy = np.mean([
        e
        for e, w in zip(daily_energy, weekdays, strict=True)
        if not w
    ])

    return {
        "n_days": len(date_labels),
        "n_points": arr.shape[1],
        "daily_kwh": float(np.mean(daily_energy)),
        "weekday_kwh": float(wd_energy),
        "weekend_kwh": float(we_energy),
        "peak_kw": float(np.max(peak_per_day)),
        "min_kw": float(np.min(np.min(arr, axis=1))),
    }


def preview_data(load_array, date_labels) -> dict:
    """原大窗口前 30 天叠加预览所需数据，不产生图形对象。"""
    arr = np.asarray(load_array)
    n_show = min(30, len(arr))

    dates = list(date_labels[:n_show])
    weekdays = [
        datetime.strptime(d, "%Y-%m-%d").weekday() < 5
        for d in dates
    ]

    return {
        "n_show": n_show,
        "load_array": arr[:n_show].copy(),
        "date_labels": dates,
        "is_weekday": weekdays,
        "mean_profile": np.nanmean(arr[:n_show], axis=0),
    }


def simulate_batch(
    rows,
    seed: int | None = None,
) -> dict:
    """批量生成，单行失败不影响其余场景。

    seed=None 时保留服务层默认随机行为。
    显式 seed 时，各行使用 seed + 原始行号。
    """
    results = []
    errors = []

    for index, row in enumerate(rows):
        try:
            scenario = BatchScenario.from_row(row)

            row_seed = (
                None
                if seed is None
                else (seed + index) % (2**32)
            )

            data = generate_load_profile(
                scenario.to_config(),
                seed=row_seed,
            )

            results.append({
                "index": index,
                "scenario": scenario,
                "data": data,
            })

        except Exception as exc:
            errors.append({
                "index": index,
                "row": index + 1,
                "error": str(exc),
            })

    return {
        "results": results,
        "errors": errors,
        "success_count": len(results),
    }


def parse_sensitivity_steps(text: str) -> list[float]:
    """对应旧阶梯输入框的逗号分割规则。"""
    try:
        return [
            float(s.strip())
            for s in text.split(",")
            if s.strip()
        ]
    except ValueError as exc:
        raise ValueError("阶梯值必须是数字") from exc


def sensitivity_config(
    params: LoadSimulationParams,
    param_key: str,
    step_val: float,
) -> dict:
    """旧敏感性扫描的真实引擎字段映射。"""
    param_key = SENSITIVITY_PARAMS.get(
        param_key,
        param_key,
    )

    config = {
        "industry": params.industry,
        "n_days": min(30, params.days),
        "n_points": params.n_points,
    }

    if param_key == "avg_power_kw":
        config["avg_power_kw"] = step_val / 24.0

    elif param_key == "n_days":
        config["n_days"] = int(step_val)

    elif param_key == "peak_kw":
        template = industry_templates().get(
            params.industry,
            {},
        )
        dlf = float(
            template.get("daily_load_factor", 0.7)
        )
        config["avg_power_kw"] = max(
            1e-6,
            step_val * max(dlf, 0.05),
        )

    elif param_key == "weekend":
        config["weekend_factor"] = max(
            0.0,
            min(2.0, 1.0 - step_val / 100.0),
        )

    elif param_key == "noise":
        config["noise_std"] = max(
            0.0,
            min(1.0, step_val / 100.0),
        )

    else:
        raise ValueError(f"未知敏感性参数: {param_key}")

    return config


def run_sensitivity(
    params: LoadSimulationParams,
    param_key: str,
    steps,
    seed: int | None = None,
) -> list[dict]:
    """执行敏感性扫描。

    显式指定 seed 时，所有阶梯共享同一随机种子，
    便于对拍各参数本身的影响。

    lf 字段按原第二张结果表及导出表使用百分数。
    """
    key = SENSITIVITY_PARAMS.get(
        param_key,
        param_key,
    )

    results = []

    for step in steps:
        step_val = float(step)

        config = sensitivity_config(
            params,
            key,
            step_val,
        )

        data = generate_load_profile(
            config,
            seed=seed,
        )

        stats = load_statistics(data["load_array"])

        results.append({
            "step": step_val,
            key: step_val,
            "peak": stats["peak"],
            "avg": stats["avg"],
            "daily_kwh": stats["daily_mean"],
            "par": stats["par"],
            "lf": stats["lf"] * 100.0,
            "daily_mean": stats["daily_mean"],
            "daily_std": stats["daily_std"],
            "cv": stats["cv"],
        })

    return results


def sensitivity_table(
    results: list[dict],
    param_label: str,
) -> tuple[list[str], list[list[str]]]:
    """旧敏感性 CSV/XLSX 共享的表头及单元格内容。"""
    headers = [
        param_label,
        "峰值kW",
        "均值kW",
        "峰谷比",
        "负荷率%",
        "日CV%",
    ]

    rows = [
        [
            f'{r["step"]:.1f}',
            f'{r["peak"]:.0f}',
            f'{r["avg"]:.0f}',
            f'{r["par"]:.2f}',
            f'{r["lf"]:.1f}',
            (
                f'{r["daily_std"] / max(r["daily_mean"], 1e-9) * 100:.1f}'
            ),
        ]
        for r in results
    ]

    return headers, rows


@dataclass(slots=True)
class LoadSimulationModel:
    """原负荷模拟大窗口的非 UI 状态。

    预设读写由上层配置服务负责，本模型只保存可序列化数据。
    """

    params: LoadSimulationParams = field(
        default_factory=LoadSimulationParams
    )

    equipment: list[Equipment] = field(default_factory=list)
    presets: dict[str, dict] = field(default_factory=dict)
    batch_rows: list[BatchScenario] = field(default_factory=list)

    batch_mode: bool = False

    last_result: dict | None = field(
        default=None,
        repr=False,
    )

    def add_equipment(
        self,
        equipment: Equipment | None = None,
    ) -> Equipment:
        item = equipment if equipment is not None else Equipment()
        self.equipment.append(item)
        return item

    def remove_equipment(self, index: int) -> None:
        if 0 <= index < len(self.equipment):
            del self.equipment[index]

    def equipment_config(self) -> list[dict]:
        return [item.to_dict() for item in self.equipment]

    def save_preset(self, name: str) -> None:
        name = name.strip()

        if not name:
            return

        self.presets[name] = self.params.to_dict()

    def delete_preset(self, name: str) -> None:
        self.presets.pop(name, None)

    def load_preset(self, name: str) -> bool:
        if name not in self.presets:
            return False

        # 以当前状态为基础恢复，兼容缺少部分字段的旧预设。
        values = self.params.to_dict()
        values.update(deepcopy(self.presets[name]))

        self.params = LoadSimulationParams.from_dict(values)
        return True

    def preset_names(self) -> list[str]:
        return sorted(self.presets)

    def apply_industry_preset(self, industry: str) -> None:
        self.params.apply_industry_preset(industry)

    def set_batch_mode(self, enabled: bool) -> None:
        self.batch_mode = bool(enabled)

        if self.batch_mode and not self.batch_rows:
            self.add_batch_row()

    def add_batch_row(self) -> BatchScenario:
        row = BatchScenario.from_params(self.params)
        self.batch_rows.append(row)
        return row

    def remove_batch_row(self, index: int) -> None:
        if 0 <= index < len(self.batch_rows):
            del self.batch_rows[index]

    def preview(self, seed: int | None = None) -> dict:
        result = simulate_from_params(
            self.params,
            seed=seed,
        )
        self.last_result = result
        return result

    def generate(self, seed: int | None = None) -> dict:
        self.params.validate()
        return self.preview(seed=seed)

    def generate_batch(self, seed: int | None = None) -> dict:
        return simulate_batch(
            self.batch_rows,
            seed=seed,
        )

    def sensitivity(
        self,
        param_key: str,
        steps,
        seed: int | None = None,
    ) -> list[dict]:
        return run_sensitivity(
            self.params,
            param_key,
            steps,
            seed=seed,
        )

    def statistics(self) -> dict | None:
        if self.last_result is None:
            return None

        return load_statistics(
            self.last_result["load_array"]
        )

    def summary(self) -> dict | None:
        if self.last_result is None:
            return None

        return simulation_summary(
            self.last_result["load_array"],
            self.last_result["date_labels"],
        )


def slider_config(
    industry: str,
    avg_power_kw: int,
    daily_load_factor: int,
    peak_valley_ratio: int,
    weekend_factor: int,
    noise_std: int,
    pv_kw: int,
) -> dict:
    """旧小窗口 _collect_config 的原始滑杆值转换。

    参数为滑杆底层整数值，而非显示文本。
    保留旧 noise_std / 100.0 的实际换算。
    """
    return {
        "industry": industry,
        "avg_power_kw": avg_power_kw,
        "daily_load_factor": daily_load_factor / 100.0,
        "peak_valley_ratio": peak_valley_ratio / 100.0,
        "weekend_factor": weekend_factor / 100.0,
        "noise_std": noise_std / 100.0,
        "pv_kw": pv_kw,
    }


def industry_slider_values(industry: str) -> dict | None:
    """原小窗口切换行业时需覆盖的滑杆值。"""
    template = industry_templates().get(industry)

    if not template:
        return None

    return {
        "daily_load_factor": int(
            template["daily_load_factor"] * 100
        ),
        "peak_valley_ratio": int(
            template["peak_valley_ratio"] * 100
        ),
        "weekend_factor": int(
            template["weekend_factor"] * 100
        ),
        "pv_kw": 0,
        "source": template.get("source", ""),
    }


def typical_day_preview(
    config: dict,
    seed: int | None = None,
) -> dict:
    """旧小窗口典型日预览：一天、无噪声。"""
    cfg = dict(config)
    cfg["n_days"] = 1
    cfg["noise_std"] = 0

    return generate_load_profile(
        cfg,
        seed=seed,
    )


def tariff_price_spread(
    province: str | None = None,
    tariff_db: dict | None = None,
) -> float:
    """原储能快算峰谷价差读取逻辑，电价表由上层注入。"""
    price_spread = 0.5

    try:
        if province and tariff_db is not None:
            info = tariff_db.get(province, {})
            peak = info.get("peak", 1.0)
            valley = info.get("valley", 0.3)
            price_spread = round(peak - valley, 2)
    except Exception:
        pass

    return price_spread


def quick_bess_calc(
    config: dict,
    power_kw: float = 500,
    cap_kwh: float = 2000,
    price_per_wh: float = 1.0,
    price_spread: float = 0.5,
    seed: int | None = None,
) -> dict:
    """Ultra LoadSimDialog 的简易储能经济测算。

    不是正式储能调度、财务 IRR 模型。
    不替换 analysis.finance 或 analysis.dispatch。
    """
    cfg = {
        key: config[key]
        for key in (
            "industry",
            "avg_power_kw",
            "daily_load_factor",
            "peak_valley_ratio",
            "weekend_factor",
        )
        if key in config
    }
    cfg["noise_std"] = 0.01

    data = generate_load_profile(
        cfg,
        seed=seed,
    )
    arr = data["load_array"]

    daily_avg_load = np.mean(arr)
    daily_peak_load: float = float(np.max(arr))

    daily_charge_kwh = min(
        power_kw * 8,
        cap_kwh * 0.9,
    )

    daily_discharge_kwh = min(
        power_kw * 8,
        cap_kwh * 0.9,
    ) * 0.93

    annual_kwh = daily_discharge_kwh * 365

    annual_revenue = annual_kwh * price_spread
    total_investment = cap_kwh * price_per_wh * 1000

    payback = total_investment / max(annual_revenue, 1)
    irr = (
        annual_revenue / max(total_investment, 1)
    ) * 100

    return {
        "daily_avg_load": float(daily_avg_load),
        "daily_peak_load": float(daily_peak_load),
        "daily_charge_kwh": float(daily_charge_kwh),
        "daily_discharge_kwh": float(daily_discharge_kwh),
        "annual_kwh": float(annual_kwh),
        "price_spread": float(price_spread),
        "annual_revenue": float(annual_revenue),
        "total_investment": float(total_investment),
        "payback": float(payback),
        "irr": float(irr),
    }
