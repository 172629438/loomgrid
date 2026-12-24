"""Qt adapter for the pure preview scheduling core."""

from __future__ import annotations

from PySide6.QtCore import (
    QObject,
    QTimer,
    Qt,
    Signal,
    Slot,
)
from PySide6.QtGui import QPixmap

from ..imaging.preview_scheduler import (
    PreviewRenderScheduler as SchedulerCore,
)


class PreviewRenderScheduler(QObject):
    """GUI-thread adapter compatible with Ultra scheduler signals."""

    renderReady = Signal(int, QPixmap)
    renderError = Signal(int, str)
    cacheProgress = Signal(str)

    _dispatch = Signal(object)

    def __init__(
        self,
        provider,
        summaries,
        settings_model,
        strategy_getter,
        title_tpl_getter,
        parent=None,
        *,
        plot_options,
        max_cache,
        worker_spec,
        day_type_getter,
        title_parser,
        default_title,
        process_pool_factory=None,
        data_pool_factory=None,
    ):
        super().__init__(parent)

        self._closed = False

        self._dispatch.connect(
            self._execute,
            Qt.ConnectionType.QueuedConnection,
        )

        self._core = SchedulerCore(
            provider,
            summaries,
            settings_model,
            strategy_getter,
            title_tpl_getter,
            plot_options=plot_options,
            max_cache=max_cache,
            worker_spec=worker_spec,
            day_type_getter=day_type_getter,
            title_parser=title_parser,
            default_title=default_title,
            post=self._dispatch.emit,
            call_later=self._call_later,
            decode_png=self._decode_png,
            on_ready=self.renderReady.emit,
            on_error=self.renderError.emit,
            on_progress=self.cacheProgress.emit,
            process_pool_factory=process_pool_factory,
            data_pool_factory=data_pool_factory,
        )

    @Slot(object)
    def _execute(self, callback) -> None:
        if not self._closed:
            callback()

    def _call_later(self, milliseconds, callback):
        """Return an idempotent cancellation callback."""
        timer = QTimer(self)
        timer.setSingleShot(True)

        active = True

        def cancel():
            nonlocal active

            if not active:
                return

            active = False
            timer.stop()
            timer.deleteLater()

        def fire():
            nonlocal active

            if not active:
                return

            active = False
            timer.deleteLater()

            if not self._closed:
                callback()

        timer.timeout.connect(fire)
        timer.start(int(milliseconds))

        return cancel

    @staticmethod
    def _decode_png(png_bytes):
        pixmap = QPixmap()

        if not pixmap.loadFromData(bytes(png_bytes), "PNG"):
            return None

        if pixmap.isNull():
            return None

        return pixmap

    @property
    def core(self):
        return self._core

    @property
    def generation(self):
        return self._core.generation

    @property
    def active_count(self):
        return self._core.active_count

    @property
    def pending_count(self):
        return self._core.pending_count

    @property
    def cached_count(self):
        return self._core.cached_count

    @property
    def plot_options(self):
        return self._core.plot_options

    def set_cleaned_data(self, cleaned_data):
        self._core.set_cleaned_data(cleaned_data)

    def set_plot_options(self, opts):
        self._core.set_plot_options(opts)

    def set_no_data_indices(self, indices):
        self._core.set_no_data_indices(indices)

    def has_pixmap(self, idx):
        return self._core.has_pixmap(idx)

    def get_pixmap(self, idx):
        return self._core.get_pixmap(idx)

    def is_rendering(self, idx):
        return self._core.is_rendering(idx)

    def is_pending(self, idx):
        return self._core.is_pending(idx)

    def clear_all_caches(self):
        self._core.clear_all_caches()

    def clear_cache_for_index(self, idx):
        self._core.clear_cache_for_index(idx)

    def allow_retry(self, idx):
        self._core.allow_retry(idx)

    def cancel_all(self):
        self._core.cancel_all()

    def cancel_distant(self, focus_idx, radius=5):
        self._core.cancel_distant(focus_idx, radius)

    def schedule_render(self, idx):
        self._core.schedule_render(idx)

    def schedule_batch(self, priority_indices):
        self._core.schedule_batch(priority_indices)

    @Slot()
    def shutdown(self):
        if self._closed:
            return

        self._closed = True
        self._core.shutdown()


# Migration alias for any retained Ultra-style Python callers.
_PreviewRenderScheduler = PreviewRenderScheduler
