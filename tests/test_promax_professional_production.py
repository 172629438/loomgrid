# -*- coding: utf-8 -*-
"""2026-12-26 深对比审计：ProfessionalServices 生产装配（adapters 接线）。

此前 `pro_max/bridge/preview.py::_build_professional_services` 只给 segment_periods /
segmented_spaces → actions 为空 → ProfessionalWindow 里「综合诊断 / 调度仿真 / 预测 /
MPC / Monte Carlo」全报「尚未接入分析服务」。本文件直测生产装配本身（不注入 fake）。
"""
from __future__ import annotations

import threading

import numpy as np

from pro_max.professional.model import ProfessionalModel, SourceGroup
from pro_max.professional.wiring import build_professional_services


def _group():
    loads = np.tile(np.linspace(100.0, 400.0, 96), (2, 1))
    times = ["%02d:%02d" % (i // 4, (i % 4) * 15) for i in range(96)]
    return SourceGroup(
        index=0,
        asset="A001",
        month="2025-01",
        billing={"value": 500},
        multiplier=1.0,
        data={
            "load_array": loads,
            "time_labels": times,
            "date_labels": ["2025-01-01", "2025-01-02"],
        },
    )


def _model():
    services = build_professional_services()
    model = ProfessionalModel("A", services)
    model.load(
        [_group()],
        province="浙江",
        periods={
            "1": [
                {"type": "charge", "start": 0, "end": 6},
                {"type": "discharge", "start": 16, "end": 22},
            ]
        },
    )
    model.recalculate()
    return model


def test_production_services_wiring():
    s = build_professional_services()
    for name in ("diagnose", "margin", "dispatch", "forecast", "mpc", "monteCarlo"):
        assert name in s.actions, name
    assert s.fitted_curves is not None
    assert s.tariff_prices is not None
    assert s.diagnostic_summary is not None
    assert s.demand_summary is not None
    assert s.tariff_prices("浙江") == (1.16, 0.28)


def test_dispatch_action_end_to_end():
    from pro_max.professional.actions import run_action

    model = _model()
    result = run_action(model, "dispatch", {}, lambda a, b: None, threading.Event())
    assert result["title"] == "调度仿真"
    assert "月均充电量" in result["text"]


def test_demand_summary_on_production_model():
    model = _model()
    out = model.services.demand_summary(model)
    assert out["max_demand"] > 0
    assert any(str(k).endswith("2025-01") for k in out["months"])


def test_economic_summary_end_to_end():
    """G-02：economic_summary（Ultra calc_economic_summary 移植）接上后 update_economics 能跑。"""
    model = _model()
    out = model.update_economics()
    for key in ("annual_arbitrage", "demand_saving", "annual_benefit", "npv",
                "irr", "payback_years", "reducible_kw", "annual_cycles"):
        assert key in out, key
    assert model.economics == out
    assert out["irr_risk"] in (True, False)


def test_economic_summary_overrides():
    model = _model()
    a = model.services.economic_summary(model)
    b = model.services.economic_summary(model, system_cost_per_kwh=500.0)
    assert b["system_cost"] < a["system_cost"]


def test_calc_capacity_revenue_grid_side_only():
    from pro_max.analysis.capacity_revenue import calc_capacity_revenue

    assert calc_capacity_revenue(100, 2) ["applicable"] is False
    r = calc_capacity_revenue(100, 5, province="浙江", storage_type="grid_side")
    assert r["applicable"] is True
    assert r["annual_revenue"] > 0


def test_pv_algorithm_wired():
    """G-03：PV 算法体系迁入并接上（pv_output + pv_cities + 省→城）。"""
    s = build_professional_services()
    assert s.pv_output is not None
    assert len(s.pv_cities) > 10
    assert s.province_default_city
    result = s.pv_output("上海", 7, 100.0, 0.8, 0)
    assert result["power_kw"] and result["daily_kwh"] > 0


def test_apply_pv_end_to_end():
    model = _model()
    model.options.update({"pv_capacity": 100.0, "pv_city": "上海", "pv_algorithm": 0})
    model.apply_pv()
    assert model.pv_profile
    assert model.pv_metadata.get("total_kwh", 0) > 0


def test_extra_actions_run():
    """G-05 续：sensitivity / peakCompare / cycle 三个 adapter 能跑。"""
    from pro_max.professional.actions import run_action

    model = _model()
    for name in ("sensitivity", "peakCompare", "cycle"):
        res = run_action(model, name, {}, lambda a, b: None, threading.Event())
        assert res.get("title"), name
        assert res.get("text"), name


def test_tariff_prices_unknown_province_is_none():
    s = build_professional_services()
    assert s.tariff_prices("不存在的省") is None


def test_extra_actions_batch_a(tmp_path):
    """G-05 续二：demandReduction / algorithmCompare / scenarioCompare / htmlReport。"""
    from pro_max.professional.actions import run_action

    model = _model()
    for name in ("demandReduction", "algorithmCompare", "scenarioCompare"):
        res = run_action(model, name, {}, lambda a, b: None, threading.Event())
        assert res.get("title"), name
        assert res.get("text"), name

    res = run_action(
        model, "htmlReport", {"output_dir": str(tmp_path)},
        lambda a, b: None, threading.Event(),
    )
    assert res["title"] == "HTML专业报告"
    assert "已生成" in res["text"]
    files = list(tmp_path.glob("*.html"))
    assert files and files[0].stat().st_size > 1000


def test_extra_actions_batch_b():
    """G-05 续三：optimization / simulation / pareto / milp。"""
    from pro_max.professional.actions import run_action

    model = _model()
    for name in ("optimization", "simulation", "pareto"):
        res = run_action(model, name, {}, lambda a, b: None, threading.Event())
        assert res.get("title"), name
        assert res.get("text"), name

    res = run_action(model, "milp", {}, lambda a, b: None, threading.Event())
    assert res["status"] in ("optimal", "feasible")
    assert res.get("title") == "MILP精准规划"
    assert res.get("text")
    # v0.6.1：MILP 允许选 0 台（亏损项目不再被迫装 1 台）。
    # 本用例的 2 天数据在年化口径下不盈利，solver 选 0 台是正确结果。
    assert model.options.config_capacity >= 0


def test_extra_actions_batch_c(tmp_path):
    """G-05 续四：battery / deviceCompare / pvFeedback / importPv。"""
    import csv as _csv

    from pro_max.professional.actions import run_action

    model = _model()
    for name in ("battery", "deviceCompare", "pvFeedback"):
        res = run_action(model, name, {}, lambda a, b: None, threading.Event())
        assert res.get("title"), name
        assert res.get("text"), name

    # 无 path → 说明文本（不抛错）
    res = run_action(model, "importPv", {}, lambda a, b: None, threading.Event())
    assert res.get("title") == "导入光伏数据"
    assert "路径" in res["text"]

    # 有 path（日期列 + 96 点数值）→ 导入并设置 pv_profile
    csv_path = tmp_path / "pv.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        w = _csv.writer(fh)
        w.writerow(["日期"] + ["t%d" % i for i in range(96)])
        w.writerow(["2025-01-01"] + [50.0] * 96)
        w.writerow(["2025-01-02"] + [50.0] * 96)
    res = run_action(
        model, "importPv", {"path": str(csv_path)}, lambda a, b: None, threading.Event()
    )
    assert res.get("title") == "导入光伏数据"
    assert "已导入" in res["text"]
    assert model.pv_profile


def _qml_action_names():
    """ProfessionalWindow.qml 里触发 action 的三种写法：actionName / win.run / bridge.runAction。"""
    import re
    from pathlib import Path

    qml = (
        Path(__file__).resolve().parents[1] / "pro_max" / "qml" / "ProfessionalWindow.qml"
    ).read_text(encoding="utf-8")
    names = set(re.findall(r'actionName:\s*"([^"]+)"', qml))
    names |= set(re.findall(r'win\.run\("([^"]+)"\)', qml))
    names |= set(re.findall(r'bridge\.runAction\(\s*"([^"]+)"', qml))
    # importPv 改走 bridge.importPvMatch（FileDialog → PVMonthMatchDialog）
    if "bridge.importPvMatch(" in qml:
        names.add("importPv")
    return names


def test_all_qml_actions_available():
    """G-05 收尾：ProfessionalWindow 用到的 action 全部可解析（24 个 actionName + importPrice = 25）。"""
    names = _qml_action_names()

    services = build_professional_services()
    builtin = {"stress", "settlement", "heatmap"}
    missing = sorted(n for n in names if n not in services.actions and n not in builtin)

    assert not missing, missing
    assert len(names) == 25, sorted(names)
    # importPv / importPrice 走 FileDialog（bridge.runAction），也一样要能解析
    assert "importPv" in names and "importPrice" in names


def test_rainflow_annual_cycles_helper():
    """G-0x：economic_summary 的 rainflow 循环修正（从 daily_cycles*365 口径升级）。"""
    from types import SimpleNamespace

    from pro_max.professional.economics import _rainflow_annual_cycles

    # v3.2.31fix: 恒定每日满充满放 95 kWh（cap·dod=95）→ 每天 1 次等效满循环 → 365 次/年（原返回 0）
    flat = {"m": SimpleNamespace(charge=[np.array([95.0, 95.0])],
                                 discharge=[np.array([95.0, 95.0])])}
    assert abs(_rainflow_annual_cycles(flat, 100.0, 0.95) - 365.0) < 1e-6

    # 起伏深度 → efc > 0 → 年等效循环 > 0
    wave = {"m": SimpleNamespace(charge=[np.array([95.0, 0.0, 95.0, 0.0])],
                                  discharge=[np.array([95.0, 0.0, 95.0, 0.0])])}
    out = _rainflow_annual_cycles(wave, 100.0, 0.95)
    assert out > 0

    # 没有空间数据 → 0
    assert _rainflow_annual_cycles({}, 100.0, 0.95) == 0.0


def test_all_actions_end_to_end(tmp_path):
    """全部 action 经 run_action 跑通（dict 且 title/text 非空）—— 含 G-01 的 6 个老 adapter。"""
    from pro_max.professional.actions import run_action

    names = _qml_action_names()

    model = _model()
    for name in sorted(names):
        payload = {"output_dir": str(tmp_path)} if name == "htmlReport" else {}
        res = run_action(model, name, payload, lambda a, b: None, threading.Event())
        assert isinstance(res, dict), name
        assert res.get("title"), name
        assert res.get("text"), name


def test_import_pv_accepts_url_payload(tmp_path):
    """importPv 的 payload 既可以 path 也可以是 FileDialog 给的 file:// URL。"""
    from pro_max.professional.actions_extended import _payload_path

    p = tmp_path / "a b.csv"
    p.write_text("x", encoding="utf-8")
    url = "file:///" + p.as_posix().replace(" ", "%20")

    assert _payload_path({"url": url}) == p.as_posix()
    assert _payload_path({"path": str(p)}) == str(p)
    assert _payload_path({}) == ""


def test_import_price_action(tmp_path):
    """importPrice：FileDialog 选 csv → tariff.import_market_prices → 写入 live PROVINCE_TARIFF_DB。"""
    from pro_max.analysis.tariff import PROVINCE_TARIFF_DB
    from pro_max.professional.actions import run_action

    model = _model()
    csv_path = tmp_path / "prices.csv"
    csv_path.write_text(
        "province,peak,valley,flat,mode\n测试省ZZ,1.00,0.30,0.60,两充两放\n",
        encoding="utf-8",
    )

    try:
        res = run_action(
            model, "importPrice", {"path": str(csv_path)}, lambda a, b: None, threading.Event()
        )
        assert res["title"] == "导入市场化电价"
        assert "已导入" in res["text"]
        assert "测试省ZZ" in PROVINCE_TARIFF_DB
        # 导入后 services.tariff_prices 要能读到新值（读的是 live 副本）
        assert model.services.tariff_prices("测试省ZZ") == (1.0, 0.3)
    finally:
        PROVINCE_TARIFF_DB.pop("测试省ZZ", None)


def test_monte_carlo_end_to_end():
    """Monte Carlo 端到端（G-01 期绑的 adapter）—— 返回 dict，title/text 有实质内容。"""
    from pro_max.professional.actions import run_action

    model = _model()
    res = run_action(model, "monteCarlo", {}, lambda a, b: None, threading.Event())
    assert res["title"] == "Monte Carlo风险分析"
    assert "模拟次数" in res["text"]


def test_diagnostic_summary_end_to_end():
    """diagnostic_summary 端到端：返回 diagnose 报告（summary / load_quality / economics / recommendation）。"""
    model = _model()
    out = model.services.diagnostic_summary(model)
    assert isinstance(out, dict) and out
    for key in ("summary", "load_quality", "economics", "recommendation"):
        assert key in out, key
    assert out["summary"]


def test_diagnostic_summary_is_cached():
    """_diagnostic_summary 走 compute_cache._get_or_compute —— 同一数据第二次是同一对象（缓存命中）。"""
    model = _model()
    a = model.services.diagnostic_summary(model)
    b = model.services.diagnostic_summary(model)
    assert a is b


def test_economic_summary_uses_rainflow_when_larger(monkeypatch):
    """rainflow 的 rf_annual 大于 daily_cycles×365 时，annual_cycles 取 rf（整合断言）。"""
    from pro_max.professional import economics as eco

    model = _model()
    monkeypatch.setattr(eco, "_rainflow_annual_cycles", lambda *a, **k: 99999.0)
    out = model.services.economic_summary(model)
    assert out["annual_cycles"] == 99999


def test_apply_pv_match_sets_pv_profile():
    """G-13：PVMonthMatchDialog confirm 的映射 → apply_pv_match → set_pv_profile。"""
    from pro_max.professional.actions_extended import apply_pv_match

    model = _model()
    dates = ["2025-01-01", "2025-01-02"]
    values = np.full((2, 96), 60.0)
    n = apply_pv_match(model, dates, values, {"A001|2025-01": "2025-01"})
    assert n == 1
    assert model.pv_profile
    assert apply_pv_match(model, dates, values, {}) == 0
