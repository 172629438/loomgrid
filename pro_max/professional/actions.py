
from __future__ import annotations

import json
import threading
from typing import Any, Callable

import numpy as np

from .model import ProfessionalModel
from .presentation import economic_text, plain


ACTION_LABELS = {
    "diagnose": "综合诊断",
    "dispatch": "调度仿真",
    "scenarioCompare": "场景对比",
    "simulation": "负荷模拟",
    "milp": "MILP精准规划",
    "forecast": "负荷预测",
    "mpc": "MPC滚动控制",
    "monteCarlo": "Monte Carlo风险分析",
    "pareto": "四目标对比",
    "optimization": "储能优化",
    "algorithmCompare": "算法对比",
    "cycle": "循环分析",
    "battery": "电池选型",
    "deviceCompare": "设备比选",
    "margin": "边际收益",
    "stress": "压力测试",
    "peakCompare": "削峰对比",
    "demandReduction": "降需测算",
    "heatmap": "空间热力图",
    "sensitivity": "敏感性分析",
    "settlement": "结算明细",
    "htmlReport": "HTML专业报告",
    "importPrice": "导入市场化电价",
    "importPv": "导入光伏数据",
    "pvFeedback": "光伏返送详情",
    "forecastExport": "导出预测结果",
}


ADVANCED_ACTIONS = {
    "dispatch",
    "scenarioCompare",
    "monteCarlo",
    "sensitivity",
    "margin",
    "stress",
    "battery",
    "peakCompare",
}


BUILTIN_ACTIONS = {
    "stress",
    "settlement",
    "heatmap",
}


def run_action(
    model: ProfessionalModel,
    name: str,
    payload: dict[str, Any],
    progress: Callable[[int, int], None],
    cancel_event: threading.Event,
) -> dict[str, Any]:
    if name not in ACTION_LABELS:
        raise ValueError(f"未知专业分析操作：{name}")

    if (
        model.options.engine == "basic"
        and name in ADVANCED_ACTIONS
    ):
        raise ValueError("该功能需要专业引擎")

    if name not in {"importPrice"} and not model.work_data():
        raise ValueError("无可用负荷数据")

    if cancel_event.is_set():
        return {"cancelled": True}

    if name == "stress" and name not in model.services.actions:
        return stress_test(model)

    if name == "settlement" and name not in model.services.actions:
        return settlement(model)

    if name == "heatmap" and name not in model.services.actions:
        return heatmap_data(model)

    fn = model.services.get_action(name)

    result = fn(
        model,
        payload,
        progress,
        cancel_event,
    )

    if cancel_event.is_set():
        return {
            "cancelled": True,
            "title": ACTION_LABELS[name],
            "text": "任务已取消",
        }

    if result is None:
        result = {}

    if not isinstance(result, dict):
        raise TypeError(f"{name} 必须返回字典")

    result = dict(result)

    if result.get("cancelled"):
        return result

    if "capacity" in result:
        if name == "milp":
            status = result.get("status", "")

            if status not in {"optimal", "feasible"}:
                raise ValueError(f"MILP求解未成功：{status}")

        model.options.update({
            "config_capacity": result["capacity"]
        })

        model.configured = model.options.config_capacity > 0
        model.report_generated = False

        if model.services.economic_summary:
            model.update_economics()

    if "scenario_data" in result:
        scenario_data = result.pop("scenario_data")
        scenario_name = str(
            result.get("scenario_name", "")
        ).strip()

        model.save_scenario(
            scenario_name,
            scenario_data,
        )

        model.recalculate()

    if "pv_profile" in result:
        profile = result.pop("pv_profile")
        metadata = result.pop("pv_metadata", {})

        model.set_pv_profile(profile, metadata)
        model.recalculate()

    result.setdefault("title", ACTION_LABELS[name])

    if "text" not in result:
        result["text"] = json.dumps(
            plain(result),
            ensure_ascii=False,
            indent=2,
        )

    return plain(result)


def stress_test(model: ProfessionalModel) -> dict[str, Any]:
    """Ultra _run_stress_test 的窗口级统计口径。"""

    # v3.2.31fix: 模式 A 下 model.rated_power 为 None，原用 100.0 兜底 → 典型负荷恒判高风险。
    # 改用已配置系统功率（台数×125）；未配置容量时明确说明无法评估。
    rated = model.rated_power
    if rated is None:
        try:
            rated = float(model.system_scale().get("total_power") or 0.0)
        except Exception:
            rated = 0.0
    if not rated or rated <= 0 or float(getattr(model.options, "config_capacity", 0.0) or 0.0) <= 0:
        return {"title": "压力测试", "text": "尚未配置储能容量，无法评估负荷增加 20% 时的过载风险。"}

    total = 0
    overload = 0

    for item in model.work_data().values():
        for row in item.load_array:
            total += 1

            valid = row[~np.isnan(row)]

            if valid.size and float(np.max(valid)) * 1.2 > rated:
                overload += 1

    pct = overload / max(total, 1) * 100

    level = (
        "高风险" if pct > 20
        else "需关注" if pct > 5
        else "正常"
    )

    return {
        "title": "压力测试",
        "text": (
            f"负荷增加20%时超过额定功率："
            f"{overload}/{total}天（{pct:.1f}%）\n"
            f"额定功率：{rated:.1f}kW\n"
            f"评估：{level}"
        ),
    }


def settlement(model: ProfessionalModel) -> dict[str, Any]:
    """
    Ultra v3.2.1 N1：
    结算只读取统一经济模型，不再次独立计算现金流。
    """

    economics = model.economics or model.update_economics()

    rows = []
    total = 0.0
    peak = 0.0

    for key, item in sorted(model.work_data().items()):
        arr = item.load_array

        daily = (
            np.nansum(np.maximum(arr, 0), axis=1)
            * 24.0
            / max(item.points, 1)
        )

        month_energy = float(np.sum(daily))

        month_peak = (
            float(np.nanmax(arr))
            if not np.all(np.isnan(arr))
            else 0.0
        )

        total += month_energy
        peak = max(peak, month_peak)

        rows.append([
            key,
            f"{month_energy:,.0f}",
            f"{month_peak:,.0f}",
            f"{month_energy / max(item.days, 1):,.0f}",
        ])

    return {
        "title": "月度负荷结算",
        "text": (
            f"全年用电 {total:,.0f} kWh"
            f"  |  最大需量 {peak:,.0f} kW\n"
            + economic_text(economics)
        ),
        "table": {
            "headers": [
                "月份",
                "用电(kWh)",
                "峰值(kW)",
                "日均(kWh)",
            ],
            "kinds": ["key", "normal", "strong", "normal"],
            "rows": rows,
        },
    }


def heatmap_data(model: ProfessionalModel) -> dict[str, Any]:
    from .presentation import monthly_table

    return {
        "title": "充放电空间热力图",
        "text": "按月份和实际可见充放电段汇总，单位 kWh。",
        "table": monthly_table(model),
        "chart": {
            "type": "spaceHeatmap",
        },
    }
