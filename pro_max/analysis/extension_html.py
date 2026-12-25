"""高级分析结果的 HTML 章节生成。"""

from __future__ import annotations

from html import escape


def _text(value):
    return escape(str(value), quote=True)


def _table(headers, rows):
    head = "".join(
        f"<th>{_text(value)}</th>" for value in headers
    )

    body = "".join(
        "<tr>"
        + "".join(f"<td>{_text(value)}</td>" for value in row)
        + "</tr>"
        for row in rows
    )

    return f"<table><tr>{head}</tr>{body}</table>"


def _note(data):
    return (
        '<p style="color:#666;font-size:12px;">'
        + _text(data.get("note", ""))
        + "</p>"
    )


def _ext_html_section(ext_results):
    if not ext_results:
        return ""

    sections = []

    rf = ext_results.get("rainflow", {})

    if rf and rf.get("equivalent_full_cycles", 0) > 0:
        sections.append(
            "<h3>🔄 电池循环寿命分析 (Rainflow)</h3>"
        )
        sections.append(_table(
            ("指标", "数值"),
            [
                ("等效全循环次数", rf["equivalent_full_cycles"]),
                ("半循环总数", rf["half_cycles"]),
                (
                    "总吞吐量",
                    f"{rf.get('total_throughput_kwh', 0):,.0f} kWh",
                ),
            ],
        ))

        sections.append("<h4>放电深度分布</h4>")
        sections.append(_table(
            ("DoD 区间", "半循环数"),
            rf.get("dod_bins", {}).items(),
        ))
        sections.append(_note(rf))

    k6 = rf.get("k6") if rf else None

    if k6:
        is_efc = k6.get("cycle_metric") == "efc"
        sections.append("<h3>🔄 循环口径（K6 · SOC 估算）</h3>")
        sections.append(_table(
            ("指标", "数值"),
            [
                (
                    "等效满循环（EFC）" if is_efc else "完整循环（配对能量）",
                    f"{k6.get('value', 0):.3f}",
                ),
                (
                    "容量基数",
                    "额定容量" if k6.get("efc_capacity_basis") == "rated"
                    else "可用容量",
                ),
                ("充电量（SOC 增量）", f"{k6.get('charge_kwh', 0):,.1f} kWh"),
                ("放电量（SOC 减量）", f"{k6.get('discharge_kwh', 0):,.1f} kWh"),
            ],
        ))
        sections.append(_note({
            "note": "基于模拟 SOC 轨迹的相邻点增量估算，非电表侧实测充放电量；"
                    "与雨流 equivalent_full_cycles 并列，互不覆盖。",
        }))

    pp = ext_results.get("peak_predict", {})

    if pp and pp.get("status") == "ok":
        sections.append(
            "<h3>📈 峰值负荷预测 (SARIMA)</h3>"
        )
        sections.append(_table(
            ("指标", "数值"),
            [
                (
                    "预测峰值",
                    f"{pp.get('predicted_max_kw', '-')} kW",
                ),
                (
                    "历史峰值",
                    f"{pp.get('historical_max_kw', '-')} kW",
                ),
                ("变化", f"{pp.get('delta_pct', 0):+.1f}%"),
            ],
        ))
        sections.append(_note(pp))

    joint = ext_results.get("joint_optimize", {})

    if joint and joint.get("status") == "ok":
        sections.append(
            "<h3>🧮 联合优化经济性 (DOPER)</h3>"
        )
        sections.append(_table(
            ("指标", "独立计算", "联合优化"),
            [
                (
                    "日节省电费",
                    "(见原报告)",
                    f"{joint.get('daily_savings', '-')} 元",
                ),
                (
                    "最大需量",
                    "(见原报告)",
                    f"{joint.get('max_grid_import_kw', '-')} kW",
                ),
            ],
        ))
        sections.append(
            '<div class="callout">'
            "💡 联合优化将峰谷套利与需量管理合并建模,"
            "避免独立计算的收益高估."
            "若联合优化收益明显低于独立计算,"
            "说明需量管理和套利存在容量冲突,"
            "建议比对后取保守值."
            "</div>"
        )

    degradation = ext_results.get("degradation", {})

    if degradation:
        sections.append(
            "<h3>🔬 电池退化预估 (Arrhenius)</h3>"
        )
        sections.append(_table(
            ("参数", "数值"),
            [
                ("电池类型", degradation.get("chemistry", "-")),
                (
                    "运行温度",
                    f"{degradation.get('ambient_temp_c', '-')}degC",
                ),
                (
                    "年均循环",
                    f"{degradation.get('cycles_per_year', '-')}次",
                ),
                (
                    "第5年 SOH",
                    f"{degradation.get('year5_soh_pct', '-')}%",
                ),
                (
                    "第10年 SOH",
                    f"{degradation.get('year10_soh_pct', '-')}%",
                ),
                (
                    "预计更换年",
                    degradation.get("replacement_year", "未触发"),
                ),
            ],
        ))

        sections.append("<h4>逐年SOH</h4>")
        sections.append(_table(
            ("年份", "SOH"),
            [
                (f"第{year}年", f"{value}%")
                for year, value in enumerate(
                    degradation.get("yearly_soh_pct", []),
                    1,
                )
            ],
        ))
        sections.append(_note(degradation))

    sequential = ext_results.get("sequential_plan", {})

    if sequential and sequential.get("status") == "ok":
        sections.append(
            "<h3>📋 序贯调度规划 (FlexPower)</h3>"
        )
        sections.append(_table(
            ("阶段", "结果"),
            [
                (
                    "Phase1 充电窗口",
                    f"{sequential.get('phase1_charge_windows', 0)}个",
                ),
                (
                    "Phase1 放电窗口",
                    f"{sequential.get('phase1_discharge_windows', 0)}个",
                ),
                (
                    "Phase2 需量峰值目标",
                    f"{sequential.get('phase2_peak_targets', 0)}个",
                ),
                (
                    "Phase3 充电余量",
                    f"{sequential.get('phase3_daily_charge_headroom_kwh', 0)}"
                    " kWh/天",
                ),
                (
                    "Phase3 放电余量",
                    f"{sequential.get('phase3_daily_discharge_headroom_kwh', 0)}"
                    " kWh/天",
                ),
            ],
        ))

        sections.append("<h4>Top3 需量峰值目标</h4>")
        sections.append(_table(
            ("日期", "时段", "负荷"),
            [
                (
                    f"第{peak['day'] + 1}天",
                    f"时段{peak['t_idx']}",
                    f"{peak['load_kw']:.0f} kW",
                )
                for peak in sequential.get(
                    "phase2_top3_peaks", []
                )
            ],
        ))
        sections.append(_note(sequential))

    if not sections:
        return ""

    return (
        "<h2>⚡ 高级分析(扩展模块 v3.0)</h2>\n"
        + "\n".join(sections)
    )


ext_html_section = _ext_html_section
