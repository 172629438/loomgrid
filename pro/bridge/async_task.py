
from __future__ import annotations

import logging

from PySide6.QtCore import (
    QObject,
    QRunnable,
    Signal,
    Slot,
)


log = logging.getLogger(__name__)


class TaskSignals(QObject):
    completed = Signal(int, object)
    failed = Signal(int, str)


class AsyncTask(QRunnable):
    def __init__(self, ticket, function):
        super().__init__()

        self.ticket = int(ticket)
        self.function = function
        self.signals = TaskSignals()

    @Slot()
    def run(self):
        try:
            result = self.function()

        except Exception as exc:
            log.debug(
                "后台任务失败",
                exc_info=True,
            )

            self.signals.failed.emit(
                self.ticket,
                str(exc) or type(exc).__name__,
            )
        else:
            self.signals.completed.emit(
                self.ticket,
                result,
            )
