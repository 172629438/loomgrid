from __future__ import annotations

import threading

from PySide6.QtCore import (
    QObject,
    Property,
    QRunnable,
    QThreadPool,
    Signal,
    Slot,
)

from pro.jobs.professional_pool import execute_plot_tasks


class PlotSignals(QObject):
    progress_max = Signal(int)
    progress = Signal(int)
    log = Signal(str)
    eta = Signal(str)

    succeeded = Signal(list, list)
    failed = Signal(str)
    finished = Signal()


class PlotRunnable(QRunnable):
    def __init__(
        self,
        worker_args,
        worker,
        signals,
        cancel_event,
        workers,
        total_charts,
        translate_error,
    ):
        super().__init__()

        self.worker_args = worker_args
        self.worker = worker
        self.signals = signals
        self.cancel_event = cancel_event
        self.workers = workers
        self.total_charts = total_charts
        self.translate_error = translate_error

    def run(self):
        try:
            paths, failures = execute_plot_tasks(
                self.worker_args,
                None,
                self.signals,
                self.cancel_event,
                worker=self.worker,
                translate_error=self.translate_error,
                actual_workers=self.workers,
                total_charts=self.total_charts,
            )

            self.signals.succeeded.emit(paths, failures)

        except Exception as exc:
            self.signals.failed.emit(
                f"{type(exc).__name__}: {exc}"
            )
        finally:
            self.signals.finished.emit()


class ProfessionalPlotJobs(QObject):
    busyChanged = Signal()
    progressChanged = Signal()
    etaChanged = Signal()

    log = Signal(str)
    completed = Signal(list, list)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)

        self._busy = False
        self._value = 0
        self._maximum = 0
        self._eta = ""

        self._signals = None
        self._cancel_event = None
        self._job = None

    @Property(bool, notify=busyChanged)
    def busy(self):
        return self._busy

    @Property(int, notify=progressChanged)
    def value(self):
        return self._value

    @Property(int, notify=progressChanged)
    def maximum(self):
        return self._maximum

    @Property(str, notify=etaChanged)
    def eta(self):
        return self._eta

    def start(
        self,
        worker_args,
        config_manager,
        worker,
        *,
        translate_error=None,
        total_charts=None,
        actual_workers=None,
    ):
        if self._busy:
            raise RuntimeError("已有出图任务正在执行")

        # Config 在主线程读取，不传入 worker 或后台调度线程。
        workers = (
            int(actual_workers)
            if actual_workers is not None
            else int(config_manager.get_plot_processes())
        )

        self._busy = True
        self._value = 0
        self._maximum = 0
        self._eta = ""

        self.busyChanged.emit()
        self.progressChanged.emit()
        self.etaChanged.emit()

        self._cancel_event = threading.Event()
        self._signals = PlotSignals(self)

        self._signals.progress_max.connect(self._set_maximum)
        self._signals.progress.connect(self._set_progress)
        self._signals.eta.connect(self._set_eta)
        self._signals.log.connect(self.log)
        self._signals.succeeded.connect(self.completed)
        self._signals.failed.connect(self.failed)
        self._signals.finished.connect(self._finished)

        try:
            self._job = PlotRunnable(
                list(worker_args),
                worker,
                self._signals,
                self._cancel_event,
                workers,
                total_charts,
                translate_error,
            )

            self._pool.start(self._job)
        except Exception:
            # P1 #16：_busy 在前就被置 True；list()/构造/start 抛错若不回滚，
            # 之后每次 start 都报「已有出图任务正在执行」
            self._busy = False
            self._job = None
            self._cancel_event = None

            signals = self._signals
            self._signals = None
            if signals is not None:
                signals.deleteLater()

            self.busyChanged.emit()
            raise

    @Slot()
    def cancel(self):
        if self._cancel_event is not None:
            self._cancel_event.set()

    @Slot(int)
    def _set_maximum(self, value):
        self._maximum = value
        self.progressChanged.emit()

    @Slot(int)
    def _set_progress(self, value):
        self._value = value
        self.progressChanged.emit()

    @Slot(str)
    def _set_eta(self, value):
        self._eta = value
        self.etaChanged.emit()

    @Slot()
    def _finished(self):
        self._busy = False
        self._job = None
        self._cancel_event = None

        signals = self._signals
        self._signals = None

        if signals is not None:
            signals.deleteLater()

        self.busyChanged.emit()

    def shutdown(self):
        self.cancel()
        self._pool.waitForDone()
