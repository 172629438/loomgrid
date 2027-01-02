# -*- coding: utf-8 -*-
"""充放策略生成器桥接（Pro / Pro Max 共用）。

QML 侧只跟这个 QObject 打交道：读取省份/策略组 → 载入分钟制草稿 → 编辑（带撤销）→
保存回 LoomGrid 的 Config（同一份 price_strategies 数据）→ 实时返回逐分钟 SOC/经济分析。
业务口径全部在 services.strategy_studio，这里只做状态、校验与 QVariant 序列化。
"""

from __future__ import annotations

import logging

from pathlib import Path
from typing import Any

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from services import strategy_studio as core

log = logging.getLogger(__name__)

_UNDO_LIMIT = 50
_APP_BATTERY = "strategy_studio_battery"
_APP_PRICES = "strategy_studio_prices"
_APP_BOUNDARY = "strategy_studio_boundary"
_APP_USER_PRESETS = "strategy_studio_user_presets"
_APP_DAYS = "strategy_studio_days"


def _name_text(value: Any) -> str:
    """名称类参数：None 视为空串（str(None) 会变成合法的 'None' 名称）。"""
    return "" if value is None else str(value).strip()


def _as_int_list(values: Any) -> list[int]:
    result: list[int] = []
    if isinstance(values, (list, tuple)):
        for item in values:
            try:
                month = int(item)
            except (TypeError, ValueError):
                continue
            if 1 <= month <= 12 and month not in result:
                result.append(month)
    return sorted(result)


def _months_text(months: list[int]) -> str:
    if not months:
        return "未排月"
    return "、".join(str(m) for m in months)


class StrategyStudioBridge(QObject):
    changed = Signal()
    saved = Signal(str)

    def __init__(self, cfg: Any = None, parent: QObject | None = None):
        super().__init__(parent)
        self._cfg = cfg
        self._province = ""
        self._name = ""
        self._original: str | None = None
        self._draft: list[dict[str, Any]] = []
        self._months: list[int] = []
        self._dirty = False
        self._undo: list[tuple[list[dict[str, Any]], list[int], bool]] = []
        self._redo: list[tuple[list[dict[str, Any]], list[int], bool]] = []
        self._battery = core.normalize_battery(self._load_app(_APP_BATTERY))
        self._prices = core.normalize_prices(self._load_app(_APP_PRICES))
        self._boundary = core.copy_boundary_style(self._load_app(_APP_BOUNDARY))
        self._user_presets = self._load_user_presets()
        try:
            self._days = max(1, min(core.MAX_SIM_DAYS, int(self._load_app(_APP_DAYS) or 1)))
        except (TypeError, ValueError):
            self._days = 1
        self._analysis_cache: dict[str, Any] | None = None
        self._clipboard: list[dict[str, Any]] = []

    # ------------------------------------------------------------------
    # 持久化偏好
    # ------------------------------------------------------------------

    def _load_app(self, key: str) -> Any:
        cfg = self._cfg
        getter = getattr(cfg, "app_set", None)
        if callable(getter):
            try:
                return getter(key, None)
            except Exception:
                return None
        return None

    def _save_app(self, key: str, value: Any) -> None:
        cfg = self._cfg
        setter = getattr(cfg, "set_app", None)
        if callable(setter):
            try:
                setter(key, value)
            except Exception:
                log.exception("保存策略生成器偏好失败：%s", key)

    def _load_user_presets(self) -> dict[str, dict[str, float]]:
        raw = self._load_app(_APP_USER_PRESETS)
        result: dict[str, dict[str, float]] = {}
        if isinstance(raw, dict):
            for name, values in raw.items():
                if not isinstance(values, dict) or not str(name).strip():
                    continue
                try:
                    merged = dict(core.DEFAULT_BATTERY)
                    merged.update(values)
                    result[str(name).strip()[:40]] = core.normalize_battery(merged)
                except core.StudioError:
                    continue
        return result

    def _remember(self) -> None:
        if self._province:
            self._save_app("strategy_studio_last", {
                "province": self._province,
                "name": self._name if self._original else "",
            })

    @Slot(result="QVariantMap")
    def restoreLast(self) -> dict[str, Any]:
        """恢复上次会话的省份/策略（无当前选择时由 openFor 调用）。"""
        if self._province:
            return {"ok": True}
        raw = self._load_app("strategy_studio_last")
        if not isinstance(raw, dict):
            return {"ok": False}
        province = str(raw.get("province", ""))
        if province not in self.provinces:
            return {"ok": False}
        name = str(raw.get("name", ""))
        self._province = province
        self._clear_draft()
        if name:
            group = next((g for g in self._province_groups(province) if g.get("name") == name), None)
            if group is not None:
                try:
                    self._draft = core.from_loomgrid_periods(group.get("periods") or [])
                except core.StudioError:
                    self._draft = []
                self._name = name
                self._original = name
                self._months = _as_int_list(group.get("months"))
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True, "province": province, "name": self._name}

    # ------------------------------------------------------------------
    # 只读属性
    # ------------------------------------------------------------------



    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def provinces(self) -> list[str]:
        cfg = self._cfg
        if cfg is None:
            return []
        try:
            return [str(name) for name in cfg.provinces()]
        except Exception:
            return []

    def _province_groups(self, province: str) -> list[dict[str, Any]]:
        cfg = self._cfg
        if cfg is None or not province:
            return []
        try:
            return list(cfg.get_province_groups(province) or [])
        except Exception:
            return []

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def groups(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for group in self._province_groups(self._province):
            periods = group.get("periods") or []
            try:
                minutes = core.from_loomgrid_periods(periods)
            except Exception:
                minutes = []
            stats = core.period_stats(minutes)
            months = _as_int_list(group.get("months"))
            rows.append({
                "name": str(group.get("name", "")),
                "months": months,
                "monthText": _months_text(months),
                "count": len(periods),
                "chargeHours": stats["chargeHours"],
                "dischargeHours": stats["dischargeHours"],
                "valid": not core.validate_periods(minutes),
            })
        return rows

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def state(self) -> dict[str, Any]:
        errors = core.validate_periods(self._draft)
        rows = core.display_rows(self._draft)
        return {
            "province": self._province,
            "name": self._name,
            "original": self._original or "",
            "isNew": self._original is None,
            "months": list(self._months),
            "monthText": _months_text(self._months),
            "dirty": self._dirty,
            "canUndo": bool(self._undo),
            "canRedo": bool(self._redo),
            "valid": not errors,
            "errors": errors[:8],
            "rows": rows,
            "stats": core.period_stats(self._draft),
        }

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def analysis(self) -> dict[str, Any]:
        if self._analysis_cache is None:
            try:
                self._analysis_cache = core.simulate(
                    self._draft, self._battery, self._prices, self._days
                )
            except Exception as exc:  # 防御：分析失败不能拖垮界面
                log.exception("策略分析失败")
                self._analysis_cache = {"valid": False, "errors": [str(exc)], "warnings": [],
                                         "soc": [], "states": [], "priceBands": [], "days": [],
                                         "totals": {}, "economics": {}, "stats": {}}
        return self._analysis_cache

    @Property(int, notify=changed)
    def simulationDays(self) -> int:
        return self._days

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def battery(self) -> dict[str, float]:
        return dict(self._battery)

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def prices(self) -> dict[str, float]:
        return dict(self._prices)

    @Property("QVariantMap", notify=changed)  # type: ignore[arg-type]
    def boundaryStyle(self) -> dict[str, Any]:
        return dict(self._boundary)

    @Property("QVariantList", constant=True)  # type: ignore[arg-type]
    def templates(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for name in core.template_names():
            rows.append({"name": name, "count": len(core.STRATEGY_TEMPLATES[name])})
        return rows

    @Property("QVariantList", constant=True)  # type: ignore[arg-type]
    def batteryPresets(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for name, preset in core.BATTERY_PRESETS.items():
            rows.append({"name": name, **preset})
        return rows

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def allBatteryPresets(self) -> list[dict[str, Any]]:
        """内置预设 + 用户自定义预设（自定义带 custom=True）。"""
        rows: list[dict[str, Any]] = []
        for name, preset in core.BATTERY_PRESETS.items():
            rows.append({"name": name, "custom": False, **preset})
        for name, preset in self._user_presets.items():
            rows.append({"name": name, "custom": True, **preset})
        return rows

    @Property("QVariantList", notify=changed)  # type: ignore[arg-type]
    def userBatteryPresets(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for name, preset in self._user_presets.items():
            rows.append({"name": name, **preset})
        return rows

    @Property("QVariantList", constant=True)  # type: ignore[arg-type]
    def priceTypes(self) -> list[dict[str, str]]:
        return [{"key": key, "label": core.PRICE_TYPE_DISPLAY[key]} for key in core.PRICE_ORDER]

    # ------------------------------------------------------------------
    # 草稿编辑（全部会 emit changed）
    # ------------------------------------------------------------------

    def _touch(self) -> None:
        self._dirty = True
        self._analysis_cache = None
        self.changed.emit()

    def _snapshot(self) -> tuple[list[dict[str, Any]], list[int], bool]:
        return ([dict(p) for p in self._draft], list(self._months), self._dirty)

    def _push_undo(self) -> None:
        self._undo.append(self._snapshot())
        if len(self._undo) > _UNDO_LIMIT:
            self._undo.pop(0)
        self._redo.clear()

    def _restore(self, snap: tuple[list[dict[str, Any]], list[int], bool]) -> None:
        """恢复快照（含 dirty 标志）：撤销回已保存状态时不再误标为「已修改」。"""
        self._draft, self._months, self._dirty = snap
        self._analysis_cache = None
        self.changed.emit()

    def _error(self, message: str) -> dict[str, Any]:
        return {"ok": False, "error": message}

    @Slot()
    def reload(self) -> None:
        if self._province and self._province not in self.provinces:
            self._province = ""
            self._clear_draft()
        self._analysis_cache = None
        self.changed.emit()

    def _clear_draft(self) -> None:
        self._name = ""
        self._original = None
        self._draft = []
        self._months = []
        self._dirty = False
        self._undo.clear()
        self._redo.clear()
        self._analysis_cache = None

    @Slot(str, result="QVariantMap")
    def selectProvince(self, province: str) -> dict[str, Any]:
        if province not in self.provinces:
            return self._error("省份不存在")
        self._province = province
        self._clear_draft()
        self._remember()
        self.changed.emit()
        return {"ok": True}

    @Slot(str, result="QVariantMap")
    def selectStrategy(self, name: str) -> dict[str, Any]:
        if not self._province:
            return self._error("请先选择省份")
        group = next(
            (g for g in self._province_groups(self._province) if g.get("name") == name),
            None,
        )
        if group is None:
            return self._error("策略组已不存在")
        try:
            self._draft = core.from_loomgrid_periods(group.get("periods") or [])
        except core.StudioError as exc:
            return self._error(str(exc))
        self._name = name
        self._original = name
        self._months = _as_int_list(group.get("months"))
        self._dirty = False
        self._undo.clear()
        self._redo.clear()
        self._analysis_cache = None
        self._remember()
        self.changed.emit()
        return {"ok": True}

    def _used_months(self, exclude: str | None) -> set[int]:
        used: set[int] = set()
        for group in self._province_groups(self._province):
            if exclude is not None and group.get("name") == exclude:
                continue
            used.update(_as_int_list(group.get("months")))
        return used

    @Slot(str, "QVariantList", result="QVariantMap")
    def newStrategy(self, name: str, months: Any) -> dict[str, Any]:
        if not self._province:
            return self._error("请先选择省份")
        clean = core.sanitize_name(_name_text(name))
        if not clean or not core.is_clean_name(_name_text(name)):
            return self._error("策略名称不能为空，且不能包含 / \\ : * ? \" < > |")
        if any(g.get("name") == clean for g in self._province_groups(self._province)):
            return self._error("同名策略已存在")
        chosen = _as_int_list(months)
        if not chosen:
            return self._error("请至少选择一个适用月份")
        overlap = sorted(set(chosen) & self._used_months(None))
        if overlap:
            return self._error("月份已被其他策略占用：" + "、".join(str(m) for m in overlap))
        self._name = clean
        self._original = None
        self._draft = []
        self._months = chosen
        self._dirty = True
        self._undo.clear()
        self._redo.clear()
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True}

    @Slot(int, str, str, str, str, result="QVariantMap")
    def updatePeriod(self, index: int, start_text: str, end_text: str, type_value: str, price_value: str) -> dict[str, Any]:
        if not 0 <= index < len(self._draft):
            return self._error("时段序号已失效")
        try:
            start = core.parse_time_text(start_text)
            end = core.parse_time_text(end_text)
            type_ = core.parse_type(type_value)
            price_type = core.normalize_price_type(price_value)
        except core.StudioError as exc:
            return self._error(str(exc))
        candidate = [dict(p) for p in self._draft]
        candidate[index] = {"start": start, "end": end, "type": type_, "price_type": price_type}
        self._push_undo()
        self._draft = candidate
        self._touch()
        return {"ok": True}

    @Slot(result="QVariantMap")
    def addPeriod(self) -> dict[str, Any]:
        """追加一个时段：优先找 60 分钟空档，没有就找 30 分钟空档，全排满则明确报错。"""
        length = 60
        start = self._first_free_slot(length)
        if start is None:
            length = 30
            start = self._first_free_slot(length)
        if start is None:
            return self._error("全天 24 小时已排满，请先调整或删除已有时间段再添加")
        self._push_undo()
        self._draft = [*self._draft, {"start": start, "end": min(start + length, core.MINUTES_PER_DAY),
                                    "type": "charge", "price_type": "flat"}]
        self._touch()
        return {"ok": True, "index": len(self._draft) - 1}

    def _first_free_slot(self, length: int = 60) -> int | None:
        """第一个连续空闲 length 分钟的窗口起点（按 STEP_MINUTES 对齐）；没有返回 None。"""
        length = max(core.STEP_MINUTES, int(length))
        occupied = [False] * core.MINUTES_PER_DAY
        for item in core.expand_overnight(self._draft):
            for minute in range(max(0, int(item["start"])), min(core.MINUTES_PER_DAY, int(item["end"]))):
                occupied[minute] = True
        for start in range(0, core.MINUTES_PER_DAY - length + 1, core.STEP_MINUTES):
            if not any(occupied[start:start + length]):
                return start
        return None

    @Slot(int, result="QVariantMap")
    def removePeriod(self, index: int) -> dict[str, Any]:
        if not 0 <= index < len(self._draft):
            return self._error("时段序号已失效")
        self._push_undo()
        self._draft = [p for i, p in enumerate(self._draft) if i != index]
        self._touch()
        return {"ok": True}

    @Slot(result="QVariantMap")
    def sortPeriods(self) -> dict[str, Any]:
        if len(self._draft) < 2:
            return {"ok": True}
        self._push_undo()
        self._draft = sorted(self._draft, key=lambda p: (int(p["start"]), int(p["end"])))
        self._touch()
        return {"ok": True}

    @Slot("QVariantList", str, str, result="QVariantMap")
    def batchUpdate(self, indices: Any, field: str, value: str) -> dict[str, Any]:
        if field not in ("type", "price_type"):
            return self._error("不支持的批量字段")
        try:
            parsed = core.parse_type(value) if field == "type" else core.normalize_price_type(value)
        except core.StudioError as exc:
            return self._error(str(exc))
        targets = {int(i) for i in (indices or []) if isinstance(i, (int, float)) and 0 <= int(i) < len(self._draft)}
        if not targets:
            return self._error("请选择要修改的时段")
        self._push_undo()
        draft = [dict(p) for p in self._draft]
        for index in targets:
            draft[index][field] = parsed
        self._draft = draft
        self._touch()
        return {"ok": True, "changed": len(targets)}

    @Slot(int, result="QVariantMap")
    def setSimulationDays(self, days: int) -> dict[str, Any]:
        try:
            value = max(1, min(core.MAX_SIM_DAYS, int(days)))
        except (TypeError, ValueError):
            return self._error("仿真天数必须是整数")
        self._days = value
        self._save_app(_APP_DAYS, value)
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True, "days": value}

    @Slot("QVariantList", int, result="QVariantMap")
    def movePeriods(self, indices: Any, direction: int) -> dict[str, Any]:
        """选中行整体上移(-1)/下移(+1)一位（连续块一起移动）。"""
        targets = sorted({
            int(i) for i in (indices or [])
            if isinstance(i, (int, float)) and 0 <= int(i) < len(self._draft)
        })
        if not targets:
            return self._error("请先勾选要移动的时段")
        step = -1 if int(direction) < 0 else 1
        moved = list(range(len(self._draft)))
        target_set = set(targets)
        if step < 0:
            for i in targets:
                pos = moved.index(i)
                if pos > 0 and moved[pos - 1] not in target_set:
                    moved[pos - 1], moved[pos] = moved[pos], moved[pos - 1]
        else:
            for i in reversed(targets):
                pos = moved.index(i)
                if pos < len(moved) - 1 and moved[pos + 1] not in target_set:
                    moved[pos + 1], moved[pos] = moved[pos], moved[pos + 1]
        if moved == list(range(len(self._draft))):
            return {"ok": True, "moved": False}
        self._push_undo()
        self._draft = [self._draft[i] for i in moved]
        self._touch()
        return {"ok": True, "moved": True}

    @Slot(str, result="QVariantMap")
    def applyTemplate(self, name: str) -> dict[str, Any]:
        try:
            periods = core.apply_template(name)
        except core.StudioError as exc:
            return self._error(str(exc))
        self._push_undo()
        self._draft = periods
        self._touch()
        return {"ok": True}

    @Slot(result="QVariantMap")
    def applyDerived(self) -> dict[str, Any]:
        if not self._province:
            return self._error("请先选择省份")
        month = self._months[0] if self._months else None
        periods = core.derive_from_tou(self._province, month)
        if not periods:
            return self._error("该省份没有可用的分时电价政策，无法推导")
        self._push_undo()
        self._draft = periods
        self._touch()
        return {"ok": True}

    @Slot("QVariantList", result="QVariantMap")
    def setMonths(self, months: Any) -> dict[str, Any]:
        chosen = _as_int_list(months)
        if not chosen:
            return self._error("请至少选择一个适用月份")
        overlap = sorted(set(chosen) & self._used_months(self._original))
        if overlap:
            return self._error("月份已被其他策略占用：" + "、".join(str(m) for m in overlap))
        if chosen == self._months:
            return {"ok": True}
        self._push_undo()
        self._months = chosen
        self._touch()
        return {"ok": True}

    @Slot()
    def undo(self) -> None:
        if not self._undo:
            return
        self._redo.append(self._snapshot())
        self._restore(self._undo.pop())

    @Slot()
    def redo(self) -> None:
        if not self._redo:
            return
        self._undo.append(self._snapshot())
        self._restore(self._redo.pop())

    # ------------------------------------------------------------------
    # 保存 / 删除
    # ------------------------------------------------------------------

    @Slot(result="QVariantMap")
    def saveStrategy(self) -> dict[str, Any]:
        cfg = self._cfg
        if cfg is None or not self._province:
            return self._error("配置不可用")
        name = core.sanitize_name(self._name)
        if not name or not core.is_clean_name(self._name.strip()):
            return self._error("策略名称不能为空，且不能包含 / \\ : * ? \" < > |")
        errors = core.validate_periods(self._draft)
        if errors:
            return self._error(errors[0])
        if not self._months:
            return self._error("请至少选择一个适用月份")
        used = self._used_months(self._original)
        overlap = sorted(set(self._months) & used)
        if overlap:
            return self._error("月份已被其他策略占用：" + "、".join(str(m) for m in overlap))
        names = [str(g.get("name")) for g in self._province_groups(self._province)]
        if self._original is None and name in names:
            return self._error("同名策略已存在")
        if self._original is not None and name != self._original and name in names:
            return self._error("同名策略已存在")
        periods = core.to_loomgrid_periods(self._draft)
        try:
            materialize = getattr(cfg, "materialize_province", None)
            if callable(materialize):
                materialize(self._province)
            if self._original is None:
                result = cfg.add_group(self._province, name, list(self._months), periods)
            else:
                result = cfg.update_group(self._province, self._original, name, list(self._months), periods)
        except Exception as exc:
            log.exception("保存策略失败")
            return self._error(f"保存失败：{exc}")
        if result is False:
            return self._error("保存失败：省份不存在或月份与已有策略冲突")
        self._name = name
        self._original = name
        self._dirty = False
        self._analysis_cache = None
        self._remember()
        self.saved.emit(self._province)
        self.changed.emit()
        return {"ok": True, "name": name}

    @Slot(str, str, result="QVariantMap")
    def renameStrategy(self, old_name: str, new_name: str) -> dict[str, Any]:
        """重命名当前省份的策略组（保留月份与时段）。"""
        cfg = self._cfg
        if cfg is None or not self._province:
            return self._error("配置不可用")
        clean = core.sanitize_name(_name_text(new_name))
        if not clean or not core.is_clean_name(_name_text(new_name)):
            return self._error("策略名称不能为空，且不能包含 / \\ : * ? \" < > |")
        groups = self._province_groups(self._province)
        group = next((g for g in groups if g.get("name") == old_name), None)
        if group is None:
            return self._error("策略组已不存在")
        if old_name == clean:
            return {"ok": True, "name": clean}
        if any(g.get("name") == clean for g in groups):
            return self._error("同名策略已存在")
        try:
            materialize = getattr(cfg, "materialize_province", None)
            if callable(materialize):
                materialize(self._province)
            result = cfg.update_group(
                self._province, old_name, clean,
                list(group.get("months") or []), list(group.get("periods") or []),
            )
        except Exception as exc:
            return self._error(f"重命名失败：{exc}")
        if result is False:
            return self._error("重命名失败")
        if self._original == old_name:
            self._original = clean
            self._name = clean
            self._remember()
        self.saved.emit(self._province)
        self.changed.emit()
        return {"ok": True, "name": clean}

    @Slot(str, result="QVariantMap")
    def deleteStrategy(self, name: str) -> dict[str, Any]:
        cfg = self._cfg
        if cfg is None or not self._province:
            return self._error("配置不可用")
        try:
            result = cfg.delete_group(self._province, name)
        except Exception as exc:
            return self._error(f"删除失败：{exc}")
        if result is False:
            return self._error("删除失败：策略组不存在")
        if self._original == name:
            self._clear_draft()
        self.saved.emit(self._province)
        self.changed.emit()
        return {"ok": True}

    # ------------------------------------------------------------------
    # 电池 / 电价 / 边界样式
    # ------------------------------------------------------------------

    @Slot("QVariantMap", result="QVariantMap")
    def setBattery(self, values: Any) -> dict[str, Any]:
        merged = dict(self._battery)
        if isinstance(values, dict):
            for key in core.DEFAULT_BATTERY:
                if key in values and values[key] is not None:
                    merged[key] = values[key]
        try:
            battery = core.normalize_battery(merged)
        except core.StudioError as exc:
            return self._error(str(exc))
        self._battery = battery
        self._save_app(_APP_BATTERY, dict(battery))
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True}

    @Slot(str, result="QVariantMap")
    def applyBatteryPreset(self, name: str) -> dict[str, Any]:
        preset = core.BATTERY_PRESETS.get(name) or self._user_presets.get(name)
        if not preset:
            return self._error("未知电池预设")
        merged = dict(self._battery)
        merged.update(preset)
        try:
            self._battery = core.normalize_battery(merged)
        except core.StudioError as exc:
            return self._error(str(exc))
        self._save_app(_APP_BATTERY, dict(self._battery))
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True}

    @Slot(str, result="QVariantMap")
    def saveBatteryPreset(self, name: str) -> dict[str, Any]:
        """把当前电池参数存为命名预设。"""
        raw = _name_text(name)
        clean = core.sanitize_name(raw)
        if not clean or len(raw) > 40:
            return self._error("预设名称不能为空且不超过 40 字")
        if raw in core.BATTERY_PRESETS or clean in core.BATTERY_PRESETS:
            return self._error("与内置预设同名，请换一个名称")
        self._user_presets[clean] = dict(self._battery)
        self._save_app(_APP_USER_PRESETS, {k: dict(v) for k, v in self._user_presets.items()})
        self.changed.emit()
        return {"ok": True, "name": clean}

    @Slot(str, result="QVariantMap")
    def deleteBatteryPreset(self, name: str) -> dict[str, Any]:
        if name not in self._user_presets:
            return self._error("只能删除自定义预设")
        del self._user_presets[name]
        self._save_app(_APP_USER_PRESETS, {k: dict(v) for k, v in self._user_presets.items()})
        self.changed.emit()
        return {"ok": True}

    @Slot("QVariantMap", result="QVariantMap")
    def setPrices(self, values: Any) -> dict[str, Any]:
        merged = dict(self._prices)
        if isinstance(values, dict):
            for key in core.PRICE_TYPES:
                if key in values and values[key] is not None:
                    merged[key] = values[key]
        try:
            prices = core.normalize_prices(merged)
        except core.StudioError as exc:
            return self._error(str(exc))
        self._prices = prices
        self._save_app(_APP_PRICES, dict(prices))
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True}

    @Slot(result="QVariantMap")
    def resetPrices(self) -> dict[str, Any]:
        self._prices = dict(core.DEFAULT_PRICES)
        self._save_app(_APP_PRICES, dict(self._prices))
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True}

    @Slot(result="QVariantMap")
    def suggestPrices(self) -> dict[str, Any]:
        month = self._months[0] if self._months else None
        prices = core.price_map_from_tou(self._province, month)
        self._prices = core.normalize_prices(prices)
        self._save_app(_APP_PRICES, dict(self._prices))
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True, "prices": dict(self._prices)}

    @Slot("QVariantMap", result="QVariantMap")
    def setBoundaryStyle(self, values: Any) -> dict[str, Any]:
        style = dict(self._boundary)
        if isinstance(values, dict):
            style.update(values)
        self._boundary = core.copy_boundary_style(style)
        self._save_app(_APP_BOUNDARY, dict(self._boundary))
        self.changed.emit()
        return {"ok": True}

    # ------------------------------------------------------------------
    # 导入 / 导出（桌面工具 province_config.json）
    # ------------------------------------------------------------------

    @Slot(str, result=str)
    def toLocalPath(self, value: str) -> str:
        """QML FileDialog 的 file:// URL → 本地路径（供 Canvas 导出 PNG 使用）。"""
        return str(self._local_path(value))

    @staticmethod
    def _local_path(value: str) -> Path:
        text = str(value or "").strip()
        if text.startswith("file:"):
            local = QUrl(text).toLocalFile()
            if local:
                return Path(local)
        return Path(text)

    def _assign_months(self, free: list[int], count: int) -> list[list[int]]:
        """把 free 个月份尽量均匀地分给 count 个导入策略，每个至少 1 个（够分时）。"""
        result: list[list[int]] = []
        if count <= 0:
            return result
        total = len(free)
        for index in range(count):
            start = (index * total) // count
            end = ((index + 1) * total) // count
            result.append(free[start:end] if end > start else [])
        return result

    @Slot(str, result="QVariantMap")
    def importDesktopFile(self, path_or_url: str) -> dict[str, Any]:
        cfg = self._cfg
        if cfg is None:
            return self._error("配置不可用")
        path = self._local_path(path_or_url)
        try:
            text = path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            return self._error(f"读取文件失败：{exc}")
        try:
            parsed, warnings = core.parse_desktop_config(text)
        except core.StudioError as exc:
            return self._error(str(exc))
        added = 0
        skipped = 0
        for province, entries in parsed.items():
            try:
                if province not in cfg.provinces():
                    cfg.add_province(province)
                else:
                    materialize = getattr(cfg, "materialize_province", None)
                    if callable(materialize):
                        materialize(province)
                existing = self._province_groups(province)
                names = {str(g.get("name")) for g in existing}
                used: set[int] = set()
                for group in existing:
                    used.update(_as_int_list(group.get("months")))
                free = [m for m in range(1, 13) if m not in used]
                allocation = self._assign_months(free, len(entries))
                for entry, months in zip(entries, allocation):
                    if not months:
                        skipped += 1
                        warnings.append(f"{province} / {entry['name']}：没有空闲月份，已跳过")
                        continue
                    name = str(entry["name"])
                    base = name
                    suffix = 2
                    while name in names:
                        name = f"{base} ({suffix})"
                        suffix += 1
                    periods = core.to_loomgrid_periods(entry["periods"])
                    if cfg.add_group(province, name, list(months), periods) is False:
                        skipped += 1
                        warnings.append(f"{province} / {name}：写入失败，已跳过")
                        continue
                    names.add(name)
                    added += 1
            except Exception as exc:
                log.exception("导入策略失败：%s", province)
                warnings.append(f"{province}：导入失败（{exc}）")
        self.reload()
        self.saved.emit(self._province)
        return {"ok": True, "added": added, "skipped": skipped, "warnings": warnings[:20]}

    @Slot(str, result="QVariantMap")
    def exportDesktopFile(self, path_or_url: str) -> dict[str, Any]:
        if not self._province:
            return self._error("请先选择省份")
        path = self._local_path(path_or_url)
        groups = self._province_groups(self._province)
        entries = core.groups_to_desktop_entries(groups)
        try:
            text = core.export_desktop_config({self._province: entries})
            path.write_text(text, encoding="utf-8")
        except OSError as exc:
            return self._error(f"写入文件失败：{exc}")
        return {"ok": True, "path": str(path), "count": len(entries)}

    @Slot(str, result="QVariantMap")
    def createProvince(self, name: str) -> dict[str, Any]:
        """在策略生成器里直接新建自定义省份并选中（与策略管理器同一份数据）。"""
        cfg = self._cfg
        if cfg is None:
            return self._error("配置不可用")
        clean = core.sanitize_name(_name_text(name))
        if not clean or not core.is_clean_name(_name_text(name)):
            return self._error("省份名称不能为空，且不能包含 / \\ : * ? \" < > |")
        if clean in self.provinces:
            return self._error("省份已存在")
        try:
            result = cfg.add_province(clean)
        except Exception as exc:
            return self._error(f"新建省份失败：{exc}")
        if result is False:
            return self._error("新建省份失败")
        self._province = clean
        self._clear_draft()
        self._remember()
        self.changed.emit()
        return {"ok": True, "province": clean}

    @Slot(str, result="QVariantList")
    def freeMonthsFor(self, province: str) -> list[int]:
        """目标省份未被其他策略占用的月份（复制策略到省份时用）。"""
        if not province:
            return []
        used: set[int] = set()
        for group in self._province_groups(province):
            used.update(_as_int_list(group.get("months")))
        return [month for month in range(1, 13) if month not in used]

    @Slot(str, str, "QVariantList", result="QVariantMap")
    def copyStrategyTo(self, province: str, name: str, months: Any) -> dict[str, Any]:
        """把当前草稿复制成目标省份的一个新策略组（月份须为目标省份空闲月份）。"""
        cfg = self._cfg
        if cfg is None or not province:
            return self._error("请选择目标省份")
        if province not in self.provinces:
            return self._error("目标省份不存在")
        clean = core.sanitize_name(_name_text(name))
        if not clean or not core.is_clean_name(_name_text(name)):
            return self._error("策略名称不能为空，且不能包含 / \\ : * ? \" < > |")
        errors = core.validate_periods(self._draft)
        if errors:
            return self._error(errors[0])
        chosen = _as_int_list(months)
        if not chosen:
            return self._error("请至少选择一个目标月份")
        existing = self._province_groups(province)
        if any(str(g.get("name")) == clean for g in existing):
            return self._error("目标省份已有同名策略")
        used: set[int] = set()
        for group in existing:
            used.update(_as_int_list(group.get("months")))
        overlap = sorted(set(chosen) & used)
        if overlap:
            return self._error("月份已被目标省份其他策略占用：" + "、".join(str(m) for m in overlap))
        try:
            materialize = getattr(cfg, "materialize_province", None)
            if callable(materialize):
                materialize(province)
            result = cfg.add_group(province, clean, chosen, core.to_loomgrid_periods(self._draft))
        except Exception as exc:
            return self._error(f"复制失败：{exc}")
        if result is False:
            return self._error("复制失败：目标省份不存在或月份冲突")
        self.saved.emit(province)
        self.changed.emit()
        return {"ok": True, "province": province, "name": clean}

    @Slot("QVariantList", result="QVariantMap")
    def copyPeriods(self, indices: Any) -> dict[str, Any]:
        """复制选中的时段行到内部剪贴板（粘贴到当前策略末尾）。"""
        targets = sorted({
            int(i) for i in (indices or [])
            if isinstance(i, (int, float)) and 0 <= int(i) < len(self._draft)
        })
        if not targets:
            return self._error("请先勾选要复制的时段")
        self._clipboard = [dict(self._draft[i]) for i in targets]
        return {"ok": True, "count": len(self._clipboard)}

    @Slot(result="QVariantMap")
    def pastePeriods(self) -> dict[str, Any]:
        if not self._clipboard:
            return self._error("剪贴板为空：请先勾选时段并「复制选中行」")
        self._push_undo()
        self._draft = self._draft + [dict(p) for p in self._clipboard]
        self._touch()
        return {"ok": True, "count": len(self._clipboard)}

    @Slot(result="QVariantList")
    def compareProvince(self) -> list[dict[str, Any]]:
        """当前省份全部策略组在同一电池/电价/仿真天数假设下的对比摘要（SOC 15 分钟采样）。"""
        if not self._province:
            return []
        entries: list[dict[str, Any]] = []
        for group in self._province_groups(self._province):
            try:
                minutes = core.from_loomgrid_periods(group.get("periods") or [])
            except core.StudioError:
                minutes = []
            entries.append({"name": str(group.get("name", "")), "periods": minutes})
        try:
            return core.compare_strategies(entries, self._battery, self._prices, days=self._days)
        except Exception:
            log.exception("策略对比失败")
            return []

    def _export_options(self, options: Any) -> dict[str, Any]:
        opts = options if isinstance(options, dict) else {}
        try:
            dpi = int(opts.get("dpi", 150) or 150)
        except (TypeError, ValueError):
            dpi = 150
        return {
            "theme": str(opts.get("theme", "deep") or "deep"),
            "palette": str(opts.get("palette", "obsidian") or "obsidian"),
            "background": str(opts.get("background", "theme") or "theme"),
            "dpi": dpi,
        }

    @Slot(str, "QVariantMap", result="QVariantMap")
    def exportChart(self, path_or_url: str, options: Any) -> dict[str, Any]:
        """导出当前策略的 24h 状态/SOC 图：png / jpg / jpeg / svg / pdf，可选背景与 DPI。"""
        if not self._province:
            return self._error("请先选择省份")
        path = self._local_path(path_or_url)
        try:
            from lgui.strategy_studio_export import save_schedule

            title = f"{self._name or '未命名策略'} · 24 小时状态与 SOC"
            fmt = save_schedule(
                path, self.analysis, self._boundary, title=title,
                **self._export_options(options),
            )
        except Exception as exc:
            log.exception("导出调度图失败")
            return self._error(f"导出失败：{exc}")
        return {"ok": True, "path": str(path), "format": fmt}

    @Slot(str, "QVariantMap", result="QVariantMap")
    def exportCompareChart(self, path_or_url: str, options: Any) -> dict[str, Any]:
        """导出当前省份多策略 SOC 对比图（同一套格式/背景/DPI 选项）。"""
        if not self._province:
            return self._error("请先选择省份")
        results = self.compareProvince()
        if not results:
            return self._error("没有可导出的策略")
        path = self._local_path(path_or_url)
        try:
            from lgui.strategy_studio_export import save_compare

            fmt = save_compare(
                path, results, title=f"策略对比 · {self._province}",
                **self._export_options(options),
            )
        except Exception as exc:
            log.exception("导出对比图失败")
            return self._error(f"导出失败：{exc}")
        return {"ok": True, "path": str(path), "format": fmt}

    @Slot(result="QVariantMap")
    def optimizeDraft(self) -> dict[str, Any]:
        """按当前电价时段标注 + 电池约束，用 MILP 求 24h 最优充放并写回草稿（可撤销）。"""
        try:
            result = core.optimize_schedule(self._draft, self._battery, self._prices)
        except core.StudioError as exc:
            return self._error(str(exc))
        except Exception as exc:
            log.exception("最优策略求解失败")
            return self._error(f"求解失败：{exc}")
        self._push_undo()
        self._draft = result["periods"]
        self._touch()
        return {
            "ok": True,
            "profit": result["profit"],
            "chargeKwh": result["chargeKwh"],
            "dischargeKwh": result["dischargeKwh"],
            "curtailedKwh": result["curtailedKwh"],
            "count": len(self._draft),
            "lpRevenue": result["lpRevenue"],
            "optimal": result["optimal"],
        }

    @Slot(float, result="QVariantMap")
    def forecastYear(self, flat_price: float = 0.7) -> dict[str, Any]:
        """按省分时电价 12 个月浮比预测当前策略的逐月 / 全年收益（平段价可调）。"""
        if not self._province:
            return self._error("请先选择省份")
        try:
            flat = float(flat_price)
        except (TypeError, ValueError):
            return self._error("平段电价必须是数字")
        if not 0.05 <= flat <= 5.0:
            return self._error("平段电价应在 0.05~5 元/kWh 之间")
        try:
            data = core.estimate_year(self._draft, self._battery, self._province, flat_price=flat)
        except core.StudioError as exc:
            return self._error(str(exc))
        except Exception as exc:
            log.exception("年度收益预测失败")
            return self._error(f"预测失败：{exc}")
        return {"ok": True, **data}

    @Slot(result="QVariantMap")
    def resetBattery(self) -> dict[str, Any]:
        self._battery = dict(core.DEFAULT_BATTERY)
        self._save_app(_APP_BATTERY, dict(self._battery))
        self._analysis_cache = None
        self.changed.emit()
        return {"ok": True}
