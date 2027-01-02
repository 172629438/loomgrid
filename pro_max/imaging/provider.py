# -*- coding: utf-8 -*-
"""QQuickImageProvider —— 把内存里的预览 PNG 给 QML Image 用（ADR-0001 §D6）。

image://lgpreview/<key>.png

v3.2.31fix（F-SCHED-01）：LRU（原 FIFO pop 丢最旧）与锁 —— PreviewScheduler 的缓存
命中会 move_to_end，provider 必须同序淘汰，否则 scheduler 回一个已淘汰的 URL（空白图）；
put/requestImage 会在 QThreadPool 线程与 GUI 线程并发访问，必须加锁。
"""
from __future__ import annotations

import hashlib
import threading
from collections import OrderedDict

from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider


class PreviewImageProvider(QQuickImageProvider):
    NAME = 'lgpreview'
    CAPACITY = 64   # 内存里保留多少张 PNG；PreviewScheduler 的缓存上限与它同源

    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._store: OrderedDict[str, bytes] = OrderedDict()
        self._lock = threading.Lock()

    def put(self, png: bytes) -> str:
        """存一张 PNG 字节，返回 key（LRU 上限 CAPACITY 张）。"""
        key = hashlib.sha1(png).hexdigest()[:16]
        with self._lock:
            self._store[key] = png
            self._store.move_to_end(key)
            while len(self._store) > self.CAPACITY:
                self._store.popitem(last=False)
        return key

    def touch(self, key: str) -> bool:
        """把已有 key 标为最近使用；不在缓存里返回 False（Scheduler 据此判定缓存失效重渲染）。"""
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
                return True
            return False

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return key in self._store

    def requestImage(self, id, size, requestedSize):    # noqa: N802
        key = str(id).split('?')[0].split('.')[0]
        with self._lock:
            data = self._store.get(key)
            if data is not None:
                self._store.move_to_end(key)
        img = QImage()
        if data:
            img.loadFromData(data, 'PNG')
        if not img.isNull() and size is not None:
            try:
                size.setWidth(img.width())
                size.setHeight(img.height())
            except Exception:
                pass
        return img
