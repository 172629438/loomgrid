# -*- coding: utf-8 -*-
"""桌面工具 province_config.json（version 5，分钟制）的导入导出。"""
from __future__ import annotations

import json

from collections.abc import Mapping, Sequence
from typing import Any

from .constants import StudioError
from .periods import normalize_price_type, parse_type, sanitize_name, validate_periods


def parse_desktop_config(text: str) -> tuple[dict[str, list[dict[str, Any]]], list[str]]:
    """解析桌面工具 province_config.json → {省: [{name, periods(分钟)}]}；附警告列表。

    兼容 version < 3 的小时制旧数据与 < 5 的缺 price_type 数据。
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise StudioError(f"JSON 解析失败：{exc}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("provinces"), dict):
        raise StudioError("不是有效的策略配置：缺少 provinces")
    try:
        version = int(data.get("version", 1))
    except (TypeError, ValueError):
        version = 1
    warnings: list[str] = []
    result: dict[str, list[dict[str, Any]]] = {}
    for province, pdata in data["provinces"].items():
        if not isinstance(pdata, dict) or not isinstance(pdata.get("strategies"), dict):
            warnings.append(f"省份「{province}」结构无效，已跳过")
            continue
        entries: list[dict[str, Any]] = []
        for name, raw_periods in pdata["strategies"].items():
            if not isinstance(raw_periods, list):
                warnings.append(f"策略「{name}」时段不是列表，已跳过")
                continue
            periods: list[dict[str, Any]] = []
            bad = False
            for raw in raw_periods:
                if not isinstance(raw, dict):
                    bad = True
                    break
                try:
                    if version < 3:
                        start = int(round(float(raw.get("start", 0)) * 60))
                        end = int(round(float(raw.get("end", 0)) * 60))
                    else:
                        start = int(round(float(raw.get("start", 0))))
                        end = int(round(float(raw.get("end", 0))))
                    type_ = parse_type(raw.get("type", "charge"))
                    price_type = normalize_price_type(raw.get("price_type", "flat"))
                except (TypeError, ValueError, StudioError):
                    bad = True
                    break
                periods.append({"start": start, "end": end, "type": type_, "price_type": price_type})
            if bad:
                warnings.append(f"策略「{name}」含无效时段，已跳过")
                continue
            errors = validate_periods(periods)
            if errors:
                warnings.append(f"策略「{name}」有 {len(errors)} 条问题：{errors[0]}")
            clean_name = sanitize_name(name) or "策略"
            entries.append({"name": clean_name, "periods": periods})
        if entries:
            result[str(province)] = entries
    return result, warnings


def groups_to_desktop_entries(groups: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """LoomGrid 策略组（小时制）→ 桌面工具格式的策略列表（分钟制）。"""
    from .periods import from_loomgrid_periods

    entries: list[dict[str, Any]] = []
    for group in groups:
        try:
            periods = from_loomgrid_periods(group.get("periods") or [])
        except StudioError:
            periods = []
        entries.append({"name": str(group.get("name", "策略")), "periods": periods})
    return entries


def export_desktop_config(provinces: Mapping[str, Sequence[Mapping[str, Any]]]) -> str:
    """导出为桌面工具可识别的 province_config.json（version 5，分钟制）。"""
    out: dict[str, Any] = {"provinces": {}, "version": 5}
    for province, entries in provinces.items():
        strategies: dict[str, list[dict[str, Any]]] = {}
        for entry in entries:
            name = sanitize_name(str(entry.get("name", "策略"))) or "策略"
            if name in strategies:
                # 消毒后重名（如「A/B」与「A:B」）不能互相覆盖：加序号后缀
                base_name = name
                suffix = 2
                while name in strategies:
                    name = f"{base_name} ({suffix})"
                    suffix += 1
            periods: list[dict[str, Any]] = []
            for p in entry.get("periods") or []:
                periods.append({
                    "start": int(p.get("start", 0)),
                    "end": int(p.get("end", 0)),
                    "type": str(p.get("type", "charge")),
                    "price_type": normalize_price_type(p.get("price_type", "flat")),
                })
            strategies[name] = periods
        out["provinces"][str(province)] = {"strategies": strategies}
    return json.dumps(out, ensure_ascii=False, indent=2)


__all__ = ["parse_desktop_config", "groups_to_desktop_entries", "export_desktop_config"]
