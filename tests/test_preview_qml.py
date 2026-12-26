# -*- coding: utf-8 -*-
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QUrl
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from lgui.theme import theme_map
from pro.bridge.preview_app import PreviewAppBridge


def test_preview_qml_component_loads():
    application = (
        QApplication.instance()
        or QApplication([])
    )

    QQuickStyle.setStyle("Basic")

    engine = QQmlEngine()
    bridge = PreviewAppBridge()

    bridge.attach_engine(engine)

    engine.addImageProvider(
        "lgpreview",
        bridge.image_provider(),
    )

    context = engine.rootContext()

    context.setContextProperty("app", bridge)
    context.setContextProperty("theme", theme_map("deep"))

    path = (
        Path(__file__).resolve().parents[1]
        / "pro" / "qml" / "PreviewDialog.qml"
    )

    component = QQmlComponent(
        engine,
        QUrl.fromLocalFile(str(path)),
    )

    errors = "\n".join(
        error.toString()
        for error in component.errors()
    )

    assert component.status() == QQmlComponent.Ready, errors

    dialog = component.create()

    assert dialog is not None, "\n".join(
        error.toString()
        for error in component.errors()
    )

    assert dialog.property("minimumWidth") == 1000
    # 2026-12-26 缩放适配：min 650→560（过 1280×720@125% 逻辑 1024×576）
    assert dialog.property("minimumHeight") == 560
    assert not bridge.preview.active

    dialog.deleteLater()

    application.processEvents()

    bridge.shutdown_preview()
