# -*- coding: utf-8 -*-
"""「跟随系统主题」接线回归（2026-12-27）。

设计规范 A2.1：默认主题跟随系统，取不到系统设置时使用浅色。
实现：lgui.theme.system_theme() 读 HKCU ...\\Themes\\Personalize\\AppsUseLightTheme
（1=浅色 0=深色），异常回退 default；Pro / Pro Max 的 bridge 各有一个 followSystemTheme() slot，
菜单「视图 → 主题 → 跟随系统」接线（Pro 的 MainMenuBar + Main.qml，Pro Max 的 Main.qml）。
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_system_theme_returns_valid_name():
    from lgui.theme import system_theme

    assert system_theme() in ("light", "deep")


def test_system_theme_maps_registry_value(monkeypatch):
    import winreg

    from lgui import theme as theme_mod

    monkeypatch.setattr(winreg, "QueryValueEx", lambda key, name: (1, 4))
    assert theme_mod.system_theme() == "light"

    monkeypatch.setattr(winreg, "QueryValueEx", lambda key, name: (0, 4))
    assert theme_mod.system_theme() == "deep"


def test_system_theme_falls_back_on_error(monkeypatch):
    import winreg

    from lgui import theme as theme_mod

    def boom(*a, **k):  # noqa: ANN001, ANN002
        raise OSError("no such key")

    monkeypatch.setattr(winreg, "OpenKey", boom)
    assert theme_mod.system_theme() == "light"
    assert theme_mod.system_theme(default="deep") == "deep"


def test_pro_menu_wires_follow_system():
    bar = (ROOT / "pro" / "qml" / "MainMenuBar.qml").read_text(encoding="utf-8")
    main = (ROOT / "pro" / "qml" / "Main.qml").read_text(encoding="utf-8")
    bridge = (ROOT / "pro" / "bridge" / "app.py").read_text(encoding="utf-8")
    assert "跟随系统" in bar
    assert "followSystemThemeRequested" in bar
    assert "app.followSystemTheme()" in main
    assert "def followSystemTheme" in bridge


def test_promax_menu_wires_follow_system():
    main = (ROOT / "pro_max" / "qml" / "Main.qml").read_text(encoding="utf-8")
    bridge = (ROOT / "pro_max" / "bridge" / "app.py").read_text(encoding="utf-8")
    assert "跟随系统" in main
    assert "app.followSystemTheme()" in main
    assert "def followSystemTheme" in bridge


def test_density_menu_present_both_apps():
    """界面密度（标准/紧凑）菜单在两程序都在（第 1/5 轮 GPT 代码已接）。"""
    assert "界面密度" in (ROOT / "pro" / "qml" / "MainMenuBar.qml").read_text(encoding="utf-8")
    assert "界面密度" in (ROOT / "pro_max" / "qml" / "Main.qml").read_text(encoding="utf-8")
