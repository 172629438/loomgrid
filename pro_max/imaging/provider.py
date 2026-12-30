# -*- coding: utf-8 -*-
"""QQuickImageProvider —— 把内存里的预览 PNG 给 QML Image 用（ADR-0001 §D6）。

image://lgpreview/<key>.png
"""
from __future__ import annotations

import hashlib

from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider


class PreviewImageProvider(QQuickImageProvider):
    NAME = 'lgpreview'
    CAPACITY = 64   # 内存里保留多少张 PNG；PreviewScheduler 的缓存上限与它同源

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._store = {}

    def put(self, png: bytes) -> str:
        """存一张 PNG 字节，返回 key（LRU 上限 64 张）。"""
        key = hashlib.sha1(png).hexdigest()[:16]
        self._store[key] = png
        while len(self._store) > self.CAPACITY:
            self._store.pop(next(iter(self._store)))
        return key

    def requestImage(self, id, size, requestedSize):    # noqa: N802
        key = str(id).split('?')[0].split('.')[0]
        img = QImage()
        data = self._store.get(key)
        if data:
            img.loadFromData(data, 'PNG')
        if not img.isNull() and size is not None:
            try:
                size.setWidth(img.width())
                size.setHeight(img.height())
            except Exception:
                pass
        return img
