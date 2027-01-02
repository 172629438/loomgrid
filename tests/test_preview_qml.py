# -*- coding: utf-8 -*-
from __future__ import annotations

import os
import subprocess
import sys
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


def _run_preview_qml_load():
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


def test_preview_qml_component_loads():
    """在独立子进程里跑 QML 加载（与 test_main_window_qml.py 同法）。

    同进程内 QQmlEngine 的 QQuickWindow 在 deleteLater()+processEvents() 时，
    完整套件里会触发 Qt 离屏后端的 access violation（0xC0000005，Python 侧栈顶就是
    processEvents）；单跑则稳定通过。按进程隔离后不再受同进程其它 QML 测试的影响。
    """
    code = (
        "import os, sys\n"
        "sys.path.insert(0, r'%s')\n"
        "sys.path.insert(0, r'%s')\n"
        "from test_preview_qml import _run_preview_qml_load\n"
        "_run_preview_qml_load()\n"
        "print('PREVIEW_QML_OK')\n"
    ) % (str(Path(__file__).resolve().parents[1]), str(Path(__file__).resolve().parent))
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", code], cwd=str(Path(__file__).resolve().parents[1]),
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=240, env=env)
    out = (r.stdout or "") + (r.stderr or "")
    assert r.returncode == 0 and "PREVIEW_QML_OK" in out, out[-3000:]
