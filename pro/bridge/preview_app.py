# -*- coding: utf-8 -*-
from __future__ import annotations

from PySide6.QtCore import QObject, Property, Slot

from pro.bridge.app import AppBridge
from pro.bridge.preview import PreviewBridge

from pro.contracts import (
    KIND_MAPPING,
    KIND_PREVIEW,
    KIND_EXPORT_CONFIRM,
)


class PreviewAppBridge(AppBridge):
    def __init__(self, parent=None, services=None):
        super().__init__(parent)

        self._preview = PreviewBridge(
            self, services=services
        )

        # 共享 Config（快速模式等配置项）：NativePreviewServices 不传时为 None
        self._cfg = getattr(services, 'cfg', None)

        self._grid_engine = None

    @Property(QObject, constant=True)
    def preview(self):
        return self._preview

    def attach_engine(self, engine):
        super().attach_engine(engine)

        if self._grid_engine is not engine:
            engine.addImageProvider(
                "lggrid",
                self._preview.queue.images,
            )
            self._grid_engine = engine

    def _on_dialog_requested(self, token, kind, payload):
        # 与 ReplyChannel 的直接 emit 路径保持同一策略。
        if self._ui_dialogs and kind in (
            KIND_MAPPING,
            KIND_PREVIEW,
            KIND_EXPORT_CONFIRM,
        ):
            self.dialogRequested.emit(
                int(token), str(kind), dict(payload or {})
            )
            return

        self._auto_reply(token, kind, payload)

    @Slot()
    def cancel(self):
        if self._preview.active:
            self._preview.finish(False)

        super().cancel()

    def shutdown_preview(self):
        self._preview.shutdown()
