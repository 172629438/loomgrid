# -*- coding: utf-8 -*-
"""G-05 续：三个额外 action adapter（sensitivity / peakCompare / cycle）。

都是 pro_max.analysis 已有算法的薄包装（risk / demand / algorithms.battery）。
其余未接的 action（milp / optimization / pareto / scenarioCompare / htmlReport / deviceCompare /
demandReduction / simulation / algorithmCompare / battery / importPv / pvFeedback）暂缺 —— 不注册（disabled）。
"""

from __future__ import annotations

import numpy as np


def bind_sensitivity(services):
    def sensitivity(model, payload, progress, cancel):
        from pro_max.analysis.risk import run_sensitivity_analysis

        econ = services.economic_summary
        if econ is None:
            raise ValueError("经济分析服务未接入")

        peak, valley = model.price_params()
        cost = float(getattr(model.options, "system_cost_per_kwh", 750.0) or 750.0)

        ranges = {
            "peak_price": (round(peak * 0.8, 2), round(peak * 1.2, 2), 5),
            "valley_price": (round(valley * 0.8, 2), round(valley * 1.2, 2), 5),
            "system_cost_per_kwh": (cost * 0.8, cost * 1.2, 5),
        }
        res = run_sensitivity_analysis(lambda **kw: econ(model, **kw), ranges)

        rows = []
        for param, sweep in res.items():
            for value, irr, npv, payback in sweep:
                rows.append([param, str(value), str(irr), str(npv), str(payback)])

        return {
            "title": "敏感性分析",
            "text": "对 %s 各取 5 档扫描（IRR / NPV / 回收期）" % "、".join(res),
            "table": {
                "headers": ["参数", "取值", "IRR (%)", "NPV (¥)", "回收期 (年)"],
                "rows": rows,
            },
        }

    services.actions["sensitivity"] = sensitivity


def bind_peak_compare(services):
    def peak_compare(model, payload, progress, cancel):
        from pro_max.analysis.demand import load_array_to_series, compare_windows

        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")

        lines = []
        rows = []
        for key in sorted(work):
            item = work[key]
            try:
                s = load_array_to_series(item.load_array, item.time_labels, item.date_labels)
                w = compare_windows(s)
            except Exception:
                continue
            lines.append(
                "%s: 固定窗 %.1f / 滑窗 %.1f kW（Δ %.1f）"
                % (key, w["fixed_max"], w["sliding_max"], w["delta_kw"])
            )
            rows.append([
                str(key),
                "%.1f" % w["fixed_max"],
                "%.1f" % w["sliding_max"],
                "%.1f" % w["delta_kw"],
            ])

        return {
            "title": "削峰对比",
            "text": "\n".join(lines[:12]) or "无可算月份",
            "table": {
                "headers": ["月份", "固定窗最大需量(kW)", "滑窗最大需量(kW)", "差值(kW)"],
                "rows": rows,
            },
        }

    services.actions["peakCompare"] = peak_compare


def bind_cycle(services):
    def cycle(model, payload, progress, cancel):
        from algorithms.battery import rainflow_count

        depths = []
        for res in model.spaces.values():
            for d in range(res.days):
                ch = sum(float(s[d]) for s in res.charge if d < len(s))
                dh = sum(float(s[d]) for s in res.discharge if d < len(s))
                depths.append(min(ch, dh))

        if not depths:
            raise ValueError("无充放电空间数据")

        arr = np.asarray(depths, dtype=float)
        cap = float(getattr(model.options, "config_capacity", 0) or 0)
        # 与 economics._rainflow_annual_cycles 同口径：分母用可用容量 cap*dod（旧写法用额定容量，EFC 差 1/dod）。
        _dod = float(getattr(model.options, "dod", 95) or 95) / 100.0

        out = rainflow_count(arr, capacity_ref=(cap * _dod) if cap > 0 else 1.0)

        return {
            "title": "循环分析",
            "text": (
                "雨流计数（逐日）：整循环 %s 个、半循环 %s 个；EFC %s"
                % (out.get("n_full"), len(out.get("half_cycles") or []), out.get("efc"))
            ),
            "table": {
                "headers": ["指标", "值"],
                "rows": [
                    ["整循环数", str(out.get("n_full"))],
                    ["半循环数", str(len(out.get("half_cycles") or []))],
                    ["EFC（等效满充放）", str(out.get("efc"))],
                ],
            },
        }

    services.actions["cycle"] = cycle
