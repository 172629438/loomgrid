"""工商业储能 HTML 方案报告。"""

from __future__ import annotations

import logging
from datetime import datetime
from html import escape
from pathlib import Path

import numpy as np

from ._shared import bind_source, source
from .extension_html import _ext_html_section, _table
from .legacy_symbols import ENGINE_MODE_META

# fallback 模板要 source("ENGINE_MODE_META")（Ultra v2.16 原值，已迁入 ultra_legacy）
bind_source(ENGINE_MODE_META=ENGINE_MODE_META)


log = logging.getLogger(__name__)

TEMPLATE_PATH = Path(__file__).with_name("report_template.html")


_STYLE = """
*{margin:0;padding:0;box-sizing:border-box}
body{
 font-family:'Microsoft YaHei','PingFang SC',sans-serif;
 color:#2C3E50;line-height:1.8;background:#F5F7FA
}
.cover{
 background:linear-gradient(135deg,#1a365d 0%,#2563eb 60%,#3b82f6 100%);
 color:#fff;padding:80px 60px;text-align:center;min-height:60vh;
 display:flex;flex-direction:column;justify-content:center
}
.cover h1{font-size:36px;margin-bottom:12px;font-weight:700;letter-spacing:2px}
.cover .subtitle{font-size:18px;opacity:.85;margin-bottom:8px}
.cover .date{font-size:14px;opacity:.6;margin-top:40px}
.cover .divider{width:80px;height:3px;background:#ffffff66;margin:20px auto}
.page{
 max-width:960px;margin:0 auto;padding:40px 50px;background:#fff;
 box-shadow:0 1px 3px #00000014
}
h2{
 color:#1e40af;font-size:22px;margin:36px 0 16px;padding-bottom:8px;
 border-bottom:2px solid #e2e8f0
}
h3{color:#334155;font-size:16px;margin:20px 0 10px}
.metric-grid{display:flex;flex-wrap:wrap;gap:12px;margin:16px 0}
.metric{
 flex:1;min-width:180px;padding:16px;background:#F8FAFC;
 border-radius:10px;border:1px solid #e2e8f0;text-align:center
}
.metric .value{font-size:28px;font-weight:700;color:#1e40af}
.metric .label{font-size:13px;color:#64748b;margin-top:4px}
.metric.good .value{color:#059669}
.metric.warn .value{color:#d97706}
.metric.bad .value{color:#dc2626}
table{width:100%;border-collapse:collapse;margin:12px 0;font-size:14px}
th{
 background:#f1f5f9;padding:10px 12px;text-align:left;
 font-weight:600;color:#475569;border-bottom:2px solid #e2e8f0
}
td{padding:8px 12px;border-bottom:1px solid #f1f5f9}
tr:hover td{background:#f8fafc}
.callout,.warn-box{
 padding:14px 18px;margin:16px 0;border-radius:0 8px 8px 0;font-size:14px
}
.callout{background:#eff6ff;border-left:4px solid #3b82f6}
.warn-box{background:#fffbeb;border-left:4px solid #f59e0b}
.footer{
 text-align:center;color:#94a3b8;font-size:12px;padding:40px 0 20px;
 border-top:1px solid #e2e8f0;margin-top:40px
}
@media print{
 body{background:#fff}
 .page{box-shadow:none;padding:20px 30px}
}
"""


def _text(value):
    return escape(str(value), quote=True)


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0.0
    return value


def _pct(part, total):
    if total and total != 0:
        return int(round(part / total * 100))
    return 0


def _clean_economics(economic_summary):
    econ = dict(economic_summary or {})

    for key in (
        "annual_charge_kwh",
        "annual_discharge_kwh",
        "npv",
        "annual_benefit",
        "annual_arbitrage",
        "demand_saving",
        "system_cost",
    ):
        econ[key] = _number(econ.get(key))

    daily = econ.get("daily_cycles")

    if isinstance(daily, bool) or not isinstance(daily, (int, float)):
        annual = econ.get("annual_cycles")
        daily = _number(annual) / 365.0

    econ["daily_cycles"] = float(daily)
    return econ


def _monthly_rows(monthly_data):
    rows = []

    for month, data in sorted((monthly_data or {}).items()):
        arr = np.asarray(data.get("load_array", []))

        if arr.size == 0:
            continue

        rows.append({
            "month": month,
            "days": arr.shape[0],
            "avg": f"{float(np.nanmean(arr)):.1f}",
            "peak": f"{float(np.nanmax(arr)):.1f}",
            "valley": f"{float(np.nanmin(arr)):.1f}",
        })

    return rows


def _metrics(items):
    cards = []

    for item in items:
        label, value = item[:2]
        grade = item[2] if len(item) == 3 else ""

        cards.append(
            f'<div class="metric {_text(grade)}">'
            f'<div class="value">{_text(value)}</div>'
            f'<div class="label">{_text(label)}</div>'
            "</div>"
        )

    return '<div class="metric-grid">' + "".join(cards) + "</div>"


def _pv_section(pv_config):
    if not pv_config:
        return ""

    pv = dict(pv_config)

    annual = _number(pv.get("annual_kwh"))
    self_use = _number(pv.get("self_use_rate"))
    efficiency = _number(pv.get("efficiency"))

    return (
        "<h2>☀️ 光伏配置</h2>"
        + _table(
            ("参数", "数值"),
            [
                ("装机容量", f"{pv.get('capacity_kwp', '-')} kWp"),
                ("所在城市", pv.get("city", "-")),
                ("系统效率", f"{efficiency * 100:.0f}%"),
                ("峰值日照小时", f"{pv.get('peak_hours', '-')} h/天"),
                ("年发电量估算", f"{annual:,.0f} kWh"),
                ("自发自用率", f"{self_use:.0f}%"),
                ("模型", pv.get("model", "离线简化")),
            ],
        )
        + '<div class="callout">'
        "💡 光伏发电优先自用,余量返送电网."
        "净负荷 = 原始负荷 - 光伏发电."
        "储能系统基于净负荷进行充放电空间计算和经济性分析."
        "</div>"
    )


def _mc_data(mc):
    if not mc or not isinstance(mc.get("irr"), dict):
        return None

    irr = mc["irr"]

    return {
        "p50_irr": irr.get("p50", "-"),
        "p10_irr": irr.get("p10", "-"),
        "p90_irr": irr.get("p90", "-"),
        "loss_probability": mc.get("loss_probability", "-"),
        "n_simulations": mc.get("n_simulations", 1000),
    }


def _mc_section(mc):
    data = _mc_data(mc)

    if data is None:
        return ""

    loss = data["loss_probability"]
    grade = "bad" if _number(loss) > 10 else "good"

    cards = _metrics([
        ("P50 IRR", f"{data['p50_irr']}%"),
        ("P10 IRR(保守)", f"{data['p10_irr']}%"),
        ("P90 IRR(乐观)", f"{data['p90_irr']}%"),
        ("亏损概率", f"{loss}%", grade),
    ])

    return (
        "<h2>🎲 蒙特卡洛风险分析</h2>"
        + cards
        + '<p style="color:#666;font-size:12px;">'
        f"基于 {_text(data['n_simulations'])} 次模拟。"
        f"P10 IRR={_text(data['p10_irr'])}% "
        "意味着 90% 场景下 IRR 高于此值(保守下限);"
        f"P90 IRR={_text(data['p90_irr'])}% "
        "意味着 90% 场景下 IRR 低于此值(乐观上限)."
        "</p>"
    )


def _template_data(
    rows,
    econ,
    diag,
    sc,
    title,
    subtitle,
    now,
):
    return {
        "cover_title": title,
        "cover_subtitle": subtitle,
        "now": now,
        "diag": {
            "total_days": diag.get("total_days", "-"),
            "resolution": diag.get("resolution", "-"),
            "type": diag.get("type", "-"),
            "max_demand": diag.get("max_demand", "-"),
        },
        "sc": {
            "power_kW": sc.get("power_kW", "-"),
            "capacity_kWh": sc.get("capacity_kWh", "-"),
            "dod": sc.get("dod", 90),
            "efficiency": sc.get("efficiency", 90),
        },
        "monthly_rows": rows,
        "econ": {
            "irr": econ.get("irr", "-"),
            "npv": f"{econ['npv']:,.0f}",
            "payback_years": econ.get("payback_years", "-"),
            "annual_benefit": f"{econ['annual_benefit']:,.0f}",
            "annual_arbitrage": f"{econ['annual_arbitrage']:,.0f}",
            "demand_saving": f"{econ['demand_saving']:,.0f}",
            "arbitrage_pct": econ.get("arbitrage_pct", 0),
            "demand_pct": econ.get("demand_pct", 0),
            "system_cost": f"{econ['system_cost']:,.0f}",
        },
        "mc": _mc_data(econ.get("monte_carlo")),
        # 与旧模板分支传入的数据保持一致。
        "pv_section": "",
        "ext_html": "",
    }


def _fallback_overview(diag, sc) -> list[str]:
    """基础 HTML 报告：「项目概况」+「推荐储能配置」两节。"""
    return [
        "<h2>📋 项目概况</h2>",
        _metrics([
            ("有效数据天数", diag.get("total_days", "-")),
            ("采样分辨率", diag.get("resolution", "-")),
            ("用电类型", diag.get("type", "-")),
            ("年最大需量", f"{diag.get('max_demand', '-')} kW"),
        ]),
        "<h2>🔋 推荐储能配置</h2>",
        _metrics([
            ("推荐功率", f"{sc.get('power_kW', '-')} kW"),
            ("推荐容量", f"{sc.get('capacity_kWh', '-')} kWh"),
            ("放电深度", f"{sc.get('dod', 90)}%"),
            ("充放电效率", f"{sc.get('efficiency', 90)}%"),
        ]),
        '<div class="callout">'
        "💡 <strong>配置建议:</strong>"
        "基于历史负荷数据与充放电空间分析,"
        "推荐以上参数组合以平衡投资回报与系统可用性."
        "额定功率应能覆盖峰时放电需求,容量满足谷时充电空间."
        "</div>",
    ]


def _fallback_disclaimer() -> list[str]:
    """基础 HTML 报告：「重要声明」一节。"""
    return [
        "<h2>⚠️ 重要声明</h2>",
        '<div class="warn-box">'
        "<p><strong>1. 数据依赖:</strong>"
        "本报告基于提供的历史负荷数据测算."
        "若数据未覆盖全年典型工况"
        "(如夏季空调负荷、冬季供暖负荷),测算结果可能偏差.</p>"
        "<p><strong>2. 政策风险:</strong>"
        "峰谷电价政策、需量电费政策可能调整,"
        "实际收益受政策变动影响.</p>"
        "<p><strong>3. 现场条件:</strong>"
        "储能系统实际安装需结合现场勘测,"
        "确认空间、通风、消防、并网接入等条件.</p>"
        "<p><strong>4. 设备选型:</strong>"
        "最终设备型号、品牌需结合商务谈判确认,"
        "本报告提供的是技术参数建议.</p>"
        "</div>",
    ]


def _fallback_html(
    rows,
    econ,
    diag,
    sc,
    title,
    subtitle,
    now,
    engine_mode,
    pv_config,
):
    mode_meta = source("ENGINE_MODE_META")
    mode = mode_meta.get(engine_mode, mode_meta["professional"])
    mode_badge = f"{mode['icon']} {mode['label']}"

    parts = [
        '<!DOCTYPE html><html lang="zh"><head>',
        '<meta charset="utf-8">',
        f"<title>{_text(title)}</title>",
        f"<style>{_STYLE}</style>",
        "</head><body>",
        '<div class="cover">',
        f"<h1>{_text(title)}</h1>",
        '<div class="divider"></div>',
        f'<p class="subtitle">{_text(subtitle)}</p>',
        f'<p class="date">报告生成时间: {_text(now)}</p>',
        "</div>",
        '<div class="page">',
        *_fallback_overview(diag, sc),
        "<h2>⚡ 充放电空间分析</h2>",
        _metrics([
            ("年充电量", f"{econ['annual_charge_kwh']:,.0f} kWh"),
            ("年放电量", f"{econ['annual_discharge_kwh']:,.0f} kWh"),
            ("日均循环次数", f"{econ['daily_cycles']:.1f}"),
        ]),
        '<div class="callout">'
        "📊 <strong>解读:</strong>"
        "充放电空间反映储能系统在各月的利用率."
        "若年充电量与放电量差距较大,"
        "说明存在弃电或充放不匹配."
        "日均循环次数约 0.8~1.2 次为理想区间."
        '详见专业模式中的"月度充放电空间"标签页.'
        "</div>",
        "<h2>📊 月度负荷概要</h2>",
    ]

    if rows:
        parts.append(_table(
            ("月份", "天数", "均值(kW)", "峰值(kW)", "谷值(kW)"),
            [
                (
                    row["month"],
                    row["days"],
                    row["avg"],
                    row["peak"],
                    row["valley"],
                )
                for row in rows
            ],
        ))
    else:
        parts.append(
            '<table><tr><td colspan="5" '
            'style="text-align:center;color:#999">'
            "暂无月数据</td></tr></table>"
        )

    parts.append(_pv_section(pv_config))

    benefit = econ["annual_benefit"]
    arbitrage = econ["annual_arbitrage"]
    demand = econ["demand_saving"]

    parts.extend([
        "<h2>💰 经济分析</h2>",
        _metrics([
            ("全投资 IRR", f"{econ.get('irr', '-')}%", "good"),
            ("净现值 NPV", f"¥{econ['npv']:,.0f}"),
            ("投资回收期", f"{econ.get('payback_years', '-')} 年"),
            ("年均收益", f"¥{benefit:,.0f}"),
        ]),
        "<h3>收益明细</h3>",
        _table(
            ("收益项目", "年收益(元)", "占比"),
            [
                (
                    "峰谷套利收益",
                    f"¥{arbitrage:,.0f}",
                    f"{_pct(arbitrage, benefit)}%",
                ),
                (
                    "需量电费节省",
                    f"¥{demand:,.0f}",
                    f"{_pct(demand, benefit)}%",
                ),
                ("合计年收益", f"¥{benefit:,.0f}", "100%"),
                ("系统总投资", f"¥{econ['system_cost']:,.0f}", ""),
            ],
        ),
        _mc_section(econ.get("monte_carlo")),
        "<h2>🔍 负荷特征诊断</h2>",
        _metrics([
            ("数据完整度", f"{diag.get('completeness', '-')}%"),
            ("需量波动率", f"{diag.get('demand_volatility', '-')}%"),
            ("峰谷比", diag.get("peak_valley_ratio", "-")),
        ]),
        *_fallback_disclaimer(),
        _ext_html_section(diag.get("extensions", {})),
        '<div class="footer">',
        "<p>由 负荷曲线批量生成工具 Ultra 自动生成 | "
        f"计算引擎: {_text(mode_badge)}</p>",
    ])

    warning = (
        " | ⚠ 基础模式结果仅供参考,正式决策请使用专业模式"
        if engine_mode == "basic"
        else ""
    )

    parts.extend([
        f"<p>{_text(now)}{warning}</p>",
        "</div></div></body></html>",
    ])

    return "\n".join(parts)


def generate_html_report(
    monthly_data,
    economic_summary,
    diagnostic,
    output_path,
    company_name="",
    project_name="",
    storage_config=None,
    engine_mode="professional",
    pv_config=None,
):
    try:
        diag = diagnostic or {}
        econ = _clean_economics(economic_summary)
        sc = storage_config or {}

        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        title = project_name or "工商业储能系统配置方案"
        subtitle = company_name or ""

        rows = _monthly_rows(monthly_data)

        if TEMPLATE_PATH.exists():
            try:
                from jinja2 import Template

                template = Template(
                    TEMPLATE_PATH.read_text(encoding="utf-8"),
                    autoescape=True,
                )

                html = template.render(**_template_data(
                    rows,
                    econ,
                    diag,
                    sc,
                    title,
                    subtitle,
                    now,
                ))

                Path(output_path).write_text(
                    html,
                    encoding="utf-8",
                )
                return True, "ok"

            except Exception as exc:
                log.debug(
                    "jinja2 模板渲染失败, 回退 f-string: %s",
                    exc,
                )

        html = _fallback_html(
            rows,
            econ,
            diag,
            sc,
            title,
            subtitle,
            now,
            engine_mode,
            pv_config,
        )

        Path(output_path).write_text(html, encoding="utf-8")
        return True, output_path

    except Exception as exc:
        return False, str(exc)
