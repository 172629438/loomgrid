# -*- coding: utf-8 -*-
"""Pro 主窗 QML 的 tools 绑定回归（2026-12-26）。

背景：Main.qml 里 ``MainMenuBar { tools: tools }`` / ``MainNoticeQueue { tools: tools }``
两个子组件自带 ``required property var tools``，与 context property ``tools`` 同名。
Qt 6 的绑定作用域先看对象自身属性 → 自引用 → tools 为 undefined：e2e_pro 每次启动
报 5 条 Connections 警告，主菜单（打开输出 / 关于 / 导入导出配置）与通知队列
（生成完成弹窗、错误/警告提示）全部哑掉。

修法：根窗口用 ``readonly property var toolsBridge: tools`` 接住 context property，
子组件显式 ``tools: win.toolsBridge``。这里做文本级回归，防同型自引用回潮。
"""
from __future__ import annotations

import re
from pathlib import Path

PRO_QML = Path(__file__).resolve().parents[1] / "pro" / "qml"


def _main_qml() -> str:
    return (PRO_QML / "Main.qml").read_text(encoding="utf-8")


def test_main_qml_has_no_self_referential_tools_binding():
    text = _main_qml()
    assert not re.search(r"^\s*tools:\s*tools\s*$", text, re.M), (
        "Main.qml 又出现了 tools: tools 自引用绑定（Qt 6 下会解析成 undefined）"
    )


def test_main_qml_root_bridges_tools_context_property():
    text = _main_qml()
    assert "readonly property var toolsBridge: tools" in text
    # MainMenuBar 与 MainNoticeQueue 都要走根窗口桥接，不能各自另写
    assert text.count("tools: win.toolsBridge") >= 2


def test_children_do_not_declare_tools_property_under_other_name():
    """MainMenuBar / MainNoticeQueue 的属性名必须仍是 tools（内部 root.tools 依赖它）。"""
    for name in ("MainMenuBar.qml", "MainNoticeQueue.qml"):
        body = (PRO_QML / name).read_text(encoding="utf-8")
        assert "required property var tools" in body, name
