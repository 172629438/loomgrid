"""Pro Max 储能经济分析层纯逻辑测试。"""

from __future__ import annotations

import ast
import math
from enum import Enum
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pro_max.analysis import (
    DataBus,
    EnergyStorageEngineer,
    FinanceEngine,
    ReportEngine,
    StorageOptimizer,
    UltraAPI,
    WorkflowOrchestrator,
)
from pro_max.analysis._source import (
    MissingAnalysisDependency,
    algo,
)
from pro_max.analysis.capacity import (
    CostScenario,
    ITCConfig,
    InvestmentParams,
    calc_investment,
    get_nrel_costs,
    resolve_investment_params,
    scan_capacity,
    scan_capacity_multi_scenario,
    sensitivity_analysis,
)
from pro_max.analysis.demand import (
    DemandConfig,
    analyze_from_series,
    calc_demand,
    calc_demand_charge,
    compare_demand,
    compare_windows,
    load_array_to_series,
    load_dict_to_series,
    periods_to_price_series,
)
from pro_max.analysis.dispatch import (
    BESSParams,
    DispatchInput,
    _validate,
    greedy_dispatch_annual,
    optimal_dispatch_lp,
)
from pro_max.analysis.finance import (
    calc_irr,
    calc_lcos,
    calc_npv,
    calc_simple_payback,
)
from pro_max.analysis.settlement import settle_dispatch


class _PeriodType(Enum):
    CHARGE = "charge"
    DISCHARGE = "discharge"


@pytest.fixture
def load():
    return np.full(
        (10, 96),
        500.0,
        dtype=float,
    )


@pytest.fixture
def times():
    return [
        f"{minute // 60:02d}:{minute % 60:02d}"
        for minute in range(0, 1440, 15)
    ]


@pytest.fixture
def bindings():
    """测试算例参数，不代表生产系统默认值。"""

    return {
        "DQ_HEALTH_ABORT_THRESHOLD": 50,
        "CAP_PEAK_VALLEY_RATIO": 0.70,
        "CAP_MIN_POWER_KW": 50,
        "CAP_MAX_POWER_KW": 2000,
        "XFMR_POWER_FACTOR": 0.90,
        "BESS_DOD_DEFAULT": 0.90,
        "BESS_EFF_CHARGE": 0.95,
        "BESS_EFF_DISCHARGE": 0.95,
        "BESS_EFF_RT": 0.90,
        "BESS_SOC_MAX": 0.95,
        "ECON_SYSTEM_COST_PER_KWH": 800.0,
        "ECON_VAT_RATE": 0.065,
        "CHARGE_MODE_TWO_CYCLES": "两充两放",
        "CHARGE_MODE_ONE_CYCLE": "一充一放",
        "CHARGE_MODE_MARKET": "现货",
        "PeriodType": _PeriodType,

        "_compute_data_health_score": lambda data: {
            "grade": "A",
            "score": 95,
            "warnings": [],
        },

        "_classify_consumer_type": lambda data: {
            "type": "工业用户",
            "load_factor": 0.75,
        },

        "_analyze_demand_characteristics": (
            lambda data, transformer: {
                "max_demand": 1200.0,
                "p95_demand": 1000.0,
                "reducible": 400.0,
            }
        ),

        "_extreme_day_analysis": lambda data: {
            "peak_day": "2026-01-01",
        },

        "_decompose_load_trend": lambda data: {
            "trend": "平稳",
        },

        "_recommend_display_params": (
            lambda arr, labels: {"mode": "A"}
        ),

        "_get_operating_days": lambda: 365,

        "PROVINCE_TARIFF_DB": {
            "测试省": {
                "peak": 1.0,
                "valley": 0.3,
                "flat": 0.6,
                "mode": "两充两放",
            },

            "单充省": {
                "peak": 1.0,
                "valley": 0.3,
                "flat": 0.6,
                "mode": "一充一放",
                "periods": [
                    (
                        [1, 2, 3],
                        [
                            (0, 6, "valley"),
                            (6, 8, "flat"),
                            (8, 12, "peak"),
                        ],
                    )
                ],
            },

            "现货省": {
                "peak": 1.0,
                "valley": 0.3,
                "mode": "现货",
            },

            "平价省": {
                "peak": 0.5,
                "valley": 0.5,
                "mode": "两充两放",
            },
        },

        "tariff_to_strategy": (
            lambda province, month: [
                (0, 6, "charge"),
                (8, 12, "discharge"),
            ]
        ),

        "check_tariff_db_freshness": (
            lambda: (False, False, "")
        ),

        "estimate_dr_revenue": (
            lambda power, duration, province: {
                "annual_dr_revenue": 1000.0,
                "dr_price": 3.0,
                "note": "测试需求响应",
            }
        ),

        "compute_segmented_spaces": (
            lambda arr, times, periods, billing, mode: (
                np.array([50.0, 100.0]),
                np.array([40.0, 80.0]),
            )
        ),

        "_run_extensions": lambda raw, report: {
            "available": True,
        },

        "_infer_dt_minutes": (
            lambda labels, points: 1440 / points
        ),
    }


@pytest.fixture
def api(bindings):
    return UltraAPI(bindings)


# ─────────────────────────────────────────────
# A. 分层与复用
# ─────────────────────────────────────────────


def test_analysis_has_no_qt_or_pro_import():
    root = (
        Path(__file__).resolve().parents[1]
        / "pro_max"
        / "analysis"
    )

    for path in root.glob("*.py"):
        tree = ast.parse(
            path.read_text(encoding="utf-8")
        )

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [
                    entry.name for entry in node.names
                ]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue

            for name in names:
                assert name.split(".")[0] not in {
                    "PySide6",
                    "pro",
                }, f"{path.name}: {name}"


def test_finance_functions_are_reused():
    module = algo("finance")

    assert calc_npv is module.calc_npv
    assert calc_irr is module.calc_irr
    assert (
        calc_simple_payback
        is module.calc_simple_payback
    )


def test_dispatch_functions_are_reused():
    module = algo("dispatch")

    assert (
        greedy_dispatch_annual
        is module.greedy_dispatch_annual
    )
    assert (
        optimal_dispatch_lp
        is module.optimal_dispatch_lp
    )


def test_milp_functions_are_reused():
    from pro_max.analysis.dispatch import (
        bridge_ultra_to_milp,
        solve_milp_capacity,
    )

    module = algo("milp")

    assert (
        solve_milp_capacity
        is module.solve_milp_capacity
    )
    assert (
        bridge_ultra_to_milp
        is module.bridge_ultra_to_milp
    )


def test_explicit_dependency_has_priority():
    api = UltraAPI(
        {"ECON_SYSTEM_COST_PER_KWH": 1234}
    )

    assert api.ECON_SYSTEM_COST_PER_KWH == 1234


def test_missing_dependency_raises_clear_error():
    api = UltraAPI()

    with pytest.raises(
        MissingAnalysisDependency,
        match="NOT_A_REAL_ANALYSIS_DEPENDENCY",
    ):
        api.require(
            "NOT_A_REAL_ANALYSIS_DEPENDENCY"
        )


# ─────────────────────────────────────────────
# B. 综合诊断
# ─────────────────────────────────────────────


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        np.empty((0, 96)),
        np.empty((2, 0)),
    ],
)
def test_diagnose_empty(bad):
    result = EnergyStorageEngineer.diagnose(bad)
    assert result == {"error": "无有效负荷数据"}


def test_diagnose_wrong_dimension():
    result = EnergyStorageEngineer.diagnose(
        np.ones(96)
    )

    assert "2D数组" in result["error"]


def test_diagnose_resolution_too_low():
    result = EnergyStorageEngineer.diagnose(
        np.ones((10, 1))
    )

    assert "时间分辨率不足" in result["error"]


def test_diagnose_invalid_numeric_array():
    result = EnergyStorageEngineer.diagnose(
        [["invalid", "data"]]
    )

    assert "error" in result


def test_quality_abort_stops_later_steps(
    load,
    bindings,
):
    bindings["_compute_data_health_score"] = (
        lambda data: {
            "grade": "F",
            "score": 30,
            "warnings": ["缺失数据严重"],
        }
    )

    def unexpected(data):
        pytest.fail("质量门禁后不应进入用户画像")

    bindings["_classify_consumer_type"] = unexpected

    result = EnergyStorageEngineer.diagnose(
        load,
        api=UltraAPI(bindings),
    )

    assert result["quality_abort"] is True
    assert result["recommendation"]["power_kw"] == 0
    assert result["recommendation"]["capacity_kwh"] == 0

    assert "annual_revenue" not in result["economics"]
    assert "缺失数据严重" in result["quality_abort_reason"]


def test_quality_equal_to_threshold_continues(
    load,
    bindings,
):
    bindings["_compute_data_health_score"] = (
        lambda data: {
            "grade": "D",
            "score": 50,
            "warnings": [],
        }
    )

    result = EnergyStorageEngineer.diagnose(
        load,
        api=UltraAPI(bindings),
    )

    assert "quality_abort" not in result
    assert "recommendation" in result
    assert any(
        "数据质量D级" in item
        for item in result["risks"]
    )


def test_diagnose_without_province(load, api):
    result = EnergyStorageEngineer.diagnose(
        load,
        api=api,
    )

    assert "error" not in result
    assert result["tariff"]["province"] == "未指定"

    assert result["data_profile"] == {
        "n_days": 10,
        "n_points": 96,
        "resolution": "15分钟",
        "max_demand": 1200.0,
        "p95_demand": 1000.0,
    }

    rec = result["recommendation"]

    assert rec["power_kw"] == 280
    assert rec["duration_h"] == 2.0
    assert rec["capacity_kwh"] == 620

    assert result["economics"] == {}
    assert "工业用户" in result["summary"]


def test_diagnose_full_chain(load, times, api):
    result = EnergyStorageEngineer.diagnose(
        load,
        time_labels=times,
        province="测试省",
        month=1,
        periods=[(0, 8, "charge")],
        billing={"value": 800},
        api=api,
    )

    assert "error" not in result

    required = {
        "data_profile",
        "consumer",
        "demand",
        "load_quality",
        "tariff",
        "spaces",
        "recommendation",
        "economics",
        "extreme_days",
        "trend",
        "display_recommendation",
        "summary",
        "risks",
        "extensions",
    }

    assert required <= result.keys()

    assert result["spaces"] == {
        "charge_kwh": 150.0,
        "discharge_kwh": 120.0,
    }

    assert result["extensions"]["available"] is True
    assert result["economics"]["spread"] == 0.7

    assert "roi_est" in result["economics"]
    assert "irr_est" not in result["economics"]


def test_transformer_constraint(load, api):
    result = EnergyStorageEngineer.diagnose(
        load,
        transformer_capacity=200,
        api=api,
    )

    rec = result["recommendation"]

    assert rec["power_kw"] == 180
    assert rec["capacity_kwh"] == 400

    assert (
        result["transformer_constraint"]
        ["max_charge_power_kw"]
        == 180.0
    )

    assert "受变压器" in rec["reasoning"]


def test_one_cycle_uses_actual_valley_hours(
    load,
    api,
):
    result = EnergyStorageEngineer.diagnose(
        load,
        province="单充省",
        month=1,
        api=api,
    )

    rec = result["recommendation"]

    assert rec["duration_h"] == 6
    assert rec["power_kw"] == 280
    assert rec["capacity_kwh"] == 1870


def test_forced_power_and_capacity(load, api):
    result = EnergyStorageEngineer.diagnose(
        load,
        province="测试省",
        force_power_kw=100,
        force_capacity_kwh=200,
        api=api,
    )

    rec = result["recommendation"]

    assert rec["power_kw"] == 100
    assert rec["capacity_kwh"] == 200
    assert rec["duration_h"] == 2.0


def test_force_capacity_alone_does_not_override(
    load,
    api,
):
    result = EnergyStorageEngineer.diagnose(
        load,
        force_capacity_kwh=9000,
        api=api,
    )

    assert (
        result["recommendation"]["capacity_kwh"]
        == 620
    )


def test_forced_power_can_trigger_transformer_risk(
    load,
    api,
):
    result = EnergyStorageEngineer.diagnose(
        load,
        transformer_capacity=100,
        force_power_kw=500,
        force_capacity_kwh=1000,
        api=api,
    )

    assert result["recommendation"]["power_kw"] == 500

    assert any(
        "扩容" in risk
        for risk in result["risks"]
    )


def test_economics_efficiency_vat_and_dr(load, api):
    result = EnergyStorageEngineer.diagnose(
        load,
        province="测试省",
        month=1,
        force_power_kw=100,
        force_capacity_kwh=200,
        system_cost_per_kwh=750,
        api=api,
    )

    economics = result["economics"]

    daily = (
        200 * 0.9 * 0.95
        - 200 * 0.9 / 0.95 * 0.3
    ) * 2

    annual = daily * 365 * (1 - 0.065)
    investment = 200 * 750

    assert economics["daily_revenue"] == round(daily, 0)

    assert economics["annual_revenue"] == (
        round(annual, 0) + 1000
    )

    assert economics["est_cost"] == investment

    assert economics["payback_years"] == round(
        investment / (round(annual, 0) + 1000),
        1,
    )

    # v3.2.31fix: DR 叠加后 roi_est 同步重算（原停在未含 DR 的值，与 annual_revenue 对不上）。
    assert economics["roi_est"] == round(
        economics["annual_revenue"] / economics["est_cost"] * 100,
        1,
    )

    assert economics["dr_revenue"] == 1000
    assert "含DR补贴" in economics["total_note"]


def test_zero_spread_still_has_dr(load, api):
    result = EnergyStorageEngineer.diagnose(
        load,
        province="平价省",
        api=api,
    )

    economics = result["economics"]

    assert economics["annual_revenue"] == 1000
    assert "est_cost" not in economics
    assert "payback_years" not in economics


def test_spot_market_risks(load, api):
    result = EnergyStorageEngineer.diagnose(
        load,
        province="现货省",
        api=api,
    )

    assert len(result["risks"]) == 2

    assert any(
        "CSV" in risk
        for risk in result["risks"]
    )


def test_space_failure_is_local(load, times, bindings):
    def fail(*args):
        raise ValueError("测试空间异常")

    bindings["compute_segmented_spaces"] = fail

    result = EnergyStorageEngineer.diagnose(
        load,
        time_labels=times,
        periods=[(0, 8, "charge")],
        api=UltraAPI(bindings),
    )

    assert "error" not in result
    assert "测试空间异常" in result["spaces"]["error"]
    assert result["recommendation"]["power_kw"] > 0


def test_extension_failure_is_optional(load, bindings):
    def fail(*args):
        raise RuntimeError("扩展暂不可用")

    bindings["_run_extensions"] = fail

    result = EnergyStorageEngineer.diagnose(
        load,
        api=UltraAPI(bindings),
    )

    assert "error" not in result
    assert "extensions" not in result
    assert result["recommendation"]["power_kw"] > 0


def test_tariff_stale_warning_is_retained(load, bindings):
    bindings["check_tariff_db_freshness"] = (
        lambda: (True, True, "超过有效期")
    )

    result = EnergyStorageEngineer.diagnose(
        load,
        province="测试省",
        api=UltraAPI(bindings),
    )

    assert (
        result["tariff"]["stale_warning"]
        == "超过有效期"
    )

    ctx = ReportEngine.from_diagnosis(result)
    assert "超过有效期" in ctx["advice"]


def test_sweep_capacity_matrix(load, api):
    result = EnergyStorageEngineer.sweep_capacity(
        load,
        province="测试省",
        power_range=[100, 200],
        duration_range=[1.0, 2.0, 4.0],
        api=api,
    )

    assert result["revenue_matrix"].shape == (2, 3)
    assert result["payback_matrix"].shape == (2, 3)

    assert (
        result["revenue_matrix"][1, 2]
        > result["revenue_matrix"][0, 0]
    )

    assert result["best_payback"] == float(
        np.min(result["payback_matrix"])
    )


def test_sweep_default_shape(load, api):
    result = EnergyStorageEngineer.sweep_capacity(
        load,
        api=api,
    )

    assert result["revenue_matrix"].shape == (8, 6)
    assert result["payback_matrix"].shape == (8, 6)

    assert np.all(result["revenue_matrix"] == 0)
    assert np.all(result["payback_matrix"] == 99)

    assert result["best_power"] == 50
    # v3.2.31fix: sweep 的 capacity 按铭牌容量算（power*duration/dod，与 _recommend 同口径）。
    assert result["best_capacity"] == 60


def test_sweep_empty_range(load, api):
    result = EnergyStorageEngineer.sweep_capacity(
        load,
        power_range=[],
        api=api,
    )

    assert "error" in result


# ─────────────────────────────────────────────
# C. 财务
# ─────────────────────────────────────────────


def test_finance_engine_salvage():
    result = FinanceEngine.npv(
        100,
        40,
        project_life=2,
        discount_rate=0,
    )

    assert result == -10.0


def test_finance_engine_npv_with_degradation():
    investment = 100000
    cashflow = 20000

    expected = -investment

    for year in range(1, 11):
        expected += (
            cashflow * 0.98 ** (year - 1)
            / 1.06 ** year
        )

    expected += investment * 0.1 / 1.06 ** 10

    result = FinanceEngine.npv(
        investment,
        cashflow,
        degradation=0.02,
    )

    assert result == round(expected, 0)


def test_finance_engine_invalid_inputs():
    assert FinanceEngine.npv(
        1000, float("nan")
    ) == float("-inf")

    assert FinanceEngine.irr(1000, 0) == 0.0
    assert FinanceEngine.payback(1000, 0) == 99.0

    assert (
        FinanceEngine.discounted_payback(1000, -1)
        == 99.0
    )


def test_finance_engine_payback_interpolation():
    assert (
        FinanceEngine.payback(
            150,
            100,
            degradation=0.2,
        )
        == 1.6
    )

    assert (
        FinanceEngine.discounted_payback(
            150,
            100,
            discount_rate=0,
            degradation=0.2,
        )
        == 1.6
    )


def test_finance_engine_irr_not_capped_at_99():
    # v3.2.31fix: 不再把 IRR 上限截到 99%（原 100/1000 的高收益被压成 99%）。
    value = FinanceEngine.irr(100, 1000)

    assert value > 99.0
    assert value == 1000.0


def test_general_finance_non_positive_cashflow():
    assert math.isinf(
        calc_simple_payback(1000, 0)
    )

    assert calc_irr(investment=1000, annual_cashflow=0) is None


def test_lcos_formula_and_boundary():
    result = calc_lcos(
        investment=1000,
        annual_throughput_kwh=500,
        project_life=2,
        discount_rate=0,
        fixed_om_rate=0.02,
        variable_om=0.05,
    )

    # CAPEX=1000，年运维=20+25，2年吞吐=1000。
    assert result == pytest.approx(1.09)

    assert math.isinf(calc_lcos(-1, 500))
    assert math.isinf(calc_lcos(1000, 0))


# ─────────────────────────────────────────────
# D. 成本模型与容量扫描
# ─────────────────────────────────────────────


def test_nrel_costs_moderate():
    pack, bos = get_nrel_costs(
        CostScenario.MODERATE,
        exchange_rate=7.2,
    )

    assert pack == pytest.approx(241 * 7.2)
    assert bos == pytest.approx(339 * 7.2)


def test_nrel_cost_modes():
    conservative = get_nrel_costs(
        CostScenario.CONSERVATIVE
    )

    moderate = get_nrel_costs(
        CostScenario.MODERATE
    )

    advanced = get_nrel_costs(
        CostScenario.ADVANCED
    )

    assert conservative[0] > moderate[0] > advanced[0]
    assert conservative[1] > moderate[1] > advanced[1]


def test_manual_investment():
    params = InvestmentParams(
        cost_scenario=CostScenario.MANUAL,
        capex_per_kwh=750,
        capex_per_kw=200,
    )

    assert calc_investment(
        100, 200, params
    ) == 170000


def test_itc_cap():
    itc = ITCConfig(
        base_rate=0.4,
        domestic_content=True,
        energy_community=True,
    )

    assert itc.total_rate == 0.5

    params = InvestmentParams(
        cost_scenario=CostScenario.MANUAL,
        capex_per_kwh=1000,
        itc=itc,
    )

    assert calc_investment(0, 100, params) == 50000


def test_nrel_om_uses_source_values():
    params = InvestmentParams()

    _, _, fixed, variable = (
        resolve_investment_params(params)
    )

    assert fixed == 0.025
    assert variable == 0.0005


def test_capacity_scan_defaults():
    plans = scan_capacity(
        [100, 200, 500, 300],
        0.7,
    )

    assert len(plans) == 12

    assert all(
        plan.optimal_power_kw == 150
        for plan in plans
    )

    irr = [plan.irr_percent for plan in plans]
    assert irr == sorted(irr, reverse=True)


def test_capacity_scan_zero_load():
    assert scan_capacity([0, 0, 0], 0.7) == []


def test_capacity_scan_negative_load():
    assert scan_capacity([-10, -5, -20], 0.7) == []


@pytest.mark.parametrize(
    "step",
    [0, -1, float("nan"), float("inf")],
)
def test_capacity_scan_invalid_step(step):
    with pytest.raises(ValueError):
        scan_capacity(
            [100, 500],
            0.7,
            step=step,
        )


def test_capacity_multi_scenario():
    result = scan_capacity_multi_scenario(
        [100, 300, 500],
        0.7,
    )

    assert set(result) == {
        "conservative",
        "moderate",
        "advanced",
    }

    assert all(result.values())


def test_sensitivity_analysis_modes():
    capex = sensitivity_analysis(
        100000,
        30000,
        "capex",
        [0.8, 1.0, 1.2],
    )

    assert len(capex) == 3
    assert capex[0]["npv"] > capex[2]["npv"]

    savings = sensitivity_analysis(
        100000,
        30000,
        "savings",
        [0.8, 1.0, 1.2],
    )

    assert savings[0]["npv"] < savings[2]["npv"]

    assert sensitivity_analysis(
        100000,
        30000,
        "unknown",
        [1.0],
    ) == []


# ─────────────────────────────────────────────
# E. 需量与时间适配
# ─────────────────────────────────────────────


def test_load_array_to_series_mw():
    series = load_array_to_series(
        np.array([[1.0, 2.0]]),
        ["00:00", "00:15"],
        ["2026-01-01"],
        power_unit="MW",
    )

    assert series.tolist() == [1000.0, 2000.0]
    assert isinstance(series.index, pd.DatetimeIndex)


def test_monthly_series_deduplicates_dates():
    data = {
        "2026-01": {
            "load_array": np.array([[10.0, 20.0]]),
            "time_labels": ["00:00", "00:15"],
            "date_labels": ["2026-01-31"],
        },
        "2026-02": {
            "load_array": np.array([[30.0, 40.0]]),
            "time_labels": ["00:00", "00:15"],
            "date_labels": ["2026-01-31"],
        },
    }

    result = load_dict_to_series(data)

    assert len(result) == 2
    assert result.tolist() == [10.0, 20.0]


def test_price_period_cross_midnight():
    prices, kinds = periods_to_price_series(
        ["00:00", "05:45", "06:00", "22:00", "23:30"],
        {
            "充电": [("23:00", "06:00")],
        },
        default_price=0.7,
    )

    assert prices.tolist() == pytest.approx(
        [0.3, 0.3, 0.7, 0.7, 0.3]
    )

    assert kinds.tolist() == [
        "充电", "充电", "flat", "flat", "充电"
    ]


def test_price_period_later_overrides_earlier():
    prices, kinds = periods_to_price_series(
        ["08:00", "09:00", "10:00"],
        {
            "充电": [("08:00", "11:00")],
            "放电": [("09:00", "10:00")],
        },
    )

    assert prices.tolist() == pytest.approx(
        [0.3, 1.2, 0.3]
    )

    assert kinds.iloc[1] == "放电"


def test_sliding_and_fixed_windows():
    series = pd.Series(
        [0.0, 100.0, 100.0, 0.0],
        index=pd.date_range(
            "2026-01-01",
            periods=4,
            freq="15min",
        ),
    )

    result = compare_windows(
        series,
        window_minutes=30,
    )

    assert result["fixed_max"] == 50
    assert result["sliding_max"] == 100
    assert result["delta_kw"] == 50
    assert result["delta_pct"] == 100


def test_demand_mw_and_charge():
    power = pd.Series(
        [0.3, 0.5, 0.4],
        index=pd.date_range(
            "2026-01-01",
            periods=3,
            freq="15min",
        ),
    )

    result = calc_demand(
        power,
        DemandConfig(
            power_unit="MW",
            demand_price=40,
        ),
    )

    assert result.max_demand == 500

    assert (
        calc_demand_charge(result)["demand_charge"]
        == 20000
    )


def test_demand_empty_series():
    result = calc_demand(
        pd.Series(dtype=float)
    )

    assert result.max_demand == 0
    assert pd.isna(result.peak_timestamp)
    assert result.monthly_max.empty


def test_demand_all_nan():
    result = calc_demand(
        pd.Series(
            [np.nan, np.nan],
            index=pd.date_range(
                "2026-01-01",
                periods=2,
                freq="15min",
            ),
        )
    )

    assert result.max_demand == 0
    assert pd.isna(result.peak_timestamp)


def test_analyze_from_series():
    series = pd.Series(
        [100, 200, 300, 400],
        index=pd.date_range(
            "2026-01-01",
            periods=4,
            freq="15min",
        ),
    )

    result = analyze_from_series(series)

    assert result["charge"]["demand_charge"] == 16000

    assert "最大需量" in result["summary"]
    assert "comparison" in result


def test_demand_comparison(load, times, api):
    dates = [
        f"2026-01-{day:02d}"
        for day in range(1, 11)
    ]

    result = compare_demand(
        load,
        times,
        dates,
        api=api,
    )

    assert result.original_max_kw == 500
    assert result.ele_max_kw == 500
    assert result.delta_kw == 0
    assert result.agreement == "✓ 一致"


# ─────────────────────────────────────────────
# F. 调度、结算与 MILP 桥
# ─────────────────────────────────────────────


def test_dispatch_settlement():
    result = settle_dispatch(
        buy_price=[0.3, 1.0],
        grid_import=[100.0, 50.0],
        charge_power=[10.0, 0.0],
        discharge_power=[0.0, 10.0],
        step_hours=0.5,
        demand_charge_rate=40.0,
        cycle_cost_rate=0.1,
    )

    assert result["energy_cost"] == 40
    assert result["demand_cost"] == 4000
    assert result["cycle_cost"] == 1
    assert result["total_cost"] == 4041


def test_dispatch_settlement_length_guard():
    with pytest.raises(ValueError):
        settle_dispatch(
            [0.3, 1.0],
            [100],
            [0, 0],
            [0, 0],
            step_hours=1,
            demand_charge_rate=0,
        )


def test_dispatch_input_validation():
    inp = DispatchInput(
        timestamps=[0, 1],
        load_forecast=[100.0, float("nan")],
        buy_price=[0.3, 1.0],
        bess=BESSParams(
            capacity=200,
            soc_min=20,
            soc_max=190,
            p_ch_max=100,
            p_dis_max=100,
        ),
        initial_soc=100,
        demand_charge_rate=40,
        step_hours=1,
    )

    with pytest.raises(ValueError, match="NaN"):
        _validate(inp)


def test_greedy_dispatch_energy_conservation():
    load = np.full(24, 100.0)
    pv = np.full(24, 150.0)

    result = greedy_dispatch_annual(
        load,
        pv_kw=pv,
        batt_kwh=200,
        c_rate=0.5,
        dt_hours=1.0,
    )

    generated = result["total_gen"]

    accounted = (
        result["direct_use"]
        + float(np.sum(result["bess_charge"]))
        + result["total_curtail"]
    )

    assert generated == pytest.approx(
        accounted,
        abs=1e-6,
    )


def test_greedy_dispatch_invalid_dt():
    with pytest.raises(ValueError):
        greedy_dispatch_annual(
            np.ones(24),
            dt_hours=0,
        )


def test_milp_bridge_tariff_and_negative_load():
    from pro_max.analysis.dispatch import (
        bridge_ultra_to_milp,
    )

    arr = np.full((1, 24), 100.0)
    arr[0, 0] = -20.0

    result = bridge_ultra_to_milp(
        {
            "2026-01": {
                "load_array": arr,
                "date_labels": ["2026-01-01"],
            }
        },
        tariff_periods={
            "1": [
                ("23:00", "06:00", "低谷"),
                ("08:00", "12:00", "高峰"),
            ]
        },
        peak_price=1.1,
        valley_price=0.27,
        flat_price=0.7,
    )

    assert len(result) == 24
    assert result.iloc[0]["consume"] == 0
    assert result.iloc[0]["produce"] == 20

    assert result.iloc[0]["price"] == pytest.approx(0.27)
    assert result.iloc[8]["price"] == pytest.approx(1.1)
    assert result.iloc[12]["price"] == pytest.approx(0.7)


def test_optimal_dispatch_terminal_soc():
    scipy_optimize = pytest.importorskip("scipy.optimize")

    if not hasattr(scipy_optimize, "milp"):
        pytest.skip("当前 scipy 不提供 milp")

    load = np.full(24, 100.0)

    prices = np.array(
        [0.3] * 8 + [1.0] * 12 + [0.3] * 4
    )

    result = optimal_dispatch_lp(
        load,
        prices,
        np.zeros(24),
        batt_kwh=200,
        Pmax=100,
        soc_init=0.5,
        dt=1,
    )

    assert result["feasible"] is True

    assert result["soc"][-1] == pytest.approx(
        100.0,
        abs=1e-5,
    )

    assert np.all(
        np.minimum(result["ch"], result["dis"])
        <= 1e-5
    )


# ─────────────────────────────────────────────
# G. 四目标优化
# ─────────────────────────────────────────────


@pytest.fixture
def optimizer(api):
    return StorageOptimizer(
        np.full((2, 24), 500.0),
        [f"{hour:02d}:00" for hour in range(24)],
        ["2026-01-01", "2026-02-01"],
        api=api,
    )


def test_optimizer_sample_days(optimizer):
    assert optimizer._sample_days() == [0, 1]


def test_optimizer_greedy_boundaries(optimizer):
    assert optimizer._dispatch_greedy(
        0, 200
    ) == (0, 0, 0)

    assert optimizer._dispatch_greedy(
        100, 0
    ) == (0, 0, 0)


def test_optimizer_greedy_dispatch(optimizer):
    dc, dd, dpv = optimizer._dispatch_greedy(
        100, 200
    )

    assert dc > 0
    assert dd > 0
    assert dpv == 0.0


def test_optimizer_fallback(optimizer, monkeypatch):
    def unavailable(*args):
        raise RuntimeError("测试求解器不可用")

    monkeypatch.setattr(
        optimizer,
        "_dispatch_milp",
        unavailable,
    )

    assert optimizer._dispatch(
        100, 200
    ) == optimizer._dispatch_greedy(
        100, 200
    )


def test_optimizer_four_targets(optimizer, monkeypatch):
    monkeypatch.setattr(
        optimizer,
        "_dispatch",
        lambda p, c: (100.0, 90.0, 0.0),
    )

    result = optimizer.optimize(
        power_range=[100, 200],
        duration_range=[1, 2],
    )

    assert set(result) == {
        "best_npv",
        "best_payback",
        "best_profit",
        "best_pv",
    }

    for plan in result.values():
        assert plan is not None
        assert "power" in plan
        assert "capacity" in plan
        assert "npv" in plan
        assert "annual_net" in plan
        assert "investment" in plan


def test_optimizer_device_cost_isolation(
    optimizer,
    monkeypatch,
):
    monkeypatch.setattr(
        optimizer,
        "_dispatch",
        lambda p, c: (100.0, 90.0, 0.0),
    )

    result = optimizer.compare_devices(
        [
            {"label": "设备A", "cost": 600},
            {"label": "设备B", "cost": 900},
        ],
        power_range=[100],
        duration_range=[2],
    )

    a = result["设备A"]["best_npv"]
    b = result["设备B"]["best_npv"]

    assert a["investment"] == 120000
    assert b["investment"] == 180000
    assert a["npv"] > b["npv"]

    assert optimizer.cost_kwh == 750.0


def test_optimizer_multiple_cost_scenarios(
    optimizer,
    monkeypatch,
):
    monkeypatch.setattr(
        optimizer,
        "_dispatch",
        lambda p, c: (100.0, 90.0, 0.0),
    )

    optimizer.cost_scenarios = [
        ("低成本", 600),
        ("高成本", 900),
    ]

    result = optimizer.optimize_scenarios(
        [100], [2]
    )

    assert set(result) == {
        "低成本",
        "高成本",
    }

    assert (
        result["低成本"]["best_npv"]["investment"]
        == 120000
    )

    assert (
        result["高成本"]["best_npv"]["investment"]
        == 180000
    )


# ─────────────────────────────────────────────
# H. 消息总线与报告
# ─────────────────────────────────────────────


def test_databus_singleton():
    assert DataBus() is DataBus()

    assert (
        WorkflowOrchestrator()
        is WorkflowOrchestrator()
    )


def test_databus_subscribe_and_unsubscribe():
    calls = []

    def handler(event, payload):
        calls.append((event, payload))

    DataBus.subscribe(handler)

    try:
        DataBus.publish(
            "simulated",
            {"source": "test"},
        )

        assert calls == [
            ("simulated", {"source": "test"})
        ]

    finally:
        DataBus.unsubscribe(handler)

    DataBus.publish(
        "simulated",
        {"source": "again"},
    )

    assert len(calls) == 1


def test_workflow_recent_data():
    WorkflowOrchestrator.clear_recent()

    payload = {
        "data": np.ones((2, 24))
    }

    DataBus.publish("processed", payload)

    assert (
        WorkflowOrchestrator.get_last("processed")
        is payload
    )


def test_workflow_request_analysis():
    workflow = WorkflowOrchestrator()
    calls = []

    workflow.analysis_requested.connect(calls.append)

    try:
        WorkflowOrchestrator.request_analysis(
            "summary",
            {"value": 1},
        )

        assert calls == [
            {
                "summary": "summary",
                "data": {"value": 1},
            }
        ]

        assert (
            WorkflowOrchestrator.get_last(
                "analysis_requested"
            )
            == calls[0]
        )

    finally:
        workflow.analysis_requested.disconnect(
            calls.append
        )


@pytest.mark.parametrize(
    "fmt",
    ["text", "html", "markdown"],
)
def test_report_generation(fmt):
    ctx = {
        "overview": {"项目": "测试项目"},
        "config": {"功率": "100kW"},
        "econ": {"收益": "50000元"},
        "advice": ["核实电价"],
    }

    report = ReportEngine.generate(ctx, fmt)

    assert "储能配置方案建议书" in report
    assert "测试项目" in report
    assert "100kW" in report
    assert "50000元" in report
    assert "核实电价" in report

    if fmt == "html":
        assert "<!DOCTYPE html>" in report

    if fmt == "markdown":
        assert "## 项目概况" in report


def test_html_report_escapes_input():
    result = ReportEngine.generate(
        {
            "overview": {
                "项目": "<script>alert(1)</script>"
            }
        },
        "html",
    )

    assert "<script>" not in result
    assert "&lt;script&gt;" in result


def test_report_from_diagnosis(load, api):
    diagnosis = EnergyStorageEngineer.diagnose(
        load,
        province="测试省",
        month=1,
        api=api,
    )

    ctx = ReportEngine.from_diagnosis(diagnosis)

    assert ctx["overview"]["省份"] == "测试省"
    assert ctx["config"]["推荐功率(kW)"] == 280
    assert ctx["config"]["推荐容量(kWh)"] == 620

    text = ReportEngine.generate(ctx)

    assert "推荐配置" in text
    assert "经济指标" in text
    assert "简单ROI" in text


def test_report_from_diagnosis_none_sections():
    ctx = ReportEngine.from_diagnosis(
        {
            "data_profile": None,
            "consumer": None,
            "demand": None,
            "load_quality": None,
            "spaces": None,
            "recommendation": None,
            "economics": None,
            "tariff": None,
            "risks": None,
        }
    )

    assert ctx["overview"] == {}
    assert ctx["advice"] == []
    assert "储能配置方案建议书" in ReportEngine.generate(ctx)
