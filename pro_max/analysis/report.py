"""统一储能方案报告生成。"""

from __future__ import annotations

from datetime import datetime
from html import escape


class ReportEngine:
    """输入报告上下文，输出文本、HTML 或 Markdown。"""

    _SECTIONS = (
        ("overview", "项目概况"),
        ("load", "负荷特征"),
        ("space", "充放电空间"),
        ("config", "推荐配置"),
        ("econ", "经济指标"),
    )

    @classmethod
    def generate(cls, ctx, fmt="text"):
        if fmt == "html":
            return cls._html(ctx)

        if fmt == "markdown":
            return cls._md(ctx)

        return cls._text(ctx)

    @classmethod
    def _text(cls, ctx):
        lines = [
            "=" * 50,
            "          储能配置方案建议书",
            "=" * 50,
            "",
        ]

        for key, title in cls._SECTIONS:
            section = ctx.get(key)

            if not section:
                continue

            lines.append(f"【{title}】")

            for name, value in section.items():
                lines.append(f"{name}: {value}")

            lines.append("")

        if ctx.get("advice"):
            lines.append("【建议】")

            for advice in ctx["advice"]:
                lines.append(f"• {advice}")

            lines.append("")

        timestamp = datetime.now().strftime(
            "%Y-%m-%d %H:%M"
        )

        lines.append(
            f"由Ultra v2.31自动生成 | {timestamp}"
        )
        lines.append("=" * 50)

        return "\n".join(lines)

    @classmethod
    def _html(cls, ctx):
        text = escape(
            cls._text(ctx)
        ).replace("\n", "<br>")

        return (
            '<!DOCTYPE html><html><head>'
            '<meta charset="utf-8">'
            "<style>"
            "body{font-family:'Microsoft YaHei',sans-serif;"
            "font-size:13px;line-height:1.8;"
            "max-width:700px;margin:40px auto;color:#333}"
            "h2{border-bottom:2px solid #2563EB}"
            ".highlight{color:#2563EB;font-weight:bold}"
            "</style></head>"
            f"<body>{text}</body></html>"
        )

    @classmethod
    def _md(cls, ctx):
        return (
            cls._text(ctx)
            .replace("【", "## ")
            .replace("】", "")
        )

    @staticmethod
    def from_diagnosis(report: dict) -> dict:
        """将工程师综合诊断适配为旧 ReportEngine 上下文。"""

        if "error" in report:
            return {
                "overview": {
                    "分析状态": "失败",
                    "原因": report["error"],
                }
            }

        profile = report.get("data_profile") or {}
        consumer = report.get("consumer") or {}
        demand = report.get("demand") or {}
        quality = report.get("load_quality") or {}
        spaces = report.get("spaces") or {}
        rec = report.get("recommendation") or {}
        economics = report.get("economics") or {}
        tariff = report.get("tariff") or {}

        def rename(source, fields):
            return {
                label: source[key]
                for key, label in fields
                if key in source
            }

        overview = rename(
            profile,
            (
                ("n_days", "数据天数"),
                ("resolution", "时间分辨率"),
            ),
        )

        overview.update(
            rename(
                tariff,
                (
                    ("province", "省份"),
                    ("month", "月份"),
                    ("mode", "电价模式"),
                    ("as_of", "电价数据截至"),
                ),
            )
        )

        overview.update(
            rename(
                quality,
                (
                    ("grade", "数据质量等级"),
                    ("score", "数据健康分"),
                ),
            )
        )

        load_section = rename(
            consumer,
            (
                ("type", "用户类型"),
                ("load_factor", "负荷率"),
            ),
        )

        load_section.update(
            rename(
                demand,
                (
                    ("max_demand", "最大需量(kW)"),
                    ("p95_demand", "P95需量(kW)"),
                    ("reducible", "可削减功率(kW)"),
                ),
            )
        )

        advice = list(report.get("risks") or [])

        if tariff.get("stale_warning"):
            advice.insert(
                0,
                str(tariff["stale_warning"]),
            )

        if report.get("quality_abort_reason"):
            advice.insert(
                0,
                report["quality_abort_reason"],
            )

        return {
            "overview": overview,
            "load": load_section,
            "space": rename(
                spaces,
                (
                    ("charge_kwh", "充电空间(kWh)"),
                    ("discharge_kwh", "放电空间(kWh)"),
                    ("error", "空间计算"),
                ),
            ),
            "config": rename(
                rec,
                (
                    ("power_kw", "推荐功率(kW)"),
                    ("capacity_kwh", "推荐容量(kWh)"),
                    ("duration_h", "时长(h)"),
                    ("charge_mode", "充放模式"),
                    ("dod", "放电深度"),
                    ("reasoning", "推荐依据"),
                    ("note", "说明"),
                ),
            ),
            "econ": rename(
                economics,
                (
                    ("system_cost_per_kwh", "系统单价(元/kWh)"),
                    ("spread", "峰谷价差(元/kWh)"),
                    ("daily_revenue", "日收益(元)"),
                    ("annual_revenue", "年收益(元)"),
                    ("est_cost", "总投资(元)"),
                    ("payback_years", "回收期(年)"),
                    ("roi_est", "简单ROI(%)"),
                    ("dr_revenue", "需求响应收益(元)"),
                    ("efficiency_note", "效率说明"),
                    ("note", "说明"),
                ),
            ),
            "advice": advice,
        }
