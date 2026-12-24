"""纯 Python 分析事件总线与工作流编排。"""

from __future__ import annotations

import logging
from collections.abc import Callable
from threading import RLock

log = logging.getLogger(__name__)


class _Signal:
    """同步信号，订阅和取消订阅线程安全。"""

    def __init__(self):
        self._lock = RLock()
        self._handlers: list[Callable] = []

    def connect(self, handler: Callable) -> None:
        if not callable(handler):
            raise TypeError("handler 必须可调用")

        with self._lock:
            self._handlers.append(handler)

    def disconnect(self, handler: Callable) -> None:
        with self._lock:
            self._handlers = [
                current
                for current in self._handlers
                if current != handler
            ]

    def emit(self, *args) -> None:
        with self._lock:
            handlers = tuple(self._handlers)

        # 不持有锁执行回调，允许回调再次发布事件。
        for handler in handlers:
            try:
                handler(*args)
            except Exception:
                log.exception(
                    "分析事件订阅者执行失败: %r",
                    handler,
                )


class DataBus:
    """分析域单例事件总线。"""

    _instance = None
    _lock = RLock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                instance = super().__new__(cls)
                instance.data_changed = _Signal()
                cls._instance = instance

            return cls._instance

    @classmethod
    def publish(cls, event_type, payload=None):
        cls().data_changed.emit(
            event_type,
            {} if payload is None else payload,
        )

    @classmethod
    def subscribe(cls, handler):
        cls().data_changed.connect(handler)

    @classmethod
    def unsubscribe(cls, handler):
        cls().data_changed.disconnect(handler)


class WorkflowOrchestrator:
    """协调仿真、可视化和分析域的数据流。"""

    _instance = None
    _lock = RLock()

    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                instance = super().__new__(cls)

                instance._recent_data = {}
                instance.analysis_requested = _Signal()

                DataBus.subscribe(
                    instance._on_data_event
                )

                cls._instance = instance

            return cls._instance

    def _on_data_event(self, event_type, payload):
        with self._lock:
            self._recent_data[event_type] = payload

    @classmethod
    def get_last(cls, event_type):
        instance = cls()

        with cls._lock:
            return instance._recent_data.get(event_type)

    @classmethod
    def request_analysis(cls, summary, data):
        instance = cls()

        payload = {
            "summary": summary,
            "data": data,
        }

        with cls._lock:
            instance._recent_data[
                "analysis_requested"
            ] = payload

        instance.analysis_requested.emit(payload)

        DataBus.publish(
            "analysis_requested",
            payload,
        )

    @classmethod
    def clear_recent(cls):
        instance = cls()

        with cls._lock:
            instance._recent_data.clear()
