# -*- coding: utf-8 -*-
"""ProfessionalServices 的生产装配（2026-12-26 深对比审计补）。

背景（已核实）：`pro_max/bridge/preview.py::_build_professional_services` 曾只返回
`ProfessionalServices(segment_periods=..., segmented_spaces=...)` —— `actions == {}`，
`economic_summary / diagnostic_summary / demand_summary / tariff_prices / fitted_curves`
全是 None → ProfessionalWindow 里点「综合诊断」「调度仿真」「预测」「MPC」「Monte Carlo」
会 `ServiceUnavailable: 尚未接入分析服务：…`。`adapters.bind_*` 从未被生产代码调用。

这里是唯一的生产装配入口（`_build_professional_services` 改为调它）。
已接（2026-12-26 收尾）：economic_summary（economics.py，G-02）、pv_output/pv_cities（pv_algorithm.py，G-03）、
额外 action sensitivity / peakCompare / cycle（extra_actions.py，G-05）。
G-05 续二（extra_actions2.py）：demandReduction / algorithmCompare / scenarioCompare / htmlReport。
G-05 续三（extra_actions3.py）：optimization / milp / simulation / pareto。
G-05 续四（extra_actions4.py）：battery / deviceCompare / pvFeedback / importPv。
→ QML 的 24 个 actionName 全部可用（24/24）。
"""

from __future__ import annotations


def _tariff_prices(province):
    """(peak, valley) 元/kWh —— 取自 PROVINCE_TARIFF_DB（live 副本；importPrice 导入会写它）；查不到返回 None。"""
    try:
        from pro_max.analysis.tariff import PROVINCE_TARIFF_DB

        entry = PROVINCE_TARIFF_DB.get(str(province or ""))

        if not isinstance(entry, dict):
            return None

        peak = entry.get("peak")
        valley = entry.get("valley")

        if peak is None or valley is None:
            return None

        return float(peak), float(valley)
    except Exception:
        return None


def _diagnostic_summary(model):
    """摘要诊断 = EnergyStorageEngineer.diagnose（与 adapters.bind_engineer 同源）。

    v3.2 计算缓存：recalculate() 每次都调本函数，diagnose 很贵 →
    用 compute_cache._get_or_compute 按（full 的轻量哈希, stage=省+账单）缓存。
    """
    from pro_max.analysis.compute_cache import _compute_cache_key, _get_or_compute
    from pro_max.analysis.engineer import EnergyStorageEngineer

    data = model.work_data()

    if not data:
        return {}

    # P-opt-3（v0.6.1）：full_load() 的 vstack 与 6.7MB 数组的 sha256 只在数据变过之后算一次。
    # 缓存挂在 model 上，以 work_data() 返回的 dict 身份为「数据代数」：invalidate() 清空
    # _work 后，下次 work_data() 重建新 dict → 身份不同 → 自动重算。
    # （ProfessionalModel 约定数组只替换、不原位修改；fork() 的浅拷贝也不会共享此缓存命中。）
    cache = getattr(model, "_diagnostic_inputs", None)
    if not (isinstance(cache, dict) and cache.get("work") is data):
        full, times, dates = model.full_load()
        import hashlib as _hashlib
        _dt_sig = _hashlib.sha256(
            ("|".join(map(str, dates)) + "||" + "|".join(map(str, times))).encode()
        ).hexdigest()[:12]
        cache = {
            "work": data,
            "full": full,
            "times": times,
            "dates": dates,
            "key": _compute_cache_key(full),
            "dt_sig": _dt_sig,
        }
        try:
            model._diagnostic_inputs = cache
        except Exception:
            pass
    full = cache["full"]
    times = cache["times"]
    dates = cache["dates"]
    key = cache["key"]
    first = next(iter(data.values()))
    billing = getattr(first, "billing", None)

    # dates/times 也参与 stage：数值相同但日期/时刻不同时，诊断（节假日/健康分/推荐参数）会不同。
    stage = "diagnose|%s|%r|%s" % (model.province, billing, cache["dt_sig"])

    def _calc():
        from pro_max.analysis.extensions import DEFAULT_EXT_CONFIG
        report = EnergyStorageEngineer.diagnose(
            full,
            times,
            dates,
            province=model.province,
            billing=billing,
            extensions_config=DEFAULT_EXT_CONFIG,
        )

        return report if isinstance(report, dict) else {}

    return _get_or_compute(key, stage, _calc)


def _demand_summary(model):
    """需量摘要：逐月滑窗最大需量（calc_demand 默认 15min 滑窗）。"""
    from pro_max.analysis import demand as _demand

    work = model.work_data()

    if not work:
        return {}

    months = {}
    peak = 0.0

    for key, item in work.items():
        try:
            series = _demand.load_array_to_series(
                item.load_array,
                item.time_labels,
                item.date_labels,
            )
            value = float(_demand.calc_demand(series).max_demand)
        except Exception:
            continue

        months[str(key)] = round(value, 2)
        peak = max(peak, value)

    if not months:
        return {}

    return {"max_demand": round(peak, 2), "months": months}


def build_professional_services():
    """生产版 ProfessionalServices（adapters 全绑）。"""
    from pro_max.professional.services import ProfessionalServices
    from pro_max.professional import adapters

    from pro_max.analysis.engineer import EnergyStorageEngineer
    from pro_max.analysis import dispatch as _dispatch
    from pro_max.analysis.forecast import ForecastConfig, ForecastEngine
    from pro_max.analysis.mpc import MPCConfig, MPCController
    from pro_max.analysis.risk import run_monte_carlo
    from pro_max.analysis.curve_fit import compute_fitted_curves
    from pro_max.analysis.ultra_legacy import XFMR_POWER_FACTOR
    from pro_max.professional.economics import economic_summary
    from core.periods import _segment_periods
    from core.spaces import compute_segmented_spaces

    services = ProfessionalServices(
        segment_periods=_segment_periods,
        segmented_spaces=compute_segmented_spaces,
        fitted_curves=compute_fitted_curves,
        tariff_prices=_tariff_prices,
        diagnostic_summary=_diagnostic_summary,
        demand_summary=_demand_summary,
        economic_summary=economic_summary,
        transformer_power_factor=XFMR_POWER_FACTOR,
    )

    adapters.bind_engineer(services, EnergyStorageEngineer)
    adapters.bind_dispatch(services, _dispatch.simulate_daily_dispatch)
    adapters.bind_forecast(services, ForecastConfig, ForecastEngine)
    adapters.bind_mpc(services, MPCConfig, MPCController)
    adapters.bind_monte_carlo(services, run_monte_carlo)

    # G-03：PV 算法体系（Ultra L2472–3237 原样迁入 pv_algorithm.py）
    from pro_max.analysis import pv_algorithm as _pv

    adapters.bind_pv(
        services,
        _pv.calc_pv_hourly_output,
        _pv,
        _pv.CITY_LAT_LON,
        _pv.PROVINCE_DEFAULT_CITY,
    )

    # G-05 续：三个额外 action（sensitivity / peakCompare / cycle）
    from pro_max.professional.extra_actions import (
        bind_cycle,
        bind_peak_compare,
        bind_sensitivity,
    )

    bind_sensitivity(services)
    bind_peak_compare(services)
    bind_cycle(services)

    # G-05 续二：批 A —— demandReduction / algorithmCompare / scenarioCompare / htmlReport
    from pro_max.professional.extra_actions2 import (
        bind_algorithm_compare,
        bind_demand_reduction,
        bind_html_report,
        bind_scenario_compare,
    )

    bind_demand_reduction(services)
    bind_algorithm_compare(services)
    bind_scenario_compare(services)
    bind_html_report(services)

    # G-05 续三：批 B —— optimization / milp / simulation / pareto
    from pro_max.professional.extra_actions3 import (
        bind_milp,
        bind_optimization,
        bind_pareto,
        bind_simulation,
    )

    bind_optimization(services)
    bind_milp(services)
    bind_simulation(services)
    bind_pareto(services)

    # G-05 续四：批 C —— battery / deviceCompare / pvFeedback / importPv
    from pro_max.professional.extra_actions4 import (
        bind_battery,
        bind_device_compare,
        bind_import_price,
        bind_import_pv,
        bind_pv_feedback,
    )

    bind_battery(services)
    bind_device_compare(services)
    bind_pv_feedback(services)
    bind_import_pv(services)
    bind_import_price(services)

    return services
