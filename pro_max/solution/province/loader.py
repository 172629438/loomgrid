# -*- coding: utf-8 -*-
"""省收益模型加载器：把「储能收益测算-<省>.xlsx」按标签解析成 RevenueModel 列表。

不写死单元格坐标：按标签文字定位（放电深度 / 年运行天数 / 额定容量 / 效率 / 各电价 /
每天…循环次数 / 系统容量保持率 / EPC单价 / 需量电费减少）。
"""
from __future__ import annotations

import os
import re

from ..contracts import CycleRule, RevenueModel

__all__ = ["load_province_models", "load_for_province", "available_provinces",
           "templates_dir", "ProvinceModelError"]


class ProvinceModelError(ValueError):
    pass


def templates_dir() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates")


def _s(v) -> str:
    return "" if v is None else str(v).strip()


def _label_cells(ws, text, max_row=60, max_col=6):
    """找含某标签文本的格子（忽略空格）。"""
    key = text.replace(" ", "")
    hits = []
    for r in range(1, min(ws.max_row, max_row) + 1):
        for c in range(1, min(ws.max_column, max_col) + 1):
            v = _s(ws.cell(r, c).value).replace(" ", "")
            if key and key in v:
                hits.append((r, c, _s(ws.cell(r, c).value)))
    return hits


def _right_value(ws_val, r, c):
    """标签右侧一格（跳过空）。"""
    for cc in range(c + 1, min(ws_val.max_column, c + 4) + 1):
        v = ws_val.cell(r, cc).value
        if isinstance(v, (int, float)):
            return float(v)
    return None


def _find_value_after(ws_val, ws_f, label, max_row=60):
    hits = _label_cells(ws_val, label, max_row=max_row)
    if not hits:
        return None
    r, c, _ = hits[0]
    v = _right_value(ws_val, r, c)
    if v is not None:
        return v
    # 标签自己就在值单元格（如 B9 光伏上网价 的值在 C9）→ 看右侧
    return None


def _parse_sheet(ws_f, ws_v, sheet_name: str) -> RevenueModel:
    name = sheet_name.strip()
    m = RevenueModel(name=name, sheet=sheet_name)

    # 电价四档
    for label, attr in (("尖峰", "price_sharp"), ("高峰", "price_peak"),
                        ("平段", "price_flat"), ("低谷", "price_valley")):
        hits = _label_cells(ws_v, label)
        val = None
        for r, c, _ in hits:
            v = _right_value(ws_v, r, c)
            if v is not None:
                val = v
                break
        if val is not None:
            setattr(m, attr, float(val))
    m.price_pv = float(_find_value_after(ws_v, ws_f, "光伏上网价") or 0.0)
    m.capacity_fee = float(_find_value_after(ws_v, ws_f, "变压器容量") or 0.0)
    m.demand_fee = float(_find_value_after(ws_v, ws_f, "最大需量") or 0.0)

    # 参数
    dod = _find_value_after(ws_v, ws_f, "放电深度")
    m.dod = float(dod) if dod is not None else 0.95
    days = _find_value_after(ws_v, ws_f, "年运行天数")
    m.run_days = float(days) if days is not None else 260.0

    # 额定容量（公式 = 261*5）→ 每柜容量 + 基准柜数
    hits = _label_cells(ws_v, "额定容量")
    if hits:
        r, c, _ = hits[0]
        f = _s(ws_f.cell(r, c + 1).value)
        mm = re.match(r"=\s*([\d.]+)\s*\*\s*([\d.]+)", f)
        if mm:
            m.kwh_per_unit = float(mm.group(1))
            m.base_units = int(float(mm.group(2)))
        else:
            v = ws_v.cell(r, c + 1).value
            if isinstance(v, (int, float)):
                m.kwh_per_unit = float(v)
    if not m.kwh_per_unit:
        m.kwh_per_unit = 261.0

    # 效率（标签在 A，值在 C）
    for label, attr in (("系统综合充电效率", "charge_eff"), ("系统综合放电效率", "discharge_eff")):
        hits = _label_cells(ws_v, label)
        if hits:
            r, c, _ = hits[0]
            for cc in range(c + 1, c + 4):
                v = ws_v.cell(r, cc).value
                if isinstance(v, (int, float)):
                    setattr(m, attr, float(v))
                    break

    # 循环次数
    for r in range(1, min(ws_v.max_row, 60) + 1):
        lab = _s(ws_v.cell(r, 1).value).replace(" ", "")
        if not (lab.startswith("每天") and "循环次数" in lab):
            continue
        mid = lab[2:lab.find("循环次数")].replace("次", "").replace("数", "")
        # 如 峰谷/尖谷/峰平/尖平/峰光/尖光
        if len(mid) < 2:
            continue
        discharge = mid[0]
        charge = mid[1]
        normal = ws_v.cell(r, 2).value
        summer = ws_v.cell(r, 3).value
        m.cycles.append(CycleRule(label=mid,
                                  charge_price=charge, discharge_price=discharge,
                                  normal=float(normal or 0), summer=float(summer or 0)))

    # 系统容量保持率（10 年）
    hits = _label_cells(ws_v, "系统容量保持率", max_row=60)
    fade_col = None
    fade_start = None
    if hits:
        r, c, _ = hits[0]
        fade_col = c
        fade_start = r + 1
        for rr in range(fade_start, min(ws_v.max_row, r + 14) + 1):
            y = ws_v.cell(rr, 1).value
            if isinstance(y, (int, float)):
                v = ws_v.cell(rr, fade_col).value
                if isinstance(v, (int, float)):
                    m.fade.append(float(v))
    if not m.fade:
        m.fade = [0.95, 0.9, 0.865, 0.835, 0.81, 0.79, 0.77, 0.75, 0.73, 0.71]

    # 需量电费减少（每年，列标题含 需量）
    hits = _label_cells(ws_v, "需量电费减少", max_row=60)
    if hits:
        r, c, _ = hits[0]
        vals = []
        for rr in range(r + 1, min(ws_v.max_row, r + 12) + 1):
            v = ws_v.cell(rr, c).value
            if isinstance(v, (int, float)):
                vals.append(float(v))
        m.demand_saving = vals[0] if vals else 0.0

    # 7-9 月天数：找 B32 那类 "=B13-C32-D32" 公式
    for r in range(1, min(ws_f.max_row, 60) + 1):
        for c in range(1, min(ws_f.max_column, 6) + 1):
            f = _s(ws_f.cell(r, c).value)
            if f.startswith("=") and "B13" in f and "C" in f:
                cv = ws_v.cell(r, 3).value
                if isinstance(cv, (int, float)):
                    m.summer_days = float(cv)
                break
        if m.summer_days:
            break

    # EPC 单价
    epc = _find_value_after(ws_v, ws_f, "EPC单价")
    if epc is not None:
        m.epc_per_wh = float(epc)
    else:
        # 某些表写作 EPC 单价（元/Wh）
        epc = _find_value_after(ws_v, ws_f, "EPC单价（元/Wh）")
        if epc is not None:
            m.epc_per_wh = float(epc)

    # 业主分成比例
    hits = _label_cells(ws_v, "业主分成比例")
    if hits:
        r, c, _ = hits[0]
        v = ws_v.cell(r, c + 1).value
        if isinstance(v, (int, float)):
            m.owner_share = float(v)

    if not m.cycles:
        raise ProvinceModelError(f"sheet {sheet_name!r} 没有解析到「每天…循环次数」")

    return m


def load_province_models(path: str) -> list[RevenueModel]:
    """读取一个省 xlsx → 每个 sheet 一个 RevenueModel。"""
    try:
        import openpyxl
    except Exception as exc:  # pragma: no cover
        raise ProvinceModelError("缺少 openpyxl") from exc

    wb_f = openpyxl.load_workbook(path, data_only=False)
    wb_v = openpyxl.load_workbook(path, data_only=True)
    try:
        out = []
        for sn in wb_f.sheetnames:
            out.append(_parse_sheet(wb_f[sn], wb_v[sn], sn))
        if not out:
            raise ProvinceModelError(f"省模型 xlsx 没有任何 sheet: {path}")
        return out
    finally:
        wb_f.close()
        wb_v.close()


def available_provinces() -> list[str]:
    """templates 目录里已有的省模型（文件名「储能收益测算-<省>.xlsx」）。"""
    d = templates_dir()
    out = []
    for f in os.listdir(d):
        m = re.match(r"^储能收益测算-(.+)\.xlsx$", f)
        if m:
            out.append(m.group(1).strip())
    return sorted(out)


def load_for_province(province: str) -> list[RevenueModel]:
    """按省名找 templates 目录下的 xlsx。"""
    d = templates_dir()
    key = (province or "").replace("省", "").strip()
    if not key:
        avail = "、".join(available_provinces()) or "（无）"
        raise ProvinceModelError(f"未指定省份；当前已有省模型：{avail}")
    cands = [f for f in os.listdir(d) if f.endswith(".xlsx") and key in f]
    if not cands:
        # 没有省 xlsx 模板 → 按 services.tou 的分时电价政策推导通用模型（兜底）
        try:
            from .generic import build_generic_models
            generic = build_generic_models(province)
        except Exception:
            generic = []
        if generic:
            return generic
        avail = "、".join(available_provinces()) or "（无）"
        raise ProvinceModelError(
            f"没有找到 {key} 的储能收益测算模板（当前已有：{avail}；"
            f"可把「储能收益测算-{key}.xlsx」放入 {d}）"
        )
    return load_province_models(os.path.join(d, cands[0]))
