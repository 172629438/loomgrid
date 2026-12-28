# -*- coding: utf-8 -*-
from __future__ import annotations

import itertools
import threading
from collections import OrderedDict
from dataclasses import dataclass

from PySide6.QtCore import (
    QObject, QRunnable, QThreadPool, Signal, Slot, Qt,
)
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider


class GridImageProvider(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.Image)
        self._images = {}
        self._lock = threading.RLock()

    def put(self, key, image):
        with self._lock:
            self._images[key] = image

    def remove(self, key):
        with self._lock:
            self._images.pop(key, None)

    def clear(self):
        with self._lock:
            self._images.clear()

    def requestImage(self, image_id, size, requested_size):
        key = image_id.split("?", 1)[0]

        with self._lock:
            image = self._images.get(key)

            if image is None:
                result = QImage()
            else:
                result = QImage(image)

        if size is not None:
            size.setWidth(result.width())
            size.setHeight(result.height())

        if requested_size.isValid() and not result.isNull():
            result = result.scaled(
                requested_size,
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )

        return result


@dataclass
class CacheEntry:
    fingerprint: object
    key: str
    dates: list

    @property
    def url(self):
        return f"image://lggrid/{self.key}"


class _Relay(QObject):
    done = Signal(object, object, str)


class _Task(QRunnable):
    def __init__(self, idx, fingerprint, work, relay):
        super().__init__()
        self.idx = idx
        self.fingerprint = fingerprint
        self.work = work
        self.relay = relay
        self.cancelled = threading.Event()

    def run(self):
        result = None
        error = ""

        try:
            if not self.cancelled.is_set():
                result = self.work(self.cancelled)

        except Exception as exc:
            error = str(exc)

        finally:
            self.relay.done.emit(self, result, error)


class GroupScheduler(QObject):
    ready = Signal(int, str, object)
    failed = Signal(int, str)
    changed = Signal()
    drained = Signal()

    def __init__(self, parent=None, max_cache=100):
        super().__init__(parent)

        self.images = GridImageProvider()
        self.max_cache = max(1, int(max_cache))

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(2)

        self._relay = _Relay(self)
        self._relay.done.connect(
            self._done, Qt.QueuedConnection
        )

        self._pending = OrderedDict()
        self._jobs = {}
        self._executing = set()

        self._cache = OrderedDict()
        self._serial = itertools.count(1)

    @property
    def cached_count(self):
        return len(self._cache)

    @property
    def busy(self):
        return bool(self._executing or self._pending)

    def contains(self, idx):
        return idx in self._cache

    def rendering(self, idx):
        return idx in self._jobs

    @property
    def inflight(self):
        """已受理但未完成的任务数（排队 + 执行中）；预热按它补满 2 个绘图槽。"""
        return len(self._jobs)

    def invalidate(self, idx):
        old = self._cache.pop(idx, None)

        if old is not None:
            self.images.remove(old.key)

        task = self._jobs.pop(idx, None)

        if task is not None:
            task.cancelled.set()

        self._pending.pop(idx, None)
        self.changed.emit()

    def reset(self):
        for task in self._jobs.values():
            task.cancelled.set()

        self._jobs.clear()
        self._pending.clear()
        self._cache.clear()
        self.images.clear()

        self.changed.emit()

        if not self._executing:
            self.drained.emit()

    def request(self, idx, fingerprint, work, priority=False):
        cached = self._cache.get(idx)

        if cached is not None and cached.fingerprint == fingerprint:
            self._cache.move_to_end(idx)
            self.ready.emit(idx, cached.url, cached.dates)
            return

        running = self._jobs.get(idx)

        if running is not None and running.fingerprint == fingerprint:
            if priority and idx in self._pending:
                self._pending.move_to_end(idx, last=False)
            return

        self.invalidate(idx)

        task = _Task(idx, fingerprint, work, self._relay)
        self._jobs[idx] = task
        self._pending[idx] = task

        if priority:
            self._pending.move_to_end(idx, last=False)

        self._pump()

    def _pump(self):
        while self._pending and len(self._executing) < 2:
            idx, task = self._pending.popitem(last=False)

            if task.cancelled.is_set():
                continue

            self._executing.add(task)
            self._pool.start(task)

    @Slot(object, object, str)
    def _done(self, task, result, error):
        self._executing.discard(task)

        idx = task.idx

        # 旧任务结束不能删除新任务，也不能回写新参数缓存。
        current = self._jobs.get(idx) is task

        if current:
            self._jobs.pop(idx, None)

        if current and not task.cancelled.is_set():
            if error:
                self.failed.emit(idx, error)

            elif result is not None:
                png, dates = result
                image = QImage.fromData(png, "PNG")

                if image.isNull():
                    self.failed.emit(idx, "预览图 PNG 解码失败")
                else:
                    key = f"p{next(self._serial)}.png"

                    while len(self._cache) >= self.max_cache:
                        _, old = self._cache.popitem(last=False)
                        self.images.remove(old.key)

                    entry = CacheEntry(
                        task.fingerprint,
                        key,
                        list(dates),
                    )

                    self.images.put(key, image)
                    self._cache[idx] = entry

                    self.ready.emit(idx, entry.url, entry.dates)

        self.changed.emit()
        self._pump()

        if not self.busy:
            self.drained.emit()

    def shutdown(self):
        self.reset()
        self._pool.waitForDone()
