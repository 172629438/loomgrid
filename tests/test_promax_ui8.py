"""B8-09 performance and preview scheduling tests.

Run:
    python -m unittest discover -s tests -p "test_promax_ui8.py" -v
"""

from __future__ import annotations

import struct
import unittest

from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool
from enum import Enum
from types import SimpleNamespace

from pro_max.imaging.performance import (
    _classify_gpu_names,
    _estimated_core_mask,
    _parse_wmic_names,
    _performance_mask,
)
from pro_max.imaging.render_worker import (
    RenderWorkerSpec,
    _process_render_in_subprocess,
)


class RateType(Enum):
    PEAK = "peak"
    VALLEY = "valley"


class FakeOptions:
    def __init__(self):
        self.dark_theme = False
        self.highlight_mode = "none"
        self.show_avg = True

    def to_dict(self):
        return {
            "dark_theme": self.dark_theme,
            "highlight_mode": self.highlight_mode,
            "show_avg": self.show_avg,
        }


class FakeSettings:
    def __init__(self):
        self.multiplier = 1.0
        self.billing = {"value": 100}

    def effective_multiplier(self, idx):
        return self.multiplier

    def effective_billing(self, idx):
        return self.billing


class FakePool:
    """Manual Future executor. No worker is actually started."""

    def __init__(self):
        self.calls = []
        self.shutdown_calls = []
        self.submit_error = None

    def submit(self, fn, *args):
        if self.submit_error is not None:
            raise self.submit_error

        future = Future()
        self.calls.append((fn, args, future))
        return future

    def shutdown(self, *, wait, cancel_futures):
        self.shutdown_calls.append((wait, cancel_futures))

    def future(self, pos=-1):
        return self.calls[pos][2]

    def index(self, pos=-1):
        # _load_render_data receives idx as its final argument.
        return self.calls[pos][1][-1]


class FakeTimer:
    def __init__(self, milliseconds, callback):
        self.milliseconds = milliseconds
        self.callback = callback
        self.active = True

    def cancel(self):
        self.active = False

    def fire(self):
        if not self.active:
            return

        self.active = False
        self.callback()


class FakeLoop:
    def __init__(self):
        self.queue = []
        self.timers = []
        self.now = 100.0

    def post(self, callback):
        self.queue.append(callback)

    def flush(self):
        while self.queue:
            callback = self.queue.pop(0)
            callback()

    def call_later(self, milliseconds, callback):
        timer = FakeTimer(milliseconds, callback)
        self.timers.append(timer)
        return timer.cancel

    def fire_next(self):
        for timer in self.timers:
            if timer.active:
                timer.fire()
                self.flush()
                return timer

        raise AssertionError("没有活动定时器")


def make_data(idx=0):
    import numpy as np

    return {
        "month_str": f"2025-{idx + 1:02d}",
        "load_array": np.asarray([[1.0, 2.0]]),
        "date_labels": ["2025-01-01"],
        "time_labels": ["00:00", "00:15"],
        "table_no": "T01",
        "asset": "A01",
        "sheet": "Sheet1",
    }


class PerformanceLogicTests(unittest.TestCase):
    @staticmethod
    def cpu_record(
        logical,
        *,
        efficiency=1,
        group=0,
        size=32,
    ):
        record = bytearray(size)

        struct.pack_into("<II", record, 0, size, 0)
        struct.pack_into("<I", record, 8, 100 + logical)
        struct.pack_into("<H", record, 12, group)

        record[14] = logical
        record[18] = efficiency

        return bytes(record)

    def test_cpu_set_real_offsets(self):
        raw = b"".join((
            self.cpu_record(0),
            self.cpu_record(1),
            self.cpu_record(2, efficiency=0),
            self.cpu_record(3),
            self.cpu_record(4, group=1),
        ))

        self.assertEqual(
            _performance_mask(raw, pointer_bits=64),
            0b1011,
        )

    def test_cpu_mask_preserves_high_bits(self):
        raw = self.cpu_record(42)

        self.assertEqual(
            _performance_mask(raw, pointer_bits=64),
            1 << 42,
        )

        self.assertEqual(
            _performance_mask(raw, pointer_bits=32),
            0,
        )

    def test_cpu_set_malformed_record_stops(self):
        raw = (
            self.cpu_record(1)
            + struct.pack("<II", 0, 0)
        )

        self.assertEqual(_performance_mask(raw), 2)

    def test_estimation_boundaries(self):
        self.assertEqual(_estimated_core_mask(7), 0)
        self.assertEqual(_estimated_core_mask(8), 0b1111)

        self.assertEqual(
            _estimated_core_mask(20),
            (1 << 12) - 1,
        )

        self.assertEqual(
            _estimated_core_mask(65, pointer_bits=64),
            0,
        )

    def test_integrated_gpu(self):
        self.assertEqual(
            _classify_gpu_names(["Intel(R) UHD Graphics"]),
            (False, ["Intel(R) UHD Graphics"]),
        )

    def test_discrete_gpu(self):
        self.assertEqual(
            _classify_gpu_names([
                "Intel(R) UHD Graphics",
                "NVIDIA GeForce RTX 4060",
            ]),
            (True, ["NVIDIA GeForce RTX 4060"]),
        )

    def test_multi_gpu_unknown_fallback(self):
        self.assertEqual(
            _classify_gpu_names([
                "Intel(R) Iris Xe",
                "Unknown Adapter",
            ]),
            (True, ["Unknown Adapter"]),
        )

    def test_single_unknown_gpu(self):
        self.assertEqual(
            _classify_gpu_names(["Unknown Adapter"]),
            (False, ["Unknown Adapter"]),
        )

    def test_wmic_csv_parse(self):
        output = (
            "\r\nNode,Name\r\n"
            "PC01,NVIDIA GeForce RTX 4060\r\n"
            "PC01,NVIDIA GeForce RTX 4060\r\n"
            "PC01,Intel(R) UHD Graphics\r\n"
        )

        self.assertEqual(
            _parse_wmic_names(output, csv_mode=True),
            [
                "NVIDIA GeForce RTX 4060",
                "Intel(R) UHD Graphics",
            ],
        )

    def test_wmic_plain_parse(self):
        output = "Name\r\n\r\nRadeon RX 7800 XT\r\n"

        self.assertEqual(
            _parse_wmic_names(output, csv_mode=False),
            ["Radeon RX 7800 XT"],
        )



if __name__ == "__main__":
    unittest.main()
