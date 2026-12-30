# -*- coding: utf-8 -*-
"""v0.7 深度审查报告 Pro Max 分析/专业层修复回归（2026-12-29）。

覆盖：
- P1-1 33 个 UI 省名 → tariff_data 规范键（tariff/engineer/capacity_revenue/wiring/model）
- P1-2 场景对比 power/capacity/efficiency 真正进入 economic_summary
- P1-3 调度仿真按月份取策略、多月逐月、无策略明确报错
- P1-4 Pareto 年收益按数据天数年化（30 天 vs 365 天一致）
- P1-6 策略编辑 period_form 按类型回填 typeIndex
- P1-8 月份键解析（asset 含 "-"、2025/01、2025-01）
- PM-P2-1 full/minimum 缺侧与占位补零数组不当有效配对
- PM-P2-2 Monte Carlo 使用 model.options 与当前省电价
"""
from __future__ import annotations

import csv
import datetime as _dt
import threading

import numpy as np
import pytest

from pro_max.professional.actions import run_action
from pro_max.professional.model import ProfessionalModel, SourceGroup, SpaceResult
from pro_max.professional.wiring import build_professional_services


def _dates(month: str, days: int) -> list[str]:
    year, mon = (int(part) for part in month.replace("/", "-").split("-")[:2])
    start = _dt.date(year, mon, 1)
    return [(start + _dt.timedelta(days=i)).isoformat() for i in range(days)]


def _group(asset="A001", month="2025-01", days=30, billing=500.0, index=0):
    times = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
    arr = np.tile(np.linspace(100.0, 400.0, 96), (days, 1))
    return SourceGroup(
        index=index,
        asset=asset,
        month=month,
        billing={"value": billing},
        multiplier=1.0,
        data={"load_array": arr, "time_labels": times, "date_labels": _dates(month, days)},
    )


def _periods(month_num: int) -> dict:
    return {
        str(month_num): [
            {"type": "charge", "start": 0, "end": 8},
            {"type": "discharge", "start": 8, "end": 12},
        ]
    }


def _month_num(month: str) -> int:
    return int(month.replace("/", "-").split("-")[1])


def _model(days=30, province="浙江省", month="2025-01", asset="A001", periods=None):
    model = ProfessionalModel("A", build_professional_services())
    model.load(
        [_group(asset, month, days)],
        province=province,
        periods=periods if periods is not None else _periods(_month_num(month)),
    )
    model.recalculate()
    return model


# ---------------------------------------------------------------------
# P1-1 省份名 canonical + 电价查询
# ---------------------------------------------------------------------


def test_all_33_ui_provinces_resolve_tariff():
    from services.tou import PROVINCE_TOU
    from pro_max.analysis import tariff
    from pro_max.professional.wiring import _tariff_prices

    assert len(PROVINCE_TOU) == 33

    missing = []
    for name in PROVINCE_TOU:
        entry = tariff.get_tariff_entry(name)
        if not entry or "periods" not in entry:
            missing.append(name)
            continue
        prices = (float(entry["peak"]), float(entry["valley"]))
        assert tariff.get_tariff_prices(name) == prices, name
        assert _tariff_prices(name) == prices, name
        strategy = tariff.tariff_to_strategy(name, 1)
        assert strategy, name
        canonical = tariff.canonical_province_name(name)
        assert strategy == tariff.tariff_to_strategy(canonical, 1), name
    assert missing == []

    assert tariff.canonical_province_name("浙江省") == "浙江"
    assert tariff.canonical_province_name("上海市") == "上海"
    assert tariff.canonical_province_name("内蒙古（蒙西）") == "蒙西"
    assert tariff.canonical_province_name("内蒙古（蒙东）") == "蒙东"
    assert tariff.canonical_province_name("冀北") == "河北"
    assert tariff.canonical_province_name("河北南网") == "河北"
    assert _tariff_prices("不存在的省") is None


def test_capacity_revenue_engineer_and_price_params_use_canonical_names():
    from pro_max.analysis._source import DEFAULT_API
    from pro_max.analysis.capacity_revenue import calc_capacity_revenue
    from pro_max.analysis.engineer import EnergyStorageEngineer
    from pro_max.professional.services import ProfessionalServices
    from core.periods import _segment_periods
    from core.spaces import compute_segmented_spaces

    expected = {
        "云南省": (33000, 330),
        "四川省": (23100, 231),
        "浙江省": (16500, 165),
        "冀北": (16500, 165),
    }
    for province, (revenue, coal) in expected.items():
        result = calc_capacity_revenue(
            100, 5, province=province, storage_type="grid_side", project_year=2026
        )
        assert result["annual_revenue"] == revenue, province
        assert result["coal_price"] == coal, province

    report = {"risks": []}
    info = EnergyStorageEngineer._tariff(report, "浙江省", 1, DEFAULT_API)
    assert info.get("peak") == 1.16
    assert report["tariff"]["peak_price"] == 1.16
    assert report["tariff"]["strategy"]

    model = _model(days=2, province="浙江省")
    assert model.price_params() == (1.16, 0.28)

    # 自定义 tariff_prices 只认短名时，price_params 退回 canonical 再查一次。
    services = ProfessionalServices(
        segment_periods=_segment_periods,
        segmented_spaces=compute_segmented_spaces,
        tariff_prices=lambda p: (1.16, 0.28) if p == "浙江" else None,
    )
    fallback = ProfessionalModel("A", services)
    fallback.province = "浙江省"
    assert fallback.price_params() == (1.16, 0.28)


# ---------------------------------------------------------------------
# P1-2 场景对比：power/capacity/efficiency 进入 economic_summary
# ---------------------------------------------------------------------


def test_economic_summary_overrides_power_capacity_efficiency():
    from pro_max.professional.economics import economic_summary

    model = _model(days=30, province="浙江")
    base = economic_summary(
        model, rated_power=100, capacity=100, dod=0.95, efficiency=0.93
    )
    big = economic_summary(
        model, rated_power=300, capacity=600, dod=0.90, efficiency=0.93
    )
    low_eff = economic_summary(
        model, rated_power=100, capacity=100, dod=0.95, efficiency=0.80
    )
    zero = economic_summary(
        model, rated_power=100, capacity=0, dod=0.95, efficiency=0.93
    )

    assert base["annual_arbitrage"] > 0
    assert big["annual_arbitrage"] > base["annual_arbitrage"]
    assert big["system_cost"] > base["system_cost"]
    assert big["demand_saving"] >= base["demand_saving"]
    assert big["npv"] != base["npv"]
    assert big["irr"] != base["irr"]
    assert base["annual_arbitrage"] > low_eff["annual_arbitrage"]
    assert base["npv"] > low_eff["npv"]
    assert zero["annual_arbitrage"] == 0
    assert zero["annual_discharge_kwh"] == 0
    assert zero["system_cost"] == 0
    assert base["rated_power_kw"] == 100.0
    assert base["capacity_kwh"] == 100.0


def test_scenario_compare_rows_depend_on_power_and_capacity():
    model = _model(days=30, province="浙江省")
    model.calculate_capacity()
    assert model.options.config_capacity > 0

    result = run_action(model, "scenarioCompare", {}, lambda a, b: None, threading.Event())
    rows = result["table"]["rows"]
    assert len(rows) == 3
    assert rows[1][1] == "300 / 600"
    assert rows[2][1] == "250 / 500"

    irrs = [row[2] for row in rows]
    npvs = [row[3] for row in rows]
    assert all(value not in ("", None) for value in irrs)
    assert len(set(irrs)) >= 2
    assert len(set(npvs)) == 3


# ---------------------------------------------------------------------
# P1-3 调度仿真：逐月策略 + 无策略报错
# ---------------------------------------------------------------------


def test_dispatch_uses_first_month_strategy_for_non_january():
    model = _model(days=3, province="浙江", month="2025-02", asset="A-1")
    assert list(model.work_data()) == ["A-1|2025-02"]

    result = run_action(model, "dispatch", {}, lambda a, b: None, threading.Event())
    assert "参与月份：1 个月" in result["text"]
    assert "月均充电量：0 kWh" not in result["text"]
    assert max(result["chart"]["values"]) > 60.0


def test_dispatch_multimonth_uses_each_month_strategy_and_errors_when_missing():
    from pro_max.professional import adapters

    services = build_professional_services()
    p1 = [{"type": "charge", "start": 0, "end": 6}, {"type": "discharge", "start": 16, "end": 20}]
    p2 = [{"type": "charge", "start": 0, "end": 8}, {"type": "discharge", "start": 8, "end": 12}]
    calls = []

    def fake_simulate(load_array, time_labels, periods, capacity, power,
                      initial_soc=0.5, soc_min=0.05, soc_max=0.95,
                      transformer_capacity=None):
        calls.append({
            "periods": periods,
            "initial_soc": initial_soc,
            "days": load_array.shape[0],
            "capacity": capacity,
            "power": power,
        })
        n_days = load_array.shape[0]
        feb = periods == p2
        return {
            "charge_kwh": np.full(n_days, 20.0 if feb else 10.0),
            "discharge_kwh": np.full(n_days, 18.0 if feb else 9.0),
            "soc_trajectory": np.full((n_days, 2), 80.0 if feb else 60.0),
            "final_soc": 60.0 if feb else 55.0,
            "transformer_limit_events": 2 if feb else 1,
        }

    adapters.bind_dispatch(services, fake_simulate)
    model = ProfessionalModel("A", services)
    model.load(
        [
            _group(asset="A-1", month="2025-01", days=2, index=0),
            _group(asset="A-1", month="2025-02", days=2, index=1),
        ],
        province="浙江",
        periods={"1": p1, "2": p2},
    )
    model.recalculate()

    result = run_action(model, "dispatch", {}, lambda a, b: None, threading.Event())
    assert [call["periods"] for call in calls] == [p1, p2]
    assert calls[0]["initial_soc"] == pytest.approx(0.5)
    assert calls[1]["initial_soc"] == pytest.approx(0.55)
    assert "参与月份：2 个月" in result["text"]
    assert "月均充电量：15 kWh" in result["text"]
    assert "月均放电量：14 kWh" in result["text"]
    assert "变压器限功率事件：3 次" in result["text"]

    model.strategy_periods = {"1": p1}
    with pytest.raises(ValueError) as excinfo:
        run_action(model, "dispatch", {}, lambda a, b: None, threading.Event())
    assert "未配置充放电策略" in str(excinfo.value)
    assert "A-1|2025-02" in str(excinfo.value)


# ---------------------------------------------------------------------
# P1-4 Pareto 年收益年化
# ---------------------------------------------------------------------


def test_pareto_annual_revenue_is_annualized_30_vs_365_days():
    rows = {}
    expected = {}
    for days in (30, 365):
        model = _model(days=days, province="浙江")
        total_ch = sum(
            float(np.nansum(seg))
            for res in model.spaces.values()
            for seg in res.charge
        )
        total_dis = sum(
            float(np.nansum(seg))
            for res in model.spaces.values()
            for seg in res.discharge
        )
        n_days = sum(int(res.days) for res in model.spaces.values())
        peak, valley = model.price_params()
        expected[days] = (total_dis * peak - total_ch * valley) * 365.0 / n_days

        result = run_action(model, "pareto", {}, lambda a, b: None, threading.Event())
        # 第 5 列：年收益(万元)
        rows[days] = float(result["table"]["rows"][0][4])

    assert rows[30] == pytest.approx(expected[30] / 10000.0, abs=0.06)
    assert rows[365] == pytest.approx(expected[365] / 10000.0, abs=0.06)
    assert rows[30] == pytest.approx(rows[365], abs=0.15)


# ---------------------------------------------------------------------
# P1-6 策略编辑回填 typeIndex
# ---------------------------------------------------------------------


def _strategy_rules():
    from core.models import PeriodType
    from core.timegrid import _fmt_hour, _valid_periods, parse_flexible_time
    from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB
    from pro_max.model.strategy import StrategyRules

    return StrategyRules(
        parse_time=parse_flexible_time,
        fmt_hour=_fmt_hour,
        valid_periods=_valid_periods,
        period_type=PeriodType,
        tariff_db=PROVINCE_TARIFF_DB,
    )


def test_period_form_type_index_roundtrip():
    from core.models import PeriodType
    from pro_max.analysis.tariff_data import PROVINCE_TARIFF_DB
    from pro_max.model.strategy import GroupDraft, builtin_groups

    class _Cfg:
        def get_province_groups(self, name):
            return []

        def provinces(self):
            return ["浙江"]

    rules = _strategy_rules()
    group = builtin_groups("浙江", PROVINCE_TARIFF_DB["浙江"], PeriodType)[0]
    draft = GroupDraft(_Cfg(), rules, "浙江", group)
    before = [row["charge"] for row in draft.view()["periods"]]
    assert any(before) and not all(before)

    # 打开每个时段 → typeIndex 必须对应原类型；原样保存不改变类型。
    for index, was_charge in enumerate(before):
        form = draft.period_form(index)
        assert form["typeIndex"] == (0 if was_charge else 1), index
        draft.put_period(index, form["start"], form["end"], form["typeIndex"])
    after = [row["charge"] for row in draft.view()["periods"]]
    assert after == before

    fresh = GroupDraft(_Cfg(), rules, "浙江")
    fresh.put_period(-1, "08:00", "11:00", 1)
    assert fresh.period_form(0)["typeIndex"] == 1
    fresh.put_period(0, "00:00", "08:00", 0)
    assert fresh.period_form(0)["typeIndex"] == 0


# ---------------------------------------------------------------------
# PM-P2-1 full/minimum 缺侧与占位数组
# ---------------------------------------------------------------------


def test_static_daily_needs_full_and_minimum_ignore_missing_side():
    model = _model(days=2, province="浙江")
    key = "A001|2025-01"
    assert key in model.spaces

    model.options.estimate = "full"
    model.spaces[key] = SpaceResult(
        charge=[np.array([100.0, 200.0]), np.array([300.0, 400.0])],
        discharge=[np.array([80.0, 150.0])],
    )
    assert model.daily_needs() == [80.0, 150.0]

    model.spaces[key] = SpaceResult(
        charge=[np.array([100.0, 200.0]), np.array([300.0, 400.0])],
        discharge=[np.array([80.0, 150.0]), np.array([240.0, 350.0])],
    )
    assert model.daily_needs() == [240.0, 350.0]

    # 生产空间：与 segments 同长、反向段补零（N4）。占位零不得把需求压成 0。
    model.spaces[key] = SpaceResult(
        charge=[np.array([80.0, 150.0]), np.zeros(2)],
        discharge=[np.zeros(2), np.array([60.0, 120.0])],
        segments=[
            {"type": "charge", "start": 0, "end": 6},
            {"type": "discharge", "start": 6, "end": 12},
        ],
    )
    model.options.estimate = "full"
    assert model.daily_needs() == [60.0, 120.0]
    model.options.estimate = "minimum"
    assert model.daily_needs() == [60.0, 120.0]

    # 只有充电侧：full 与 minimum 都不能把单侧当有效需求。
    model.spaces[key] = SpaceResult(
        charge=[np.array([300.0, 400.0])],
        discharge=[np.zeros(2)],
        segments=[{"type": "charge", "start": 0, "end": 6}],
    )
    model.options.estimate = "full"
    assert model.daily_needs() == [0.0, 0.0]
    model.options.estimate = "minimum"
    assert model.daily_needs() == [0.0, 0.0]


# ---------------------------------------------------------------------
# PM-P2-2 Monte Carlo 基准参数
# ---------------------------------------------------------------------


def test_monte_carlo_uses_model_options_and_current_tariff():
    from pro_max.professional import adapters
    from pro_max.professional.economics import economic_summary

    services = build_professional_services()
    captured = {}

    def fake_monte_carlo(evaluate, uncertainties, **kwargs):
        captured["uncertainties"] = uncertainties
        captured["base_eval"] = evaluate(
            **{key: spec["base"] for key, spec in uncertainties.items()}
        )
        dummy = {"p10": 0, "p50": 0, "p90": 0, "mean": 0}
        return {
            "irr": dummy,
            "npv": dummy,
            "payback": dummy,
            "loss_probability": 0.0,
            "below_benchmark_probability": 0.0,
            "samples": {"irr": [0.0], "payback": [0.0]},
            "n_simulations": 1000,
        }

    adapters.bind_monte_carlo(services, fake_monte_carlo)
    model = ProfessionalModel("A", services)
    model.load([_group(days=30, month="2025-01")], province="上海市", periods=_periods(1))
    model.options.update({
        "system_cost_per_kwh": 500.0,
        "degradation": 0.03,
        "config_capacity": 200.0,
    })
    model.recalculate()

    result = run_action(model, "monteCarlo", {}, lambda a, b: None, threading.Event())
    assert result["title"] == "Monte Carlo风险分析"

    uncertainties = captured["uncertainties"]
    assert uncertainties["system_cost_per_kwh"]["base"] == 500.0
    assert uncertainties["annual_degradation"]["base"] == pytest.approx(0.03)
    assert uncertainties["demand_charge"]["base"] == pytest.approx(33.0)
    assert uncertainties["peak_price"]["base"] == pytest.approx(1.19)
    assert uncertainties["valley_price"]["base"] == pytest.approx(0.30)

    evaluated = captured["base_eval"]
    direct = economic_summary(model)
    assert evaluated["system_cost"] == pytest.approx(200.0 * 500.0)
    assert evaluated["npv"] == pytest.approx(direct["npv"])
    assert evaluated["annual_benefit"] == pytest.approx(direct["annual_benefit"])


# ---------------------------------------------------------------------
# P1-8 月份键解析 + PV 导入 + MILP 适配
# ---------------------------------------------------------------------


def test_month_keys_parse_dash_asset_and_slash_month():
    from pro_max.analysis.month_keys import (
        month_from_value,
        try_month_from_value,
        year_month_key,
    )
    from pro_max.analysis.pv_month_match import (
        PVMonthMatchModel,
        auto_match_pv_months,
    )

    assert month_from_value("A-1|2025-01") == 1
    assert month_from_value("A|B|2025/12") == 12
    assert month_from_value("2025/01") == 1
    assert month_from_value("2025-1") == 1
    assert month_from_value("202501") == 1
    assert month_from_value("7") == 7
    assert month_from_value(7) == 7
    assert try_month_from_value("bad") is None
    with pytest.raises(ValueError):
        month_from_value("2025-13")

    assert year_month_key("2025/1/1") == "2025-01"
    assert year_month_key("2025-01-01 00:00:00") == "2025-01"
    assert year_month_key("20250101") == "2025-01"

    match = auto_match_pv_months(
        ["A-1|2025-01", "A-2|2025/07"], ["2025/01", "2024-07"]
    )
    assert match == {"A-1|2025-01": "2025/01", "A-2|2025/07": "2024-07"}

    model = PVMonthMatchModel(["A-1|2025-01"], ["2025/01"])
    assert model.confirm() == {"A-1|2025-01": "2025/01"}


def test_import_pv_accepts_slash_dates_and_dash_asset(tmp_path):
    model = _model(days=2, province="浙江", month="2025-01", asset="A-1")
    csv_path = tmp_path / "pv.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["日期"] + ["t%d" % i for i in range(96)])
        writer.writerow(["2025/01/01"] + [50.0] * 96)
        writer.writerow(["2025/01/02"] + [50.0] * 96)

    result = run_action(
        model, "importPv", {"path": str(csv_path)}, lambda a, b: None, threading.Event()
    )
    assert "已导入" in result["text"]
    assert "A-1|2025-01" in model.pv_profile


def test_milp_adapter_handles_dash_asset_and_slash_month():
    model = _model(days=2, province="浙江省", month="2025/02", asset="A-1")
    assert list(model.work_data()) == ["A-1|2025/02"]

    result = run_action(model, "milp", {}, lambda a, b: None, threading.Event())
    assert result["title"] == "MILP精准规划"
    assert result["status"] in ("optimal", "feasible")
    assert "推荐配置" in result["text"]
