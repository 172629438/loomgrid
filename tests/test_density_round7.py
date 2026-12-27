# -*- coding: utf-8 -*-
"""界面密度持久化（第 7 轮）。

第 6 轮核实：Pro 的密度写 workspaceSettings.density（QML Settings，重启还在），
Pro Max 的 densityMode 只是 Main.qml 的局部 property，重启丢。
本轮给 Pro Max 补 bridge API：配置键 density_mode（-1 跟随设计系统 / 0 标准 / 1 紧凑），
setDensityMode() 写盘，AppBridge.densityMode 读回；Main.qml 的 densityMode 绑定到 app.densityMode。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _bridge(config_path):
    # 注意：不能在这里建 QCoreApplication——后面的 QML 测试（如 test_preview_qml）需要 QApplication，
    # 两者混用会让 Qt 直接 0xC0000409 崩溃（第 7 轮踩到）。AppBridge 的 QTimer 不启动时无需 app 实例。
    from pro_max.bridge.app import AppBridge

    return AppBridge(config_path=str(config_path))


def test_defaults_has_density_mode():
    from pro_max.ui_logic import defaults

    assert defaults()["density_mode"] == -1


def test_validated_settings_accepts_three_modes_and_rejects_others():
    import pytest

    from pro_max.ui_logic import validated_settings

    for mode in (-1, 0, 1):
        assert validated_settings({"density_mode": mode})["density_mode"] == mode

    for bad in (-2, 2, 99):
        with pytest.raises(ValueError, match="界面密度"):
            validated_settings({"density_mode": bad})


def test_bridge_persists_density_mode_across_restart(tmp_path):
    cfg = tmp_path / "workbench.json"

    first = _bridge(cfg)
    assert first.densityMode == -1

    first.setDensityMode(1)
    assert first.densityMode == 1
    assert json.loads(cfg.read_text(encoding="utf-8"))["density_mode"] == 1

    # 重启：新 bridge 读同一份配置，密度还在
    second = _bridge(cfg)
    assert second.densityMode == 1

    second.setDensityMode(0)
    third = _bridge(cfg)
    assert third.densityMode == 0

    third.setDensityMode(-1)
    fourth = _bridge(cfg)
    assert fourth.densityMode == -1


def test_bridge_ignores_invalid_density_mode(tmp_path):
    cfg = tmp_path / "workbench.json"
    bridge = _bridge(cfg)

    bridge.setDensityMode(1)
    bridge.setDensityMode(7)  # 非法值：拒绝且不改状态
    assert bridge.densityMode == 1
    assert json.loads(cfg.read_text(encoding="utf-8"))["density_mode"] == 1


def test_promax_qml_density_is_bound_to_bridge():
    """Main.qml 的 densityMode 读 app.densityMode；三档菜单写 app.setDensityMode(...)。"""
    main = (ROOT / "pro_max" / "qml" / "Main.qml").read_text(encoding="utf-8")

    assert "readonly property int densityMode: app.densityMode" in main
    assert "onTriggered: app.setDensityMode(-1)" in main
    assert "onTriggered: app.setDensityMode(0)" in main
    assert "onTriggered: app.setDensityMode(1)" in main
    # 旧的局部写死赋值必须消失，否则又变回重启丢
    assert "win.densityMode = " not in main


def test_promax_bridge_exposes_density_api():
    src = (ROOT / "pro_max" / "bridge" / "app.py").read_text(encoding="utf-8")
    assert "def densityMode(self)" in src
    assert "def setDensityMode(self, mode)" in src
    assert 'self._cfg["density_mode"] = int(mode)' in src


# 设计规范 A5.1「两档密度」表逐行对照：(控件, 紧凑, 标准, token)
A51_TABLE = [
    ("菜单栏高度", 26, 30, "menuBarHeight"),
    ("主工具条高度", 36, 44, "toolbarHeight"),
    ("普通按钮高度", 28, 32, "controlHeight"),
    ("主操作按钮高度", 32, 36, "primaryHeight"),
    ("图标按钮", 28, 32, "iconButtonSize"),
    ("输入框高度", 28, 32, "inputHeight"),
    ("下拉框高度", 28, 32, "inputHeight"),
    ("复选框可见方框", 16, 18, "checkBoxSize"),
    ("复选框交互高度", 28, 32, "controlHeight"),
    ("单选框直径", 16, 18, "checkBoxSize"),
    ("表头高度", 28, 32, "headerRowHeight"),
    ("表格行高", 26, 32, "rowHeight"),
    ("树节点行高", 26, 32, "rowHeight"),
    ("日志行高", 21, 24, "logRowHeight"),
    ("页签高度", 32, 38, "tabHeight"),
    ("底部操作栏", 48, 56, "bottomBarHeight"),
    ("状态栏", 22, 26, "statusBarHeight"),
    ("工作区边距", 12, 16, "workspacePadding"),
    ("滚动条交互宽度", 12, 14, "scrollbarWidth"),
]


def test_a51_density_table_matches_theme_tokens():
    from lgui.theme import theme_map

    compact = theme_map("light", True)
    standard = theme_map("light", False)

    for label, c, s, token in A51_TABLE:
        assert compact[token] == c, f"{label} → {token} 紧凑应为 {c}，实为 {compact[token]}"
        assert standard[token] == s, f"{label} → {token} 标准应为 {s}，实为 {standard[token]}"

    assert compact["compact"] is True and standard["compact"] is False


def test_a51_table_has_no_unmapped_row():
    """规范表 20 行：19 行映射到 token；剩下「组内间距」（区间值 6–8 / 8–12）未 token 化，写在这里备查。"""
    assert len(A51_TABLE) == 19
    from lgui.theme import theme_map

    assert "groupGap" not in theme_map("light", True)


def test_promax_bridge_theme_follows_density(tmp_path):
    cfg = tmp_path / "workbench.json"
    bridge = _bridge(cfg)

    assert bridge._theme_tokens()["compact"] is False
    assert bridge._theme_tokens()["rowHeight"] == 32

    bridge.setDensityMode(1)
    assert bridge._theme_tokens()["compact"] is True
    assert bridge._theme_tokens()["rowHeight"] == 26
    assert bridge._theme_tokens()["inputHeight"] == 28

    bridge.setDensityMode(0)
    assert bridge._theme_tokens()["compact"] is False
    assert bridge._theme_tokens()["rowHeight"] == 32


def test_promax_follow_system_theme_changes_state(tmp_path, monkeypatch):
    """行为级：followSystemTheme() 真的改 themeName 并写回配置（不是字符串 in）。"""
    import pro_max.bridge.app as bridge_mod

    monkeypatch.setattr(bridge_mod, "system_theme", lambda default="light": "light")
    cfg = tmp_path / "workbench.json"
    bridge = _bridge(cfg)

    bridge.setTheme("deep")
    assert bridge.themeName == "deep"

    assert bridge.followSystemTheme() == "light"
    assert bridge.themeName == "light"
    assert json.loads(cfg.read_text(encoding="utf-8"))["dark_theme"] is False


def test_pro_bridge_has_set_compact():
    src = (ROOT / "pro" / "bridge" / "app.py").read_text(encoding="utf-8")
    assert "def setCompact(self, compact)" in src
    assert "theme_map(name, self._compact)" in src
    main = (ROOT / "pro" / "qml" / "Main.qml").read_text(encoding="utf-8")
    assert "app.setCompact(compact === true)" in main
    assert "app.setCompact(compactMode)" in main
    assert "app.setCompact(false)" in main


def test_new_tokens_are_consumed_in_qml():
    """新增 token 至少 4 处 QML 真消费（不是只存不用）。"""
    filelist = (ROOT / "pro" / "qml" / "FileListPanel.qml").read_text(encoding="utf-8")
    assert "readonly property int headerRowHeight: theme.headerRowHeight" in filelist
    assert "readonly property int dataRowHeight: theme.rowHeight" in filelist

    exp = (ROOT / "pro" / "qml" / "ExportConfirmDialog.qml").read_text(encoding="utf-8")
    assert "actionBarHeight: t.bottomBarHeight" in exp

    fpanel = (ROOT / "pro_max" / "qml" / "FilePanel.qml").read_text(encoding="utf-8")
    assert "panelInset: theme.workspacePadding" in fpanel
    assert "headerHeight: theme.headerRowHeight" in fpanel

    mon = (ROOT / "pro_max" / "qml" / "MonitorPanel.qml").read_text(encoding="utf-8")
    assert "theme.workspacePadding" in mon

    main = (ROOT / "pro" / "qml" / "Main.qml").read_text(encoding="utf-8")
    assert "implicitHeight: theme.toolbarHeight" in main
