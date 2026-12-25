# -*- coding: utf-8 -*-
"""D-3：旧任务（旧 Runner）的回调不污染新任务（2026-12-26）。

AppBridge._start 每次新建 Runner；旧的先 blockSignals(True) 再释放。这里用假 Runner
验证：第二轮开始后，旧 Runner 再发 stateChanged / finishedRun / failedRun 都不会改
AppBridge 的状态；新 Runner 的信号照常生效。
"""
from __future__ import annotations

import sys
import unittest

from PySide6.QtCore import QObject, Signal


class _FakeRunner(QObject):
    log = Signal(str)
    stateChanged = Signal(str)
    progressMax = Signal(int)
    progress = Signal(int)
    dialogRequested = Signal(int, str, "QVariantMap")
    finishedRun = Signal(object)
    failedRun = Signal(str)

    instances = []

    def __init__(self, spec, channel, config_manager=None, parent=None):
        super().__init__(parent)
        self.spec = spec
        self.channel = channel
        self.started = False
        _FakeRunner.instances.append(self)

    def start(self):
        self.started = True

    def isRunning(self):
        return False

    def wait(self, ms=0):
        return True

    def cancel(self):
        pass


class OldRunnerCallbackTests(unittest.TestCase):
    # 注意：不建 QCoreApplication——后续 test_preview_qml 要 QApplication.instance()
    # （它只判 instance() 不管类型），先建 QCore 会让 QtWidgets 的 QApplication 不成立。
    def test_stale_runner_callbacks_do_not_pollute_new_task(self):
        from unittest.mock import patch

        from pro.bridge.app import AppBridge

        _FakeRunner.instances = []
        with patch("pro.pipeline.runner.Runner", _FakeRunner):
            b = AppBridge()
            b._input._rows = [{
                "path": "D:/fake/a.csv",
                "name": "a.csv",
                "directory": "D:/fake",
                "size_text": "1 KB",
            }]

            b._start("D:/fake/out1")
            first = _FakeRunner.instances[-1]
            self.assertTrue(first.started)
            self.assertIs(b._runner, first)

            # 新一轮：上一轮 Runner 必须被静音（blockSignals(True)）
            b._busy = False
            b._start("D:/fake/out2")
            second = _FakeRunner.instances[-1]
            self.assertIsNot(first, second)
            self.assertTrue(first.signalsBlocked())

            state_before = b.state
            first.stateChanged.emit("done")
            first.finishedRun.emit({"paths": ["stale.png"], "failed": []})
            first.failedRun.emit("old error")
            self.assertEqual(b.state, state_before)

            # 新 Runner 的信号照常生效
            second.stateChanged.emit("preview")
            self.assertEqual(b.state, "preview")

            # 新 Runner 的 finishedRun 才更新 retry_context / finished
            seen = []
            b.finished.connect(seen.append)
            second.finishedRun.emit({"paths": ["new.png"], "failed": []})
            self.assertEqual(len(seen), 1)
            self.assertEqual(seen[0]["paths"], ["new.png"])


if __name__ == "__main__":
    unittest.main()
