# -*- coding: utf-8 -*-
"""预览渲染调度 —— 回植 Fusion `_PreviewRenderScheduler` 的语义（会诊 C4）。

- QThreadPool 2 线程（不占主线程）
- 指纹缓存 LRU 与 PreviewImageProvider.CAPACITY 同源（session 内）
- 每次 request 取一个「代次」generation；旧代次的结果到达时丢弃（防乱序）
- 命中缓存 → 立即 ready
"""
from __future__ import annotations

import threading
from collections import OrderedDict

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Task(QRunnable):
    def __init__(self, gen, fp, fn, done):
        super().__init__()
        self.gen = gen
        self.fp = fp
        self.fn = fn
        self.done = done

    def run(self):
        png = None
        try:
            png = self.fn()
        except Exception:
            png = None
        self.done(self.gen, self.fp, png)


class PreviewScheduler(QObject):
    ready = Signal(str)     # image:// url（只发当前代次）

    # 缓存上限默认取 provider.CAPACITY：两者必须一致，旧默认 100 会缓存已淘汰的 URL（空白图）
    def __init__(self, provider, max_cache=None, workers=2, parent=None):
        super().__init__(parent)
        self._provider = provider
        self._cache = OrderedDict()     # fingerprint -> url
        self._max_cache = getattr(provider, 'CAPACITY', 64) if max_cache is None else max_cache
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(workers)
        self._gen = 0
        self._lock = threading.Lock()

    def request(self, fingerprint, render_fn):
        """发起一次预览请求。命中缓存 → 直接 ready；否则排队渲染（旧代次作废）。"""
        with self._lock:
            url = self._cache.get(fingerprint)
            if url is not None:
                self._cache.move_to_end(fingerprint)
                self._gen += 1
            else:
                self._gen += 1
                gen = self._gen

        if url is not None:
            self.ready.emit(url)
            return True

        self._pool.start(_Task(gen, fingerprint, render_fn, self._done))
        return False

    def _done(self, gen, fp, png):
        with self._lock:
            if gen != self._gen:        # 旧代次：丢弃
                return
        if png is None:
            return
        key = self._provider.put(png)
        url = f'image://lgpreview/{key}.png'
        with self._lock:
            self._cache[fp] = url
            self._cache.move_to_end(fp)
            while len(self._cache) > self._max_cache:
                self._cache.popitem(last=False)
        self.ready.emit(url)

    def cancel_all(self):
        with self._lock:
            self._gen += 1
        self._pool.clear()

    def wait_for_done(self, msecs=30000):
        return self._pool.waitForDone(msecs)
