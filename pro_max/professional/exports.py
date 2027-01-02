
from __future__ import annotations

import csv
import html
import math
from pathlib import Path
from typing import Any

import numpy as np

from .model import ProfessionalModel
from .presentation import (
    annual_summary,
    daily_table,
    economic_text,
    monthly_table,
    visible_columns,
)


CHAPTERS = (
    "overview",
    "load",
    "space",
    "config",
    "econ",
    "advice",
)


def _space_rows(
    model: ProfessionalModel,
) -> list[list[Any]]:
    table = monthly_table(model)
    columns = visible_columns(model)

    labels = [
        f"{'充电' if direction == 'charge' else '放电'}_{label}"
        for direction, label in columns
    ]

    if not labels:
        labels = [
            "充电_(未配置充电时段)",
            "放电_(未配置放电时段)",
        ]

    rows: list[list[Any]] = [
        ["月份", *labels, "月最小值(kWh)"]
    ]

    for row in table["rows"]:
        if columns:
            rows.append([
                row[0],
                *row[1:-2],
                row[-1],
            ])
        else:
            rows.append([
                row[0],
                "0.00",
                "0.00",
                "0.00",
            ])

    return rows


def _safe_cell(value: Any) -> Any:
    """
    外部资产名、日期等文本不能在 Excel 中被当作公式执行。
    纯数值字符串仍保留为数值。
    """
    if not isinstance(value, str):
        return value

    try:
        number = float(value)
        if math.isfinite(number):
            return value
    except ValueError:
        pass

    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value

    return value


def _write_csv(
    path: str | Path,
    rows: list[list[Any]],
) -> None:
    with Path(path).open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as fp:
        writer = csv.writer(fp)

        for row in rows:
            writer.writerow([
                _safe_cell(value)
                for value in row
            ])


def export_space_csv(
    model: ProfessionalModel,
    path: str | Path,
) -> None:
    _write_csv(path, _space_rows(model))


def export_report(
    model: ProfessionalModel,
    path: str | Path,
) -> None:
    path = Path(path)

    if path.suffix.lower() == ".xlsx":
        export_xlsx(model, path)
        return

    if path.suffix.lower() != ".csv":
        raise ValueError("专业分析报告仅支持 CSV / XLSX")

    rows: list[list[Any]] = [
        ["LoomGrid Pro Max - 专业分析报告"],
        ["模式", model.options.mode],
        ["省份", model.province or "无"],
        ["实际数据天数", model.available_days],
        [],
        ["月度充放电空间汇总 (kWh)"],
    ]

    monthly = monthly_table(model)

    rows.append(monthly["headers"])
    rows.extend(monthly["rows"])

    rows.extend([
        [],
        ["逐日充放电明细"],
    ])

    for key in sorted(model.work_data()):
        daily = daily_table(model, key)

        rows.append([f"--- {key} ---"])
        rows.append(daily["headers"])
        rows.extend(daily["rows"])

    _write_csv(path, rows)


def export_xlsx(
    model: ProfessionalModel,
    path: str | Path,
) -> None:
    try:
        from openpyxl import Workbook
    except ImportError as exc:
        raise RuntimeError(
            "当前环境没有可用的 openpyxl，"
            "请使用 CSV 导出"
        ) from exc

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "充放电空间"

    for i, row in enumerate(_space_rows(model)):
        if i == 0:
            sheet.append([_safe_cell(value) for value in row])
        else:
            sheet.append([
                _safe_cell(row[0]),
                *[float(value) for value in row[1:]],
            ])

    workbook.save(path)


def proposal_text(
    model: ProfessionalModel,
    chapters: list[str] | None = None,
) -> str:
    selected = set(
        CHAPTERS if chapters is None else chapters
    )

    if not selected:
        raise ValueError("至少选择一个报告章节")

    if not model.work_data():
        raise ValueError("无可用数据")

    scale = model.system_scale()
    summary = annual_summary(model)

    lines = [
        "=" * 46,
        "储能配置方案建议书",
        "=" * 46,
        "",
    ]

    modes = {
        "A": "需量管理",
        "B": "纯光伏消纳",
        "C": "光伏+峰谷",
    }

    if "overview" in selected:
        lines.extend([
            "【项目概况】",
            f"资产/表号：{model.asset}",
            f"省份：{model.province or '无'}",
            f"模式：{modes[model.options.mode]}",
            f"数据：{summary['months']}个月 / {summary['days']}天",
            "",
        ])

    if "load" in selected:
        full, _, _ = model.full_load()
        valid = full[np.isfinite(full)]

        lines.append("【负荷特征】")

        if valid.size:
            peak = float(np.max(valid))
            average = float(np.mean(valid))
            valley = float(np.min(valid))

            lines.extend([
                f"峰值：{peak:.1f} kW",
                f"均值：{average:.1f} kW",
                f"负荷率：{average / max(peak, 1):.2f}",
                f"峰谷差率：{(peak - valley) / max(peak, 1):.2f}",
            ])
        else:
            lines.append("有效负荷数据不足")

        lines.append("")

    if "space" in selected:
        lines.extend([
            "【充放电空间】",
            f"充电：{summary['charge']:,.0f} kWh",
            f"放电：{summary['discharge']:,.0f} kWh",
            f"日均充电：{summary['average_charge']:,.0f} kWh",
            f"日均放电：{summary['average_discharge']:,.0f} kWh",
            "",
        ])

    if "config" in selected:
        capacity = model.options.config_capacity
        rated = model.rated_power or (
            capacity / 2.0 if capacity > 0 else 0.0
        )

        lines.extend([
            "【推荐配置】",
            f"额定功率：{rated:.1f} kW",
            f"配置容量：{capacity:.3f} kWh",
            f"单柜数量：{scale['units']} 台",
            f"系统功率：{scale['total_power']:.1f} kW",
            f"系统容量：{scale['total_capacity']:.3f} kWh",
            "",
        ])

    if "econ" in selected:
        lines.append("【经济指标】")

        if model.economics:
            lines.append(economic_text(model.economics))

            lines.append(
                f"总投资：¥"
                f"{model.economics.get('system_cost', 0):,.0f}"
            )
        else:
            lines.append("经济指标尚未计算")

        lines.append("")

    if "advice" in selected:
        lines.append("【建议】")

        if summary["months"] < 12:
            lines.append("建议补充全年数据后进行最终投资决策。")

        for warning in model.warnings:
            lines.append(f"注意：{warning}")

        lines.append("本建议书由 LoomGrid Pro Max 自动生成。")

    return "\n".join(lines)


def export_proposal_html(
    text: str,
    path: str | Path,
) -> None:
    body = html.escape(text)

    document = (
        "<!doctype html>"
        "<html lang='zh-CN'>"
        "<head><meta charset='utf-8'>"
        "<title>储能配置方案建议书</title>"
        "<style>"
        "body{font-family:'Microsoft YaHei',sans-serif;"
        "font-size:14px;line-height:1.8;"
        "max-width:760px;margin:40px auto;color:#333}"
        "pre{white-space:pre-wrap;font-family:inherit}"
        "</style></head>"
        f"<body><pre>{body}</pre></body></html>"
    )

    Path(path).write_text(document, encoding="utf-8")
