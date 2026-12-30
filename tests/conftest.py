# -*- coding: utf-8 -*-
"""pytest 会话级护栏。

PySide6 6.11 离屏 QML 测试：QApplication 由各测试局部创建 → 测试返回后 Python 包装对象
被回收，后续 QML 组件测试在 processEvents 里偶发 access violation（0xC0000005）。
这里建一个会话级 QApplication 并全程持有，测试内的 `QApplication.instance()` 复用它，
进程退出时由 Python 统一释放。"""
from __future__ import annotations

import os

import pytest


@pytest.fixture(scope="session", autouse=True)
def _session_qapplication():
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QT_QUICK_BACKEND", "software")

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app
