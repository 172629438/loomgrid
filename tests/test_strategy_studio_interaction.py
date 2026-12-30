# -*- coding: utf-8 -*-
"""真实事件级交互回归：用 QMouseEvent / QTest 键盘驱动内嵌生成器（拖拽/悬停/微调），
并验证关闭拦截与 leaveGenerator 自动选中。"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / "tools"


def _app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


def _pump(n=25, dt=0.02):
    app = _app()
    for _ in range(n):
        app.processEvents()
        time.sleep(dt)


def _pro_bundle(tmp_path, monkeypatch):
    _app()
    if str(TOOLS) not in sys.path:
        sys.path.append(str(TOOLS))
    from services.config import Config

    monkeypatch.setattr(Config, "FILE", str(tmp_path / "column_mapping_config.json"))
    monkeypatch.setattr(Config, "BACKUP_DIR", str(tmp_path / "config_backups"))
    from e2e_pro import EngineBundle

    bundle = EngineBundle()
    bundle.bridge.setTheme("deep")
    _pump(40)
    from PySide6.QtCore import QObject

    root = bundle.engine.rootObjects()[0]
    # 保持 Python 引用：rootObjects() 返回的包装一旦被回收，QQuickWindow 会被析构。
    bundle._test_root = root
    manager = next(o for o in root.findChildren(QObject) if "StrategyManager" in o.metaObject().className())
    return bundle, manager


def _manager_window():
    from PySide6.QtGui import QGuiApplication

    for window in QGuiApplication.topLevelWindows():
        title = str(window.title() or "")
        if window.isVisible() and ("策略管理" in title or "充放策略生成器" in title):
            return window
    return None


def _walk(item):
    yield item
    for child in item.childItems():
        yield from _walk(child)


def test_real_mouse_drag_hover_and_keyboard_nudge_inside_embedded_panel(tmp_path, monkeypatch):
    from PySide6.QtCore import QEvent, QMetaObject, QPointF, Q_ARG, QCoreApplication, Qt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtTest import QTest

    bundle, manager = _pro_bundle(tmp_path, monkeypatch)
    try:
        QMetaObject.invokeMethod(manager, "openGenerator", Q_ARG("QVariant", "浙江省"))
        _pump(60)
        assert manager.property("generatorMode") is True
        studio = bundle.bridge.strategy.studio
        assert studio.applyTemplate("两充两放典型")["ok"]
        _pump(30)
        window = _manager_window()
        assert window is not None
        chart = window.findChild(object, "strategyChart")
        assert chart is not None
        width = chart.width()
        height = chart.height()
        assert width > 400 and height > 100
        pad_l, pad_r = 48.0, 14.0
        cw = width - pad_l - pad_r
        origin = chart.mapToScene(QPointF(0, 0))

        def x_of(minute):
            return origin.x() + pad_l + minute / 1440.0 * cw

        def send(kind, x, y, button, buttons):
            event = QMouseEvent(kind, QPointF(x, y), QPointF(x, y), button, buttons,
                                Qt.KeyboardModifier.NoModifier)
            QCoreApplication.sendEvent(window, event)

        left = Qt.MouseButton.LeftButton
        none = Qt.MouseButton.NoButton
        assert [(r["start"], r["end"]) for r in studio.state["rows"]][0] == (0, 300)
        # 按住第 0 行右边缘（分钟 290）拖到 360，真实 QMouseEvent 走 MouseArea
        send(QEvent.Type.MouseButtonPress, x_of(290), origin.y() + 120, left, left)
        _pump(3)
        send(QEvent.Type.MouseMove, x_of(330), origin.y() + 120, none, left)
        send(QEvent.Type.MouseMove, x_of(360), origin.y() + 120, none, left)
        _pump(3)
        send(QEvent.Type.MouseButtonRelease, x_of(360), origin.y() + 120, left, none)
        _pump(20)
        rows = [(r["start"], r["end"]) for r in studio.state["rows"]]
        assert rows[0] == (0, 360), rows

        # 无按键移动 → 悬停高亮第 1 行
        send(QEvent.Type.MouseMove, x_of(500), origin.y() + 120, none, none)
        _pump(10)
        panel = window.findChild(object, "strategyStudioPanel")
        assert panel is not None and panel.property("hoverIndex") == 1

        # 键盘 ↑ 微调：聚焦第 0 行结束时间（06:00）→ +30 分钟到 06:30
        items = list(_walk(window.contentItem()))
        ends = [it for it in items if it.objectName() == "rowEndField"]
        assert ends, "行的结束时间输入框应存在于可视树"
        field = ends[0]
        field.forceActiveFocus()
        _pump(4)
        assert field.property("activeFocus") is True
        QTest.keyClick(window, Qt.Key.Key_Up)
        _pump(20)
        assert [(r["start"], r["end"]) for r in studio.state["rows"]][0] == (0, 390)
    finally:
        try:
            current = _manager_window()
            panel = current.findChild(object, "strategyStudioPanel") if current is not None else None
            if panel is not None:
                QMetaObject.invokeMethod(panel, "discardAndClose")
                _pump(15)
        except Exception:
            pass
        bundle.close()


def test_close_guard_and_leave_generator_auto_select(tmp_path, monkeypatch):
    from PySide6.QtCore import QMetaObject, Q_ARG

    bundle, manager = _pro_bundle(tmp_path, monkeypatch)
    try:
        QMetaObject.invokeMethod(manager, "openGenerator", Q_ARG("QVariant", ""))
        _pump(50)
        studio = bundle.bridge.strategy.studio
        assert studio.createProvince("融合省")["ok"]
        assert studio.newStrategy("融合策略", [1, 2])["ok"]
        assert studio.applyTemplate("一充一放谷电")["ok"]
        assert studio.saveStrategy()["ok"]
        QMetaObject.invokeMethod(manager, "leaveGenerator")
        _pump(30)
        assert manager.property("generatorMode") is False
        assert manager.property("selectedProvince") == "融合省"
        assert manager.property("selectedGroup") == 0
        node = next(n for n in bundle.bridge.strategy.tree if n["name"] == "融合省")
        assert [g["name"] for g in node["groups"]] == ["融合策略"]

        # 回到生成器改脏 → 直接关宿主窗口被拦截 → 放弃并关闭恢复草稿并关闭窗口
        QMetaObject.invokeMethod(manager, "openGenerator", Q_ARG("QVariant", "融合省"))
        _pump(40)
        assert studio.applyTemplate("两充两放典型")["ok"]
        _pump(10)
        assert studio.state["dirty"] is True
        window = _manager_window()
        assert window is not None
        window.close()
        _pump(25)
        assert window.isVisible() is True, "有未保存草稿时宿主窗口不应关闭"
        popup = window.findChild(object, "closeConfirmPopup")
        assert popup is not None and popup.property("visible") is True
        panel = window.findChild(object, "strategyStudioPanel")
        QMetaObject.invokeMethod(panel, "discardAndClose")
        _pump(25)
        assert window.isVisible() is False
        assert studio.state["dirty"] is False
    finally:
        bundle.close()
