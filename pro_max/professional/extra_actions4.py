# -*- coding: utf-8 -*-
"""G-05 续四：批 C —— battery / deviceCompare / pvFeedback / importPv。

- battery       电池选型：battery_catalog.compare_battery_options（Ultra v2.26 原样）
- deviceCompare 设备比选：StorageOptimizer.compare_devices + BESS_CATALOG
- pvFeedback    光伏返送详情：dialog_models.PVFeedbackModel.refresh 逐月汇总
- importPv      导入光伏数据：payload["path"] 给文件（xlsx/xls/csv）→ 自动匹配月份 → set_pv_profile
"""

from __future__ import annotations

import os

import numpy as np


def bind_battery(services):
    def battery_action(model, payload, progress, cancel):
        from pro_max.analysis.battery_catalog import compare_battery_options

        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")
        full, times, dates = model.full_load()
        first = work[next(iter(work))]

        rows_raw = compare_battery_options(
            np.asarray(full, dtype=float),
            time_labels=list(times),
            date_labels=list(dates),
            province=model.province,
            billing=getattr(first, "billing", None),
        )
        if not rows_raw:
            raise ValueError("电池选型无结果")

        rows = []
        for r in rows_raw:
            rows.append([
                str(r.get("name", r.get("model", ""))),
                str(r.get("chemistry", "?")),
                str(r.get("cycle_life", "")),
                "%.0f" % float(r.get("cost_per_kwh", 0) or 0),
                str(r.get("safety", "?")),
                "%.0f" % float(r.get("annual_revenue", 0) or 0),
                "%.1f" % float(r.get("payback_years", 0) or 0),
            ])

        best = rows_raw[0]
        return {
            "title": "电池选型",
            "text": (
                "按回收期排序，最优：%s（%s，%s 次循环）\n"
                "回收期 %.1f 年，年收益 ¥%s，ROI %.1f%%"
                % (
                    best.get("name", ""),
                    best.get("chemistry", "?"),
                    best.get("cycle_life", ""),
                    float(best.get("payback_years", 0) or 0),
                    format(float(best.get("annual_revenue", 0) or 0), ",.0f"),
                    float(best.get("roi_est", 0) or 0),
                )
            ),
            "table": {
                "headers": ["型号", "化学", "循环寿命", "单价(元/kWh)",
                            "安全", "年收益(¥)", "回收期(年)"],
                "rows": rows,
            },
        }

    services.actions["battery"] = battery_action


def bind_device_compare(services):
    def device_compare(model, payload, progress, cancel):
        from pro_max.analysis.battery_catalog import BESS_CATALOG
        from pro_max.analysis.optimizer import StorageOptimizer

        work = model.work_data()
        if not work:
            raise ValueError("无可用负荷数据")

        first = work[next(iter(work))]
        _items = list(work.values())
        arr = np.concatenate(
            [np.asarray(item.load_array, dtype=float) for item in _items], axis=0
        )
        # 日期列表要与 arr 行对齐：竖拼了所有月，却只传首月 date_labels 会让 optimizer
        # 只采样/只统计首月（v0.6.1 修 PM-09）。
        _dates = []
        for _it in _items:
            _dates.extend(list(_it.date_labels))
        if len(_dates) != arr.shape[0]:
            _dates = list(first.date_labels)
        devices = [
            {"label": v["name"], "cost": v["cost_per_kwh"]}
            for v in BESS_CATALOG.values()
        ]

        opt = StorageOptimizer(arr, list(first.time_labels), _dates)
        results = opt.compare_devices(devices)

        # compare_devices 返回 {label: {best_npv, best_payback, best_profit, best_pv}}
        # （Ultra 旧展示直接 r.get('irr') 恒为 0；这里取 best_npv 那份作代表）
        picks = []
        for name, r in results.items():
            best = (r or {}).get("best_npv") or {}
            picks.append((name, best))
        ordered = sorted(
            picks, key=lambda kv: float(kv[1].get("irr", 0) or 0), reverse=True
        )

        lines = ["设备比选结果（按 IRR 排序）："]
        rows = []
        for name, r in ordered:
            lines.append(
                "%s: IRR=%.1f%% NPV=¥%s 回收期=%.1f年"
                % (
                    name,
                    float(r.get("irr", 0) or 0),
                    format(float(r.get("npv", 0) or 0), ",.0f"),
                    float(r.get("payback", 0) or 0),
                )
            )
            rows.append([
                str(name),
                "%.1f%%" % float(r.get("irr", 0) or 0),
                "%.0f" % float(r.get("npv", 0) or 0),
                "%.1f" % float(r.get("payback", 0) or 0),
            ])

        return {
            "title": "设备比选",
            "text": "\n".join(lines),
            "table": {
                "headers": ["设备", "IRR", "NPV(¥)", "回收期(年)"],
                "rows": rows,
            },
        }

    services.actions["deviceCompare"] = device_compare


def bind_pv_feedback(services):
    def pv_feedback(model, payload, progress, cancel):
        from pro_max.analysis.demand import _parse_time_min
        from pro_max.dialog_models import PVFeedbackModel

        work = model.work_dict()
        if not work:
            raise ValueError("无可用负荷数据")

        feedback = PVFeedbackModel(work, 1.0, _parse_time_min)

        lines = []
        rows = []
        for month in feedback.months:
            sheet = feedback.refresh(month)
            summary = str(sheet.get("summary") or "")
            if summary:
                lines.append("%s — %s" % (month, summary))
            for row in (sheet.get("rows") or [])[:31]:
                rows.append([
                    str(row.get("date", "")),
                    str(row.get("energy", "")),
                    str(row.get("power", "")),
                ])

        if not lines:
            return {
                "title": "光伏返送详情",
                "text": "当前负荷数据里没有负值（返送）记录。",
                "table": {"headers": ["日期", "返送电量(kWh)", "最大返送功率(kW)"], "rows": []},
            }

        return {
            "title": "光伏返送详情",
            "text": "\n".join(lines[:24]),
            "table": {
                "headers": ["日期", "返送电量(kWh)", "最大返送功率(kW)"],
                "rows": rows[:120],
            },
        }

    services.actions["pvFeedback"] = pv_feedback


def _read_pv_table(path):
    """读光伏数据文件 → (dates:list[str], values:np.ndarray[n, k])。"""
    import pandas as pd

    ext = os.path.splitext(path)[1].lower()
    df = pd.read_csv(path) if ext == ".csv" else pd.read_excel(path)

    if df.empty:
        raise ValueError("光伏数据文件为空")

    date_col = df.columns[0]
    dates = [str(v) for v in df[date_col].astype(str).tolist()]

    nums = df.select_dtypes(include=[np.number])
    if nums.empty:
        raise ValueError("光伏数据文件没有数值列")

    return dates, nums.to_numpy(dtype=float)


def _payload_path(payload) -> str:
    """payload.path 或 payload.url（QFileDialog 的 file:// URL）→ 本地路径。"""
    payload = payload or {}
    path = str(payload.get("path") or "").strip()
    if path:
        return path

    url = str(payload.get("url") or "").strip()
    if not url:
        return ""

    if url.startswith("file:"):
        from urllib.parse import unquote, urlparse

        p = urlparse(url).path
        if p.startswith("/") and len(p) > 2 and p[2] == ":":
            p = p[1:]
        return unquote(p)

    return url


def bind_import_pv(services):
    def import_pv(model, payload, progress, cancel):
        from pro_max.analysis.pv_month_match import auto_match_pv_months
        from pro_max.analysis.month_keys import year_month_key

        path = _payload_path(payload)
        if not path:
            return {
                "title": "导入光伏数据",
                "text": (
                    "请在「光伏数据文件」中对准 data 文件后再点：当前入口需要文件路径。\n"
                    "支持 .xlsx / .xls / .csv：首列为日期，数值列为各时刻光伏功率。"
                ),
            }

        if not os.path.isfile(path):
            raise ValueError("光伏数据文件不存在：%s" % path)

        dates, values = _read_pv_table(path)

        # P1-8：日期文本统一规范成 YYYY-MM（兼容 2025/01/01、2025-1-1、时间戳）。
        pv_keys = [year_month_key(d) for d in dates]
        pv_months = sorted(set(pv_keys))
        work = model.work_data()
        load_months = list(work.keys())

        match_map = auto_match_pv_months(load_months, pv_months)

        applied = 0
        profile = {}
        for load_month, pv_month in (match_map or {}).items():
            idx = [i for i, key in enumerate(pv_keys) if key == pv_month]
            if not idx:
                continue
            arr = values[idx]
            profile[load_month] = arr
            applied += 1

        if not profile:
            raise ValueError("光伏数据与负荷月份无法匹配")

        model.set_pv_profile(profile, {"source": path, "months": applied})
        model.recalculate()

        return {
            "title": "导入光伏数据",
            "text": "已导入光伏数据：匹配 %d 个月（来源：%s）" % (applied, os.path.basename(path)),
        }

    services.actions["importPv"] = import_pv


def apply_pv_match(model, dates, values, match_map):
    """G-13：PVMonthMatchDialog 确认的「负荷月→光伏月」映射 → set_pv_profile + 重算。

    返回应用到的月份数（0 表示拿不到匹配）。
    """
    from pro_max.analysis.month_keys import year_month_key

    pv_keys = [year_month_key(d) for d in dates]
    profile = {}
    for load_month, pv_month in (match_map or {}).items():
        target = year_month_key(pv_month)
        idx = [i for i, key in enumerate(pv_keys) if key == target]
        if idx:
            profile[load_month] = values[idx]
    if not profile:
        return 0

    model.set_pv_profile(profile, {"months": len(profile)})
    model.recalculate()
    return len(profile)


def bind_import_price(services):
    """导入市场化电价（Ultra `_on_import_price` → tariff.import_market_prices）。"""

    def import_price(model, payload, progress, cancel):
        from pro_max.analysis.tariff import import_market_prices

        path = _payload_path(payload)
        if not path:
            return {
                "title": "导入市场化电价",
                "text": "请通过「导入电价」文件对话框选择 .csv / .json 电价文件。",
            }

        if not os.path.isfile(path):
            raise ValueError("电价文件不存在：%s" % path)

        res = import_market_prices(path)

        if isinstance(res, dict) and res.get("error"):
            raise ValueError(str(res["error"]))

        parts = []
        if isinstance(res, dict):
            if res.get("province"):
                parts.append("省份 %s" % res["province"])
            if res.get("count") is not None:
                parts.append("%s 条" % res["count"])
            if res.get("format"):
                parts.append(str(res["format"]))

        return {
            "title": "导入市场化电价",
            "text": "已导入市场化电价%s" % (("（%s）" % "，".join(parts)) if parts else ""),
        }

    services.actions["importPrice"] = import_price
