# -*- coding: utf-8 -*-
"""LoomGrid Pro —— Fusion v2.3.40 的重构体（ADR-0001）。

入口：`python -m pro`
分层：qml（视图）→ bridge（Facade）→ pipeline（编排）→ core/services/plotting（冻结，不改）。
"""

__version__ = '0.3.0-beta'
APP_NAME = 'LoomGrid Pro'
