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
from pro_max.imaging.preview_scheduler import (
    PreviewRenderScheduler,
    _load_render_data,
    period_fingerprint,
    render_fingerprint,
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

    def test_period_content_fingerprint(self):
        first = [
            {"start": 8, "end": 10, "type": RateType.PEAK},
            {"start": 0, "end": 6, "type": RateType.VALLEY},
        ]

        second = [
            {"start": 0, "end": 6, "type": "valley"},
            {"start": 8, "end": 10, "type": "peak"},
        ]

        self.assertEqual(
            period_fingerprint(first),
            period_fingerprint(second),
        )

    def test_render_fingerprint_changes(self):
        args = {
            "multiplier": 1.0,
            "billing": {"value": 100},
            "opts": {"dark_theme": False},
            "periods": [],
        }

        first = render_fingerprint(**args)

        args["opts"]["dark_theme"] = True

        self.assertNotEqual(
            first,
            render_fingerprint(**args),
        )

    def test_worker_bad_shape(self):
        result = _process_render_in_subprocess(
            3,
            [1, 2, 3],
            [],
            [],
            "",
            {},
            {},
            [],
            [],
        )

        self.assertEqual(
            result,
            (3, None, "数据形状异常"),
        )

    def test_cleaned_data_replacement(self):
        import numpy as np

        original = make_data()

        provider = SimpleNamespace(
            get_group_data=lambda summary: original,
        )

        summary = SimpleNamespace(month_str="2025-01")

        cleaned = {
            "2025-01": {
                "load_array": np.asarray([[4.0, 5.0]]),
                "date_labels": ["2025-01-02"],
            }
        }

        result = _load_render_data(
            provider,
            summary,
            cleaned,
            2.0,
            0,
        )

        np.testing.assert_array_equal(
            result["load_array"],
            [[8.0, 10.0]],
        )

        np.testing.assert_array_equal(
            original["load_array"],
            [[1.0, 2.0]],
        )

        self.assertEqual(
            result["date_labels"],
            ["2025-01-02"],
        )


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.loop = FakeLoop()

        self.data_pools = []
        self.process_pools = []

        self.ready = []
        self.errors = []
        self.progress = []
        self.day_calls = []

        self.options = FakeOptions()
        self.settings = FakeSettings()
        self.title = ""

        self.periods = []

        self.fail_new_process_pool = False
        self.fail_new_data_pool = False

        def data_factory():
            if self.fail_new_data_pool:
                raise RuntimeError("new data pool failed")

            pool = FakePool()
            self.data_pools.append(pool)
            return pool

        def process_factory():
            if self.fail_new_process_pool:
                raise RuntimeError("new process pool failed")

            pool = FakePool()
            self.process_pools.append(pool)
            return pool

        def day_type(date, enable_holiday=False):
            self.day_calls.append((date, enable_holiday))
            return "holiday" if enable_holiday else "weekday"

        self.scheduler = PreviewRenderScheduler(
            provider=object(),
            summaries=[
                SimpleNamespace(month_str=f"2025-{i + 1:02d}")
                for i in range(12)
            ],
            settings_model=self.settings,
            strategy_getter=lambda idx: self.periods,
            title_tpl_getter=lambda: self.title,
            plot_options=self.options,
            max_cache=2,
            worker_spec=RenderWorkerSpec(
                draw_module="unused.in.manual.tests",
                figsize=(8.0, 4.0),
                dpi=100,
            ),
            day_type_getter=day_type,
            title_parser=lambda tpl, ctx: tpl,
            default_title=lambda ctx: ctx["year_month"],
            post=self.loop.post,
            call_later=self.loop.call_later,
            decode_png=lambda data: (
                data if data != b"bad-png" else None
            ),
            on_ready=lambda idx, image: self.ready.append(
                (idx, image)
            ),
            on_error=lambda idx, message: self.errors.append(
                (idx, message)
            ),
            on_progress=self.progress.append,
            process_pool_factory=process_factory,
            data_pool_factory=data_factory,
            clock=lambda: self.loop.now,
        )

    def tearDown(self):
        self.scheduler.shutdown()

    @property
    def data_pool(self):
        return self.data_pools[-1]

    @property
    def process_pool(self):
        return self.process_pools[-1]

    def finish_data(self, idx=0, pos=-1):
        self.data_pool.future(pos).set_result(make_data(idx))
        self.loop.flush()

    def finish_process(self, idx=0, png=b"png", pos=-1):
        self.process_pool.future(pos).set_result((idx, png))
        self.loop.flush()

    def render_one(self, idx, png=None):
        self.scheduler.schedule_render(idx)
        self.finish_data(idx)
        self.finish_process(idx, png or f"png-{idx}".encode())

    def test_completion_is_delivered_on_owner_loop(self):
        self.scheduler.schedule_render(0)

        self.data_pool.future().set_result(make_data())

        self.assertEqual(len(self.process_pool.calls), 0)

        self.loop.flush()

        self.assertEqual(len(self.process_pool.calls), 1)

    def test_success(self):
        self.render_one(0)

        self.assertEqual(self.ready, [(0, b"png-0")])
        self.assertTrue(self.scheduler.has_pixmap(0))
        self.assertFalse(self.scheduler.is_rendering(0))
        self.assertEqual(self.scheduler.active_count, 0)

    def test_duplicate_request(self):
        self.scheduler.schedule_render(0)
        self.scheduler.schedule_render(0)

        self.assertEqual(len(self.data_pool.calls), 1)
        self.assertEqual(self.scheduler.active_count, 1)

    def test_concurrency_and_foreground_priority(self):
        for idx in range(7):
            self.scheduler.schedule_render(idx)

        self.assertEqual(self.scheduler.active_count, 4)
        self.assertEqual(self.scheduler.pending_count, 3)

        self.scheduler.schedule_render(4)

        self.finish_data(0, pos=0)
        self.finish_process(0)

        self.assertEqual(self.data_pool.index(), 4)
        self.assertEqual(self.scheduler.active_count, 4)

    def test_batch_priority_order(self):
        self.scheduler.schedule_batch([7, 3, 9, 1])

        self.assertEqual(
            [self.data_pool.index(i) for i in range(4)],
            [7, 3, 9, 1],
        )

    def test_cache_hit_does_not_submit_work(self):
        self.render_one(0)

        self.scheduler.schedule_render(0)

        self.assertEqual(len(self.data_pool.calls), 1)
        self.assertEqual(len(self.process_pool.calls), 1)
        self.assertEqual(len(self.ready), 2)

    def test_lru_eviction(self):
        self.render_one(0)
        self.render_one(1)

        # Promote index 0.
        self.scheduler.schedule_render(0)

        self.render_one(2)

        self.assertTrue(self.scheduler.has_pixmap(0))
        self.assertFalse(self.scheduler.has_pixmap(1))
        self.assertTrue(self.scheduler.has_pixmap(2))

        self.assertEqual(self.scheduler.cached_count, 2)

    def test_multiplier_invalidates_cache(self):
        self.render_one(0)
        self.settings.multiplier = 2.0

        self.scheduler.schedule_render(0)

        self.assertEqual(len(self.data_pool.calls), 2)
        self.assertTrue(self.scheduler.is_rendering(0))

    def test_title_invalidates_cache(self):
        self.render_one(0)
        self.title = "新标题"

        self.scheduler.schedule_render(0)

        self.assertEqual(len(self.data_pool.calls), 2)

    def test_plot_change_during_render(self):
        self.scheduler.schedule_render(0)
        self.finish_data(0)

        self.options.dark_theme = True

        self.finish_process(0, b"obsolete")

        self.assertEqual(self.ready, [])
        self.assertFalse(self.scheduler.has_pixmap(0))

        # A fresh job must have been scheduled.
        self.assertEqual(len(self.data_pool.calls), 2)

    def test_cancel_all_clears_pending(self):
        self.scheduler.schedule_batch([0, 1])

        self.assertGreater(self.scheduler.pending_count, 0)

        generation = self.scheduler.generation

        self.scheduler.cancel_all()
        self.loop.flush()

        self.assertEqual(self.scheduler.active_count, 0)
        self.assertEqual(self.scheduler.pending_count, 0)
        self.assertGreater(self.scheduler.generation, generation)

    def test_late_render_result_discarded(self):
        self.scheduler.schedule_render(0)
        self.finish_data(0)

        old = self.process_pool.future()
        old.set_running_or_notify_cancel()

        self.scheduler.cancel_all()

        self.scheduler.schedule_render(0)
        self.finish_data(0)

        old.set_result((0, b"old"))
        self.loop.flush()

        self.assertEqual(self.ready, [])
        self.assertTrue(self.scheduler.is_rendering(0))

        self.finish_process(0, b"new")

        self.assertEqual(self.ready, [(0, b"new")])

    def test_same_generation_index_replacement(self):
        self.scheduler.schedule_render(0)

        old = self.data_pool.future()
        old.set_running_or_notify_cancel()

        generation = self.scheduler.generation

        self.scheduler.clear_cache_for_index(0)
        self.scheduler.schedule_render(0)

        self.assertEqual(self.scheduler.generation, generation)

        old.set_result(make_data(0))
        self.loop.flush()

        self.assertEqual(len(self.process_pool.calls), 0)
        self.assertTrue(self.scheduler.is_rendering(0))

        self.finish_data(0)
        self.finish_process(0)

        self.assertEqual(len(self.ready), 1)

    def test_cancel_distant(self):
        self.scheduler.schedule_batch([0, 1, 9, 10])

        self.scheduler.cancel_distant(0, radius=1)
        self.loop.flush()

        self.assertFalse(self.scheduler.is_rendering(9))
        self.assertFalse(self.scheduler.is_rendering(10))
        self.assertEqual(self.scheduler.pending_count, 0)
        self.assertEqual(self.scheduler.active_count, 2)

    def test_no_data_and_retry(self):
        self.scheduler.set_no_data_indices([2])

        self.scheduler.schedule_render(2)

        self.assertEqual(len(self.data_pool.calls), 0)

        self.scheduler.allow_retry(2)
        self.scheduler.schedule_render(2)

        self.assertEqual(len(self.data_pool.calls), 1)

    def test_data_error_releases_slot(self):
        for idx in range(5):
            self.scheduler.schedule_render(idx)

        self.data_pool.future(0).set_exception(
            ValueError("读取失败")
        )

        self.loop.flush()

        self.assertEqual(self.errors, [(0, "读取失败")])
        self.assertFalse(self.scheduler.is_rendering(0))
        self.assertTrue(self.scheduler.is_rendering(4))
        self.assertEqual(self.scheduler.active_count, 4)

    def test_data_submit_error_releases_slot(self):
        self.data_pool.submit_error = RuntimeError(
            "submit failed"
        )

        self.scheduler.schedule_render(0)

        self.assertEqual(self.scheduler.active_count, 0)
        self.assertEqual(self.errors, [(0, "submit failed")])

    def test_worker_error_tuple(self):
        self.scheduler.schedule_render(0)
        self.finish_data(0)

        self.process_pool.future().set_result(
            (0, None, "数据形状异常")
        )

        self.loop.flush()

        self.assertEqual(
            self.errors,
            [(0, "数据形状异常")],
        )

        self.assertFalse(self.scheduler.has_pixmap(0))
        self.assertEqual(self.scheduler.active_count, 0)

    def test_bad_png_is_not_cached(self):
        self.render_one(0, b"bad-png")

        self.assertFalse(self.scheduler.has_pixmap(0))
        self.assertEqual(
            self.errors,
            [(0, "PNG 图像解码失败")],
        )

    def test_data_timeout_discards_late_result(self):
        self.scheduler.schedule_render(0)

        future = self.data_pool.future()
        future.set_running_or_notify_cancel()

        timer = self.loop.fire_next()

        self.assertEqual(timer.milliseconds, 120_000)
        self.assertFalse(self.scheduler.is_rendering(0))
        self.assertIn("数据加载超时", self.errors[0][1])

        future.set_result(make_data())
        self.loop.flush()

        self.assertEqual(len(self.process_pool.calls), 0)

    def test_render_timeout(self):
        self.scheduler.schedule_render(0)
        self.finish_data(0)

        timer = self.loop.fire_next()

        self.assertEqual(timer.milliseconds, 120_000)
        self.assertIn("渲染超时", self.errors[0][1])
        self.assertEqual(self.scheduler.active_count, 0)

    def test_day_type_cache(self):
        self.render_one(0)

        self.settings.multiplier = 2.0
        self.render_one(0)

        self.assertEqual(len(self.day_calls), 1)

        self.options.highlight_mode = "holiday"
        self.render_one(0)

        self.assertEqual(len(self.day_calls), 2)
        self.assertTrue(self.day_calls[-1][1])

    def test_cleaned_data_resets_day_types(self):
        self.render_one(0)

        generation = self.scheduler.generation

        self.scheduler.set_cleaned_data({"2025-01": {}})

        self.assertGreater(self.scheduler.generation, generation)
        self.assertEqual(self.scheduler.cached_count, 0)

        self.render_one(0)

        self.assertEqual(len(self.day_calls), 2)

    def test_pool_replacement_keeps_old_on_failure(self):
        old_process = self.process_pool
        old_data = self.data_pool

        self.fail_new_process_pool = True
        self.fail_new_data_pool = True

        self.scheduler.set_cleaned_data({})

        self.assertEqual(old_process.shutdown_calls, [])
        self.assertEqual(old_data.shutdown_calls, [])

        self.render_one(0)

        self.assertEqual(self.ready, [(0, b"png-0")])

    def test_pool_replacement_closes_old_on_success(self):
        old_process = self.process_pool
        old_data = self.data_pool

        self.scheduler.set_cleaned_data({})

        self.assertIsNot(old_process, self.process_pool)
        self.assertIsNot(old_data, self.data_pool)

        self.assertEqual(
            old_process.shutdown_calls,
            [(False, True)],
        )

        self.assertEqual(
            old_data.shutdown_calls,
            [(False, True)],
        )

    def test_broken_process_pool_recovery_on_submit(self):
        old = self.process_pool
        old.submit_error = BrokenProcessPool("broken")

        self.scheduler.schedule_render(0)
        self.finish_data(0)

        timer = self.loop.fire_next()

        self.assertEqual(timer.milliseconds, 0)
        self.assertEqual(len(self.process_pools), 2)

        self.finish_process(0, b"recovered")

        self.assertEqual(self.ready, [(0, b"recovered")])
        self.assertEqual(self.errors, [])

    def test_broken_process_pool_recovery_on_result(self):
        self.scheduler.schedule_render(0)
        self.finish_data(0)

        self.process_pool.future().set_exception(
            BrokenProcessPool("worker terminated")
        )

        self.loop.flush()
        self.loop.fire_next()

        self.assertEqual(len(self.process_pools), 2)

        self.finish_process(0, b"recovered")

        self.assertEqual(self.ready, [(0, b"recovered")])

    def test_broken_pool_three_failures(self):
        self.process_pool.submit_error = BrokenProcessPool(
            "broken"
        )

        self.fail_new_process_pool = True

        self.scheduler.schedule_render(0)
        self.finish_data(0)

        delays = []

        for _ in range(3):
            timer = self.loop.fire_next()
            delays.append(timer.milliseconds)

        self.assertEqual(delays, [0, 500, 1000])
        self.assertEqual(self.scheduler.active_count, 0)

        self.assertEqual(len(self.errors), 1)
        self.assertIn("多次重建失败", self.errors[0][1])

    def test_progress_throttling(self):
        self.render_one(0)

        self.loop.now += 0.5
        self.render_one(1)

        self.assertEqual(len(self.progress), 1)

        self.loop.now += 0.5
        self.render_one(2)

        self.assertEqual(len(self.progress), 2)
        self.assertEqual(self.progress[-1], "已缓存: 2 / 12")

    def test_shutdown_idempotent(self):
        self.scheduler.schedule_render(0)

        self.scheduler.shutdown()
        self.scheduler.shutdown()

        self.loop.flush()

        self.assertEqual(
            self.process_pool.shutdown_calls,
            [(True, True)],
        )

        self.assertEqual(
            self.data_pool.shutdown_calls,
            [(True, True)],
        )

        self.scheduler.schedule_render(1)

        self.assertEqual(len(self.data_pool.calls), 1)
        self.assertEqual(self.scheduler.active_count, 0)


if __name__ == "__main__":
    unittest.main()
