"""策略管理 QObject 桥。"""

from __future__ import annotations
from typing import Any

import logging

from functools import wraps
from pathlib import Path

from PySide6.QtCore import (
    QObject,
    Property,
    QSettings,
    QStandardPaths,
    Signal,
    Slot,
)

from pro.model.strategy import (
    DEFAULT_RULES,
    StrategyEditor,
    StrategyError,
    StrategyRules,
    StrategyStore,
    covered_months,
)


log = logging.getLogger(__name__)


def _reply(fn):
    """将业务异常转换为固定的 QML 错误对象。"""

    @wraps(fn)
    def wrapped(self, *args):
        try:
            result = fn(self, *args)

            return {
                "ok": True,
                **(result or {}),
            }

        except StrategyError as exc:
            return {
                "ok": False,
                "title": exc.title,
                "error": str(exc),
                "close": exc.close,
            }

        except Exception as exc:
            log.exception("策略操作失败：%s", fn.__name__)

            return {
                "ok": False,
                "title": "策略操作失败",
                "error": str(exc),
                "close": False,
            }

    return wrapped


class StrategyBridge(QObject):
    treeChanged = Signal()
    draftChanged = Signal()
    selectedChanged = Signal()

    strategySelected = Signal(str)
    strategySaved = Signal(str)

    def __init__(
        self,
        parent=None,
        *,
        cfg=None,
        rules: StrategyRules | None = None,
    ):
        super().__init__(parent)

        self._rules = rules or DEFAULT_RULES

        self._cfg = cfg
        self._own_store = cfg is None

        self._tree: list[Any] = []
        self._selected = ""

        self._editor = None
        self._editing_province = ""
        self._studio = None

        self._settings = QSettings("LoomGrid", "LoomGrid Pro")

        location = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppConfigLocation
        )

        base = (
            Path(location)
            if location
            else Path.home() / ".loomgrid-pro"
        )

        self._path = base / "strategies.json"

    def _storage(self):
        # 延迟读取；损坏的文件不会导致主窗口启动失败。
        if self._cfg is None:
            self._cfg = StrategyStore(self._path)

        return self._cfg

    def _refresh(self):
        cfg = self._storage()
        tree = []

        for province in cfg.provinces():
            groups = cfg.get_province_groups(province)

            tree.append({
                "name": province,
                "covered": covered_months(groups),
                "groups": [
                    {
                        "name": group["name"],
                        "months": list(group["months"]),
                        "monthText": ",".join(
                            str(m) for m in group["months"]
                        ),
                        "count": len(group["periods"]),
                    }
                    for group in groups
                ],
            })

        self._tree = tree
        self.treeChanged.emit()

        if self._selected and not any(
            node["name"] == self._selected for node in tree
        ):
            self._set_selected("")

    def _set_selected(self, value):
        if value != self._selected:
            self._selected = value
            self.selectedChanged.emit()

    def _session(self) -> StrategyEditor:
        if self._editor is None:
            raise StrategyError("提示", "当前没有正在编辑的策略组")

        return self._editor

    @Property(QObject, constant=True)
    def studio(self):
        """充放策略生成器控制器（与策略管理共用同一 cfg / 同一 QSettings 外的 Config）。

        延迟创建：cfg=None 时待 _storage() 建好本地 StrategyStore 再挂上，避免出现第二份数据。
        """
        if self._studio is None:
            from lgui.strategy_studio_bridge import StrategyStudioBridge

            self._studio = StrategyStudioBridge(self._storage(), parent=self)
        return self._studio

    @Property("QVariantList", notify=treeChanged)  # type: ignore[arg-type]
    def tree(self):
        return self._tree

    @Property(str, notify=selectedChanged)
    def selected(self):
        return self._selected

    @Property("QVariantList", constant=True)  # type: ignore[arg-type]
    def typeLabels(self):
        return [
            self._rules.charge_label,
            self._rules.discharge_label,
        ]

    @Property("QVariantMap", notify=draftChanged)  # type: ignore[arg-type]
    def draft(self):
        if self._editor is not None:
            return self._editor.snapshot()

        return {
            "name": "",
            "months": [],
            "rows": [],
            "canUndo": False,
            "canRedo": False,
            "pending": False,
            "conflict": "",
        }

    @Slot(result="QVariantMap")
    @_reply
    def reload(self):
        cfg = self._storage()

        if self._own_store:
            cfg.reload()

        self._refresh()

    @Slot(str, str, str, result="QVariantMap")
    @_reply
    def province(self, op, old, value):
        cfg = self._storage()
        value = value.strip()

        if op == "add":
            if not value:
                return

            if value in cfg.provinces():
                raise StrategyError("错误", "省份已存在")

            if cfg.add_province(value) is False:
                raise StrategyError("错误", "新建省份失败")

        elif op == "rename":
            if not value or value == old:
                return

            if value in cfg.provinces():
                raise StrategyError("错误", "省份名称已存在")

            if not cfg.rename_province(old, value):
                raise StrategyError("错误", "重命名失败")

            if self._selected == old:
                self._set_selected(value)

        elif op == "delete":
            if hasattr(cfg, 'cfg') and old not in cfg.cfg.get('price_strategies', {}):
                raise StrategyError("错误", "内置省份不可删除，可在编辑后保存为自定义覆盖")
            if cfg.delete_province(old) is False:
                raise StrategyError("错误", "删除省份失败")

        else:
            raise StrategyError("错误", "未知省份操作")

        self._refresh()

    @Slot(str, result="QVariantMap")
    @_reply
    def choose(self, province):
        if not province:
            return

        if province not in self._storage().provinces():
            raise StrategyError("提示", "省份已不存在")

        self._set_selected(province)
        self.strategySelected.emit(province)

    @Slot(str, str, result="QVariantMap")
    @_reply
    def beginGroup(self, province, name):
        cfg = self._storage()

        if province not in cfg.provinces():
            raise StrategyError("提示", "省份已不存在")

        group = None

        if name:
            group = next(
                (
                    g for g in cfg.get_province_groups(province)
                    if g["name"] == name
                ),
                None,
            )

            if group is None:
                raise StrategyError("提示", "策略组已不存在")

        self._editor = StrategyEditor(group, self._rules)
        self._editing_province = province
        self.draftChanged.emit()

    @Slot(str, "QVariantList", result="QVariantMap")
    @_reply
    def saveGroup(self, name, months):
        editor = self._session()

        group = editor.result(name, months)
        province = self._editing_province
        cfg = self._storage()

        # 内置省份没有用户副本时先物化，避免写操作恒 False 被误报「月份重叠」。
        materialize = getattr(cfg, 'materialize_province', None)
        if callable(materialize):
            materialize(province)

        if editor.original_name is None:
            success = cfg.add_group(
                province,
                group["name"],
                group["months"],
                group["periods"],
            )
            title = "添加失败"

        else:
            success = cfg.update_group(
                province,
                editor.original_name,
                group["name"],
                group["months"],
                group["periods"],
            )
            title = "更新失败"

        if not success:
            # 旧组件先关闭组编辑器，再由省份窗口提示重叠。
            raise StrategyError(
                title,
                "保存失败：月份可能与已有策略组重叠，或配置文件写入失败。",
                close=True,
            )

        self._refresh()
        self.strategySaved.emit(province)
        # P1 #17：保存成功后清掉编辑会话，否则同一 editor 再保存一次会走
        # update_group(original_name) → 报「更新失败（月份重叠）」
        self.discardGroup()

    @Slot()
    def discardGroup(self):
        self._editor = None
        self._editing_province = ""
        self.draftChanged.emit()

    @Slot(str, str, result="QVariantMap")
    @_reply
    def deleteGroup(self, province, name):
        cfg = self._storage()
        materialize = getattr(cfg, 'materialize_province', None)
        if callable(materialize):
            materialize(province)
        if cfg.delete_group(province, name) is False:
            raise StrategyError("错误", "删除策略组失败")

        self._refresh()
        self.strategySaved.emit(province)

    @Slot(str, "QVariantMap", result="QVariantMap")
    @_reply
    def edit(self, op, args):
        editor = self._session()
        data = dict(args or {})

        try:
            match op:
                case "begin":
                    editor.begin()

                case "cancel":
                    editor.cancel()

                case "put":
                    editor.put(
                        data["index"],
                        data["start"],
                        data["end"],
                        data["typeIndex"],
                    )

                case "remove":
                    editor.remove(data["indices"])

                case "clear":
                    editor.clear()

                case "batch":
                    editor.batch_type(
                        data["indices"],
                        data["typeIndex"],
                    )

                case "classic" | "summer":
                    editor.preset(op)

                case "undo":
                    editor.undo()

                case "redo":
                    editor.redo()

                case "move":
                    editor.move(
                        data["indices"],
                        data["destination"],
                    )

                case _:
                    raise StrategyError("错误", "未知时段编辑操作")

        finally:
            # 错误操作也可能改变历史状态，例如冲突后保留 undo。
            self.draftChanged.emit()

    @Slot(str, result="QVariantMap")
    def geometryFor(self, key):
        prefix = f"strategyGeometry/{key}"

        try:
            if not self._settings.contains(f"{prefix}/width"):
                return {}

            return {
                field: int(self._settings.value(f"{prefix}/{field}"))
                for field in ("x", "y", "width", "height")
            }

        except (TypeError, ValueError):
            log.warning("无效窗口几何配置：%s", key)
            return {}

    @Slot(str, int, int, int, int)
    def saveGeometry(self, key, x, y, width, height):
        if not key or width <= 0 or height <= 0:
            return

        prefix = f"strategyGeometry/{key}"

        for field, value in (
            ("x", x),
            ("y", y),
            ("width", width),
            ("height", height),
        ):
            self._settings.setValue(f"{prefix}/{field}", value)

        self._settings.sync()

    def periods_for_month(self, province: str, month: int):
        """供后续 pipeline 构造运行快照；不直接将 QObject 交给工作线程。"""
        from pro.model.strategy import periods_for_month

        groups = self._storage().get_province_groups(province)
        return periods_for_month(groups, month)
