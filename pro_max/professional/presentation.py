
from __future__ import annotations

import math
from typing import Any

import numpy as np

from .model import ProfessionalModel, SpaceResult, month_number


TARIFF_GROUPS = {
    "春秋(3-6,10-11)": (3, 4, 5, 6, 10, 11),
    "夏季(7-9)": (7, 8, 9),
    "冬季(12-1)": (12, 1),
    "二月": (2,),
}


def safe_number(value: Any, default: float = 0.0) -> float:
    try:
        result = float(value)
        return result if math.isfinite(result) else default
    except (ValueError, TypeError):
        return default


def plain(value: Any) -> Any:
    """把计算结果转换为可传入 QVariant 的普通值。"""

    if isinstance(value, np.ndarray):
        return plain(value.tolist())

    if isinstance(value, np.generic):
        return plain(value.item())

    if isinstance(value, float):
        return value if math.isfinite(value) else None

    if isinstance(value, dict):
        return {
            str(k): plain(v)
            for k, v in value.items()
        }

    if isinstance(value, (list, tuple, set)):
        return [plain(v) for v in value]

    if isinstance(value, (str, int, bool)) or value is None:
        return value

    return str(value)


def _arrays(
    result: SpaceResult,
    direction: str,
) -> list[np.ndarray]:
    return (
        result.charge
        if direction == "charge"
        else result.discharge
    )


def _labels(
    result: SpaceResult,
    direction: str,
) -> list[str]:
    return (
        result.charge_labels
        if direction == "charge"
        else result.discharge_labels
    )


def segment_array(
    result: SpaceResult | None,
    direction: str,
    label: str,
) -> np.ndarray | None:
    if result is None:
        return None

    labels = _labels(result, direction)
    arrays = _arrays(result, direction)

    try:
        index = labels.index(label)
    except ValueError:
        return None

    return arrays[index] if index < len(arrays) else None


def segment_total(
    result: SpaceResult | None,
    direction: str,
    label: str,
) -> float:
    arr = segment_array(result, direction, label)

    if arr is None:
        return 0.0

    return safe_number(np.nansum(arr))


def visible_columns(
    model: ProfessionalModel,
) -> list[tuple[str, str]]:
    columns = []

    groups = (
        ("charge", model.charge_labels),
        ("discharge", model.discharge_labels),
    )

    for direction, labels in groups:
        for label in labels:
            if any(
                segment_total(result, direction, label) != 0
                for result in model.spaces.values()
            ):
                columns.append((direction, label))

    return columns


def monthly_table(
    model: ProfessionalModel,
) -> dict[str, Any]:
    columns = visible_columns(model)

    headers = (
        ["月份"]
        + [label for _, label in columns]
        + ["容量线(kW)", "月最小值(kWh)"]
    )

    kinds = (
        ["key"]
        + [direction for direction, _ in columns]
        + ["normal", "strong"]
    )

    rows = []
    work = model.work_data()

    for key in sorted(work):
        item = work[key]
        result = model.spaces.get(key)

        values = [
            segment_total(result, direction, label)
            for direction, label in columns
        ]

        billing = item.billing or {}
        capacity_line = safe_number(billing.get("value"))

        rows.append(
            [key]
            + [f"{v:.2f}" for v in values]
            + [
                f"{capacity_line:.0f}",
                f"{min(values) if values else 0.0:.2f}",
            ]
        )

    return {
        "headers": headers,
        "kinds": kinds,
        "rows": rows,
    }


def daily_table(
    model: ProfessionalModel,
    key: str,
) -> dict[str, Any]:
    columns = visible_columns(model)

    headers = (
        ["日期"]
        + [label for _, label in columns]
        + ["日需求(kWh)"]
    )

    kinds = (
        ["key"]
        + [direction for direction, _ in columns]
        + ["strong"]
    )

    table: dict[str, Any] = {
        "headers": headers,
        "kinds": kinds,
        "rows": [],
    }

    item = model.work_data().get(key)
    result = model.spaces.get(key)

    if item is None or result is None:
        return table

    n_days = result.days or item.days

    if model.options.estimate == "full":
        daily_needs = model.static_daily_needs(key)
    else:
        daily_needs = []

    for day in range(n_days):
        values = []

        for direction, label in columns:
            selected = segment_array(
                result,
                direction,
                label,
            )

            value = (
                safe_number(selected[day])
                if selected is not None and day < len(selected)
                else 0.0
            )

            # Ultra C4b：同索引互斥充放占位段的实际值。
            labels = _labels(result, direction)

            if label in labels:
                index = labels.index(label)

                if (
                    index < len(result.charge)
                    and index < len(result.discharge)
                    and index < len(result.charge_labels)
                    and index < len(result.discharge_labels)
                    and result.charge_labels[index]
                    == result.discharge_labels[index]
                ):
                    charge = result.charge[index]
                    discharge = result.discharge[index]

                    cv = (
                        safe_number(charge[day])
                        if day < len(charge)
                        else 0.0
                    )

                    dv = (
                        safe_number(discharge[day])
                        if day < len(discharge)
                        else 0.0
                    )

                    value = cv + dv

            values.append(value)

        minimum = min(values) if values else 0.0

        if model.options.estimate == "full":
            need = (
                daily_needs[day]
                if day < len(daily_needs)
                else 0.0
            )
        else:
            # COMPAT：Ultra 日表的 SOC 分支也展示可见段最小值。
            need = minimum

        if n_days != item.days:
            date = f"拟合曲线 {day + 1}"
        elif day < len(item.date_labels):
            date = item.date_labels[day]
        else:
            date = f"第{day + 1}天"

        table["rows"].append(
            [date]
            + [f"{v:.3f}" for v in values]
            + [f"{safe_number(need):.3f}"]
        )

    return table


def _segment_hours(
    result: SpaceResult,
    direction: str,
    index: int,
) -> float:
    """
    优先使用服务返回的实际时段。

    对 compute_segmented_spaces 返回的双向占位数组，
    优先使用相同位置的时段；若为已拆分数组，则按类型取段。
    """

    if len(result.segments) == len(_arrays(result, direction)):
        candidates = result.segments
    else:
        aliases = (
            {"charge", "充电", "充"}
            if direction == "charge"
            else {"discharge", "放电", "放"}
        )

        candidates = []

        for segment in result.segments:
            kind = segment.get("type", "")
            kind = getattr(kind, "value", kind)

            if str(kind).lower() in aliases:
                candidates.append(segment)

    if index >= len(candidates):
        return 1.0

    segment = candidates[index]

    start = safe_number(segment.get("start"))
    end = safe_number(segment.get("end"))

    hours = end - start if end > start else 24 - start + end

    return max(hours, 0.1)


def assessment(
    model: ProfessionalModel,
) -> dict[str, Any]:
    headers = [
        "电价组",
        "段类型",
        "段标签",
        "时长(h)",
        "最小功率(kW)",
        "对应月份",
        "该段总空间(kWh)",
    ]

    rows = []
    texts = []

    work = model.work_data()
    columns = visible_columns(model)

    for group_name, months in TARIFF_GROUPS.items():
        entries: dict[tuple[str, str], list[tuple]] = {}

        for key in sorted(work):
            if month_number(key) not in months:
                continue

            item = work[key]
            result = model.spaces.get(key)

            if result is None:
                continue

            for direction, label in columns:
                labels = _labels(result, direction)

                if label not in labels:
                    continue

                index = labels.index(label)

                total = segment_total(
                    result,
                    direction,
                    label,
                )

                hours = _segment_hours(
                    result,
                    direction,
                    index,
                )

                days = len(item.date_labels) or 1

                kw = total / days / hours

                entries.setdefault(
                    (direction, label),
                    [],
                ).append((kw, key, hours, total))

        if not entries:
            continue

        texts.append(f"【{group_name}】")

        min_charge = []
        min_discharge = []

        for (direction, label), values in entries.items():
            minimum, key, hours, total = min(
                values,
                key=lambda entry: entry[0],
            )

            mean = sum(v[0] for v in values) / len(values)
            maximum = max(v[0] for v in values)

            ratio = minimum / mean if mean > 0 else 1.0

            severity = (
                "充裕" if ratio >= 0.90
                else "偏紧" if ratio >= 0.75
                else "严重不足"
            )

            direction_name = (
                "充电" if direction == "charge" else "放电"
            )

            rows.append([
                group_name,
                direction_name,
                label,
                f"{hours:.1f}",
                f"{minimum:.0f}",
                key,
                f"{total:.0f}",
            ])

            texts.append(
                f"{direction_name} · {label}（{hours:.1f}h）："
                f"最小 {minimum:.0f}kW，{severity}；"
                f"瓶颈月 {key}，为组内均值 {ratio:.0%}，"
                f"最大 {maximum:.0f}kW。"
            )

            if direction == "charge":
                min_charge.append((minimum, hours, label))
            else:
                min_discharge.append(minimum)

        if min_discharge or min_charge:
            recommended_power = (
                max(min_discharge)
                if min_discharge
                else max(item[0] for item in min_charge)
            )

            texts.append(
                f"额定功率参考：≥ {recommended_power:.0f} kW"
            )

        if min_charge:
            kw, hours, label = max(
                min_charge,
                key=lambda item: item[0],
            )

            texts.append(
                f"容量参考：{kw:.0f} × {hours:.1f}"
                f" ≈ {kw * hours:.0f} kWh（{label}）"
            )

        texts.append("")

    return {
        "text": "\n".join(texts) or "暂无评估数据，请检查电价策略。",
        "table": {
            "headers": headers,
            "kinds": [
                "key",
                "normal",
                "normal",
                "normal",
                "strong",
                "normal",
                "normal",
            ],
            "rows": rows,
        },
    }


def annual_summary(
    model: ProfessionalModel,
) -> dict[str, Any]:
    charge = sum(
        safe_number(np.nansum(arr))
        for space in model.spaces.values()
        for arr in space.charge
    )

    discharge = sum(
        safe_number(np.nansum(arr))
        for space in model.spaces.values()
        for arr in space.discharge
    )

    days = model.available_days

    return {
        "months": len(model.work_data()),
        "days": days,
        "charge": charge,
        "discharge": discharge,
        "average_charge": charge / max(days, 1),
        "average_discharge": discharge / max(days, 1),
    }


def economic_text(economics: dict[str, Any]) -> str:
    if not economics:
        return "经济概览：等待计算"

    value = economics.get("payback_years")

    try:
        number = float(value) if value is not None else float("nan")
        payback = (
            f"{number:.2f}年"
            if math.isfinite(number)
            else "无法计算"
        )
    except (ValueError, TypeError):
        payback = "无法计算"

    text = (
        f"IRR {safe_number(economics.get('irr')):.2f}%"
        f"  |  NPV ¥{safe_number(economics.get('npv')):,.0f}"
        f"  |  年收益 ¥{safe_number(economics.get('annual_benefit')):,.0f}"
        f"  |  回收期 {payback}"
        f"  |  削峰 {safe_number(economics.get('reducible_kw')):.1f}kW"
    )

    if economics.get("irr_risk"):
        text += "  |  IRR仅供参考"

    return text


def snapshot(
    model: ProfessionalModel,
    selected_key: str = "",
) -> dict[str, Any]:
    keys = sorted(model.work_data())

    if selected_key not in keys:
        selected_key = keys[0] if keys else ""

    item = model.work_data().get(selected_key)

    billing = (item.billing or {}) if item else {}
    selected_months = (
        model.available_months
        if model.enabled_months is None
        else sorted(model.enabled_months)
    )

    p = model.options

    assessment_data = assessment(model)
    summary = annual_summary(model)

    steps = {
        "import": bool(model.monthly_data),
        "analyze": bool(model.spaces),
        "config": model.configured,
        "econ": bool(model.economics),
        "report": model.report_generated,
    }

    charge_options = model.charge_labels[:2]
    discharge_options = model.discharge_labels[:2]

    if len(charge_options) >= 2:
        charge_options = charge_options + ["合并充电段"]

    if len(discharge_options) >= 2:
        discharge_options = discharge_options + ["合并放电段"]

    return plain({
        "asset": model.asset,
        "province": model.province,
        "options": p.to_dict(),
        "effectiveRatedPower": model.rated_power,

        "monthly": monthly_table(model),
        "daily": daily_table(model, selected_key),

        "monthKeys": keys,
        "selectedKey": selected_key,

        "availableMonths": model.available_months,
        "selectedMonths": selected_months,
        "availableYears": model.available_years,

        "availableDays": model.available_days,
        "rawDays": model.raw_days,
        "effectiveDays": model.effective_days,

        "capacityLine": safe_number(billing.get("value")),

        "satisfiedDays": model.satisfied_days,
        "effectiveSatisfiedDays": model.effective_satisfied_days,

        "scale": model.system_scale(),
        "summary": summary,

        "assessment": assessment_data,
        "economics": model.economics,
        "economicText": economic_text(model.economics),

        "diagnostics": model.diagnostics,
        "demand": model.demand,

        "warnings": model.warnings,
        "steps": steps,

        "chargeOptions": charge_options,
        "dischargeOptions": discharge_options,

        "scenarios": ["原始数据", *model.scenarios],
        "scenario": model.active_scenario or "原始数据",

        "pv": model.pv_metadata,
        "pvCities": model.services.pv_cities,

        "services": {
            "soc": model.services.soc_needs is not None,
            "economics": model.services.economic_summary is not None,
            "pv": model.services.pv_output is not None,
            "segmentSelection": (
                model.services.relevant_segments is not None
            ),
            "actions": sorted(model.services.actions),
        },
    })
