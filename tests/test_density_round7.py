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
    from pro_max.model.ui_logic import defaults

    assert defaults()["density_mode"] == -1


def test_validated_settings_accepts_three_modes_and_rejects_others():
    import pytest

    from pro_max.model.ui_logic import validated_settings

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


# 设计规范 A5.1「两档密度」表 → token 映射（直接从规范文档读表逐行核对，不手拄期望值）
import re

SPEC_PATH = ROOT / "notes" / "refactor" / "gpt-ui-redesign-2026-12-27.md"

A51_TOKENS = {
    "菜单栏高度": ("menuBarHeight",),
    "主工具条高度": ("toolbarHeight",),
    "普通按钮高度": ("controlHeight",),
    "主操作按钮高度": ("primaryHeight",),
    "图标按钮": ("iconButtonSize",),          # 28×28 / 32×32 → 边宽
    "输入框高度": ("inputHeight",),
    "下拉框高度": ("inputHeight",),
    "复选框可见方框": ("checkBoxSize",),
    "复选框交互高度": ("controlHeight",),
    "单选框直径": ("checkBoxSize",),
    "表头高度": ("headerRowHeight",),
    "表格行高": ("rowHeight",),
    "树节点行高": ("rowHeight",),
    "日志行高": ("logRowHeight",),
    "页签高度": ("tabHeight",),
    "底部操作栏": ("bottomBarHeight",),
    "状态栏": ("statusBarHeight",),
    "工作区边距": ("workspacePadding",),
    "组内间距": ("groupGapMin", "groupGapMax"),   # 6–8 / 8–12 区间值 → 上下限两个 token
    "滚动条交互宽度": ("scrollbarWidth",),
}


def _a51_rows():
    """从规范文档 A5.1 节读表：[(控件, 紧凑格, 标准格), ...]。

    从标题行读到表格结束（第一个不 startsWith('|') 的行），不靠字符窗口切片。
    """
    lines = SPEC_PATH.read_text(encoding="utf-8").splitlines()
    start = next(
        i for i, line in enumerate(lines)
        if line.strip().startswith("### A5.1 两档密度")
    )
    rows = []
    for line in lines[start + 1:]:
        s = line.strip()
        if rows and not s.startswith("|"):
            break
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) != 3 or cells[0] == "控件" or set(cells[0]) <= set("-: "):
            continue
        rows.append(tuple(cells))
    return rows


def _numbers(cell):
    return [int(x) for x in re.findall(r"\d+", cell)]


def test_a51_spec_table_fully_mapped():
    """规范表 20 行一行不少，且每行都有 token（包括区间值的组内间距）。"""
    rows = _a51_rows()
    assert len(rows) == 20, f"规范 A5.1 表应为 20 行，实读 {len(rows)} 行：{[r[0] for r in rows]}"
    assert [r[0] for r in rows] == list(A51_TOKENS), "规范行名与映射表不一致（新增/改名了行？）"


def test_a51_density_table_matches_theme_tokens():
    from lgui.theme import theme_map

    compact = theme_map("light", True)
    standard = theme_map("light", False)

    for label, c_cell, s_cell in _a51_rows():
        toks = A51_TOKENS[label]
        cn, sn = _numbers(c_cell), _numbers(s_cell)
        if len(toks) == 1:
            # 一维格（如 28×28）要把两个数都验：两数不一致就不存在单一 token 能表示
            assert len(set(cn)) == 1, f"{label} 紧凑格 {c_cell} 两数不一致，无法映射到单一 token"
            assert len(set(sn)) == 1, f"{label} 标准格 {s_cell} 两数不一致"
            assert compact[toks[0]] == cn[0], f"{label} → {toks[0]} 紧凑应为 {cn[0]}，实为 {compact[toks[0]]}"
            assert standard[toks[0]] == sn[0], f"{label} → {toks[0]} 标准应为 {sn[0]}，实为 {standard[toks[0]]}"
        else:
            assert compact[toks[0]] == min(cn) and compact[toks[1]] == max(cn), f"{label} 紧凑区间 {cn} ≠ {compact[toks[0]]}–{compact[toks[1]]}"
            assert standard[toks[0]] == min(sn) and standard[toks[1]] == max(sn), f"{label} 标准区间 {sn} ≠ {standard[toks[0]]}–{standard[toks[1]]}"

    assert compact["compact"] is True and standard["compact"] is False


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
    assert "theme_map(name, self._compact, self._palette_name)" in src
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
