"""储能方案对比、经济场景对比和敏感性参数模型。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Scheme:
    power_kw: float
    capacity_kwh: float


@dataclass(frozen=True, slots=True)
class Scenario:
    label: str
    power_kw: float
    capacity_kwh: float
    dod: float = 90
    efficiency: float = 90
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class GlobalEconomics:
    system_cost_per_kwh: float = 1500
    demand_charge: float = 30
    project_years: int = 10


@dataclass(frozen=True, slots=True)
class SliderSpec:
    key: str
    label: str
    low: float
    high: float
    default: float
    step: float
    unit: str

    @property
    def tick_min(self):
        return int(self.low / self.step)

    @property
    def tick_max(self):
        return int(self.high / self.step)

    @property
    def default_tick(self):
        return int(self.default / self.step)


SLIDER_SPECS = (
    SliderSpec("peak_price", "峰时电价", 0.6, 1.4, 1.0, 0.01, "元/kWh"),
    SliderSpec("valley_price", "谷时电价", 0.2, 0.6, 0.35, 0.01, "元/kWh"),
    SliderSpec("system_cost", "系统单价", 1.0, 2.0, 1.4, 0.01, "元/Wh"),
    SliderSpec("efficiency", "充放电效率", 85, 96, 90, 1, "%"),
    SliderSpec("degradation", "年衰减率", 0.5, 3.0, 1.5, 0.1, "%/年"),
)


def normalize_sensitivity_params(params: dict) -> dict:
    result = dict(params)

    for key in ("efficiency", "degradation"):
        if key in result:
            result[key] /= 100.0

    return result


class SensitivityModel:
    """使用与旧 QSlider 相同的整数刻度，不持有定时器或信号。"""

    def __init__(self):
        self._specs = {s.key: s for s in SLIDER_SPECS}
        self._ticks = {
            s.key: max(s.tick_min, min(s.tick_max, s.default_tick))
            for s in SLIDER_SPECS
        }

    def set_tick(self, key: str, tick: int) -> float:
        spec = self._specs[key]
        self._ticks[key] = max(
            spec.tick_min,
            min(spec.tick_max, int(tick)),
        )
        return self._ticks[key] * spec.step

    def get_params(self) -> dict:
        return {
            key: tick * self._specs[key].step
            for key, tick in self._ticks.items()
        }

    def get_params_normalized(self) -> dict:
        return normalize_sensitivity_params(self.get_params())


def _scheme_rows(ra, rb, a: Scheme, b: Scheme):
    ea = ra.get("economics", {})
    eb = rb.get("economics", {})
    rec_a = ra.get("recommendation", {})
    rec_b = rb.get("recommendation", {})

    def winner(key, *, lower=False, suffix="优"):
        va = ea.get(key, 0)
        vb = eb.get(key, 0)
        # v3.2.31fix: 平局不再判 B 优（原 va==vb 走 else → B）。
        if va == vb:
            return "持平"
        a_wins = va < vb if lower else va > vb
        return ("A" if a_wins else "B") + suffix

    return [
        (
            "配置",
            f"{a.power_kw}kW/{a.capacity_kwh}kWh",
            f"{b.power_kw}kW/{b.capacity_kwh}kWh",
            "",
        ),
        (
            "峰谷价差",
            f"{ea.get('spread', 0):.2f}元",
            f"{eb.get('spread', 0):.2f}元",
            "相同",
        ),
        (
            "年收益",
            f"¥{ea.get('annual_revenue', 0):,.0f}",
            f"¥{eb.get('annual_revenue', 0):,.0f}",
            winner("annual_revenue"),
        ),
        (
            "回收期",
            f"{ea.get('payback_years', 0):.1f}年",
            f"{eb.get('payback_years', 0):.1f}年",
            winner("payback_years", lower=True),
        ),
        (
            "ROI",
            f"{ea.get('roi_est', 0):.1f}%",
            f"{eb.get('roi_est', 0):.1f}%",
            winner("roi_est"),
        ),
        (
            "投资成本",
            f"¥{ea.get('est_cost', 0):,.0f}",
            f"¥{eb.get('est_cost', 0):,.0f}",
            winner("est_cost", lower=True, suffix="低"),
        ),
        (
            "推荐功率",
            f"{rec_a.get('power_kw', '?')}kW",
            f"{rec_b.get('power_kw', '?')}kW",
            "",
        ),
        (
            "推荐容量",
            f"{rec_a.get('capacity_kwh', '?')}kWh",
            f"{rec_b.get('capacity_kwh', '?')}kWh",
            "",
        ),
    ]


def compare_schemes(
    load_array,
    time_labels,
    date_labels,
    province,
    month,
    periods=None,
    billing=None,
    system_cost=None,
    scheme_a=Scheme(200, 400),
    scheme_b=Scheme(300, 600),
    *,
    diagnose_fn=None,
):
    if diagnose_fn is None:
        from .engineer import EnergyStorageEngineer
        diagnose_fn = EnergyStorageEngineer.diagnose

    def evaluate(scheme):
        # v3.2.31fix: 原实现无条件用 scheme.capacity_kwh/2 覆盖调用方传入的 billing
        # （量纲错配：把 kWh 当 kW）。只在 billing 缺省时派生容量线，并写明 2h 假设。
        if billing is not None:
            independent_billing = billing
        elif scheme.capacity_kwh > 0:
            independent_billing = {"value": scheme.capacity_kwh / 2.0}  # 2h 倍率 kW
        else:
            independent_billing = None

        return diagnose_fn(
            load_array,
            time_labels,
            date_labels,
            province=province,
            month=month,
            periods=periods,
            billing=independent_billing,
            system_cost_per_kwh=system_cost,
            force_power_kw=scheme.power_kw,
            force_capacity_kwh=scheme.capacity_kwh,
        )

    ra = evaluate(scheme_a)
    rb = evaluate(scheme_b)

    return {
        "scheme_a": scheme_a,
        "scheme_b": scheme_b,
        "result_a": ra,
        "result_b": rb,
        "rows": _scheme_rows(ra, rb, scheme_a, scheme_b),
    }


def default_scenarios(base_config=None):
    scenarios = [
        Scenario("场景 A", 200, 400, 90, 90),
        Scenario("场景 B", 300, 600, 90, 90),
        Scenario("场景 C", 250, 500, 85, 88),
    ]

    if base_config:
        scenarios[0] = Scenario(
            "当前配置",
            base_config.get("power_kW", 200),
            base_config.get("capacity_kWh", 400),
            base_config.get("dod", 90),
            base_config.get("efficiency", 90),
        )

    return scenarios


def compare_scenarios(
    econ_calc_fn,
    scenarios=None,
    base_config=None,
    global_economics=None,
):
    if scenarios is None:
        scenarios = default_scenarios(base_config)

    shared = global_economics or GlobalEconomics()

    results = []
    displays = []
    best_irr = -999
    best_idx = 0

    for index, scenario in enumerate(scenarios):
        if not scenario.enabled:
            results.append(None)
            displays.append({"status": "disabled"})
            continue

        try:
            econ = econ_calc_fn(
                scenario.power_kw,
                scenario.capacity_kwh,
                scenario.dod,
                scenario.efficiency,
                shared.system_cost_per_kwh,
                shared.demand_charge,
                shared.project_years,
            )

            irr = econ.get("irr", 0)
            npv = econ.get("npv", 0)
            payback = econ.get("payback_years", 0)

            text = f"IRR: {irr}% | NPV: ¥{npv:,.0f} | 回收: {payback}年"

            if irr > best_irr:
                best_irr = irr
                best_idx = index

            grade = "good" if irr > 8 else "warn" if irr > 4 else "bad"

            results.append(econ)
            displays.append({
                "status": "ok",
                "text": text,
                "grade": grade,
            })

        except Exception as exc:
            results.append(None)
            displays.append({
                "status": "error",
                "text": f"计算失败: {exc}",
            })

    best = results[best_idx] if best_idx < len(results) else None

    return {
        "results": results,
        "displays": displays,
        "best_index": best_idx,
        "best_irr": best_irr,
        "best": best,
    }
