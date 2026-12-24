"""LoomGrid Pro Max — generation-aware preview render scheduler.

Pure Python scheduling core.

Threading contract:
    All public methods belong to the owner thread.
    Background future callbacks only use post(callback).
    post(callback) must enqueue callback onto the owner thread.

No PySide6 imports.
"""

from __future__ import annotations

import copy
import logging
import time
import weakref

from collections import OrderedDict
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import suppress
from dataclasses import dataclass
from functools import partial
from multiprocessing import cpu_count
from typing import Any, Callable

from .render_worker import (
    RenderWorkerSpec,
    _process_render_in_subprocess,
    create_render_pool,
)


log = logging.getLogger(__name__)


MAX_CONCURRENT_RENDERS = 4
MAX_DAY_TYPE_CACHE = 200
MAX_REBUILD_ATTEMPTS = 3
TASK_TIMEOUT_MS = 120_000
CACHE_PROGRESS_INTERVAL = 1.0
DEFAULT_CANCEL_RADIUS = 5


# Keep Ultra's fingerprint field order.
FINGERPRINT_OPTION_KEYS = (
    "show_daily",
    "show_avg",
    "show_max_demand",
    "fit_algorithm",
    "enable_fit_overlay",
    "replace_with_fit",
    "show_fit_clusters",
    "fit_percentile",
    "fit_n_clusters",
    "fit_n_components",
    "highlight_mode",
    "weekday_color",
    "weekend_color",
    "holiday_color",
    "weekend_line_width",
    "holiday_line_width",
    "show_weekend_bg",
    "legend_position",
    "mark_anomalies",
    "dark_theme",
)


def create_data_pool() -> ThreadPoolExecutor:
    try:
        count = cpu_count()
    except NotImplementedError:
        count = 1

    return ThreadPoolExecutor(
        max_workers=min(4, max(1, count)),
        thread_name_prefix="LoomPreviewData",
    )


def period_fingerprint(periods) -> tuple:
    """Content-based fingerprint, never based on object identity."""
    return tuple(sorted(
        (
            period.get("start"),
            period.get("end"),
            str(
                getattr(
                    period.get("type"),
                    "value",
                    period.get("type"),
                )
            ),
        )
        for period in periods
    ))


def render_fingerprint(
    *,
    multiplier,
    billing,
    opts: dict,
    periods,
) -> int:
    """Ultra-compatible fingerprint for rendering options."""
    values = (
        multiplier,
        billing.get("value") if billing else None,
        *(opts.get(key) for key in FINGERPRINT_OPTION_KEYS),
        period_fingerprint(periods),
    )

    return hash(values)


@dataclass(slots=True)
class _RenderPlan:
    multiplier: Any
    billing: dict
    periods: list
    opts: dict
    title_template: str
    fingerprint: int

    @property
    def cache_key(self) -> tuple:
        # Preserve the Ultra fingerprint and additionally prevent
        # stale titles after a title-template change.
        return self.fingerprint, self.title_template


@dataclass(slots=True, eq=False, weakref_slot=True)
class _RenderJob:
    index: int
    generation: int
    plan: _RenderPlan
    summary: Any

    future: Future | None = None
    pool: Any = None

    render_args: tuple | None = None
    retries: int = 0

    cancel_timer: Callable[[], None] | None = None
    stage: str = "data"


def _load_render_data(
    provider,
    summary,
    cleaned_data,
    multiplier,
    idx: int,
):
    """Background data loading; never reads GUI settings objects."""
    import numpy as np

    data = provider.get_group_data(summary)

    if not data:
        message = provider.get_load_error(summary)
        raise ValueError(message or "未读取到渲染数据")

    data = dict(data)

    month = summary.month_str

    if cleaned_data and month in cleaned_data:
        cleaned = cleaned_data[month]

        if cleaned and "load_array" in cleaned:
            data["load_array"] = cleaned["load_array"]
            data["date_labels"] = cleaned.get(
                "date_labels",
                data.get("date_labels", []),
            )

    arr = np.asarray(data["load_array"])

    if log.isEnabledFor(logging.INFO):
        try:
            vmin = float(np.nanmin(arr)) if arr.size else 0.0
            vmax = float(np.nanmax(arr)) if arr.size else 0.0

            log.info(
                "[render] idx=%s month=%s shape=%s range=[%.1f, %.1f]",
                idx,
                month,
                arr.shape,
                vmin,
                vmax,
            )
        except (TypeError, ValueError):
            log.debug("无法计算预览数据范围", exc_info=True)

    # Preserve Ultra's multiplication semantics.
    # Never modify the provider's source array in-place.
    data["load_array"] = arr * multiplier

    return data


class PreviewRenderScheduler:
    """Full Ultra-style preview scheduler without a Qt dependency.

    Required injected interfaces:

        post(callback)
            Queue callback on the scheduler owner thread.

        call_later(milliseconds, callback) -> cancel_callback
            Schedule one owner-thread timer.

        decode_png(bytes) -> image
            Decode PNG on the owner thread.

        on_ready(index, image)
        on_error(index, message)
        on_progress(message)

        day_type_getter(date, enable_holiday=bool)
        title_parser(template, context)
        default_title(context)
    """

    def __init__(
        self,
        provider,
        summaries,
        settings_model,
        strategy_getter,
        title_tpl_getter,
        *,
        plot_options,
        max_cache: int,
        worker_spec: RenderWorkerSpec,
        day_type_getter: Callable,
        title_parser: Callable,
        default_title: Callable,
        post: Callable,
        call_later: Callable,
        decode_png: Callable,
        on_ready: Callable,
        on_error: Callable,
        on_progress: Callable,
        process_pool_factory: Callable | None = None,
        data_pool_factory: Callable | None = None,
        clock: Callable = time.monotonic,
    ):
        if max_cache < 1:
            raise ValueError("max_cache 必须大于 0")

        self.provider = provider
        self.summaries = summaries
        self.settings_model = settings_model
        self.plot_options = plot_options

        self._get_strat = strategy_getter
        self._get_title_tpl = title_tpl_getter

        self._day_type = day_type_getter
        self._parse_title = title_parser
        self._default_title = default_title

        self._post = post
        self._call_later = call_later
        self._decode_png = decode_png

        self._on_ready = on_ready
        self._on_error = on_error
        self._on_progress = on_progress
        self._clock = clock

        self._max_cache = max_cache
        self._max_concurrent_renders = MAX_CONCURRENT_RENDERS

        self._generation = 0
        self._closed = False
        self._pumping = False

        self._cleaned_data = None
        self._no_data_indices: set[int] = set()

        self._active: dict[int, _RenderJob] = {}

        # OrderedDict provides deduplication and O(1) front promotion.
        self._pending_queue: OrderedDict[int, None] = OrderedDict()

        self._pixmap_cache: OrderedDict[int, Any] = OrderedDict()
        self._param_fingerprints: dict[int, tuple] = {}

        self._day_types_cache: dict[tuple, list] = {}

        self._last_cache_update: float | None = None

        self._make_process_pool = (
            process_pool_factory
            if process_pool_factory is not None
            else partial(create_render_pool, worker_spec)
        )

        self._make_data_pool = (
            data_pool_factory
            if data_pool_factory is not None
            else create_data_pool
        )

        self._process_pool = self._try_pool(
            self._make_process_pool,
            "渲染进程池",
        )

        self._data_load_executor = self._try_pool(
            self._make_data_pool,
            "数据加载线程池",
        )

    # ------------------------------------------------------------
    # Pool lifecycle
    # ------------------------------------------------------------

    @staticmethod
    def _try_pool(factory, name):
        try:
            return factory()
        except Exception:
            log.warning("%s创建失败", name, exc_info=True)
            return None

    @staticmethod
    def _close_pool(pool, *, wait: bool) -> None:
        if pool is None:
            return

        try:
            pool.shutdown(
                wait=wait,
                cancel_futures=True,
            )
        except Exception:
            log.debug("执行池关闭失败", exc_info=True)

    @staticmethod
    def _stop_timer(job: _RenderJob) -> None:
        cancel = job.cancel_timer
        job.cancel_timer = None

        if cancel is not None:
            with suppress(Exception):
                cancel()

    def set_cleaned_data(self, cleaned_data) -> None:
        """Replace cleaned data and invalidate every previous result.

        New pools are constructed before any old pool is retired.
        A failed replacement leaves the corresponding old pool usable.
        """
        if self._closed:
            return

        new_process = self._try_pool(
            self._make_process_pool,
            "新渲染进程池",
        )

        new_data = self._try_pool(
            self._make_data_pool,
            "新数据加载线程池",
        )

        old_process = self._process_pool
        old_data = self._data_load_executor

        self.cancel_all()

        self._cleaned_data = cleaned_data
        self._pixmap_cache.clear()
        self._param_fingerprints.clear()
        self._day_types_cache.clear()
        self._last_cache_update = None

        if new_process is not None:
            self._process_pool = new_process

        if new_data is not None:
            self._data_load_executor = new_data

        if new_process is not None and old_process is not new_process:
            self._close_pool(old_process, wait=False)

        if new_data is not None and old_data is not new_data:
            self._close_pool(old_data, wait=False)

    def shutdown(self) -> None:
        """Idempotent shutdown.

        Never invoke from a worker completion callback.
        """
        if self._closed:
            return

        self._closed = True
        self.cancel_all()

        process_pool = self._process_pool
        data_pool = self._data_load_executor

        self._process_pool = None
        self._data_load_executor = None

        self._close_pool(process_pool, wait=True)
        self._close_pool(data_pool, wait=True)

        self._pixmap_cache.clear()
        self._param_fingerprints.clear()
        self._day_types_cache.clear()

    # ------------------------------------------------------------
    # Public settings/cache API
    # ------------------------------------------------------------

    @property
    def generation(self) -> int:
        return self._generation

    @property
    def active_count(self) -> int:
        return len(self._active)

    @property
    def pending_count(self) -> int:
        return len(self._pending_queue)

    @property
    def cached_count(self) -> int:
        return len(self._pixmap_cache)

    def set_plot_options(self, opts) -> None:
        self.plot_options = opts

    def set_no_data_indices(self, indices) -> None:
        self._no_data_indices = set(indices)

        for idx in tuple(self._pending_queue):
            if idx in self._no_data_indices:
                self._pending_queue.pop(idx, None)

        for idx in tuple(self._active):
            if idx in self._no_data_indices:
                self._cancel_index(idx)

        for idx in self._no_data_indices:
            self._pixmap_cache.pop(idx, None)
            self._param_fingerprints.pop(idx, None)

        self._drain_pending()

    def allow_retry(self, idx: int) -> None:
        self._no_data_indices.discard(idx)

    def has_pixmap(self, idx: int) -> bool:
        return idx in self._pixmap_cache

    def get_pixmap(self, idx: int):
        return self._pixmap_cache.get(idx)

    def is_rendering(self, idx: int) -> bool:
        return idx in self._active

    def is_pending(self, idx: int) -> bool:
        return idx in self._pending_queue

    def clear_all_caches(self) -> None:
        self.cancel_all()

        self._pixmap_cache.clear()
        self._param_fingerprints.clear()
        self._day_types_cache.clear()
        self._last_cache_update = None

    def clear_cache_for_index(self, idx: int) -> None:
        self._pixmap_cache.pop(idx, None)
        self._param_fingerprints.pop(idx, None)
        self._pending_queue.pop(idx, None)

        self._day_types_cache.pop((idx, True), None)
        self._day_types_cache.pop((idx, False), None)

        self._cancel_index(idx)
        self._drain_pending()

    # ------------------------------------------------------------
    # Cancellation / stale-result protection
    # ------------------------------------------------------------

    def _is_current(self, job: _RenderJob) -> bool:
        return (
            not self._closed
            and job.generation == self._generation
            and self._active.get(job.index) is job
        )

    def _cancel_index(self, idx: int) -> None:
        # Remove identity before cancelling. Future.cancel() may run
        # callbacks synchronously in the calling thread.
        job = self._active.pop(idx, None)

        if job is None:
            return

        self._stop_timer(job)

        future = job.future
        job.future = None
        job.render_args = None

        if future is not None:
            with suppress(Exception):
                future.cancel()

    def cancel_all(self) -> None:
        self._generation += 1
        self._pending_queue.clear()

        for idx in tuple(self._active):
            self._cancel_index(idx)

    def cancel_distant(
        self,
        focus_idx: int,
        radius: int = DEFAULT_CANCEL_RADIUS,
    ) -> None:
        """Cancel submitted and pending tasks outside the focus radius."""
        for idx in tuple(self._pending_queue):
            if abs(idx - focus_idx) > radius:
                self._pending_queue.pop(idx, None)

        for idx in tuple(self._active):
            if abs(idx - focus_idx) > radius:
                self._cancel_index(idx)

        self._drain_pending()

    # ------------------------------------------------------------
    # Configuration snapshots / fingerprint
    # ------------------------------------------------------------

    def _snapshot(self, idx: int) -> _RenderPlan:
        multiplier = self.settings_model.effective_multiplier(idx)

        billing = copy.deepcopy(
            self.settings_model.effective_billing(idx) or {}
        )

        periods = copy.deepcopy(
            list(self._get_strat(idx) or [])
            if self._get_strat
            else []
        )

        title = (
            self._get_title_tpl() or ""
            if self._get_title_tpl
            else ""
        )

        opts = copy.deepcopy(
            dict(self.plot_options.to_dict())
        )

        fingerprint = render_fingerprint(
            multiplier=multiplier,
            billing=billing,
            opts=opts,
            periods=periods,
        )

        return _RenderPlan(
            multiplier=multiplier,
            billing=billing,
            periods=periods,
            opts=opts,
            title_template=title,
            fingerprint=fingerprint,
        )

    def _compute_fingerprint(self, idx: int) -> int:
        return self._snapshot(idx).fingerprint

    # ------------------------------------------------------------
    # Queue priority / scheduling
    # ------------------------------------------------------------

    def _valid_index(self, idx: int) -> bool:
        return (
            isinstance(idx, int)
            and 0 <= idx < len(self.summaries)
            and idx not in self._no_data_indices
        )

    def _offer(self, idx: int, *, front: bool) -> None:
        if self._closed or not self._valid_index(idx):
            return

        if idx in self._active or idx in self._pixmap_cache:
            try:
                plan = self._snapshot(idx)
            except Exception as exc:
                self._on_error(idx, str(exc))
                return

            running = self._active.get(idx)

            if running is not None:
                if running.plan.cache_key == plan.cache_key:
                    return

                # Same index, changed configuration.
                self._cancel_index(idx)

            if (
                idx in self._pixmap_cache
                and self._param_fingerprints.get(idx) == plan.cache_key
            ):
                image = self._pixmap_cache[idx]
                self._pixmap_cache.move_to_end(idx)
                self._pending_queue.pop(idx, None)

                self._on_ready(idx, image)
                return

            # A changed fingerprint invalidates the old image.
            self._pixmap_cache.pop(idx, None)
            self._param_fingerprints.pop(idx, None)

        self._pending_queue[idx] = None

        if front:
            self._pending_queue.move_to_end(
                idx,
                last=False,
            )

    def schedule_render(self, idx: int) -> None:
        """Foreground request; a repeated pending index is promoted."""
        self._offer(idx, front=True)
        self._drain_pending()

    def schedule_batch(self, priority_indices) -> None:
        """Schedule priority pages first, then other pages in index order."""
        if self._closed:
            return

        priority = list(dict.fromkeys(priority_indices))
        priority_set = set(priority)

        # Reverse front insertion preserves priority order.
        for idx in reversed(priority):
            self._offer(idx, front=True)

        for idx in range(len(self.summaries)):
            if idx not in priority_set:
                self._offer(idx, front=False)

        self._drain_pending()

    def _drain_pending(self) -> None:
        if self._closed or self._pumping:
            return

        self._pumping = True

        try:
            while (
                not self._closed
                and self._pending_queue
                and len(self._active) < self._max_concurrent_renders
            ):
                idx, _ = self._pending_queue.popitem(last=False)

                if not self._valid_index(idx):
                    continue

                if idx in self._active:
                    continue

                self._start_job(idx)

        finally:
            self._pumping = False

    def _start_job(self, idx: int) -> None:
        try:
            plan = self._snapshot(idx)
            summary = self.summaries[idx]

        except Exception as exc:
            self._on_error(idx, str(exc))
            return

        if (
            idx in self._pixmap_cache
            and self._param_fingerprints.get(idx) == plan.cache_key
        ):
            self._pixmap_cache.move_to_end(idx)
            self._on_ready(idx, self._pixmap_cache[idx])
            return

        job = _RenderJob(
            index=idx,
            generation=self._generation,
            plan=plan,
            summary=summary,
        )

        self._active[idx] = job

        if self._data_load_executor is None:
            self._finish(
                job,
                error="数据加载线程池不可用,请重启程序",
            )
            return

        try:
            future = self._data_load_executor.submit(
                _load_render_data,
                self.provider,
                summary,
                self._cleaned_data,
                plan.multiplier,
                idx,
            )

            self._watch_future(job, future, "data")

        except Exception as exc:
            self._finish(job, error=str(exc))

    # ------------------------------------------------------------
    # Future delivery / real stage watchdog
    # ------------------------------------------------------------

    def _watch_future(
        self,
        job: _RenderJob,
        future: Future,
        stage: str,
    ) -> None:
        self._stop_timer(job)

        job.future = future
        job.stage = stage

        scheduler_ref = weakref.ref(self)
        job_ref = weakref.ref(job)

        def timeout():
            scheduler = scheduler_ref()
            current = job_ref()

            if scheduler is None or current is None:
                return

            if (
                scheduler._is_current(current)
                and current.future is future
                and not future.done()
            ):
                with suppress(Exception):
                    future.cancel()

                message = (
                    "数据加载超时(120秒)"
                    if stage == "data"
                    else "渲染超时(120秒)"
                )

                scheduler._finish(current, error=message)

        job.cancel_timer = self._call_later(
            TASK_TIMEOUT_MS,
            timeout,
        )

        def completed(done_future):
            scheduler = scheduler_ref()

            if scheduler is None:
                return

            def deliver():
                owner = scheduler_ref()
                current = job_ref()

                if owner is None or current is None:
                    return

                owner._future_done(
                    current,
                    done_future,
                    stage,
                )

            # No cache access, Qt object creation or settings reads
            # take place on the background thread.
            try:
                scheduler._post(deliver)
            except RuntimeError:
                # The Qt owner may already have been destroyed.
                return

        future.add_done_callback(completed)

    def _future_done(
        self,
        job: _RenderJob,
        future: Future,
        stage: str,
    ) -> None:
        if not self._is_current(job):
            return

        if job.future is not future or job.stage != stage:
            return

        self._stop_timer(job)
        job.future = None

        if future.cancelled():
            self._finish(job)
            return

        try:
            result = future.result()

            if stage == "data":
                self._on_data_loaded(job, result)
            else:
                self._handle_render_done(job, result)

        except BrokenProcessPool as exc:
            if stage == "render":
                self._recover_process_pool(job, exc)
            else:
                self._finish(job, error=str(exc))

        except Exception as exc:
            self._finish(
                job,
                error=str(exc) or type(exc).__name__,
            )

    # ------------------------------------------------------------
    # Data processing / argument construction
    # ------------------------------------------------------------

    def _on_data_loaded(self, job: _RenderJob, data) -> None:
        if not self._is_current(job):
            return

        if not data:
            self._finish(job, error="未读取到渲染数据")
            return

        plan = job.plan
        idx = job.index

        enable_holiday = plan.opts.get(
            "highlight_mode",
            "none",
        ) in ("holiday", "grouped")

        day_key = (idx, enable_holiday)

        if day_key in self._day_types_cache:
            day_types = self._day_types_cache[day_key]

        else:
            day_types = [
                self._day_type(
                    date,
                    enable_holiday=enable_holiday,
                )
                for date in data["date_labels"]
            ]

            self._day_types_cache[day_key] = day_types

            # Preserve Ultra's >200 clear boundary.
            if len(self._day_types_cache) > MAX_DAY_TYPE_CACHE:
                self._day_types_cache.clear()

        context = {
            "year_month": data.get("month_str", ""),
            "table_no": data.get("table_no", ""),
            "asset": data.get("asset", ""),
            "sheet": data.get("sheet", ""),
        }

        if plan.title_template:
            title = self._parse_title(
                plan.title_template,
                context,
            )
        else:
            title = self._default_title(context)

        job.render_args = (
            idx,
            data["load_array"],
            data["time_labels"],
            data["date_labels"],
            title,
            plan.opts,
            plan.billing,
            plan.periods,
            day_types,
        )

        self._submit_render(job)

    # ------------------------------------------------------------
    # Process submission / BrokenProcessPool recovery
    # ------------------------------------------------------------

    def _submit_render(self, job: _RenderJob) -> None:
        if not self._is_current(job):
            return

        pool = self._process_pool

        if pool is None:
            self._finish(
                job,
                error="渲染进程池不可用,请重启程序",
            )
            return

        job.pool = pool

        try:
            future = pool.submit(
                _process_render_in_subprocess,
                *job.render_args,
            )

            self._watch_future(job, future, "render")

        except BrokenProcessPool as exc:
            self._recover_process_pool(job, exc)

        except Exception as exc:
            self._finish(
                job,
                error=str(exc) or type(exc).__name__,
            )

    def _recover_process_pool(
        self,
        job: _RenderJob,
        exc: Exception,
    ) -> None:
        if not self._is_current(job):
            return

        self._stop_timer(job)

        bad_pool = job.pool
        job.future = None

        if job.retries >= MAX_REBUILD_ATTEMPTS:
            if self._process_pool is bad_pool:
                self._process_pool = None
                self._close_pool(bad_pool, wait=False)

            log.error(
                "[render] 进程池重建失败 idx=%s: %s",
                job.index,
                exc,
            )

            self._finish(
                job,
                error="渲染进程崩溃且多次重建失败,请重启程序",
            )
            return

        job.retries += 1
        job.stage = "rebuild"

        attempt = job.retries

        log.warning(
            "[render] 进程池异常 idx=%s attempt=%s: %s",
            job.index,
            attempt,
            exc,
        )

        scheduler_ref = weakref.ref(self)
        job_ref = weakref.ref(job)

        def retry():
            scheduler = scheduler_ref()
            current = job_ref()

            if scheduler is None or current is None:
                return

            if not scheduler._is_current(current):
                return

            current.cancel_timer = None

            # Another job may already have replaced the failed pool.
            if scheduler._process_pool is bad_pool:
                try:
                    new_pool = scheduler._make_process_pool()

                    if new_pool is None:
                        raise RuntimeError("新进程池为空")

                except Exception as rebuild_error:
                    scheduler._recover_process_pool(
                        current,
                        rebuild_error,
                    )
                    return

                scheduler._process_pool = new_pool
                scheduler._close_pool(bad_pool, wait=False)

            scheduler._submit_render(current)

        # First attempt is immediate; subsequent attempts back off.
        delay_ms = 500 * (attempt - 1)

        try:
            job.cancel_timer = self._call_later(
                delay_ms,
                retry,
            )
        except Exception as timer_error:
            self._finish(job, error=str(timer_error))

    # ------------------------------------------------------------
    # Render completion / LRU commit
    # ------------------------------------------------------------

    def _handle_render_done(
        self,
        job: _RenderJob,
        result,
    ) -> None:
        if not self._is_current(job):
            return

        if isinstance(result, tuple):
            if len(result) < 2:
                self._finish(job, error="渲染进程返回格式异常")
                return

            if result[0] != job.index:
                self._finish(job, error="渲染结果索引不匹配")
                return

            if result[1] is None:
                message = (
                    result[2]
                    if len(result) >= 3
                    else "未知错误"
                )

                self._finish(job, error=str(message))
                return

            png_bytes = result[1]

        else:
            png_bytes = result

        # Check for settings changed during rendering, even when the
        # caller did not explicitly clear the cache.
        latest = self._snapshot(job.index)

        if latest.cache_key != job.plan.cache_key:
            idx = job.index

            self._cancel_index(idx)

            if self._valid_index(idx):
                self._pending_queue[idx] = None
                self._pending_queue.move_to_end(idx, last=False)

            self._drain_pending()
            return

        image = self._decode_png(png_bytes)

        if image is None:
            self._finish(job, error="PNG 图像解码失败")
            return

        if not self._is_current(job):
            return

        idx = job.index

        self._pixmap_cache.pop(idx, None)
        self._param_fingerprints.pop(idx, None)

        while len(self._pixmap_cache) >= self._max_cache:
            evicted, _ = self._pixmap_cache.popitem(last=False)
            self._param_fingerprints.pop(evicted, None)

        self._pixmap_cache[idx] = image
        self._param_fingerprints[idx] = job.plan.cache_key

        self._finish(job, image=image)

    def _finish(
        self,
        job: _RenderJob,
        *,
        image=None,
        error: str | None = None,
    ) -> None:
        """Single terminal path for success, cancellation and failure."""
        if not self._is_current(job):
            return

        idx = job.index
        self._active.pop(idx, None)

        self._stop_timer(job)

        job.future = None
        job.render_args = None

        try:
            if error is not None:
                self._on_error(idx, error)

            elif image is not None:
                self._on_ready(idx, image)

        finally:
            try:
                self._update_cache_progress()
            finally:
                self._drain_pending()

    def _update_cache_progress(self) -> None:
        if self._closed:
            return

        now = self._clock()
        last = self._last_cache_update

        if (
            last is not None
            and now - last < CACHE_PROGRESS_INTERVAL
        ):
            return

        self._last_cache_update = now

        total = len(self.summaries) - len(self._no_data_indices)
        cached = len(self._pixmap_cache)

        self._on_progress(
            f"已缓存: {cached} / {total}"
        )
