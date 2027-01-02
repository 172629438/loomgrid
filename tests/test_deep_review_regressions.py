# -*- coding: utf-8 -*-
"""深度审查 R1 回归测试：锁定本轮修复的 P0/P1（每条对应 deep-review-r1-fix-ledger.md）。"""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest


def test_to_dt_excel_serial_numbers():
    from core.ingest import _to_dt

    out = _to_dt(pd.Series([45658, 45659]))
    assert [str(x)[:10] for x in out] == ['2025-01-01', '2025-01-02']
    assert str(_to_dt(pd.Series(['2025-01-01']))[0])[:10] == '2025-01-01'


def test_extract_ym_rejects_illegal_months():
    from core.ingest import _extract_ym

    for bad in ('2026-13', '2026-99', '2026-00', '2026年13月'):
        assert _extract_ym(bad) == '未知月份', bad
    assert _extract_ym('2026-12') == '2026-12'
    assert _extract_ym('2026年7月') == '2026-07'


def test_pv_feedback_drops_24_tail():
    from services.pvfeedback import pv_feedback

    labels = [f'{i // 4:02d}:{(i % 4) * 15:02d}' for i in range(96)] + ['24:00']
    r = pv_feedback(np.full((1, 97), -100.0), labels, ['2026-01-01'])
    assert r['total_energy_kwh'] == pytest.approx(2400.0)


def test_joint_lp_respects_load_and_soc_t0():
    from pro_max.analysis import extensions as ext

    labels = [f'{i // 4:02d}:{(i % 4) * 15:02d}' for i in range(96)]
    periods = [{'type': 'charge', 'start': 0, 'end': 8},
               {'type': 'discharge', 'start': 8, 'end': 16},
               {'type': 'flat', 'start': 16, 'end': 24}]
    res = ext._joint_optimize_lp(np.full((1, 96), 10.0), labels, periods,
                                 {'peak': 1.2, 'valley': 0.3, 'flat': 0.6}, 1000, 100)
    assert res['status'] == 'ok'
    assert res['soc_consistency_error_kwh'] <= 1e-6
    assert max(res['optimal_discharge_kw']) <= 10.0 + 1e-6      # 放电不超过负荷
    assert res['daily_savings'] < 300.0                          # 不再凭空卖电（原 760）


def test_ultra_ingest_cumulative_crossday_not_negative():
    from pro_max.plot.ultra_ingest import _convert_accumulated_to_power

    times = [f'{i // 4:02d}:{(i % 4) * 15:02d}' for i in range(96)]
    rows = []
    for d in ('2026-01-01', '2026-01-02'):
        for i, t in enumerate(times):
            rows.append({'日期': d, '时间': t, '负荷': float(i) * 100.0 / 96})
    out, failed = _convert_accumulated_to_power(pd.DataFrame(rows), '日期', '时间', '负荷', None, None)
    assert failed is False
    assert float(out['负荷'].min()) > 0.0       # 原日界 −395.83 kW
    assert float(out['负荷'].max()) == pytest.approx(100.0 / 96 / 0.25, rel=1e-3)


def test_checklist_transformer_uses_power_factor():
    from types import SimpleNamespace

    from pro_max.solution.checklist import build_checklist

    ctx = {'bill': SimpleNamespace(max_demand_kw=3300.0)}
    chosen = SimpleNamespace(units=5)
    chk = build_checklist(ctx, chosen, {'transformer_capacity_kva': 4000})
    by = {i['key']: i for i in chk['items']}
    assert by['transformer']['status'] == 'fail'     # 4000×0.9×0.9=3240 < 3300


def test_pick_raises_when_no_feasible_candidate():
    from pro_max.solution.pipeline import _pick

    ctx = {'candidates': [], 'recommended': None, 'models': [], 'shave_kw': 300.0,
           'load': type('L', (), {'peak_kw': 100.0})()}
    with pytest.raises(ValueError):
        _pick(ctx, None, None)


def test_economic_summary_annualizes_charge_discharge():
    from pro_max.professional.economics import economic_summary
    from tests.test_audit_fix_promax_analysis import _model    # type: ignore[import-not-found]

    m_zj = _model(days=30, province='浙江')
    zj = economic_summary(m_zj, rated_power=100, capacity=100, dod=0.95, efficiency=0.93)
    # 30 天数据 ×365/30 年化（原 annual_discharge_kwh 是覆盖期总量，少报约 12 倍）。
    assert zj['annual_discharge_kwh'] > 1000
    assert zj['annual_charge_kwh'] > zj['annual_discharge_kwh']   # 充电侧效率损耗


def test_business_modes_include_residual_value():
    from pro_max.solution.business import build_business
    from pro_max.solution.contracts import Candidate, RevenueModel

    c = Candidate(units=5, kw=625, kwh=1305, epc=1_000_000.0, year1=200_000.0, demand_saving=144_000.0)
    m = RevenueModel('m')
    base = build_business(c, m, None)
    with_res = build_business(c, m, {'residual_rate': 0.2})
    assert with_res['modes'][0]['owner']['npv'] > base['modes'][0]['owner']['npv']


def test_simulate_daily_dispatch_97_columns():
    from algorithms.dispatch import simulate_daily_dispatch

    labels = [f'{i // 4:02d}:{(i % 4) * 15:02d}' for i in range(96)] + ['24:00']
    out = simulate_daily_dispatch(
        np.full((1, 97), 100.0), labels,
        [{'start': 0, 'end': 8, 'type': 'charge'}, {'start': 8, 'end': 24, 'type': 'discharge'}],
        1000, 100, efficiency=1.0, initial_soc=0.05)
    assert float(out['charge_kwh'][0]) == pytest.approx(800.0)   # 原 791.75
    assert float(out['discharge_kwh'][0]) == pytest.approx(800.0)


def test_dispatch_export_limit_is_feasible_with_curtailment():
    from algorithms.dispatch import optimal_dispatch_lp

    r = optimal_dispatch_lp(np.full(96, -50.0), np.full(96, 0.5), np.full(96, 0.2),
                            batt_kwh=1000, Pmax=250, export_limit_kw=20)
    assert r.get('feasible') is True


def test_smart_classify_does_not_take_shiduan_as_time():
    from core.ingest import _smart_classify_columns

    res = _smart_classify_columns(['日期', '时段', '时刻', '负荷(kW)'])
    assert res.get('time_col') == '时刻'
    res2 = _smart_classify_columns(['日期', '时长', '时间', '有功功率'])
    assert res2.get('time_col') == '时间'


def test_loadgen_factors_take_effect_and_mean_is_daily_kwh():
    from algorithms.loadgen import _generate_load_profile as gen

    a1, _, _ = gen('机械加工', 2400, 900, 30, 96, weekend_atten=0.4, seed=7)
    a2, _, _ = gen('机械加工', 2400, 900, 30, 96, weekend_atten=0.2, seed=7)
    a3, _, _ = gen('机械加工', 2400, 900, 30, 96, weekend_atten=0.4, seed=99)
    assert float(np.abs(a1 - a2).max()) > 1.0          # 周末衰减生效（原 0）
    assert float(np.abs(a1 - a3).max()) > 1.0          # seed 生效（原 0）
    assert float(a1.sum(axis=1).mean() * 0.25) == pytest.approx(2400.0, rel=1e-9)


def test_rainflow_cycle_count_handles_plateau():
    from pro_max.analysis.extensions import _rainflow_cycle_count

    seq = [0.1, 0.9, 0.9, 0.9, 0.1, 0.1, 0.9, 0.9, 0.1]
    r = _rainflow_cycle_count(seq, 1000.0)
    assert r['equivalent_full_cycles'] > 0


# ── 第 4 轮（round4）：分析/绘图/解析/调度回归 ──────────────────────────


def test_mixed_resolution_outlier_uses_full_day_median_curve():
    from pro_max.analysis.data_quality import _clean_asset_data_mad

    rng = np.random.default_rng(0)
    x96 = np.linspace(0, 24, 96)
    x24 = np.linspace(0, 24, 24)

    def shape(x):
        return 100 + 100 * np.sin(np.pi * np.clip((x - 6) / 12, 0, 1))

    a = np.tile(shape(x96), (20, 1)) + rng.normal(0, 1, (20, 96))
    b = np.tile(shape(x24), (10, 1)) + rng.normal(0, 1, (10, 24))
    a[0] = 500.0
    b[0] = 500.0
    monthly = {
        "2026-01": {"load_array": a, "date_labels": [f"2026-01-{i + 1:02d}" for i in range(20)]},
        "2026-02": {"load_array": b, "date_labels": [f"2026-02-{i + 1:02d}" for i in range(10)]},
    }
    cleaned, stats = _clean_asset_data_mad(monthly, mode="replace")
    assert stats["removed_days"] >= 2
    row = np.asarray(cleaned["2026-02"]["load_array"])[0]
    assert row.shape == (24,)
    # 替换曲线 = 96 点中位日按 0..24 插值回 24 点（旧实现截前 24 点 = 前 6 小时 ≈100）。
    padded_b = np.vstack([np.interp(x96, x24, r) for r in b])
    median_curve = np.nanmedian(np.vstack([a, padded_b]), axis=0)
    expected = np.interp(x24, x96, median_curve)
    np.testing.assert_allclose(row, expected, atol=1e-6)
    assert float(row.mean()) > 120.0


def test_holiday_adjustment_uses_history_end_and_holidays_arg():
    from pro_max.analysis.forecast import ForecastConfig, ForecastEngine

    eng = ForecastEngine(ForecastConfig(horizon_hours=24, freq_minutes=60))
    point = np.full(24, 100.0)
    adj, start = eng._holiday_adjustment(point, ["2026-02-28"], ["2026-03-01"])
    assert start.isoformat() == "2026-03-01"
    assert adj[0] == pytest.approx(45.0)
    _, start2 = eng._holiday_adjustment(point, ["2025-01-31"])
    assert start2.isoformat() == "2025-02-01"


def test_ultra_plot_gmm_constant_and_nan_inputs_do_not_raise():
    from pro_max.plot import ultra_plot as up

    assert len(up._fit_gmm(np.full((10, 24), 5.0), k=3)) == 3
    arr = np.random.RandomState(0).rand(20, 24)
    arr[0] = np.nan
    assert len(up._fit_gmm(arr, k=3)) == 3


def test_ultra_plot_svd_reconstruction_is_not_mean_curve():
    from pro_max.plot import ultra_plot as up

    arr = np.random.RandomState(1).rand(30, 24)
    arr[0] *= 10
    res = up._fit_svd_reconstruct(arr, n_components=2)
    assert len(res) == 2
    assert not np.allclose(res[1][0], arr.mean(axis=0))


def test_ultra_plot_dtw_clustering_is_non_mutating_and_nan_safe():
    from pro_max.plot import ultra_plot as up

    arr = np.random.RandomState(2).rand(10, 8)
    arr[0, 2] = np.nan
    orig = arr.copy()
    assert up._fit_ahc_dtw(arr, k=2)
    np.testing.assert_allclose(arr, orig, equal_nan=True)
    arr2 = np.random.RandomState(3).rand(30, 12)
    arr2[0] = np.nan
    assert up._fit_dtw_kmedoids(arr2, k=2, max_iter=3)


def test_pv_monthly_avg_daily_energy_equals_psh():
    from pro_max.analysis.pv_algorithm import (
        CITY_SUNSHINE_HOURS, PVAlgorithm, calc_pv_hourly_output,
    )

    out = calc_pv_hourly_output(
        "北京", 7, capacity_kw=100, pr=0.8, algorithm=PVAlgorithm.MONTHLY_AVG)
    assert out["daily_kwh"] == pytest.approx(
        CITY_SUNSHINE_HOURS["北京"] * 100 * 0.8, rel=1e-6)


def test_curve_resample_5min_labels_use_integer_minutes():
    from pro_max.analysis.curve_fusion import resample_load_data

    labels = [f"{h:02d}:00" for h in range(24)]
    _, out = resample_load_data(np.ones((1, 24)), labels, 5)
    assert out[5] == "00:25"
    assert out[7] == "00:35"
    assert out[-1] == "23:55"


def test_curve_fit_gmm_with_all_nan_row_any_seed():
    from pro_max.analysis import curve_fit

    arr = np.random.RandomState(0).rand(30, 24)
    arr[0] = np.nan
    for seed in (41, 48, 102):
        assert len(curve_fit._fit_gmm(arr, k=3, random_state=seed)) == 3


def test_ultra_ingest_slash_date_24h_not_dropped():
    from pro_max.plot.ultra_ingest import _to_dt

    out = _to_dt(pd.Series(["2026/01/05 24:00", "2026-01-06 24:00"]))
    assert [str(x)[:16] for x in out] == ["2026-01-06 00:00", "2026-01-07 00:00"]


def test_fingerprint_industry_is_in_directory():
    from algorithms.diagnostics import match_fingerprint_to_industry
    from algorithms.loadgen import INDUSTRY_DIRECTORY, INDUSTRY_PARAMS

    for name, tpl in INDUSTRY_PARAMS.items():
        fp = {"features": {
            "peak_valley_ratio": tpl.get("par", 0),
            "load_factor": tpl.get("lf", 0),
            "cv": tpl.get("cv", 0),
            "night_share": tpl.get("base_load", 0),
        }}
        got, _ = match_fingerprint_to_industry(fp)
        assert got in INDUSTRY_DIRECTORY, (name, got)


def test_tou_effective_entry_and_lookup_honour_history():
    from services import tariff_ledger, tou

    assert tou.effective_entry("贵州", "2020-01-01") is None
    assert tou.effective_entry("贵州", "2026-12-01") is not None
    assert tariff_ledger.lookup("贵州", 2020, 1)["has_periods"] is False
    assert tariff_ledger.lookup("贵州", 2026, 7)["has_periods"] is True


def test_dispatch_demand_rate_alone_creates_peak_and_greedy_nan_safe():
    from algorithms import dispatch, trace

    load = np.full(8, 20.0)
    buy = np.full(8, 0.30)
    sell = np.zeros(8)
    r = dispatch.optimal_dispatch_lp(
        load, buy, sell, batt_kwh=10, Pmax=5, eta_c=0.95, eta_d=0.95,
        soc_min=0.05, soc_max=0.95, soc_init=0.5, dt=1.0, demand_rate=30.0)
    assert r["feasible"] and r["demand_enabled"] is True
    assert r["demand_cost"] == pytest.approx(600.0)
    bd = trace.dispatch_breakdown(r, load, buy, sell, dt=1.0, demand_rate=30.0)
    assert bd["match"] and bd["demand_enabled"] is True

    g = dispatch.greedy_dispatch_annual(
        np.array([100.0, np.nan, 100.0]), np.full(3, 50.0),
        batt_kwh=100, c_rate=1.0, dt_hours=1.0)
    assert g["missing_steps"] == 1
    assert g["total_load"] == pytest.approx(200.0)
    assert np.isfinite(g["grid_import"]).all() and np.isfinite(g["soc"]).all()


def test_alg_common_parse_min_matches_core_for_800_and_midnight_word():
    from algorithms._common import _normalize_time_column_name, _parse_min

    assert _parse_min("800") == 480
    assert _parse_min("零点") == 0
    assert _normalize_time_column_name("800") == "8:00"
    assert _normalize_time_column_name("零点") == "0:00"


# ── 第 5 轮（round5）：容量扫描 / 方案对比 / prev_day 24:00 / 列表无障碍 ─────────


def test_scan_capacity_deducts_om_and_uses_degradation_param():
    from pro_max.analysis.capacity import InvestmentParams, scan_capacity

    plans = scan_capacity([400.0] * 96, 0.7, discharge_hours_range=(2.0, 2.0))
    assert len(plans) == 1
    p = plans[0]
    gross = (p.optimal_capacity_kwh * 0.8 * 0.7 + p.optimal_power_kw * 40.0 / 30.0) * 365
    throughput = p.optimal_capacity_kwh * 0.8 * 365
    om = p.total_investment * 0.025 + throughput * 0.0005
    assert p.annual_savings == pytest.approx(gross - om, rel=1e-9)

    d0 = scan_capacity([400.0] * 96, 0.7, discharge_hours_range=(2.0, 2.0),
                       invest_params=InvestmentParams(degradation_rate=0.0))[0]
    d5 = scan_capacity([400.0] * 96, 0.7, discharge_hours_range=(2.0, 2.0),
                       invest_params=InvestmentParams(degradation_rate=0.05))[0]
    assert d5.irr_percent < d0.irr_percent
    assert d5.npv < d0.npv


def test_compare_schemes_respects_billing_and_reports_tie():
    from pro_max.analysis.comparison import Scheme, compare_schemes

    calls = []

    def fake(*args, **kwargs):
        calls.append(kwargs)
        return {"economics": {}, "recommendation": {}}

    labels = [f"{h:02d}:00" for h in range(24)]
    compare_schemes(np.ones((1, 24)), labels, ["2026-01-01"], "浙江", 1,
                    billing={"value": 1234},
                    scheme_a=Scheme(200, 400), scheme_b=Scheme(300, 600),
                    diagnose_fn=fake)
    assert calls[0]["billing"] == {"value": 1234}
    assert calls[1]["billing"] == {"value": 1234}

    res = compare_schemes(np.ones((1, 24)), labels, ["2026-01-01"], "浙江", 1,
                          scheme_a=Scheme(200, 400), scheme_b=Scheme(300, 600),
                          diagnose_fn=fake)
    assert res["rows"][2][3] == "持平"
    assert res["rows"][5][3] == "持平"


def test_provider_prev_day_cross_month_24h_keeps_last_day_and_24_slot():
    from core.models import GroupSummary
    from services.provider import DataProvider

    fp = "mem_long_prevday.csv"
    df = pd.DataFrame({"采集时间": ["2026-01-31 23:45", "2026-01-31 24:00", "2026-02-01 00:00"],
                       "负荷": [10.0, 99.0, 20.0]})
    mapping = {"date_col": "采集时间", "time_col": "采集时间", "load_col": "负荷",
               "asset_col": None, "format_type": "long",
               "midnight_24_belongs_to": "prev_day"}
    gs = GroupSummary(fp, "S1", "未命名", "2026-01", 2, 3, 0.0, 100.0, mapping)
    p = DataProvider()
    p.inject_raw_file(fp, "S1", df)
    data, err = p._load_group_data(gs)
    assert err is None and data is not None
    assert data["date_labels"] == ["2026-01-31"]
    assert data["time_labels"] == ["23:45", "24:00"]
    assert np.asarray(data["load_array"]).tolist() == [[10.0, 99.0]]


def test_strategy_studio_lists_are_keyboard_and_a11y_ready():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    studio = (root / "qml_kit" / "StrategyStudio.qml").read_text(encoding="utf-8")
    assert "rowMouse.hovered" not in studio
    assert "rowMouse.containsMouse" in studio
    assert "Keys.onReturnPressed: studio.switchStrategy(modelData.name)" in studio
    assert "Keys.onReturnPressed: studio.pickCompareStrategy(modelData.name)" in studio
    assert studio.count("activeFocusOnTab: true") >= 2
    assert "Accessible.role: Accessible.ListItem" in studio
    issue = (root / "pro" / "qml" / "export_parts" / "IssueDialog.qml").read_text(encoding="utf-8")
    assert "Keys.onReturnPressed: activate()" in issue
    assert "activeFocusOnTab: true" in issue
    assert "Accessible.role: Accessible.ListItem" in issue


# ── 第 6 轮（round6）：IRR 截顶 / 中文时段前缀 / 台数 ceil ───────────────────


def test_finance_engine_irr_is_not_capped_at_99_percent():
    from algorithms.finance import FinanceEngine as AlgoFinance
    from pro_max.analysis.finance import FinanceEngine as PromaxFinance

    for fe in (AlgoFinance, PromaxFinance):
        assert fe.irr(100, 1000) == pytest.approx(1000.0, abs=1.0)
        assert fe.irr(100, 200, project_life=10) == pytest.approx(199.997, abs=0.05)


def test_parse_min_chinese_period_prefixes():
    from algorithms._common import _parse_min as algo_parse
    from core.timegrid import _parse_min as core_parse

    for fn in (algo_parse, core_parse):
        assert fn("下午8:00") == 1200
        assert fn("晚上8点") == 1200
        assert fn("中午12:30") == 750
        assert fn("上午8:00") == 480
        assert fn("下午8点半") == 1230

    from pro_max.plot import ultra_plot as up

    assert up._to_hour("8:30:30") == pytest.approx(8.508333, abs=1e-5)
    assert up._to_hour("8点30分") == pytest.approx(8.5)
    assert up._to_hour("下午3:00") == pytest.approx(15.0)


def test_pareto_units_use_ceil_not_round(monkeypatch):
    import threading

    from pro_max.professional.actions import run_action
    from tests.test_audit_fix_promax_analysis import _model

    model = _model(days=30, province="浙江")
    model.options.update({"unit_capacity": 261.248})
    monkeypatch.setattr(model, "calculate_capacity", lambda: 390.0)
    res = run_action(model, "pareto", {}, lambda a, b: None, threading.Event())
    row = res["table"]["rows"][0]
    assert row[1] == "390"
    assert row[2] == "2"   # 390/261.248=1.49 → ceil 2 台（原 round→1）


# ── 第 7 轮（round7）：StrategyStore 校验 / import_builtin 回滚 ─────────────


def test_strategy_store_rejects_duplicate_names_bad_periods_and_keeps_price_type():
    from pro.model.strategy import (
        StrategyStore, classic_periods, dumps_strategies, loads_strategies,
    )

    store = StrategyStore()
    store.add_province("浙江")
    assert store.add_group("浙江", "夏", [6, 7, 8], classic_periods())
    assert not store.add_group("浙江", "夏", [1, 2, 12], classic_periods())
    assert store.add_group("浙江", "冬", [1, 2, 12], classic_periods())
    assert not store.update_group("浙江", "冬", "夏", [1, 2, 12], classic_periods())

    store.add_province("江苏")
    bad = [{"start": 0, "end": 8, "type": "charge"},
           {"start": 7, "end": 10, "type": "discharge"}]
    with pytest.raises(ValueError):
        store.add_group("江苏", "坏", [1], bad)
    with pytest.raises(ValueError):
        store.add_group("江苏", "零时长", [1], [{"start": 5, "end": 5, "type": "charge"}])
    with pytest.raises(ValueError):
        store.add_group("江苏", "越界", [1], [{"start": 0, "end": 30, "type": "charge"}])

    priced = {"name": "带价", "months": [3],
              "periods": [{"start": 0, "end": 8, "type": "charge", "price_type": "valley"}]}
    assert loads_strategies(dumps_strategies({"浙江": [priced]})) == {"浙江": [priced]}


def test_import_builtin_rolls_back_partial_province_and_retries():
    from types import SimpleNamespace

    from pro_max.model.strategy import StrategyService

    class _Cfg:
        def __init__(self):
            self.cfg = {"price_strategies": {}}
            self.fail = True

        def provinces(self):
            return list(self.cfg["price_strategies"])

        def add_province(self, name):
            if name in self.cfg["price_strategies"]:
                return False
            self.cfg["price_strategies"][name] = {"type": "province", "groups": []}
            return True

        def delete_province(self, name):
            return self.cfg["price_strategies"].pop(name, None) is not None

        def add_group(self, province, name, months, periods):
            groups = self.cfg["price_strategies"][province]["groups"]
            if self.fail and groups:
                return False
            groups.append({"name": name, "months": list(months), "periods": list(periods)})
            return True

        def get_province_data(self, name):
            return self.cfg["price_strategies"].get(name, {})

        def get_province_groups(self, name):
            return self.cfg["price_strategies"].get(name, {}).get("groups", [])

    rules = SimpleNamespace(
        tariff_db={"测试省": {"periods": [
            ((1, 6), [(0, 8, "valley"), (8, 22, "flat")]),
            ((7, 12), [(0, 8, "valley"), (8, 22, "flat")]),
        ]}},
        period_type=SimpleNamespace(CHARGE="charge", DISCHARGE="discharge"),
    )
    cfg = _Cfg()
    svc = StrategyService(cfg, rules)
    r1 = svc.import_builtin()
    assert r1["imported"] == 0
    assert cfg.cfg["price_strategies"] == {}

    cfg.fail = False
    r2 = svc.import_builtin()
    assert r2["imported"] == 1
    assert "测试省" in cfg.cfg["price_strategies"]


# ── 第 8 轮（round8）：衰减口径 / simulation_apply 跨年与复制 ────────────────


def test_economic_summary_geometric_degradation_only_arbitrage():
    from pro_max.professional.economics import economic_summary
    from tests.test_audit_fix_promax_analysis import _model

    m = _model(days=30, province="浙江")
    out = economic_summary(m, annual_degradation=0.10, project_years=10, discount_rate=0.06)
    capcost = out["annual_om"] / 0.025
    arb = out["annual_arbitrage"] * (1 - 0.065)
    nondeg = out["demand_saving"] + out["capacity_revenue"]
    om = out["annual_om"]
    dep = capcost / 10
    cash = [-capcost]
    for y in range(1, 11):
        ratio = (1 - 0.10) ** (y - 1)       # 几何 (1−d)^(y−1)，原线性 1−d·y
        pre = arb * ratio + nondeg - om     # 需量/容量收益不随电池衰减
        cf = pre - max(0.0, pre - dep) * 0.25
        if out["replacement_year"] == y:
            cf -= capcost * 0.4
        if y == 10:
            cf += capcost * 0.05
        cash.append(cf)
    expected = sum(cf / (1.06 ** i) for i, cf in enumerate(cash))
    assert out["npv"] == pytest.approx(round(expected, 0), abs=1.0)


def test_simulation_apply_prefers_same_year_and_replaces_monthdata():
    from pro_max.professional.model import ProfessionalModel
    from pro_max.professional.simulation_apply import apply_simulation_configs
    from pro_max.professional.wiring import build_professional_services
    from tests.test_promax_simulation_apply import _group

    model = ProfessionalModel("A", build_professional_services())
    model.load([_group("2024-07", 100.0), _group("2025-07", 700.0), _group("2025-03", 50.0)],
               province="浙江",
               periods={"3": [{"type": "charge", "start": 0, "end": 6},
                              {"type": "discharge", "start": 16, "end": 22}]})
    model.recalculate()
    old_item = next(it for it in model.monthly_data.values() if str(it.month).endswith("2025-03"))
    changed = apply_simulation_configs(model, {2025: {3: {"src": "7月", "strategy": "平均曲线"}}})
    assert changed == 1
    new_item = next(it for it in model.monthly_data.values() if str(it.month).endswith("2025-03"))
    assert new_item is not old_item              # 不原地改共享 MonthData
    assert old_item.simulated is False           # 旧对象保持原样
    assert float(np.nanmean(new_item.load_array)) == 700.0   # 取 2025-07，不是 2024-07
    assert new_item.load_array.shape[0] == 31
    assert model.spaces == {}                    # invalidate 由 apply 自己调


# ── 第 9 轮（round9）：高级模式参数（可自定义工程/经济参数）──────────────────


def test_advanced_params_registry_and_ultraapi_override(tmp_path, monkeypatch):
    monkeypatch.setenv("LGM_ADVANCED_PARAMS_FILE", str(tmp_path / "adv_cfg.json"))
    from core import advanced_params as ap

    ap.reset_cache()
    try:
        assert ap.advanced_enabled() is False
        assert ap.get_param("CAP_PEAK_VALLEY_RATIO") == pytest.approx(0.70)
        assert ap.is_overridden("CAP_PEAK_VALLEY_RATIO") is False

        ap.set_advanced_enabled(True)
        ap.set_param("CAP_PEAK_VALLEY_RATIO", 0.5)
        assert ap.advanced_enabled() is True
        assert ap.is_overridden("CAP_PEAK_VALLEY_RATIO") is True
        assert ap.get_param("CAP_PEAK_VALLEY_RATIO") == pytest.approx(0.5)

        with pytest.raises(ap.AdvancedParamError):
            ap.set_param("CAP_PEAK_VALLEY_RATIO", 2.0)
        with pytest.raises(ap.AdvancedParamError):
            ap.set_param("CAP_PEAK_VALLEY_RATIO", float("nan"))
        with pytest.raises(ap.AdvancedParamError):
            ap.set_param("NO_SUCH_PARAM", 1.0)

        from pro_max.analysis._source import UltraAPI

        api = UltraAPI()
        assert api.CAP_PEAK_VALLEY_RATIO == pytest.approx(0.5)
        assert api.CAP_MIN_POWER_KW == pytest.approx(50.0)

        ap.set_advanced_enabled(False)
        assert ap.get_param("CAP_PEAK_VALLEY_RATIO") == pytest.approx(0.70)
        assert UltraAPI().CAP_PEAK_VALLEY_RATIO == pytest.approx(0.70)

        ap.set_advanced_enabled(True)
        assert ap.get_param("CAP_PEAK_VALLEY_RATIO") == pytest.approx(0.5)
        view = ap.params_view()
        names = {row["name"] for row in view}
        assert {"CAP_PEAK_VALLEY_RATIO", "ECON_VAT_RATE", "ECON_OM_RATE",
                "ECON_INCOME_TAX_RATE", "ECON_SALVAGE_RATE"} <= names
        row = next(r for r in view if r["name"] == "CAP_PEAK_VALLEY_RATIO")
        assert row["value"] == pytest.approx(0.5) and row["overridden"] is True

        ap.reset_param("CAP_PEAK_VALLEY_RATIO")
        assert ap.is_overridden("CAP_PEAK_VALLEY_RATIO") is False
        assert ap.get_param("CAP_PEAK_VALLEY_RATIO") == pytest.approx(0.70)
    finally:
        ap.reset_cache()


def test_advanced_params_economics_honours_vat_and_om_overrides(tmp_path, monkeypatch):
    monkeypatch.setenv("LGM_ADVANCED_PARAMS_FILE", str(tmp_path / "adv_cfg2.json"))
    from core import advanced_params as ap
    from pro_max.professional.economics import economic_summary
    from tests.test_audit_fix_promax_analysis import _model

    ap.reset_cache()
    try:
        m = _model(days=30, province="浙江")
        base = economic_summary(m)
        ap.set_advanced_enabled(True)
        ap.set_param("ECON_VAT_RATE", 0.20)
        higher_vat = economic_summary(m)
        assert higher_vat["annual_benefit"] < base["annual_benefit"]
        ap.set_param("ECON_OM_RATE", 0.05)
        higher_om = economic_summary(m)
        assert higher_om["npv"] < base["npv"]
    finally:
        ap.reset_cache()


def test_advanced_mode_bridge_and_settings_dialog_exposed():
    from pro_max.bridge.app import AppBridge

    for attr in ("advancedMode", "advancedParams", "setAdvancedMode",
                 "setAdvancedParam", "resetAdvancedParam", "resetAdvancedParams"):
        assert hasattr(AppBridge, attr), attr

    from pathlib import Path

    qml = (Path(__file__).resolve().parents[1] / "pro_max" / "qml" / "WorkbenchDialogs.qml").read_text(
        encoding="utf-8")
    for token in ("advancedDlg", "advancedParams", "setAdvancedParam",
                  "resetAdvancedParam", "advancedModeBox", "高级模式参数"):
        assert token in qml, token


def test_advanced_params_capacity_revenue_peak_duration_override(tmp_path, monkeypatch):
    monkeypatch.setenv("LGM_ADVANCED_PARAMS_FILE", str(tmp_path / "adv_cfg3.json"))
    from core import advanced_params as ap
    from pro_max.analysis.capacity_revenue import calc_capacity_revenue

    ap.reset_cache()
    try:
        base = calc_capacity_revenue(100.0, 2.0, province="浙江", storage_type="grid_side",
                                     project_year=2026)
        ap.set_advanced_enabled(True)
        ap.set_param("CAP_PEAK_DURATION_H", 2.0)
        over = calc_capacity_revenue(100.0, 2.0, province="浙江", storage_type="grid_side",
                                     project_year=2026)
        assert base["ratio"] == pytest.approx(2.0 / 5.0, abs=1e-3)
        assert over["ratio"] == pytest.approx(1.0)
        assert over["annual_revenue"] > base["annual_revenue"]
        names = {row["name"] for row in ap.params_view()}
        assert "CAP_PEAK_DURATION_H" in names
    finally:
        ap.reset_cache()


def test_advanced_params_milp_timeout_and_cache_limits(tmp_path, monkeypatch):
    monkeypatch.setenv("LGM_ADVANCED_PARAMS_FILE", str(tmp_path / "adv_cfg4.json"))
    from core import advanced_params as ap
    from pro_max.analysis import compute_cache as cc

    ap.reset_cache()
    try:
        ap.set_advanced_enabled(True)
        ap.set_param("MILP_TIMEOUT_S", 7)
        ap.set_param("COMPUTE_CACHE_MAX", 1)
        assert ap.get_param("MILP_TIMEOUT_S") == 7

        seen = {}

        class _FakeResult:
            def __init__(self, status="optimal", solve_time_s=0.0):
                self.status = status
                self.solve_time_s = solve_time_s

        class _FakeMilp:
            MilpResult = _FakeResult

            @staticmethod
            def solve_milp_capacity(df, config, dt=None, time_limit_s=None):
                seen["limit"] = time_limit_s
                return _FakeResult()

        monkeypatch.setattr(cc, "_milp_api", lambda: _FakeMilp)
        cc._run_milp_with_timeout(None, None)
        assert seen["limit"] == 7.0

        cc._invalidate_compute_cache()
        cc._get_or_compute("k1", "s", lambda: 1)
        cc._get_or_compute("k2", "s", lambda: 2)
        assert list(cc._compute_cache) == ["k2"]
    finally:
        ap.reset_cache()


def test_advanced_params_tariff_freshness_thresholds(tmp_path, monkeypatch):
    from datetime import datetime, timedelta

    monkeypatch.setenv("LGM_ADVANCED_PARAMS_FILE", str(tmp_path / "adv_cfg5.json"))
    from core import advanced_params as ap
    from pro_max.analysis import tariff

    ap.reset_cache()
    try:
        monkeypatch.setattr(
            tariff, "TARIFF_DB_LAST_UPDATED",
            (datetime.now() - timedelta(days=120)).strftime("%Y-%m-%d"))
        warned, stale, _ = tariff.check_tariff_db_freshness()
        assert (warned, stale) == (True, False)

        ap.set_advanced_enabled(True)
        ap.set_param("TARIFF_DB_STALE_DAYS", 100)
        warned2, stale2, msg2 = tariff.check_tariff_db_freshness()
        assert (warned2, stale2) == (True, True)
        assert "建议每" in msg2
    finally:
        ap.reset_cache()


def test_advanced_params_curve_fit_guardrails_and_pareto_assumptions(tmp_path, monkeypatch):
    monkeypatch.setenv("LGM_ADVANCED_PARAMS_FILE", str(tmp_path / "adv_cfg6.json"))
    from core import advanced_params as ap
    from pro_max.analysis import curve_fit

    ap.reset_cache()
    try:
        w = curve_fit._fit_guardrails("gmm", 10, {})
        assert any("最少需 15 天" in x for x in w)
        ap.set_advanced_enabled(True)
        ap.set_param("CURVE_MIN_DAYS_GMM", 3)
        w2 = curve_fit._fit_guardrails("gmm", 10, {})
        assert not any("最少需 15 天" in x for x in w2)

        import threading

        from pro_max.professional.actions import run_action
        from tests.test_audit_fix_promax_analysis import _model

        model = _model(days=30, province="浙江")
        base = run_action(model, "pareto", {}, lambda a, b: None, threading.Event())
        ap.set_param("PARETO_LIFECYCLE_YEARS", 1)
        over = run_action(model, "pareto", {}, lambda a, b: None, threading.Event())
        assert base["table"]["rows"][0][6] != over["table"]["rows"][0][6]
        assert "PARETO_LIFECYCLE_YEARS" in {r["name"] for r in ap.params_view()}
    finally:
        ap.reset_cache()


def test_demand_parse_time_min_validates_range():
    from pro_max.analysis.demand import _parse_time_min

    assert _parse_time_min("24:00") == 1440
    assert _parse_time_min("08:30") == 510
    for bad in ("24:15", "08:75", "25:00", "abc", "8"):
        with pytest.raises(ValueError):
            _parse_time_min(bad)


def test_solution_texts_use_years_finance_and_unit_capacity():
    from types import SimpleNamespace

    from pro_max.solution.contracts import Candidate
    from pro_max.solution.pipeline import _texts

    bill = SimpleNamespace(source="bill.xlsx", voltage="10kV", avg_price=0.7, account_no="A1", bill_count=1,
                           months=["2025-01"], category="工业", market_attr="市场化",
                           annual_kwh=100000.0, annual_amount=70000.0,
                           max_demand_kw=500.0, account_name="X")
    load = SimpleNamespace(
        source="load.xlsx",
        time_labels=[f"2025-01-01 {h:02d}:00" for h in range(24)],
        load_array=[300.0] * 24, interval_min=60,
        days=30, points=24, peak_kw=500.0, months=["2025-01"], avg_kw=300.0, load_rate=0.6,
        kwh_buy=100000.0, kwh_sell=0.0)
    ctx = {"bill": bill, "load": load, "province": "浙江", "shave_kw": 300.0}
    chosen = Candidate(units=5, kw=625.0, kwh=1305.0, epc=1000000.0, model_name="m",
                       year1=200000.0, total10y=1800000.0, payback=4.5, feasible=True,
                       demand_saving=10000.0)
    model = SimpleNamespace(price_sharp=1.2, price_peak=1.0, price_flat=0.6, price_valley=0.3,
                            name="m", demand_fee=30.0, kwh_per_unit=261.0, cycles=[],
                            dod=0.9, run_days=330, sheet=None, epc_per_wh=1.0,
                            charge_eff=0.94, discharge_eff=0.94, summer_days=92,
                            fade=[0.95] * 15)
    fin = {"years": 12, "total_net": 1500000.0, "payback": 6.2}
    t = _texts(ctx, chosen, model, 300.0, params={"years": 12}, finance=fin)
    assert "12 年累计收益约 150.0 万元" in t["conclusion"]
    assert "回本期约 6.2 年" in t["conclusion"]
    assert "125kW/261kWh" in t["prelim"]
    assert "261.248" not in t["prelim"] + t["conclusion"] + t["equipment_intro"]

    from pro_max.solution.pipeline import _assumption_lines

    params = {"years": 12, "discount_rate": 0.06, "om_rate": 0.01, "residual_rate": 0.05}
    joined = "\n".join(_assumption_lines(ctx, chosen, model, params))
    assert "第 12 年" in joined
    assert "125kW/261kWh" in joined


def test_solution_build_profile_uses_province_tou_when_given():
    from datetime import datetime, timedelta

    from pro_max.solution.load_profile import build_profile

    start = datetime(2025, 7, 1, 0, 0)
    times = [start + timedelta(minutes=15 * i) for i in range(96)]
    power = [100.0] * 96
    fj = build_profile(times, power)
    zj = build_profile(times, power, province="浙江")
    assert fj.tou_kwh != zj.tou_kwh          # 原一律用福建窗口；现在浙江按本省 TOU 分桶
    assert sum(zj.tou_kwh.values()) == pytest.approx(sum(fj.tou_kwh.values()))
    # 浙江 7 月 20-22 时是尖峰：全天 400 kWh 里 sharp 应 >0
    assert zj.tou_kwh["sharp"] > 0


def test_solution_candidate_cashflow_matches_financial_summary():
    from pathlib import Path

    from pro_max.solution.finance_model import financial_summary
    from pro_max.solution.province.loader import load_province_models
    from pro_max.solution.revenue import calc_candidate

    root = Path(__file__).resolve().parents[1]
    models = load_province_models(
        str(root / "pro_max" / "solution" / "province" / "templates" / "储能收益测算-福建.xlsx"))
    m25 = models[0]
    params = {"years": 12, "om_rate": 0.012, "residual_rate": 0.05}
    c = calc_candidate(m25, 5, params=params)
    fin = financial_summary(c, m25, params)
    assert c.total10y == pytest.approx(fin["total_net"], abs=1.0)
    assert c.payback == pytest.approx(fin["payback"], abs=0.01)
    assert len(c.yearly) == 12
    c5 = calc_candidate(m25, 5, params={"years": 5})
    assert c5.total10y < c.total10y

    src_docs = (root / "pro_max" / "solution" / "docs.py").read_text(encoding="utf-8")
    src_xlsx = (root / "pro_max" / "solution" / "export_xlsx.py").read_text(encoding="utf-8")
    assert 'f"{_years} 年收益 (元)"' in src_docs
    assert 'f"{_years}年收益(元)"' in src_xlsx
    assert 'f"{years}年收益(元)"' in src_xlsx


def test_econ_rainflow_annual_cycles_counts_full_cycles():
    from types import SimpleNamespace

    from pro_max.professional.economics import _rainflow_annual_cycles

    flat = {"m": SimpleNamespace(charge=[np.array([95.0, 95.0])],
                                 discharge=[np.array([95.0, 95.0])])}
    assert _rainflow_annual_cycles(flat, 100.0, 0.95) == pytest.approx(365.0)
    wave = {"m": SimpleNamespace(charge=[np.array([95.0, 0.0, 95.0, 0.0])],
                                  discharge=[np.array([95.0, 0.0, 95.0, 0.0])])}
    assert _rainflow_annual_cycles(wave, 100.0, 0.95) == pytest.approx(182.5)


def test_optimizer_metrics_share_one_cashflow(monkeypatch):
    from pro_max.analysis.optimizer import StorageOptimizer

    load = np.full((2, 24), 500.0)
    opt = StorageOptimizer(load, [f"{h:02d}:00" for h in range(24)],
                           ["2026-01-01", "2026-02-01"])
    monkeypatch.setattr(opt, "_dispatch", lambda p, c: (100.0, 90.0, 0.0))
    r = opt._evaluate(200, 400)
    inv = float(r["investment"])
    net = float(r["annual_net"])
    cfs = [-inv] + [net] * 9 + [net + inv * 0.1]   # 10 年 + 末年残值 10%
    npv = sum(cf / (1.06 ** i) for i, cf in enumerate(cfs))
    assert r["npv"] == pytest.approx(round(npv), abs=2)
    assert r["total_profit"] == pytest.approx(round(sum(cfs)), abs=2)
    assert r["irr"] is not None
    irr = r["irr"] / 100.0
    # IRR 保留 1 位小数 → 折回 NPV 有残差，按投资的 1% 容差
    assert abs(sum(cf / ((1 + irr) ** i) for i, cf in enumerate(cfs))) < inv * 0.01
    assert 0 < r["payback"] <= 10
    assert "simple_roi" in r


def test_extensions_soc_sim_limits_respect_efficiency():
    from pro_max.analysis.extensions import _simulate_soc_for_rainflow

    labels = [f"{h:02d}:{m * 15:02d}" for h in range(24) for m in range(4)]
    arr = np.zeros((1, 96))
    dis = _simulate_soc_for_rainflow(
        arr, labels, [{"start": 0, "end": 24, "type": "discharge"}], 100.0, 250.0, efficiency=0.90)
    assert dis.min() >= 0.05 - 1e-12 and dis.max() <= 0.95 + 1e-12
    assert dis[0] == pytest.approx(0.05)          # 放电到 soc_min 即停，不越过
    assert dis[-1] == pytest.approx(0.05)
    ch = _simulate_soc_for_rainflow(
        arr, labels, [{"start": 0, "end": 24, "type": "charge"}], 100.0, 250.0, efficiency=0.90)
    assert ch.max() <= 0.95 + 1e-12
    assert ch[-1] == pytest.approx(0.95)


def test_system_efficiency_roundtrip_shared_between_pro_and_promax():
    import math

    from pro.model.professional import combined_factor
    from pro_max.professional.services import ProfessionalServices

    assert combined_factor(95, 93) == pytest.approx(0.95 * math.sqrt(0.93))
    svc = ProfessionalServices()
    assert svc.charge_efficiency == pytest.approx(math.sqrt(0.93))
    assert svc.discharge_efficiency == pytest.approx(math.sqrt(0.93))
    assert svc.charge_efficiency * svc.discharge_efficiency == pytest.approx(0.93)
    # 同一 DOD/系统效率下 Pro 可搬系数 == ProMax 放电上限系数（容量×DOD×单边）
    assert combined_factor(95, 93) == pytest.approx(0.95 * svc.discharge_efficiency)


def test_loadsim_calibrates_mean_to_avg_power_and_can_disable():
    from services import loadsim

    cfg = {"industry": "农业排灌", "avg_power_kw": 500.0, "n_days": 60,
           "n_points": 48, "noise_std": 0.05}
    out = loadsim.generate_load_profile(dict(cfg), seed=7)
    assert float(np.mean(out["load_array"])) == pytest.approx(500.0, abs=1e-6)

    raw = loadsim.generate_load_profile(dict(cfg, calibrate_mean=False), seed=7)
    assert abs(float(np.mean(raw["load_array"])) - 500.0) > 1.0   # 旧口径均值偏离 avg_power_kw


def test_advanced_params_wire_forecast_demand_and_pro_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("LGM_ADVANCED_PARAMS_FILE", str(tmp_path / "adv_cfg7.json"))
    from core import advanced_params as ap

    ap.reset_cache()
    try:
        from pro.model import professional_ports as ports
        from pro_max.analysis.demand import DemandConfig
        from pro_max.analysis.forecast import ForecastConfig

        fc = ForecastConfig()
        assert (fc.horizon_hours, fc.history_days, fc.freq_minutes) == (168, 60, 15)
        assert DemandConfig().window_minutes == 15
        assert ports.defaults() == (95, 93)

        ap.set_advanced_enabled(True)
        ap.set_param("FORECAST_HORIZON_HOURS", 240)
        ap.set_param("FORECAST_HISTORY_DAYS", 90)
        ap.set_param("FORECAST_FREQ_MINUTES", 30)
        ap.set_param("DEMAND_WINDOW_MINUTES", 30)
        ap.set_param("PRO_DOD_PCT", 90)
        ap.set_param("PRO_SYS_EFF_PCT", 95)

        fc2 = ForecastConfig()
        assert (fc2.horizon_hours, fc2.history_days, fc2.freq_minutes) == (240, 90, 30)
        assert DemandConfig().window_minutes == 30
        assert ports.defaults() == (90, 95)
        names = {r["name"] for r in ap.params_view()}
        assert {"FORECAST_HORIZON_HOURS", "DEMAND_WINDOW_MINUTES", "PRO_SYS_EFF_PCT"} <= names
    finally:
        ap.reset_cache()


def test_eff_convention_coexists_rte_and_oneway(tmp_path, monkeypatch):
    monkeypatch.setenv("LGM_ADVANCED_PARAMS_FILE", str(tmp_path / "adv_conv.json"))
    from core import advanced_params as ap
    from pro.model.professional import combined_factor
    from pro_max.professional.services import ProfessionalServices

    ap.reset_cache()
    try:
        assert ap.get_eff_convention() == "rte"
        assert combined_factor(95, 93) == pytest.approx(0.95 * 0.93 ** 0.5)
        assert ProfessionalServices().charge_efficiency == pytest.approx(0.93 ** 0.5)

        ap.set_eff_convention("oneway")
        assert ap.get_eff_convention() == "oneway"
        assert combined_factor(95, 93) == pytest.approx(0.8835)
        svc = ProfessionalServices()
        assert svc.charge_efficiency == pytest.approx(0.93)
        assert svc.discharge_efficiency == pytest.approx(0.93)
        assert svc.charge_efficiency ** 2 == pytest.approx(0.93 ** 2)

        ap.set_eff_convention("rte")
        assert ap.get_eff_convention() == "rte"
        assert combined_factor(95, 93) == pytest.approx(0.95 * 0.93 ** 0.5)

        from pro_max.bridge.app import AppBridge
        assert hasattr(AppBridge, "effConvention") and hasattr(AppBridge, "setEffConvention")
    finally:
        ap.set_eff_convention("rte")
        ap.reset_cache()
