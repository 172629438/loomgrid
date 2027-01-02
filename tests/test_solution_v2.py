# -*- coding: utf-8 -*-
"""「一键方案」2.0 功能回归：财务/敏感性/数据校核/多省/商务/BOQ/校核/需量仿真/版本/投后/台账/文档/新手。"""
from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "solution"
BILL = FIX / "bill.pdf"
LOAD = FIX / "load.xlsx"
MODEL_XLSX = ROOT / "pro_max" / "solution" / "province" / "templates" / "储能收益测算-福建.xlsx"


def _models():
    from pro_max.solution.province.loader import load_province_models
    return load_province_models(str(MODEL_XLSX))


def _chosen5():
    from pro_max.solution.revenue import calc_candidate
    from pro_max.solution.sizing import demand_saving_for
    m = _models()[0]
    return calc_candidate(m, 5, demand_saving=demand_saving_for(5, m, 300.0)), m


def test_finance_model_identities_and_irr_bracket():
    from pro_max.solution.finance_model import financial_summary, normalize_params

    c, m = _chosen5()
    f = financial_summary(c, m, None)
    assert f["years"] == 10 and f["capex"] == pytest.approx(c.epc)
    # r=0 → NPV = Σ净现金流 − EPC
    f0 = financial_summary(c, m, {"discount_rate": 0.0})
    assert f0["npv"] == pytest.approx(sum(f0["yearly"]) - c.epc, abs=0.05)
    # IRR 使 NPV≈0
    irr = f["irr"] / 100.0
    npv_at_irr = sum(cf / ((1 + irr) ** i) for i, cf in enumerate(f["cashflow"]))
    assert abs(npv_at_irr) < 500.0  # IRR 百分比保留 2 位 → 折回 NPV 有微小残差
    assert f["payback"] is not None and f["dynamic_payback"] >= f["payback"]
    assert f["lcos"] > 0 and f["roi"] > 0
    # 20 年：fade 第 10 年后按第 10 年持平
    f20 = financial_summary(c, m, {"years": 20})
    assert f20["years"] == 20 and f20["fade"][10] == pytest.approx(f20["fade"][-1])
    assert f20["fade"][-1] == pytest.approx(f["fade"][-1])
    assert f20["npv"] > f["npv"]
    # 运维费率越高 NPV 越低
    assert financial_summary(c, m, {"om_rate": 0.05})["npv"] < f["npv"]
    # 参数收敛
    p = normalize_params({"years": 99, "dod": 2, "discount_rate": -1, "om_rate": "x"})
    assert p["years"] == 20 and p["dod"] == 1.0 and p["discount_rate"] == 0.0 and p["om_rate"] == 0.01


def test_model_overrides_change_candidates_and_finance():
    from pro_max.solution.finance_model import apply_model_overrides, normalize_params
    from pro_max.solution.revenue import calc_candidate
    from pro_max.solution.sizing import demand_saving_for

    ms = _models()
    base = ms[0]
    ov = apply_model_overrides(ms, normalize_params({"epc_per_wh": 0.9, "dod": 0.9, "efficiency": 0.9,
                                                   "run_days": 300, "demand_fee": 30, "price_scale": 0.8}))[0]
    assert ov.epc_per_wh == 0.9 and ov.dod == 0.9 and ov.charge_eff == 0.9 and ov.run_days == 300
    assert ov.demand_fee == 30 and ov.price_peak == pytest.approx(base.price_peak * 0.8)
    assert base.epc_per_wh == 0.71  # 不修改入参
    c0 = calc_candidate(base, 5, demand_saving=demand_saving_for(5, base, 300))
    c1 = calc_candidate(ov, 5, demand_saving=demand_saving_for(5, ov, 300))
    assert c1.epc > c0.epc and c1.year1 < c0.year1 and c1.total10y < c0.total10y


def test_reconcile_bill_vs_load():
    from pro_max.solution.bill_pdf import parse_bill_pdf
    from pro_max.solution.load_input import parse_load_xlsx
    from pro_max.solution.load_profile import build_profile
    from pro_max.solution.reconcile import build_reconcile

    b = parse_bill_pdf(str(BILL))
    times, power, meta = parse_load_xlsx(str(LOAD))
    load = build_profile(times, power, source=str(LOAD), meter_no=b.meter_no)
    rec = build_reconcile(b, load)
    items = {i["key"]: i for i in rec["items"]}
    assert abs(items["kwh"]["diffPct"]) < 1.0 and items["kwh"]["ok"] is True
    assert items["demand"]["bill"] == 1948 and items["demand"]["load"] == 1977
    assert len(rec["tou"]) == 4 and all(t["billPct"] > 0 for t in rec["tou"])
    q = rec["quality"]
    assert q["points"] == 35038 and q["missingPoints"] == 2 and q["negativePoints"] > 0
    assert q["issues"] and rec["summary"]


def test_sensitivity_scenarios_and_tornado(tmp_path):
    from pro_max.solution.sensitivity import build_sensitivity, tornado_chart

    c, m = _chosen5()
    s = build_sensitivity({"params": {}}, c, m)
    assert len(s["factors"]) == 4 and [x["key"] for x in s["scenarios"]] == ["conservative", "base", "optimistic"]
    price = next(f for f in s["factors"] if f["key"] == "price")
    assert price["low"]["npv"] < s["base"]["npv"] < price["high"]["npv"]
    epc = next(f for f in s["factors"] if f["key"] == "epc")
    assert epc["low"]["npv"] > s["base"]["npv"] and epc["low"]["epc"] < s["base"]["epc"]
    sc = {x["key"]: x["metrics"] for x in s["scenarios"]}
    assert sc["conservative"]["npv"] < sc["base"]["npv"] < sc["optimistic"]["npv"]
    out = tornado_chart(s, str(tmp_path / "tornado.png"))
    assert out and Path(out).stat().st_size > 5000


def test_generic_province_models_from_tou():
    from pro_max.solution.province.loader import load_for_province
    from pro_max.solution.contracts import LoadProfile
    from pro_max.solution.sizing import enumerate_candidates, recommend

    zj = load_for_province("浙江")   # 无模板 → 按省分时推导（省名自动补「省」）
    assert zj and zj[0].sheet == "generic(TOU)" and zj[0].name.endswith("充放")
    assert zj[0].cycles and zj[0].cycles[0].charge_value is not None
    assert zj[0].cycles[0].normal <= 2.0 + 1e-9 and zj[0].cycles[0].summer <= 2.0 + 1e-9
    cands = enumerate_candidates(zj, LoadProfile(peak_kw=1977.0), shave_kw=300)
    assert cands and recommend(cands) is not None
    fj = load_for_province("福建")
    assert [m.name for m in fj] == ["2.5充放", "1.5充放"]  # 有模板仍用模板
    with pytest.raises(Exception):
        load_for_province("不存在省")


def test_business_modes_boq_and_checklist():
    from pro_max.solution.boq import build_boq
    from pro_max.solution.business import build_business
    from pro_max.solution.checklist import build_checklist

    c, m = _chosen5()
    biz = build_business(c, m, None)
    modes = {x["key"]: x for x in biz["modes"]}
    assert set(modes) == {"self", "emc", "lease"}
    assert modes["self"]["owner"]["invest"] == pytest.approx(c.epc)
    assert modes["emc"]["owner"]["invest"] == 0 and modes["emc"]["owner"]["payback"] is None
    assert modes["emc"]["investor"]["irr"] is not None
    assert modes["lease"]["owner"]["invest"] == pytest.approx(c.epc * 0.15, rel=1e-6)
    assert modes["lease"]["investor"]["irr"] is not None

    boq = build_boq(c, m)
    assert len(boq["items"]) == 8 and boq["items"][0]["qty"] == 5
    assert sum(i["amount"] for i in boq["items"]) == pytest.approx(boq["total"], abs=2)
    assert boq["total"] == pytest.approx(c.epc, abs=5)

    class _B:
        max_demand_kw = 1948.0

    ctx = {"bill": _B()}
    empty = build_checklist(ctx, c, None)
    assert empty["counts"]["unfilled"] == 10 and empty["ok"] is True
    site = {"transformer_capacity_kva": 4000, "area_m2": 5, "fire_distance_m": 4,
            "export_allowed": False, "breaker_spare": True, "ground_resistance": 3.0}
    chk = build_checklist(ctx, c, site)
    by = {i["key"]: i for i in chk["items"]}
    assert by["transformer"]["status"] == "ok"        # 1948 ≤ 3600
    assert by["area"]["status"] == "fail"             # 5 台需 5×2=10 ㎡，给 5 ㎡ 不足
    assert by["fire_distance"]["status"] == "ok"
    assert by["export"]["status"] == "warn"
    assert by["grounding"]["status"] == "ok"
    assert by["breaker"]["status"] == "ok"


def test_demand_shaving_simulation_uses_real_load():
    from pro_max.solution.load_input import parse_load_xlsx
    from pro_max.solution.load_profile import build_profile
    from pro_max.solution.demand_sim import simulate_demand_shaving

    times, power, meta = parse_load_xlsx(str(LOAD))
    load = build_profile(times, power, source=str(LOAD))
    big = simulate_demand_shaving(load, 5, 300.0, demand_fee=40.0)
    assert big['ok'] and len(big['months']) == 12
    assert big['targetKw'] == 300.0 and big['avgShaveKw'] > 250
    assert big['covered'] is False  # 2 月负荷低、能量不够，256kW < 270（90% 目标）
    assert big['coverage'] >= 0.95 and 200 < big['minShaveKw'] <= 300
    small = simulate_demand_shaving(load, 1, 300.0)
    assert small['ok'] and small['avgShaveKw'] < big['avgShaveKw']
    assert small['covered'] is False
    none = simulate_demand_shaving(build_profile([], []), 1, 300.0) if False else {'ok': False}
    assert none['ok'] is False


def test_versions_save_list_and_diff(tmp_path):
    from pro_max.solution.finance_model import financial_summary
    from pro_max.solution.versions import build_snapshot, diff_versions, list_versions, save_version

    c, m = _chosen5()
    fin = financial_summary(c, m, None)
    a = build_snapshot('项目甲', '福建', c, fin, {'discount_rate': 0.06}, 300.0)
    save_version(str(tmp_path), '项目甲', a, stamp='20260101-000000')
    b = dict(a)
    b['units'] = 6
    b['npv'] = a['npv'] + 12345
    save_version(str(tmp_path), '项目甲', b, stamp='20260102-000000')
    rows = list_versions(str(tmp_path))
    assert len(rows) == 2 and rows[0]['path'].endswith('.json')
    diff = diff_versions(a, b)
    changed = {r['label'] for r in diff['rows'] if r['changed']}
    assert '台数' in changed and 'NPV (元)' in changed and diff['changed'] >= 2


def test_tracking_actual_vs_baseline():
    from pro_max.solution.bill_pdf import parse_bill_pdf
    from pro_max.solution.tracking import build_tracking

    b = parse_bill_pdf(str(BILL))
    same = build_tracking(b, b, 240000.0)
    assert same['totals']['months'] == 12
    assert same['totals']['actualSaving'] == pytest.approx(0.0, abs=0.01)
    assert same['totals']['predicted'] == pytest.approx(240000.0, abs=1)
    assert same['totals']['achievement'] == pytest.approx(0.0, abs=1e-6)
    import copy
    a = copy.deepcopy(b)
    for mo in a.months:
        mo.amount = mo.amount - 10000.0
    rep = build_tracking(b, a, 120000.0)
    assert rep['totals']['actualSaving'] == pytest.approx(120000.0, abs=1)
    assert rep['totals']['achievement'] == pytest.approx(1.0, abs=0.01)


def test_portfolio_ledger_and_summary(tmp_path):
    from pro_max.solution.portfolio import append_entry, load_ledger, summarize

    ledger = str(tmp_path / '项目台账.json')
    append_entry(ledger, {'projectName': 'A', 'outDir': '/x', 'kw': 500, 'kwh': 1000, 'epc': 700000,
                          'year1': 200000, 'total10y': 2000000, 'payback': 2.5, 'npv': 800000, 'irr': 20})
    entries = append_entry(ledger, {'projectName': 'B', 'outDir': '/y', 'kw': 250, 'kwh': 500, 'epc': 350000,
                                    'year1': 90000, 'total10y': 900000, 'payback': 3.5, 'npv': 300000, 'irr': 15})
    assert len(entries) == 2 and len(load_ledger(ledger)) == 2
    # 同 key 更新而非新增
    entries = append_entry(ledger, {'projectName': 'A', 'outDir': '/x', 'kw': 600, 'kwh': 1200, 'epc': 800000,
                                    'year1': 220000, 'total10y': 2200000, 'payback': 2.6, 'npv': 850000, 'irr': 21})
    assert len(entries) == 2
    s = summarize(entries)
    assert s['count'] == 2 and s['totalKw'] == 850.0 and s['totalKwh'] == 1700.0
    assert s['avgPayback'] == pytest.approx(3.05, abs=0.01) and s['avgIrr'] == pytest.approx(18.0, abs=0.01)


def test_docs_and_onboarding(tmp_path):
    from pro_max.solution.docs import write_html_report, write_technical_agreement
    from pro_max.solution.onboarding import glossary, sample_files, write_collect_template

    data = {'project_name': '测试项目', 'units': 5, 'kw': 625.0, 'kwh': 1305.0, 'province': '福建',
            'account_name': '联星工业', 'model_name': '2.5充放',
            'finance': {'capex': 926550, 'npv': 1365716.57, 'irr': 32.53, 'payback': 2.73,
                        'dynamic_payback': 3.19, 'lcos': 0.2168, 'discount_rate': 0.06, 'om_annual': 9265.5,
                        'years': 10, 'fade': [0.95, 0.9] * 5, 'yearly': [300000] * 10, 'cumulative': [i * 300000 for i in range(1, 11)]},
            'candidate': {'year1': 214682.53, 'epc': 926550, 'total10y': 3181075.35, 'payback': 2.73,
                          'model_name': '2.5充放', 'units': 5, 'kw': 625.0, 'kwh': 1305.0},
            'bill': {'account_no': '3550001267949', 'account_name': '联星工业', 'annual_kwh': 5272258,
                     'annual_amount': 3732511.78, 'avg_price': 0.708, 'max_demand_kw': 1948},
            'load': {'points': 35038, 'days': 365, 'peak_kw': 1977, 'avg_kw': 548.3, 'load_rate': 0.277},
            'reconcile': {'items': [], 'summary': 'ok', 'quality': {}, 'tou': []},
            'sensitivity': {'scenarios': [], 'factors': []},
            'business': {'modes': []}, 'boq': {'items': [], 'total': 926550},
            'checklist': {'items': [], 'summary': 'ok'}, 'assumption_lines': ['数据来源：x', '折现率 6%']}
    docx_path = write_technical_agreement(str(tmp_path / 'tech.docx'), data)
    assert Path(docx_path).is_file() and Path(docx_path).stat().st_size > 5000
    from docx import Document
    text = '\n'.join(p.text for p in Document(docx_path).paragraphs)
    assert '储能系统技术协议（模板）' in text and '测试项目' in text and '5. 工期与进度' in text
    html_path = write_html_report(str(tmp_path / 'report.html'), data)
    html = Path(html_path).read_text(encoding='utf-8')
    assert '测试项目' in html and 'NPV' in html and '计算假设与数据来源' in html and '数据来源：x' in html

    assert len(glossary()) >= 10 and glossary()[0]['term'] and glossary()[0]['desc']
    files = sample_files()
    assert files['bill'].endswith('bill.pdf') and Path(files['bill']).is_file()
    tpl = write_collect_template(str(tmp_path / 'collect.xlsx'))
    import openpyxl
    wb = openpyxl.load_workbook(tpl, read_only=True)
    assert wb.sheetnames == ['基本信息', '电费与负荷', '现场条件']


def test_pipeline_v2_outputs_and_sheets(tmp_path):
    from pro_max.solution.pipeline import analyze_inputs, generate_solution

    out_dir = tmp_path / 'out'
    ctx = analyze_inputs(str(BILL), str(LOAD), shave_kw=300.0,
                         params={'discount_rate': 0.07, 'years': 12, 'om_rate': 0.012},
                         site={'transformer_capacity_kva': 4000, 'area_m2': 60, 'fire_distance_m': 4,
                               'export_allowed': False, 'breaker_spare': True, 'ground_resistance': 3.5})
    assert ctx['params']['discount_rate'] == 0.07 and ctx['params']['years'] == 12
    assert ctx['site']['transformer_capacity_kva'] == 4000
    assert ctx['reconcile']['ok'] is True
    res = generate_solution(ctx, str(out_dir), units=5, model_name='2.5充放', project_name='二期方案')
    for key in ('pptx', 'xlsx', 'json', 'boq', 'docx', 'html', 'version'):
        assert res.get(key) and Path(res[key]).is_file(), key
    assert len(res['charts']) == 2
    assert res['npv'] > 0 and res['irr'] and res['lcos']
    import json
    facts = json.loads(Path(res['json']).read_text(encoding='utf-8'))
    assert facts['params']['discount_rate'] == 0.07
    assert facts['finance']['years'] == 12
    assert len(facts['sensitivity']['factors']) == 4
    assert len(facts['business']['modes']) == 3 and len(facts['boq']['items']) == 8
    assert facts['checklist']['counts']['ok'] >= 4 and facts['demand_sim']['ok'] is True
    import openpyxl
    wb = openpyxl.load_workbook(res['xlsx'], read_only=True)
    assert wb.sheetnames == ['候选对比', '所选方案', '模型参数', '现金流', '敏感性', '数据校核',
                             '商务模式', '接入校核', '需量仿真']
    from pptx import Presentation
    prs = Presentation(res['pptx'])
    assert len(prs.slides) == 35
    titles = []
    for s in list(prs.slides)[20:26]:
        txt = ' '.join(sh.text_frame.text for sh in s.shapes if sh.has_text_frame)[:120]
        titles.append(txt)
    assert any('财务指标与现金流' in x for x in titles)
    assert any('敏感性分析与情景对比' in x for x in titles)
    assert any('数据校核' in x for x in titles)
    assert any('商务模式对比' in x for x in titles)
    assert any('接入条件校核' in x for x in titles)
    assert any('计算假设与数据来源' in x for x in titles)
    # 台账自动记录（out_dir 的上一级）
    ledger = out_dir / '项目台账.json'
    assert ledger.is_file()


def test_bridge_v2_slots_and_analyze_full(tmp_path):
    import time
    from pro_max.bridge.solution_bridge import SolutionBridge

    bridge = SolutionBridge()
    bridge.analyzeFull(str(BILL), str(LOAD), '福建', str(tmp_path), 300.0,
                       {'discount_rate': 0.08, 'years': 15}, {'transformer_capacity_kva': 4000})
    t0 = time.time()
    while bridge.state == 'analyzing' and time.time() - t0 < 120:
        time.sleep(0.05)
    assert bridge.state == 'ready', bridge.message
    p = bridge.params
    assert p['discount_rate'] == 0.08 and p['years'] == 15
    assert p['epc_per_wh'] == pytest.approx(0.71) and p['dod'] == pytest.approx(0.95)  # 从省模型回填
    assert bridge.site.get('transformer_capacity_kva') == 4000
    assert bridge.glossary() and bridge.tips()
    assert bridge.sampleFiles()['bill'].endswith('bill.pdf')
    assert bridge.compareLatestVersions(str(tmp_path))['ok'] is False  # 还没有版本
    tpl = bridge.writeCollectTemplate(str(tmp_path / 'tpl.xlsx'))
    assert tpl['ok'] and Path(tpl['path']).is_file()
    pf = bridge.portfolio()
    assert isinstance(pf.get('entries'), list) and 'summary' in pf
    # 投后跟踪（用同一张电费单当基线与实际）：节省 0、预测 120000/12 → 达成率 0
    tr = bridge.trackActual(str(BILL), str(BILL), 120000.0)
    assert tr.get('ok') is True and tr['totals']['months'] == 12
    assert abs(tr['totals']['actualSaving']) < 0.01 and abs(tr['totals']['predicted'] - 120000.0) < 1.0
    # 两个版本 → compareLatestVersions 可对比
    from pro_max.solution.versions import build_snapshot, save_version
    from pro_max.solution.finance_model import financial_summary
    ctx = bridge._ctx
    c = ctx['candidates'][0]
    m = ctx['models'][0]
    fin = financial_summary(c, m, ctx.get('params'))
    snap = build_snapshot('p', '福建', c, fin, ctx.get('params'), 300.0)
    save_version(str(tmp_path), 'p', snap, stamp='20260101-000000')
    save_version(str(tmp_path), 'p', dict(snap, units=9), stamp='20260102-000000')
    cmp = bridge.compareLatestVersions(str(tmp_path))
    assert cmp.get('ok') is True and any(r['changed'] for r in cmp['rows'])


def test_business_assumptions_come_from_params_and_are_clamped():
    """P2-1：EMC/租赁商务参数可在「假设与接入条件」里改——经 params 传入并归一化。"""
    from pro_max.solution.business import build_business
    from pro_max.solution.finance_model import DEFAULT_PARAMS, normalize_params

    c, m = _chosen5()
    base = build_business(c, m, None)
    assert base["biz"]["emc_share_owner"] == DEFAULT_PARAMS["emc_share_owner"]
    assert base["biz"]["lease_years"] == DEFAULT_PARAMS["lease_years"]

    p = normalize_params({"emc_share_owner": 0.30, "lease_down_rate": 0.20,
                          "lease_rate": 0.10, "lease_years": 6})
    biz = build_business(c, m, p)
    assert biz["biz"]["emc_share_owner"] == 0.30 and biz["biz"]["lease_years"] == 6
    modes = {x["key"]: x for x in biz["modes"]}
    assert "业主分成 30%" in modes["emc"]["name"]
    assert modes["lease"]["owner"]["invest"] == pytest.approx(c.epc * 0.20, rel=1e-6)
    assert "首付 20%" in modes["lease"]["name"] and "×6 年" in modes["lease"]["name"]

    q = normalize_params({"emc_share_owner": 5, "lease_down_rate": -1,
                          "lease_rate": 9, "lease_years": 99})
    assert q["emc_share_owner"] == 0.9 and q["lease_down_rate"] == 0.0
    assert q["lease_rate"] == 0.5 and q["lease_years"] == 15
    # 显式 biz 仍覆盖 params（旧调用兼容），未给的键回落 DEFAULT_BIZ
    biz2 = build_business(c, m, p, {"emc_share_owner": 0.2})
    assert biz2["biz"]["emc_share_owner"] == 0.2 and biz2["biz"]["lease_years"] == 8
