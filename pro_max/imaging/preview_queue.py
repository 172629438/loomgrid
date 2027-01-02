"""B8-02 有界预览调度器。"""

from __future__ import annotations

import threading
import time

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from PySide6.QtCore import (
    QObject,
    QSize,
    QTimer,
    Qt,
    Signal,
)
from PySide6.QtGui import QImage
from PySide6.QtQuick import QQuickImageProvider

from pro_max.model.preview_jobs import render_plan


class PreviewImageBank(QQuickImageProvider):
    """GUI 和 Qt Quick 图像加载线程共享的有界 QImage 缓存。"""

    def __init__(
        self,
        *,
        max_images=24,
        max_thumbnails=160,
        max_bytes=192 * 1024 * 1024,
    ):
        super().__init__(QQuickImageProvider.ImageType.Image)

        self._lock = threading.RLock()
        self._images = OrderedDict()
        self._thumbs = OrderedDict()

        self._max_images = max_images
        self._max_thumbs = max_thumbnails
        self._max_bytes = max_bytes
        self._bytes = 0
        self._pinned = None

    def clear(self):
        with self._lock:
            self._images.clear()
            self._thumbs.clear()
            self._bytes = 0
            self._pinned = None

    def pin(self, key):
        with self._lock:
            self._pinned = key

    def put(self, key, image):
        thumb = image.scaled(
            QSize(258, 178),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )

        with self._lock:
            old = self._images.pop(key, None)

            if old is not None:
                self._bytes -= old.sizeInBytes()

            self._images[key] = image
            self._bytes += image.sizeInBytes()

            self._thumbs.pop(key, None)
            self._thumbs[key] = thumb

            while len(self._thumbs) > self._max_thumbs:
                self._thumbs.popitem(last=False)

            while (
                len(self._images) > self._max_images
                or self._bytes > self._max_bytes
            ):
                removable = next(
                    (
                        candidate
                        for candidate in self._images
                        if candidate != self._pinned
                        and candidate != key
                    ),
                    None,
                )

                if removable is None:
                    break

                removed = self._images.pop(removable)
                self._bytes -= removed.sizeInBytes()

    def remove(self, key):
        with self._lock:
            old = self._images.pop(key, None)

            if old is not None:
                self._bytes -= old.sizeInBytes()

            self._thumbs.pop(key, None)

            if self._pinned == key:
                self._pinned = None

    def get(self, key, thumb=False):
        with self._lock:
            store = self._thumbs if thumb else self._images
            image = store.get(key)

            if image is None:
                return QImage()

            store.move_to_end(key)
            return QImage(image)

    def contains(self, key, thumb=False):
        with self._lock:
            store = self._thumbs if thumb else self._images
            return key in store

    def count(self):
        with self._lock:
            return len(self._images)

    def requestImage(self, id, size, requestedSize):
        ident = str(id).split("?", 1)[0]
        thumb = ident.startswith("thumb/")
        key = ident.split("/", 1)[-1]

        image = self.get(key, thumb=thumb)

        if size is not None:
            size.setWidth(image.width())
            size.setHeight(image.height())

        if (
            not image.isNull()
            and requestedSize.isValid()
            and requestedSize.width() > 0
            and requestedSize.height() > 0
        ):
            return image.scaled(
                requestedSize,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

        return image


@dataclass
class Pending:
    epoch: int
    serial: int
    plan: object


@dataclass
class Cached:
    key: str
    fingerprint: tuple
    dates: tuple
    time_points: int


def _render_image(plan, full_renderer):
    output = render_plan(plan, full_renderer)

    image = QImage.fromData(output.png, "PNG")

    if image.isNull():
        raise RuntimeError("PNG 解码失败")

    return image, output.date_labels, output.time_points


class PreviewQueue(QObject):
    ready = Signal(int, str)
    thumbnailReady = Signal(int, str)
    failed = Signal(int, str)
    loading = Signal(int)
    progressChanged = Signal()
    idleChanged = Signal()

    def __init__(
        self,
        bank,
        parent=None,
        *,
        max_workers=4,
        full_renderer=None,
    ):
        super().__init__(parent)

        self.bank = bank
        self.full_renderer = full_renderer

        self._executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="lg-preview",
        )

        self._limit = max_workers
        self._closed = False
        self._epoch = 0
        self._serial = 0
        self._focus = -1

        self.pending = OrderedDict()
        self.running = {}
        self._futures = {}
        self._cache = {}
        self._failed = set()
        self._completed = set()

        self._timer = QTimer(self)
        self._timer.setInterval(35)
        self._timer.timeout.connect(self._poll)

        self._last_progress = 0.0

    @property
    def busy(self):
        return bool(self.pending or self.running)

    @property
    def completed_count(self):
        return len(self._completed)

    @property
    def cached_count(self):
        return self.bank.count()

    def begin(self):
        self.clear()
        self._focus = -1

    def set_focus(self, index):
        self._focus = index

        cached = self._cache.get(index)
        self.bank.pin(cached.key if cached else None)

    def _url(self, cached, thumb=False):
        kind = "thumb" if thumb else "full"
        return f"image://b8preview/{kind}/{cached.key}"

    def url(self, index, thumb=False):
        cached = self._cache.get(index)

        if (
            cached is not None
            and self.bank.contains(cached.key, thumb)
        ):
            return self._url(cached, thumb)

        return ""

    def dates(self, index):
        cached = self._cache.get(index)
        return cached.dates if cached else ()

    def image(self, index):
        cached = self._cache.get(index)

        if cached is None:
            return QImage()

        return self.bank.get(cached.key)

    def has_image(self, index):
        return bool(self.url(index))

    def is_scheduled(self, index):
        return index in self.running or index in self.pending

    def is_completed(self, index):
        return index in self._completed

    def is_failed(self, index):
        return index in self._failed

    def schedule(self, plan, *, priority=False, retry=False):
        if self._closed:
            return

        idx = plan.index
        cached = self._cache.get(idx)

        if (
            cached is not None
            and cached.fingerprint == plan.fingerprint
            and self.bank.contains(cached.key)
        ):
            if priority:
                self.ready.emit(idx, self._url(cached))

            return

        if idx in self._failed and not retry:
            return

        current = self.running.get(idx)

        if current is not None:
            if current.plan.fingerprint == plan.fingerprint:
                return

            self.invalidate({idx})

        queued = self.pending.get(idx)

        if queued is not None:
            if queued.plan.fingerprint == plan.fingerprint:
                if priority:
                    self.pending.move_to_end(idx, last=False)
                return

            self.pending.pop(idx, None)

        self._failed.discard(idx)

        self._serial += 1

        request = Pending(
            epoch=self._epoch,
            serial=self._serial,
            plan=plan,
        )

        self.pending[idx] = request

        if priority:
            self.pending.move_to_end(idx, last=False)

        self._pump()

    def _pump(self):
        if self._closed:
            return

        # 包含已失效但不可取消的工作，防止快速修改参数时
        # 无限提交后台任务。
        while self.pending and len(self._futures) < self._limit:
            idx, request = self.pending.popitem(last=False)

            if request.epoch != self._epoch:
                continue

            self.running[idx] = request

            try:
                future = self._executor.submit(
                    _render_image,
                    request.plan,
                    self.full_renderer,
                )
            except Exception as exc:
                self.running.pop(idx, None)
                self._failed.add(idx)
                self.failed.emit(idx, str(exc))
                continue

            self._futures[future] = request
            self.loading.emit(idx)

        if self._futures and not self._timer.isActive():
            self._timer.start()

        self.idleChanged.emit()

    def _poll(self):
        if self._closed:
            return

        for future, request in list(self._futures.items()):
            if not future.done():
                continue

            self._futures.pop(future, None)

            idx = request.plan.index

            # 旧任务不能删除同一 idx 的新请求。
            valid = (
                request.epoch == self._epoch
                and self.running.get(idx) is request
            )

            if not valid:
                continue

            self.running.pop(idx, None)

            if future.cancelled():
                continue

            try:
                image, dates, time_points = future.result()

                key = (
                    f"{request.epoch}-"
                    f"{idx}-"
                    f"{request.serial}"
                )

                old = self._cache.get(idx)

                if old is not None:
                    self.bank.remove(old.key)

                if idx == self._focus:
                    self.bank.pin(key)

                self.bank.put(key, image)

                cached = Cached(
                    key=key,
                    fingerprint=request.plan.fingerprint,
                    dates=dates,
                    time_points=time_points,
                )

                self._cache[idx] = cached

                self._failed.discard(idx)
                self._completed.add(idx)

                self.ready.emit(idx, self._url(cached))
                self.thumbnailReady.emit(
                    idx,
                    self._url(cached, thumb=True),
                )

            except Exception as exc:
                self._failed.add(idx)
                self.failed.emit(idx, str(exc))

        self._pump()

        if not self._futures:
            self._timer.stop()

        now = time.monotonic()

        if now - self._last_progress >= 1.0 or not self.busy:
            self._last_progress = now
            self.progressChanged.emit()

    def invalidate(self, indices):
        targets = set(indices)

        for idx in targets:
            self.pending.pop(idx, None)
            self.running.pop(idx, None)
            self._completed.discard(idx)
            self._failed.discard(idx)

            old = self._cache.pop(idx, None)

            if old:
                self.bank.remove(old.key)

        for future, request in list(self._futures.items()):
            if request.plan.index in targets:
                future.cancel()

        self.progressChanged.emit()

    def cancel_distant(self, focus, radius=5, keep=None):
        keep = set(keep or ())

        targets = {
            idx
            for idx in set(self.pending) | set(self.running)
            if (
                abs(idx - focus) > radius
                and idx not in keep
            )
        }

        for idx in targets:
            self.pending.pop(idx, None)
            self.running.pop(idx, None)

        for future, request in list(self._futures.items()):
            if request.plan.index in targets:
                future.cancel()

        # 仅取消任务，不删除已有缓存。
        self._pump()

    def clear(self):
        self._epoch += 1

        self.pending.clear()
        self.running.clear()
        self._cache.clear()
        self._failed.clear()
        self._completed.clear()

        for future in list(self._futures):
            future.cancel()

        self.bank.clear()

        self.progressChanged.emit()
        self.idleChanged.emit()

    def shutdown(self, timeout: float = 3.0):
        if self._closed:
            return

        self._closed = True
        self._timer.stop()

        pending = list(self._futures)
        self.clear()

        self._executor.shutdown(
            wait=False,
            cancel_futures=True,
        )

        self._futures.clear()

        # v3.2.31fix（F-BRIDGE-01）：限时等待已提交的渲染线程结束（原 wait=False 直接返回，
        # 退出时被运行中的 4 张 3200×1600 渲染拖住数秒）。
        try:
            from concurrent.futures import wait as _fut_wait
            _fut_wait(pending, timeout=max(0.0, float(timeout)))
        except Exception as exc:
            self._last_shutdown_error = str(exc)
