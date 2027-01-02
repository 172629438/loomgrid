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
    # 与 pro/app.py、pro_max/app.py 一致：Controls 样式必须在 QApplication 创建前定好。
    # 以前是 test_preview_qml 在进程内 QQuickStyle.setStyle("Basic") 顺带设置的；
    # 该测试改子进程隔离后主进程再没人设 → 默认样式与 qml_kit 的定制控件打架、离屏崩溃变频繁。
    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")

    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    import gc

    gc.collect()
    gc.disable()          # 见 _gc_between_tests：循环 GC 改到测试边界的安全点手动跑
    yield app
    gc.enable()
    gc.collect()


@pytest.fixture(autouse=True)
def _gc_between_tests(request):
    """循环 GC 只在测试边界的安全点跑，不在 Qt 的 C++ 调用栈里被自动触发。

    2027-01-01 实测：完整套件里离屏 QML 测试偶发 access violation（processEvents 期间
    PySide 包装对象被 Python 循环 GC 回收）。会话期 gc.disable() 后同套件不再崩；
    这里每条测试后 collect(0)（便宜），每 100 条做一次 full collect。"""
    import gc

    yield
    _n = getattr(_gc_between_tests, "n", 0) + 1
    _gc_between_tests.n = _n
    if _n % 100 == 0:
        gc.collect()
    else:
        gc.collect(0)
