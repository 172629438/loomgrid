# -*- coding: utf-8 -*-
"""lgui —— LoomGrid 共用表现层 kit（ADR-0001 / ADR-0003 §D1）。

Pro 与 Pro Max 共用：设计 token（ADR-0002）、请求-应答通道、QML 组件库。
本包不依赖任何业务模块（core/services/plotting 一律不 import）。
"""

__all__ = ['theme', 'requests']
__version__ = '0.1.0'
