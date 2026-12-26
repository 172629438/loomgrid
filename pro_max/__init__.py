# -*- coding: utf-8 -*-
"""LoomGrid Pro Max —— Ultra v3.2.10 的全功能线重构体（ADR-0003）。

入口：`python -m pro_max`
分层：qml（视图）→ bridge（Facade）→ pipeline（编排）→ core/services/plotting（冻结，不改）。
"""

__version__ = '0.3.0-beta'
APP_NAME = 'LoomGrid Pro Max'
