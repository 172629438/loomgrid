# -*- coding: utf-8 -*-
"""一键方案：分析（电费单 + 负荷 → 省模型 → 候选）与生成（曲线/PPTX/XLSX/JSON）。"""
from __future__ import annotations

import json
import logging
import os
import re

from .bill_pdf import parse_bill_pdf
from .bill_xlsx import parse_bill_xlsx
from .charts import hourly_mean, monthly_curves, overview_curve, pair_curves
from .contracts import Candidate, RevenueModel
from .export_xlsx import write_revenue_xlsx
from .load_input import parse_load_xlsx
from .finance_model import apply_model_overrides, financial_summary, normalize_params
from .load_profile import build_profile
from .province.loader import load_for_province
from .proposal.pptx_writer import fill_proposal
from .reconcile import build_reconcile
from .boq import build_boq, export_boq_xlsx
from .business import build_business
from .checklist import build_checklist
from .demand_sim import simulate_demand_shaving
from .docs import write_html_report, write_technical_agreement
from .portfolio import append_entry
from .sensitivity import build_sensitivity, cashflow_chart, tornado_chart
from .versions import build_snapshot, save_version
from .sizing import DEFAULT_SHAVE_KW, enumerate_candidates, recommend

log = logging.getLogger(__name__)

__all__ = ["analyze_inputs", "generate_solution"]


def analyze_inputs(bill_path: str, load_xlsx: str, *, province: str | None = None,
                   shave_kw: float = DEFAULT_SHAVE_KW, params: dict | None = None,
                   site: dict | None = None) -> dict:
    """解析一份电费单（PDF 或电费汇总 xlsx）+ 一份负荷 xlsx → 候选列表与推荐。

    params：假设参数（折现率/运维费率/年限/EPC 单价/DOD/效率/运行天数/需量电价/电价系数），
            见 finance_model.normalize_params；会覆盖省模型的同名参数后重新枚举候选。
    site：接入条件（变压器容量/面积/消防间距等），供 checklist 校核。
    """
    ext = os.path.splitext(str(bill_path))[1].lower()
    if ext in (".xlsx", ".xlsm"):
        bill = parse_bill_xlsx(bill_path)
    else:
        bill = parse_bill_pdf(bill_path)
    times, power, meta = parse_load_xlsx(load_xlsx)
    prov = (province or bill.province or "").strip()
    load = build_profile(times, power, source=load_xlsx,
                         meter_no=str(meta.get("meter_no") or ""), province=prov)
    if not load.meter_no and bill.meter_no:
        load.meter_no = bill.meter_no
    params_n = normalize_params(params)
    base_models = load_for_province(prov)
    models = apply_model_overrides(base_models, params_n)
    cands = enumerate_candidates(models, load, shave_kw=shave_kw, params=params_n)
    rec = recommend(cands)
    return {
        "bill": bill, "load": load, "province": prov, "models": models,
        "base_models": base_models, "candidates": cands, "recommended": rec,
        "shave_kw": float(shave_kw), "params": params_n,
        "site": dict(site) if isinstance(site, dict) else {},
        "reconcile": build_reconcile(bill, load),
    }


def _facts(ctx: dict) -> dict:
    return {"bill": ctx["bill"].to_dict(), "load": ctx["load"].to_dict(include_series=False),
            "province": ctx["province"],
            "candidates": [c.to_dict() for c in ctx["candidates"]],
            "recommended": ctx["recommended"].to_dict() if ctx["recommended"] else None,
            "shave_kw": ctx["shave_kw"],
            "params": ctx.get("params") or normalize_params(None),
            "site": ctx.get("site") or {},
            "reconcile": ctx.get("reconcile") or build_reconcile(ctx["bill"], ctx["load"])}


def _pick(ctx: dict, units: int | None, model_name: str | None) -> Candidate:
    cands: list[Candidate] = ctx["candidates"]
    if units:
        pool = [c for c in cands if c.units == int(units)]
        if model_name:
            named = [c for c in pool if c.model_name == model_name]
            pool = named or pool
        if pool:
            return min(pool, key=lambda c: (c.payback, -c.total10y))
        # 指定了不存在的柜数 → 现算（需量节省与枚举候选同口径，按 shave_kw 封顶）
        m = next((m for m in ctx["models"] if m.name == (model_name or "")), ctx["models"][0])
        from .revenue import calc_candidate
        from .sizing import demand_saving_for
        ds = demand_saving_for(int(units), m, float(ctx.get("shave_kw", DEFAULT_SHAVE_KW)))
        c = calc_candidate(m, int(units), demand_saving=ds, params=ctx.get("params"))
        # v3.2.31fix: 现算路径套用与 enumerate_candidates 相同判据（峰值功率、枚举上限）；
        # 原直接返回 feasible=True 的候选，绕过这两道约束。
        peak = float(getattr(ctx.get("load"), "peak_kw", 0.0) or 0.0)
        cap_units = min(20, max(1, int(peak // 125.0))) if peak > 0 else 20
        if peak > 0 and float(c.kw) > peak:
            c.feasible = False
            c.note = f"功率 {float(c.kw):.0f}kW 超过峰值负荷 {peak:.0f}kW"
        elif int(units) > cap_units:
            c.feasible = False
            c.note = f"台数 {int(units)} 超过枚举上限 {cap_units}"
        return c
    recommended = ctx.get("recommended")
    if recommended is not None:
        return recommended
    # v3.2.31fix: 无可行候选时不再回退 cands[0]（那是第一个不可行候选）→ 明确报错。
    if not cands:
        raise ValueError("没有可选配置：候选列表为空")
    raise ValueError("没有可行配置：所有候选都不满足峰值功率/台数约束，请调整需量削减目标或检查负荷数据")


def _price_rows(province: str, prices: dict):
    p = province.replace("省", "")
    if p == "福建":
        return [
            ("高峰时段", prices["peak"], "10:00-12:00  15:00-20:00  21:00-22:00", "8.0"),
            ("平时时段", prices["flat"], "08:00-10:00\n12:00-15:00\n20:00-21:00\n22:00-24:00", "8.0"),
            ("低谷时段", prices["valley"], "00:00-08:00", "8.0"),
            ("尖峰时段", prices["sharp"], "7-9月，11:00-12:00，17:00-18:00为尖峰", "2.0"),
        ]
    return None


def _strategy_lines(model: RevenueModel) -> list[str] | None:
    """运行策略要点：2.5充放沿用母版既定文案（None）；其它模型按省模型的循环规则生成。"""
    if model.name.startswith("2.5"):
        return None
    lines = []
    for r in model.cycles:
        if r.normal <= 0 and r.summer <= 0:
            continue
        lines.append(
            f"「{r.label}」{r.charge_price}充 → {r.discharge_price}放："
            f"{r.normal:g} 次/日（7-9月 {r.summer:g} 次）；"
        )
    if not lines:
        return None
    lines.append("其余时间段待机。")
    return lines


def _invest_note(model: RevenueModel, chosen: Candidate, shave_kw: float) -> str:
    """p20 备注：需量节省按所选台数实际可达的削减量写（min(台数×125, 目标)），与表内数字一致。"""
    head = (
        f"注：1、测算参数按放电深度{model.dod:g}、等效年运行{model.run_days:.0f}天满充满放计算；"
        "系统容量保持率参考行业通用衰减模型。以上数据仅供参考，实际收益以项目实际运行情况为准。"
    )
    kw_eff = min(chosen.kw, max(0.0, shave_kw)) if model.demand_fee > 0 else 0.0
    if kw_eff <= 0:
        return head + "\n2、本方案未计需量电费节省。"
    return (
        head + "\n"
        f"2、需量值按照保守预估平均每月降低约{kw_eff:.0f}kW，月需量电费可节省"
        f"{kw_eff:.0f}kW*{model.demand_fee:.0f}元/kW/月={kw_eff * model.demand_fee:.0f}元/月，"
        f"年需量电费节省约{chosen.demand_saving:.0f}元。"
    )


def _tou_bucket_avgs(load, province):
    """按省 TOU 把 24h 平均负荷归到 sharp/peak/flat/valley 四桶（逐月 hourly24）；省不可用 → None。"""
    from .load_profile import _bucket_of, _tou_months

    if str(province or "").strip().rstrip("省") == "福建":
        return None   # 福建沿用原小时切片（与账单「全年尖峰」口径一致）
    months_tou = _tou_months(province) if province else None
    if months_tou is None:
        return None
    acc = {k: [0.0, 0] for k in ("sharp", "peak", "flat", "valley")}
    hourly = getattr(load, "hourly24", None) or {}
    if hourly:
        for key, vals in hourly.items():
            try:
                m = int(str(key)[-2:])
            except Exception:
                continue
            for h in range(24):
                b = _bucket_of(months_tou, m, h + 0.5)
                if b is None:
                    continue
                acc[b][0] += float(vals[h]); acc[b][1] += 1
    else:
        h24 = hourly_mean(load) if getattr(load, "time_labels", None) else []
        for h in range(min(24, len(h24))):
            b = _bucket_of(months_tou, 1, h + 0.5)
            if b is None:
                continue
            acc[b][0] += float(h24[h]); acc[b][1] += 1
    if not any(v[1] for v in acc.values()):
        return None
    return {k: (v[0] / v[1] if v[1] else None) for k, v in acc.items()}


def _texts(ctx: dict, chosen: Candidate, model: RevenueModel, shave_kw: float,
           params: dict | None = None, finance: dict | None = None) -> dict:
    bill, load = ctx["bill"], ctx["load"]
    # v3.2.31fix: 文案里的年限/累计收益/回本期/单柜容量不再写死——
    # years/total_net/payback 与财务表同口径，单柜 kW/kWh 取 chosen（原 125kW/261.248kWh 字面量）。
    _years = int((finance or {}).get("years") or (params or {}).get("years", 10))
    _total = float((finance or {}).get("total_net", chosen.total10y))
    _pb = (finance or {}).get("payback")
    _pb_txt = f"{_pb:.1f}" if isinstance(_pb, (int, float)) else "超过计算期"
    _unit_kw = chosen.kw / chosen.units if chosen.units else 0.0
    _unit_kwh = chosen.kwh / chosen.units if chosen.units else 0.0
    unit_txt = f"{_unit_kw:g}kW/{_unit_kwh:g}kWh"
    unit_kw_txt = f"{_unit_kw:g}"
    prices = {"sharp": model.price_sharp, "peak": model.price_peak,
              "flat": model.price_flat, "valley": model.price_valley}
    h24 = hourly_mean(load) if load.time_labels else [0.0] * 24
    valley_avg = sum(h24[0:8]) / 8 if h24 else 0
    peak_avg = sum(h24[10:12] + h24[15:20] + h24[21:22]) / 8 if h24 else 0
    noon_avg = sum(h24[11:13]) / 2 if h24 else 0
    # v3.2.31fix: 有省份 TOU 时谷/峰段均值按本省分时桶算（原写死福建峰谷小时切片）。
    _tb = _tou_bucket_avgs(load, ctx.get("province"))
    _valley_lbl = "（00:00-08:00）"
    if _tb is not None:
        valley_avg = _tb.get("valley") or 0.0
        _pk = [v for v in (_tb.get("peak"), _tb.get("sharp")) if v is not None]
        peak_avg = sum(_pk) / len(_pk) if _pk else 0.0
        _valley_lbl = "（按本省分时时段）"
    size_txt = f"{chosen.kw / 1000:g}MW/{chosen.kwh / 1000:g}MWh"
    return {
        "prices": prices,
        "spread_normal": f"{(prices['peak'] - prices['valley']) + (prices['peak'] - prices['flat']):.4f}",
        "spread_summer": f"{(prices['sharp'] - prices['flat']) + (prices['sharp'] - prices['valley']):.4f}",
        "price_rows": _price_rows(ctx["province"], prices),
        "price_description": (
            f"项目位于{ctx['province']}，进线等级{bill.voltage or ('交流10kV')}，"
            f"尖峰电价{model.price_sharp:g}元/kWh；"
            f"峰平谷电价来自{ctx['province']}储能收益测算模型（{model.name}）；"
            f"按用户电费单实测平均电价{bill.avg_price:.4f}元/kWh核对。"
        ),
        "bill_analysis": (
            f"分析：根据该户号（{bill.account_no}）的 {bill.bill_count} 张电费单（{len(bill.months)} 个月）可知："
            f"{bill.category}，{bill.voltage}，{bill.market_attr}；年用电量 {bill.annual_kwh:,.0f} kWh，"
            f"年电费 {bill.annual_amount:,.2f} 元，平均电价 {bill.avg_price:.4f} 元/kWh，"
            f"最大需量 {bill.max_demand_kw:.0f} kW。"
        ),
        "capacity_notes": (
            f"1. 户号 {bill.account_no}（{bill.account_name}），{bill.category}，{bill.voltage}；\n"
            f"2. 本次储能容量测算按近 {load.days} 天 15 分钟负荷数据（{load.points} 点）评估，"
            f"实测最大负荷 {load.peak_kw:.0f} kW，最大需量 {bill.max_demand_kw:.0f} kW。"
        ),
        "load_analysis": (
            f"1、该表号近 {len(load.months)} 个月最大负荷 {load.peak_kw:.0f} kW，年均负荷 {load.avg_kw:.0f} kW，"
            f"负荷率 {load.load_rate:.1%}；年购电 {load.kwh_buy:,.0f} kWh、反送 {load.kwh_sell:,.0f} kWh。\n"
            f"2、谷段{_valley_lbl}平均负荷 {valley_avg:.0f} kW；峰段平均负荷 {peak_avg:.0f} kW；"
            f"午间（11:00-13:00）平均负荷 {noon_avg:.0f} kW。\n"
            f"3、按需量电价 {model.demand_fee:.0f} 元/kW·月，目标每月降低最大需量 {shave_kw:.0f} kW"
            f"（每柜可削 {unit_kw_txt} kW）。"
        ),
        "prelim": f"初步配置：推荐 {chosen.units} 台 {unit_txt} 液冷一体柜（{size_txt}）。",
        "conclusion": (
            f"最终测算结论：推荐配置 {size_txt} 储能系统（{chosen.units} 台 {unit_txt}），"
            f"按「{model.name}」策略，首年循环收益约 {chosen.year1 / 10000:.1f} 万元，"
            f"{_years} 年累计收益约 {_total / 10000:.1f} 万元，回本期约 {_pb_txt} 年；"
            f"实现峰谷套利、需量管理、光伏消纳。"
        ),
        "equipment_intro": (
            f"本项目共配置 {unit_txt} 的储能系统，采用 {chosen.units} 台 {unit_txt} "
            f"液冷储能一体柜，若后期用电负荷增加，可视运行情况动态增加储能设备数量，实现弹性扩容，"
            f"以下是本项目初步配置清单："
        ),
        "strategy_lines": _strategy_lines(model),
        "strategy_note": (None if model.name.startswith("2.5") else (
            f"备注：\n1、按「{model.name}」测算模型：放电深度 {model.dod:g}、"
            f"等效年运行 {model.run_days:.0f} 天，各项循环的每日次数见上（普通月 / 7-9月）。\n"
            "2、光伏消纳+需量管理为策略的第一优先级，不受上述固定时段充放电限制，"
            "在储能满足要求的SOC条件下，若负荷超过最大需量值的90%，储能开始放电；"
            "若出现反向送电，储能开始充电。"
        )),
        "invest_note": _invest_note(model, chosen, shave_kw),
    }



def _assumption_lines(ctx: dict, chosen: Candidate, model: RevenueModel, params: dict) -> list[str]:
    """「计算假设与数据来源」页的条目（PPT / HTML / JSON 共用）。"""
    bill, load = ctx["bill"], ctx["load"]
    fade = list(model.fade or [])
    first_fade = fade[0] if fade else 0.0
    _years_a = int(params.get("years", 10))
    last_fade = fade[min(_years_a, len(fade)) - 1] if fade else 0.0
    _unit_kw_a = chosen.kw / chosen.units if chosen.units else 0.0
    _unit_kwh_a = chosen.kwh / chosen.units if chosen.units else 0.0
    _unit_txt_a = f"{_unit_kw_a:g}kW/{_unit_kwh_a:g}kWh"
    lines = [
        f"数据来源：电费单 {os.path.basename(str(bill.source))}；负荷 {os.path.basename(str(load.source))}",
        f"省收益模型：{ctx['province']} · {model.name}（{model.sheet or '模板'}）",
        f"电价（元/kWh）：尖峰 {model.price_sharp:g} / 峰 {model.price_peak:g} / 平 {model.price_flat:g} / 谷 {model.price_valley:g}；"
        f"需量电价 {model.demand_fee:g} 元/kW·月",
        f"配置：{chosen.units} 台 {_unit_txt_a} = {chosen.kw:g} kW / {chosen.kwh:g} kWh；"
        f"EPC 单价 {model.epc_per_wh:g} 元/Wh → 总投资 {chosen.epc:,.0f} 元",
        f"运行假设：DOD {model.dod:g}、充/放效率 {model.charge_eff:g}/{model.discharge_eff:g}、"
        f"年运行 {model.run_days:.0f} 天（7-9 月 {model.summer_days:.0f} 天）",
        f"衰减：容量保持率 首年 {first_fade:g} → 第 {_years_a} 年 {last_fade:g}"
        + (f"；{_years_a} 年后按第 {_years_a} 年持平（未计电池更换）" if _years_a > 10 else ""),
        f"需量削减：目标每月 {ctx['shave_kw']:.0f} kW（每柜 {_unit_kw_a:g} kW；实际按台数封顶）",
        f"财务假设：折现率 {params['discount_rate'] * 100:.1f}%、运维费率 {params['om_rate'] * 100:.2f}%/年（EPC 基数）、"
        f"计算年限 {params['years']} 年、残值率 {params['residual_rate'] * 100:.0f}%；税前、不含融资",
    ]
    return lines


def generate_solution(ctx: dict, out_dir: str, *, units: int | None = None,
                      model_name: str | None = None, project_name: str | None = None,
                      template: str | None = None) -> dict:
    """生成 PPTX / 测算 xlsx / 曲线 / 工程量清单 / 技术协议 / HTML 报告 / 项目 JSON / 版本快照。"""
    chosen = _pick(ctx, units, model_name)
    if not getattr(chosen, "feasible", True):
        raise ValueError(f"所选配置不可行：{getattr(chosen, 'note', '') or '不满足约束'}")
    model = next((m for m in ctx["models"] if m.name == chosen.model_name), ctx["models"][0])
    os.makedirs(out_dir, exist_ok=True)
    curve_dir = os.path.join(out_dir, "曲线")
    os.makedirs(curve_dir, exist_ok=True)

    name = (project_name or "").strip() or "储能项目"
    safe = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", name).strip(" .") or "储能项目"
    mlist = monthly_curves(ctx["load"], curve_dir)
    pairs = pair_curves(ctx["load"], curve_dir)
    try:
        overview = overview_curve(ctx["load"], curve_dir)
    except Exception:
        overview = ""

    params = ctx.get("params") or normalize_params(None)
    finance = financial_summary(chosen, model, params)
    sensitivity = build_sensitivity(ctx, chosen, model)
    business = build_business(chosen, model, params)
    boq = build_boq(chosen, model, params)
    checklist = build_checklist(ctx, chosen, ctx.get("site"))
    try:
        # v3.2.31fix: 传模型的 DOD/效率/单柜容量（原写死 eff=.94/dod=.95/kwh=261.248，
        # 用户调过假设后需量仿真仍按旧参数显示可达）。
        demand_sim = simulate_demand_shaving(
            ctx["load"], chosen.units, ctx["shave_kw"],
            kwh_per_unit=model.kwh_per_unit,
            eff=min(model.charge_eff, model.discharge_eff),
            dod=model.dod,
            demand_fee=model.demand_fee,
        )
    except Exception:
        demand_sim = {"ok": False, "reason": "需量仿真失败", "targetKw": ctx["shave_kw"], "months": []}
    reconcile = ctx.get("reconcile") or build_reconcile(ctx["bill"], ctx["load"])
    assumption_lines = _assumption_lines(ctx, chosen, model, params)

    charts: list[str] = []
    for maker, fname in ((lambda path: cashflow_chart(finance, path), "现金流_年净与累计.png"),
                         (lambda path: tornado_chart(sensitivity, path), "敏感性_龙卷风.png")):
        try:
            got = maker(os.path.join(out_dir, fname))
        except Exception:
            got = ""
        if got:
            charts.append(got)

    texts = _texts(ctx, chosen, model, ctx["shave_kw"], params=params, finance=finance)
    data = dict(texts)
    data.update({
        "project_name": name, "units": chosen.units, "kw": chosen.kw, "kwh": chosen.kwh,
        "model_name": chosen.model_name, "account_no": ctx["bill"].account_no,
        "meter_no": ctx["bill"].meter_no,
        "max_demand_kw": ctx["bill"].max_demand_kw,
        "candidate": chosen.to_dict(), "fade": model.fade,
        "curve_images": pairs,
        "finance": finance, "sensitivity": sensitivity, "reconcile": reconcile,
        "business": business, "boq": boq, "checklist": checklist,
        "demand_sim": demand_sim, "assumption_lines": assumption_lines,
        "charts": charts,
    })
    pptx_path = os.path.join(out_dir, f"{safe}_储能系统方案.pptx")
    fill_proposal(template, pptx_path, data)

    xlsx_path = os.path.join(out_dir, f"{safe}_收益测算.xlsx")
    write_revenue_xlsx(xlsx_path, ctx["models"], ctx["candidates"], chosen,
                       extras={"finance": finance, "sensitivity": sensitivity,
                               "reconcile": reconcile, "business": business,
                               "checklist": checklist, "demandSim": demand_sim})

    boq_path = os.path.join(out_dir, f"{safe}_工程量清单.xlsx")
    export_boq_xlsx(boq_path, boq, name)

    doc_data = dict(data)
    doc_data.update({
        "bill": ctx["bill"].to_dict(),
        "load": ctx["load"].to_dict(include_series=False),
        "province": ctx["province"],
    })
    docx_path = os.path.join(out_dir, f"{safe}_技术协议（模板）.docx")
    try:
        write_technical_agreement(docx_path, doc_data)
    except Exception:
        log.exception("技术协议生成失败：%s", docx_path)
        docx_path = ""
    html_path = os.path.join(out_dir, f"{safe}_方案报告.html")
    try:
        write_html_report(html_path, doc_data)
    except Exception:
        log.exception("HTML 方案报告生成失败：%s", html_path)
        html_path = ""

    snapshot = build_snapshot(name, ctx["province"], chosen, finance, params, ctx["shave_kw"])
    try:
        version_path = save_version(out_dir, name, snapshot)
    except Exception:
        log.exception("方案版本快照保存失败")
        version_path = ""

    json_path = os.path.join(out_dir, f"{safe}_项目数据.json")
    facts = _facts(ctx)
    facts["project_name"] = name
    facts["chosen"] = chosen.to_dict()
    facts["finance"] = finance
    facts["sensitivity"] = sensitivity
    facts["business"] = business
    facts["boq"] = boq
    facts["checklist"] = checklist
    facts["demand_sim"] = demand_sim
    facts["assumption_lines"] = assumption_lines
    facts["version"] = snapshot
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(facts, fh, ensure_ascii=False, indent=1)

    try:
        ledger_path = os.path.join(out_dir, "项目台账.json")
        append_entry(ledger_path, {
            "projectName": name, "outDir": out_dir, "province": ctx["province"],
            "units": chosen.units, "model": chosen.model_name, "kw": chosen.kw, "kwh": chosen.kwh,
            "epc": chosen.epc, "year1": chosen.year1, "total10y": chosen.total10y,
            "payback": chosen.payback, "npv": finance["npv"], "irr": finance["irr"],
            "lcos": finance["lcos"],
        })
    except Exception:
        log.exception("项目台账写入失败：%s", ledger_path)

    return {
        "ok": True,
        "units": chosen.units, "kw": chosen.kw, "kwh": chosen.kwh,
        "model_name": chosen.model_name, "payback": chosen.payback,
        "total10y": chosen.total10y, "year1": chosen.year1,
        "npv": finance["npv"], "irr": finance["irr"], "lcos": finance["lcos"],
        "dynamic_payback": finance["dynamic_payback"],
        "out_dir": out_dir,
        "pptx": pptx_path, "xlsx": xlsx_path, "json": json_path,
        "curves": mlist, "curve_pairs": pairs, "overview": overview,
        "boq": boq_path, "docx": docx_path, "html": html_path, "version": version_path,
        "charts": charts,
        "demand_covered": bool(demand_sim.get("covered")) if demand_sim.get("ok") else None,
        "demand_coverage": demand_sim.get("coverage") if demand_sim.get("ok") else None,
        "checklist_ok": bool(checklist.get("ok")),
    }
