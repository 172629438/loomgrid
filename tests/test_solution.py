# -*- coding: utf-8 -*-
"""「一键方案」业务线（Pro Max 独占）回归：电费单解析 / 负荷识别 / 省模型 / 选型 / 生成 PPTX。"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "solution"
BILL = FIX / "bill.pdf"
LOAD = FIX / "load.xlsx"
MODEL_XLSX = ROOT / "pro_max" / "solution" / "province" / "templates" / "储能收益测算-福建.xlsx"
SUMMARY_XLSX = FIX / "bill_summary.xlsx"


def _need_fixtures():
    if not BILL.is_file() or not LOAD.is_file():
        pytest.skip("缺少 solution 测试夹具")


def test_bill_pdf_parses_35_bills_into_12_months():
    _need_fixtures()
    from pro_max.solution.bill_pdf import parse_bill_pdf

    b = parse_bill_pdf(str(BILL))
    assert b.bill_count == 35
    assert len(b.months) == 12
    assert b.account_no == "3550001267949"
    assert b.account_name == "厦门联星工业有限公司"
    assert "大工业" in b.category
    assert "10kV" in b.voltage
    assert b.province == "福建"
    assert b.meter_no == "010152081371"
    assert abs(b.annual_kwh - 5272258) <= 1
    assert abs(b.annual_amount - 3732511.78) <= 1
    assert abs(b.max_demand_kw - 1948) <= 1
    assert abs(b.avg_price - 3732511.78 / 5272258) < 0.001
    assert b.months[0].month == "2025-10"
    assert b.months[-1].month == "2026-09"


def test_load_xlsx_parses_15min_profile():
    _need_fixtures()
    from pro_max.solution.load_input import parse_load_xlsx
    from pro_max.solution.load_profile import build_profile

    times, power, meta = parse_load_xlsx(str(LOAD))
    prof = build_profile(times, power, source=str(LOAD), meter_no=str(meta.get("meter_no") or ""))
    assert prof.points == 35038
    assert prof.days == 365
    assert prof.missing_points == 2
    assert prof.interval_min == 15
    assert abs(prof.kwh_buy - 5265552) < 2
    assert abs(prof.kwh_sell - 462999) < 2
    assert abs(prof.peak_kw - 1977.0) < 0.01
    assert abs(prof.min_kw + 1903.2) < 0.01
    assert len(prof.months) == 12
    assert prof.tou_kwh and sum(prof.tou_kwh.values()) > 0


def test_province_model_loader_and_revenue_anchor():
    from pro_max.solution.province.loader import load_province_models
    from pro_max.solution.revenue import calc_candidate

    models = load_province_models(str(MODEL_XLSX))
    assert [m.name for m in models] == ["2.5充放", "1.5充放"]
    m25, m15 = models
    assert abs(m25.dod - 0.95) < 1e-9
    assert abs(m25.kwh_per_unit - 261.0) < 1e-6 and m25.base_units == 5
    assert abs(m25.demand_saving - 144000.0) < 1
    assert abs(m25.price_peak - 0.8519) < 1e-6
    assert m25.summer_days == 80 and m15.summer_days == 83

    c25 = calc_candidate(m25, 5)
    assert abs(c25.total10y - 3088420.35) < 1
    assert abs(c25.year1 - 214682.53) < 0.01
    assert abs(c25.epc - 926550.0) < 1
    c15 = calc_candidate(m15, 2)
    assert abs(c15.total10y - 587454.72) < 1
    assert abs(c15.year1 - 73302.90) < 0.01


def test_sizing_enumerates_candidates_and_recommends():
    from pro_max.solution.province.loader import load_province_models
    from pro_max.solution.sizing import enumerate_candidates, recommend
    from pro_max.solution.contracts import LoadProfile

    models = load_province_models(str(MODEL_XLSX))
    cands = enumerate_candidates(models, LoadProfile(peak_kw=1977.0))
    assert len(cands) >= 10
    assert any(c.units == 5 and c.model_name == "2.5充放" for c in cands)
    rec = recommend(cands)
    assert rec is not None and rec.feasible
    assert rec.payback <= 10


def test_pipeline_generates_pptx_xlsx_json_curves(tmp_path):
    _need_fixtures()
    from pro_max.solution.pipeline import analyze_inputs, generate_solution

    ctx = analyze_inputs(str(BILL), str(LOAD))
    assert ctx["province"] == "福建"
    out = generate_solution(ctx, str(tmp_path), units=5,
                            project_name="厦门市集美区厦门联星工业园")
    assert out["units"] == 5 and out["kw"] == 625 and out["kwh"] == 1305
    assert out["out_dir"] == str(tmp_path)
    assert abs(out["total10y"] - 3088420.35) < 1
    from pathlib import Path as _P
    assert _P(out["pptx"]).is_file()
    assert _P(out["xlsx"]).is_file()
    assert _P(out["json"]).is_file()
    assert len(out["curves"]) == 12 and len(out["curve_pairs"]) == 6

    from pptx import Presentation
    prs = Presentation(out["pptx"])
    assert len(prs.slides) == 35  # 29 母版页 + 6 张追加动态页（财务/敏感性/数据校核/商务/接入校核/假设）
    texts = []
    for sh in prs.slides[0].shapes:
        if sh.has_text_frame:
            texts.append(sh.text_frame.text)
    assert "厦门市集美区厦门联星工业园" in texts
    assert any("0.625MW/1.305MWh" in t for t in texts)

    # p15 设备清单数量列 = 5
    tb15 = next(sh.table for sh in prs.slides[14].shapes if getattr(sh, "has_table", False))
    assert tb15.cell(1, 3).text.strip() == "5"
    # p20 10 年收益表
    tb20 = next(sh.table for sh in prs.slides[19].shapes if getattr(sh, "has_table", False))
    assert tb20.cell(11, 2).text.strip() == "3088420"
    assert tb20.cell(1, 1).text.strip() == "0.95"
    # p7–p12 标题里的旧表号已换成电费单主表号
    title7 = next(sh.text_frame.text for sh in prs.slides[6].shapes
                  if sh.has_text_frame and "表号" in sh.text_frame.text)
    assert "010152081371" in title7
    p5 = " ".join(sh.text_frame.text for sh in prs.slides[4].shapes if sh.has_text_frame)
    assert "0.7311" in p5 and "0.9107" in p5, p5
    import json

    with open(out["json"], encoding="utf-8") as fh:
        facts = json.load(fh)
    assert facts["project_name"] == "厦门市集美区厦门联星工业园"
    assert facts["chosen"]["units"] == 5 and facts["chosen"]["model_name"] == "2.5充放"


def test_bill_xlsx_fallback_matches_pdf_totals():
    if not SUMMARY_XLSX.is_file():
        pytest.skip("缺少电费汇总 xlsx 夹具")
    _need_fixtures()
    from pro_max.solution.bill_xlsx import parse_bill_xlsx

    b = parse_bill_xlsx(str(SUMMARY_XLSX))
    assert b.bill_count == 35 and len(b.months) == 12
    assert b.account_no == "3550001267949"
    assert b.account_name == "厦门联星工业有限公司"
    assert "大工业" in b.category and "10kV" in b.voltage
    assert abs(b.annual_kwh - 5272258) <= 1
    assert abs(b.annual_amount - 3732511.78) <= 1
    assert abs(b.max_demand_kw - 1948) <= 1
    assert abs(b.avg_price - 0.708) < 0.001
    assert b.bills[0].start == "2025-10-01" and b.bills[0].demand_kw > 0
    assert abs(sum(m.biz_amount for m in b.months) - 2600465.55) < 1
    assert abs(sum(m.res_amount for m in b.months) - 1150903.73) < 1

    # 管线：电费汇总 xlsx + 负荷 + 指定省份（xlsx 地址不带省名）→ 30 个候选
    from pro_max.solution.pipeline import analyze_inputs

    ctx = analyze_inputs(str(SUMMARY_XLSX), str(LOAD), province="福建")
    assert ctx["province"] == "福建" and len(ctx["candidates"]) == 30
    assert ctx["recommended"] is not None


def test_load_xlsx_generic_long_and_wide(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    from datetime import datetime, timedelta

    from pro_max.solution.load_input import LoadXlsxError, parse_load_xlsx

    # 长表：表头只有「时间」「负荷(kW)」
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "负荷"
    ws.append(["时间", "负荷(kW)"])
    t0 = datetime(2025, 1, 1, 0, 15)
    for i in range(16):
        ws.append([t0 + timedelta(minutes=15 * i), 500 + i])
    p_long = tmp_path / "long.xlsx"
    wb.save(p_long)
    times, power, meta = parse_load_xlsx(str(p_long))
    assert len(times) == 16 and meta["format"] == "long" and power[0] == 500

    # 宽表：日期 × 时刻列（一行一天）
    wb2 = openpyxl.Workbook()
    ws2 = wb2.active
    ws2.title = "表1"
    cols = ["00:00", "00:15", "00:30", "00:45", "01:00", "01:15", "01:30", "01:45"]
    ws2.append(["日期"] + cols)
    ws2.append([datetime(2025, 3, 1)] + [100.0 + i for i in range(8)])
    p_wide = tmp_path / "wide.xlsx"
    wb2.save(p_wide)
    times, power, meta = parse_load_xlsx(str(p_wide))
    assert meta["format"] == "wide" and len(times) == 8
    assert times[0] == datetime(2025, 3, 1, 0, 15)
    assert times[-1] == datetime(2025, 3, 1, 2, 0)
    assert power[0] == 100.0

    # 完全不认识的表 → LoadXlsxError
    wb3 = openpyxl.Workbook()
    ws3 = wb3.active
    ws3.append(["口号", "备注"])
    ws3.append(["a", "b"])
    p_bad = tmp_path / "bad.xlsx"
    wb3.save(p_bad)
    with pytest.raises(LoadXlsxError):
        parse_load_xlsx(str(p_bad))


def test_generate_other_model_rewrites_strategy(tmp_path):
    _need_fixtures()
    from pro_max.solution.pipeline import analyze_inputs, generate_solution

    ctx = analyze_inputs(str(BILL), str(LOAD))
    out = generate_solution(ctx, str(tmp_path), units=2, model_name="1.5充放", project_name="策略测试")
    assert out["model_name"] == "1.5充放" and out["units"] == 2

    from pptx import Presentation

    prs = Presentation(out["pptx"])
    texts = [sh.text_frame.text for sh in prs.slides[17].shapes if sh.has_text_frame]
    assert any("每天进行1.5次充放电循环" in x for x in texts), texts
    assert any("「峰光」" in x for x in texts), texts
    assert any("1.5充放" in x and "备注" in x for x in texts), texts
    assert not any("在第一个谷段" in x for x in texts), texts
    title7 = next(sh.text_frame.text for sh in prs.slides[6].shapes
                  if sh.has_text_frame and "表号" in sh.text_frame.text)
    assert "010152081371" in title7
    p5 = " ".join(sh.text_frame.text for sh in prs.slides[4].shapes if sh.has_text_frame)
    assert "0.6924" in p5 and "0.7944" in p5 and "0.7311" not in p5, p5


def test_bridge_validates_inputs_and_exposes_slots():
    from pro_max.bridge.solution_bridge import SolutionBridge

    bridge = SolutionBridge()
    bridge.analyze("", "", "", "")
    assert bridge.state == "error" and "电费单" in bridge.message
    bridge.analyzeWithShave(str(BILL), "", "福建", "", 300.0)
    assert bridge.state == "error" and "负荷" in bridge.message
    assert hasattr(bridge, "openDir") and hasattr(bridge, "openPath")
    assert "福建" in list(bridge.provinces)


def test_available_provinces_lists_fujian():
    from pro_max.solution.province.loader import ProvinceModelError, available_provinces, load_for_province

    assert "福建" in available_provinces()
    with pytest.raises(ProvinceModelError) as ei:
        load_for_province("不存在省")
    assert "福建" in str(ei.value)


def test_single_unit_note_and_project_name_sanitized(tmp_path):
    _need_fixtures()
    from pro_max.solution.pipeline import analyze_inputs, generate_solution

    ctx = analyze_inputs(str(BILL), str(LOAD))
    out = generate_solution(ctx, str(tmp_path), units=1, model_name="2.5充放", project_name="厦门/联星:C")
    assert out["units"] == 1
    assert Path(out["pptx"]).name == "厦门_联星_C_储能系统方案.pptx"

    from pptx import Presentation

    prs = Presentation(out["pptx"])
    tb = next(sh.table for sh in prs.slides[19].shapes if getattr(sh, "has_table", False))
    assert tb.cell(1, 3).text.strip() == "60000"
    note = next(sh.text_frame.text for sh in prs.slides[19].shapes
                if sh.has_text_frame and "需量值按照" in sh.text_frame.text)
    assert "125kW" in note and "60000元" in note and "144000" not in note


def test_architecture_solution_is_pro_max_only():
    for path in (ROOT / "pro").rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        t = path.read_text(encoding="utf-8", errors="ignore")
        assert "pro_max.solution" not in t and "solution_bridge" not in t, path
    assert (ROOT / "pro_max" / "solution" / "pipeline.py").is_file()
    assert (ROOT / "pro_max" / "qml" / "solution" / "SolutionWizard.qml").is_file()


def test_solution_wizard_qml_loads_offscreen():
    pytest.importorskip("PySide6")
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from lgui.theme import theme_map
    from pro_max.bridge.solution_bridge import SolutionBridge

    app = QGuiApplication.instance() or QGuiApplication([])
    eng = QQmlEngine()
    bridge = SolutionBridge()
    eng.rootContext().setContextProperty("solution", bridge)
    eng.rootContext().setContextProperty("theme", theme_map("deep"))
    comp = QQmlComponent(eng, QUrl.fromLocalFile(str(ROOT / "pro_max" / "qml" / "solution" / "SolutionWizard.qml")))
    errs = "\n".join(e.toString() for e in comp.errors())
    assert comp.status() == QQmlComponent.Ready, errs
    win = comp.create()
    assert win is not None, errs
    assert "一键方案" in str(win.property("title"))
    assert str(bridge.defaultOutDir).endswith("LoomGrid方案")
    assert "福建" in list(bridge.provinces)
    from PySide6.QtCore import Q_ARG, Q_RETURN_ARG, QMetaObject, Qt

    got = QMetaObject.invokeMethod(
        win, "pathFromUrl", Qt.ConnectionType.DirectConnection,
        Q_RETURN_ARG("QVariant"), Q_ARG("QVariant", "file:///C:/Users/a%20b/x.pdf"))
    assert str(got) == "C:/Users/a b/x.pdf"
    src = (ROOT / "pro_max" / "qml" / "solution" / "SolutionWizard.qml").read_text(encoding="utf-8")
    for token in ("analyzeFull", "assumePopup", "helpPopup", "versionPopup", "trackPopup",
                  "portfolioAt", "writeCollectTemplate", "trackActual", "compareLatestVersions",
                  "paramsObject", "siteObject", "fillParams"):
        assert token in src, token
    app.processEvents()
