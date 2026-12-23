# -*- coding: utf-8 -*-
"""请求-应答通道 —— ADR-0001 §D4「一次一单（single outstanding request）」。

旧 Fusion 的握手是 `dialog_event.wait()` + `set_*_result()` + `_dialog_handshake` 兜底；
这里换成显式的 token：

    token = channel.ask(kind, payload)     # pipeline 线程阻塞
    → emit(token, kind, payload) → UI 弹层
    → channel.reply(token, data)           # UI 线程放行

不变量 I1：每个 token 必有一份 reply（正常 / 超时 / 取消都汇到同一处返回）。
不变量 I2：同一时刻只允许一个 outstanding token；新 ask 会先把老的取消掉。
"""

import itertools
import threading

TIMEOUT = '__timeout__'
CANCELLED = '__cancelled__'


class ReplyChannel:
    """线程安全的「问一个问题，等一个答案」。

    emit: 回调 emit(token:int, kind:str, payload:object)，由宿主转成 Qt 信号（queued）。
    """

    def __init__(self, emit=None):
        self._emit = emit
        self._lock = threading.Lock()
        self._waiters = {}          # token -> (Event, box)
        self._counter = itertools.count(1)

    def set_emit(self, emit):
        self._emit = emit

    def ask(self, kind, payload=None, timeout=600.0):
        """pipeline 线程调用：发问题、等回答。返回 answer 数据；超时/取消返回哨兵 dict。"""
        token = next(self._counter)
        ev = threading.Event()
        box = {}
        with self._lock:
            # 不变量 I2：新的 ask 先把老的（若有）取消掉 —— 老的收到 CANCELLED
            old = list(self._waiters.items())
            self._waiters.clear()
            for _t, (o_ev, o_box) in old:
                o_box['data'] = {CANCELLED: True}
                o_ev.set()
            self._waiters[token] = (ev, box)
        emit = self._emit
        try:
            if emit is not None:
                emit(token, kind, payload)
            got = ev.wait(timeout)
        finally:
            with self._lock:
                self._waiters.pop(token, None)
        if not got:
            return {TIMEOUT: True}
        return box.get('data')

    def reply(self, token, data):
        """UI 线程调用：回答问题。返回是否命中一个正在等待的 token。"""
        with self._lock:
            w = self._waiters.pop(token, None)
        if w is None:
            return False
        ev, box = w
        box['data'] = data
        ev.set()
        return True

    def cancel_all(self):
        """取消全部等待（取消整次运行）。"""
        with self._lock:
            items = list(self._waiters.values())
            self._waiters.clear()
        for ev, box in items:
            box['data'] = {CANCELLED: True}
            ev.set()

    def pending(self):
        return len(self._waiters)
