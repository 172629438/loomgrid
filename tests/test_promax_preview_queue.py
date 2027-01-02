# -*- coding: utf-8 -*-
"""补测：pro_max/imaging/preview_queue.py（cov2 30.4%）—— 图像银行 + 有界预览调度器。"""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QSize, Qt
from PySide6.QtGui import QImage


def _png_bytes():
    img = QImage(16, 16, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.red)
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(ba)


def _fill(w, h):
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.blue)
    return img


def test_image_bank_put_get_evict_and_request_image():
    from pro_max.imaging.preview_queue import PreviewImageBank

    bank = PreviewImageBank(max_images=4, max_thumbnails=4)
    bank.put("a", _fill(20, 10))
    bank.put("b", _fill(20, 10))
    assert bank.count() == 2
    assert bank.contains("a") and bank.contains("a", True)
    assert bank.get("a").width() == 20 and not bank.get("a", thumb=True).isNull()
    assert bank.get("a", thumb=True).height() <= 178
    assert bank.get("missing").isNull()
    assert not bank.contains("missing")

    size = QSize()
    full = bank.requestImage("full/a", size, QSize())
    assert not full.isNull() and size.width() == 20 and size.height() == 10
    scaled = bank.requestImage("full/a", QSize(), QSize(10, 10))
    assert scaled.width() <= 10 and scaled.height() <= 10
    thumb = bank.requestImage("thumb/a", QSize(), QSize())
    assert not thumb.isNull()
    missing = bank.requestImage("full/zz", QSize(), QSize(10, 10))
    assert missing.isNull()

    bank.put("a", _fill(30, 10))            # 同 key 覆盖：字节数要减旧加新
    assert bank.count() == 2 and bank.get("a").width() == 30
    bank.remove("a")
    assert bank.count() == 1 and not bank.contains("a")
    bank.clear()
    assert bank.count() == 0


def test_image_bank_respects_pin_and_total_budget():
    from pro_max.imaging.preview_queue import PreviewImageBank

    bank = PreviewImageBank(max_images=1, max_thumbnails=1, max_bytes=64 * 1024 * 1024)
    bank.put("a", _fill(20, 20))
    bank.pin("a")
    bank.put("b", _fill(20, 20))
    assert bank.count() == 2                     # 被 pin 的 a 不被淘汰，b 是当前 key
    bank.remove("a")
    assert bank._pinned is None
    bank.put("c", _fill(20, 20))
    assert bank.count() == 1 and bank.contains("c") and not bank.contains("b")
    assert not bank.contains("b", True)         # 缩略图超过 max_thumbnails 被挤掉

    tight = PreviewImageBank(max_images=10, max_bytes=1)
    tight.put("x", _fill(20, 20))
    tight.put("y", _fill(20, 20))
    assert tight.contains("y") and not tight.contains("x")   # 当前 key 至少保留


def _wait_completed(pq, app, indices, timeout=8.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        pq._poll()
        if all(pq.is_completed(i) for i in indices):
            return True
        time.sleep(0.01)
    return False


def test_queue_renders_caches_and_emits(monkeypatch):
    from PySide6.QtWidgets import QApplication

    import pro_max.imaging.preview_queue as pq_mod
    from pro_max.imaging.preview_queue import PreviewImageBank, PreviewQueue

    app = QApplication.instance() or QApplication([])
    png = _png_bytes()
    calls = []

    class _Out:
        def __init__(self):
            self.png = png
            self.date_labels = ("2025-01-01", "2025-01-02")
            self.time_points = 96

    def fake_render(plan, full_renderer):
        calls.append(plan.index)
        return _Out()

    monkeypatch.setattr(pq_mod, "render_plan", fake_render)
    bank = PreviewImageBank()
    pq = PreviewQueue(bank, max_workers=2, full_renderer=object())
    ready, thumbs, loading, failed = [], [], [], []
    pq.ready.connect(lambda i, u: ready.append((i, u)))
    pq.thumbnailReady.connect(lambda i, u: thumbs.append((i, u)))
    pq.loading.connect(loading.append)
    pq.failed.connect(lambda i, e: failed.append((i, e)))
    try:
        plan0 = SimpleNamespace(index=0, fingerprint=("fp", 0))
        pq.schedule(plan0)
        assert pq.busy and pq.is_scheduled(0)
        assert _wait_completed(pq, app, [0])
        assert pq.completed_count == 1 and pq.cached_count == 1
        assert ready and ready[-1][0] == 0 and ready[-1][1].startswith("image://b8preview/full/")
        assert thumbs and thumbs[-1][1].startswith("image://b8preview/thumb/")
        assert "/thumb/" in pq.url(0, thumb=True)
        assert pq.dates(0) == ("2025-01-01", "2025-01-02")
        assert not pq.image(0).isNull() and pq.has_image(0)
        assert pq.is_completed(0) and not pq.is_failed(0)
        assert not pq.busy

        pq.schedule(SimpleNamespace(index=0, fingerprint=("fp", 0)), priority=True)
        assert len(calls) == 1 and ready[-1][0] == 0

        pq.set_focus(0)
        assert bank._pinned == pq._cache[0].key

        pq.schedule(SimpleNamespace(index=0, fingerprint=("fp", 9)))
        assert _wait_completed(pq, app, [0], timeout=8.0) and len(calls) == 2
        assert pq._cache[0].fingerprint == ("fp", 9)

        pq.invalidate({0})
        assert pq.completed_count == 0 and bank.count() == 0 and pq.url(0) == ""
        assert pq.image(0).isNull() and pq.dates(0) == ()
        assert not pq.is_scheduled(0)

        pq.schedule(SimpleNamespace(index=1, fingerprint=("fp", 1)))
        assert _wait_completed(pq, app, [1])
        pq.clear()
        assert pq.completed_count == 0 and bank.count() == 0 and not pq.busy
        assert failed == []
    finally:
        pq.shutdown()


def test_queue_failure_retry_cancel_and_priority(monkeypatch):
    from PySide6.QtWidgets import QApplication

    import pro_max.imaging.preview_queue as pq_mod
    from pro_max.imaging.preview_queue import PreviewImageBank, PreviewQueue

    app = QApplication.instance() or QApplication([])
    png = _png_bytes()
    state = {"fail": True, "calls": [], "gate": threading.Event(), "block": False}

    class _Out:
        def __init__(self):
            self.png = png
            self.date_labels = ()
            self.time_points = 4

    def fake_render(plan, full_renderer):
        state["calls"].append(plan.index)
        if state["block"]:
            state["gate"].wait(5)
        if state["fail"]:
            raise RuntimeError("boom")
        return _Out()

    monkeypatch.setattr(pq_mod, "render_plan", fake_render)
    bank = PreviewImageBank()
    pq = PreviewQueue(bank, max_workers=1, full_renderer=object())
    failed, ready = [], []
    pq.failed.connect(lambda i, e: failed.append((i, e)))
    pq.ready.connect(lambda i, u: ready.append((i, u)))
    try:
        pq.schedule(SimpleNamespace(index=0, fingerprint=("f", 0)))
        deadline = time.time() + 8
        while time.time() < deadline and not failed:
            app.processEvents()
            pq._poll()
            time.sleep(0.01)
        assert failed and failed[0][0] == 0 and "boom" in failed[0][1]
        assert pq.is_failed(0) and not pq.is_completed(0)

        pq.schedule(SimpleNamespace(index=0, fingerprint=("f", 0)))   # 失败默认不重试
        assert len(state["calls"]) == 1
        state["fail"] = False
        pq.schedule(SimpleNamespace(index=0, fingerprint=("f", 0)), retry=True)
        assert _wait_completed(pq, app, [0])
        assert not pq.is_failed(0) and ready[-1][0] == 0

        # 慢任务占住唯一 worker：0 号正在跑，1/2/3 排队 → cancel_distant 只留 0
        state["block"] = True
        pq.schedule(SimpleNamespace(index=0, fingerprint=("f", 100)))
        for i in (1, 2, 3):
            pq.schedule(SimpleNamespace(index=i, fingerprint=("f", i)))
        assert pq.is_scheduled(0) and 3 in pq.pending
        pq.cancel_distant(0, radius=1)
        assert 2 not in pq.pending and 3 not in pq.pending
        assert 1 in pq.pending
        state["gate"].set()
        state["block"] = False
        assert _wait_completed(pq, app, [0, 1], timeout=10)
        assert pq.is_completed(0) and pq.is_completed(1)
        assert not pq.is_completed(2) and not pq.is_completed(3)

        # priority=True 把已排队同指纹请求挪到队首并保留
        state["block"] = True
        state["gate"].clear()
        pq.schedule(SimpleNamespace(index=4, fingerprint=("f", 40)))   # 占住唯一 worker
        pq.schedule(SimpleNamespace(index=6, fingerprint=("f", 60)))
        pq.schedule(SimpleNamespace(index=5, fingerprint=("f", 50)))
        assert list(pq.pending) == [6, 5]
        pq.schedule(SimpleNamespace(index=5, fingerprint=("f", 50)), priority=True)
        assert list(pq.pending)[0] == 5
        state["gate"].set()
        state["block"] = False
        assert _wait_completed(pq, app, [4, 5, 6], timeout=10)
    finally:
        state["gate"].set()
        pq.shutdown()
