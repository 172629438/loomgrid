# -*- coding: utf-8 -*-
"""冻结包端到端入口（lgui/e2e_hook.py）的参数判定与路径剥离 —— 2026-12-26。"""
from __future__ import annotations

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def test_wants_e2e_by_flag(monkeypatch):
    from lgui import e2e_hook

    monkeypatch.delenv('LOOMGRID_E2E', raising=False)
    assert e2e_hook.wants_e2e(['LoomGrid-Pro.exe', '--e2e-pro']) == 'pro'
    assert e2e_hook.wants_e2e(['LoomGrid-ProMax.exe', '--e2e-promax']) == 'pro_max'
    assert e2e_hook.wants_e2e(['LoomGrid-Pro.exe']) is None


def test_wants_e2e_by_env(monkeypatch):
    from lgui import e2e_hook

    monkeypatch.setenv('LOOMGRID_E2E', 'pro')
    assert e2e_hook.wants_e2e(['LoomGrid-Pro.exe']) == 'pro'
    monkeypatch.setenv('LOOMGRID_E2E', 'pro_max')
    assert e2e_hook.wants_e2e(['LoomGrid-ProMax.exe']) == 'pro_max'
