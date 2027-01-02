# -*- coding: utf-8 -*-
"""Pro 的 Runner（QThread）—— 旧 ProcessingThread 的语义等价物（ADR-0001 §D3/D4）。

四阶段：
    1 map     自动映射（v0.1：智能识别；对应 MappingDialog 的推荐管道）
    2 scan    scan_all() → GroupSummary 列表
    3 preload DataProvider（注入扫描缓存，避免重复读）
    4 preview → confirm → generate

和旧实现的差别只在握手：旧的 dialog_event.wait() 换成 ReplyChannel.ask(token)；
永远有一份 reply（正常 / 超时 / 取消）—— 旧 _dialog_handshake 的不变量。
"""
from __future__ import annotations

import logging
import os
import threading

from PySide6.QtCore import QThread, Signal

from core.models import PlotOptions
from services.provider import DataProvider
from services.export import generate_report

from pro.contracts import KIND_EXPORT_CONFIRM, KIND_MAPPING, KIND_PREVIEW
from pro.pipeline import stages, workers
from services.pipeline.cache import ThreadSafeCache
from pro.model.export_confirm import (
    apply_confirm_billings,
    int_key_map,
    wire_map,
)
from pro.model.preview_settings import mult_input
from services.config import _default_scan_workers

log = logging.getLogger(__name__)


def _scan_workers():
    """扫描线程数上限（会诊 C5）：沿用 services.config 默认（≤4），不随文件数无限上涨。"""
    try:
        return max(1, min(4, int(_default_scan_workers())))
    except Exception:
        return 1


def _configured_scan_workers(config_manager=None):
    """旧版 Config.get_scan_workers：用户设置过就按用户的（服务层钳到 1..8），否则默认上限。"""
    fallback = _scan_workers()

    getter = getattr(config_manager, "get_scan_workers", None)

    if not callable(getter):
        return fallback

    try:
        return max(1, min(32, int(getter())))
    except Exception:
        return fallback


def _configured_plot_workers(config_manager=None):
    """旧版 Config.get_plot_processes：用户设置过就按用户的，否则 CPU 默认（≤4）。"""
    fallback = max(1, min(4, os.cpu_count() or 1))

    getter = getattr(config_manager, "get_plot_processes", None)

    if not callable(getter):
        return fallback

    try:
        return max(1, min(8, int(getter())))
    except Exception:
        return fallback


class Runner(QThread):
    log = Signal(str)
    stateChanged = Signal(str)
    progressMax = Signal(int)
    progress = Signal(int)
    eta = Signal(str)
    dialogRequested = Signal(int, str, object)   # token, kind, payload
    finishedRun = Signal(object)
    failedRun = Signal(str)

    def __init__(self, spec, channel, config_manager=None, parent=None):
        super().__init__(parent)
        self.spec = spec
        self.channel = channel
        self.config_manager = config_manager
        self._cancel = threading.Event()
        self._mp_cancel = None   # 进程池用的可 pickle 的取消事件（mp.Manager().Event()）

        self.state = 'idle'
        self.summaries = []
        self.mappings = {}
        self.data_provider = None
        self.settings = {}
        self.selected_indices = []
        self.global_multiplier = 1.0
        self.per_group_multiplier = {}
        self.per_group_billing = {}
        self.billing_dict = {}
        self.price_periods = {}
        self.title_template = '{table_no}_{year_month}_负荷曲线'
        self.filename_template = '{table_no}_{year_month}_负荷曲线'
        self.classify_by_asset = False
        self.output_dir = spec.output_dir
        self.plot_options = PlotOptions()
        self._highlight_flags = {}
        self.failed_tasks = []
        # 「重试失败项」（GPT Pro 完成页设计）：带 orig index 的失败项 + 可重放快照
        self.failed_indices = []
        self.retry_context = None
        # C2-5：orig_idx → 实际落盘路径（报告按组回填用）
        self.paths_by_index = {}

    # ---- 小工具 ----
    def _log(self, s):
        self.log.emit(s)

    def _set_state(self, s):
        self.state = s
        self.stateChanged.emit(s)

    def cancel(self):
        self._cancel.set()
        if self._mp_cancel is not None:
            try:
                self._mp_cancel.set()
            except Exception:
                pass
        try:
            self.channel.cancel_all()
        except Exception:
            pass

    def cancelled(self):
        return self._cancel.is_set()

    # ---- 阶段 1：逐文件问 QML 映射对话框（ADR-0001 §D4）----
    def _ask_mappings(self, files):
        """返回 mappings 字典；用户取消时返回 None。"""
        mappings = {}
        reuse = None
        for fp in files:
            fname = os.path.basename(fp)
            if reuse is not None:
                # 「应用到所有文件」：只复用映射字段，工作表清单按当前文件重建——
                # 直接把首个文件的 sheet_map 套给异名工作表的文件会按不存在的 sheet 扫描 → 丢数据。
                sheets = stages.file_sheets(fp)
                reuse_sheets = (reuse or {}).get('sheets') or {}
                base = next(iter(reuse_sheets.values()), None)
                if not sheets or not isinstance(base, dict):
                    self._log(f'沿用上一文件映射失败（无工作表）: {fname}')
                    continue
                sheet_map = {}
                for s in sheets:
                    src = reuse_sheets.get(s) if isinstance(reuse_sheets.get(s), dict) else base
                    sheet_map[s] = dict(src)
                mappings[fp] = {'sheets': sheet_map,
                                'is_single': len(sheet_map) == 1,
                                'apply_all': True}
                self._log(f'沿用上一文件的映射: {fname}（{len(sheet_map)} 个工作表）')
                continue
            sheets = stages.file_sheets(fp)
            if not sheets:
                self._log(f'文件解析失败或没有工作表: {fname}')
                continue
            cols = {s: stages.columns_of(fp, s) for s in sheets}
            suggested = {
                s: stages._auto_mapping_from_columns(fp, s, cols[s])
                for s in sheets
            }
            _timeout = 600.0
            try:
                from services.batch_policy import mapping_timeout_seconds
                if self.config_manager is not None:
                    _timeout = float(mapping_timeout_seconds(self.config_manager))
            except Exception as exc:
                log.warning("读取映射超时设置失败，回退 %.0fs：%s", _timeout, exc)
            ans = self.channel.ask(KIND_MAPPING, {
                'file_path': fp, 'file_name': fname,
                'sheets': sheets, 'columns': cols, 'suggested': suggested,
            }, timeout=_timeout)
            if not isinstance(ans, dict) or ans.get('__cancelled__'):
                self._log('用户取消处理')
                return None
            if ans.get('__timeout__'):
                self._log('映射应答超时，流程终止')
                return None
            if ans.get('skip'):
                self._log(f'跳过文件: {fname}')
                continue
            m = ans.get('mapping')
            if not isinstance(m, dict) or 'date_col' not in m:
                self._log(f'{fname}: 映射不完整，跳过')
                continue
            if ans.get('apply_all_sheets'):
                sheet_map = {s: dict(m) for s in sheets}
            else:
                sheet_map = {ans.get('sheet') or sheets[0]: dict(m)}
            # 映射对话框选择的 CSV 编码必须随映射进入扫描/取数链路
            encoding = ans.get('encoding')
            if isinstance(encoding, str) and encoding and encoding != 'auto':
                for _sheet_map in sheet_map.values():
                    _sheet_map['encoding'] = encoding
            mappings[fp] = {'sheets': sheet_map, 'is_single': len(sheet_map) == 1,
                            'apply_all': bool(ans.get('apply_all_sheets'))}
            self._log(f'映射已确认: {fname}（{len(sheet_map)} 个工作表）')
            if ans.get('apply_all_files'):
                reuse = mappings[fp]
        return mappings

    # ---- 主流程 ----
    def run(self):
        try:
            self._run()
        except Exception as e:
            from core.ingest import _translate_error
            friendly = _translate_error(type(e), str(e))
            self._log(f'处理线程异常: {friendly}')
            self._set_state('failed')
            self.failedRun.emit(friendly)

    def _run(self):
        spec = self.spec
        # 重试失败项：直接进生成，跳过 mapping/scan/preload/preview/confirm（不弹映射窗）
        if getattr(spec, 'retry_context', None):
            self._run_retry(spec.retry_context)
            return
        files = list(spec.files)

        # ---- 1 map ----
        self._set_state('mapping')
        if spec.mappings:
            self.mappings = spec.mappings
            self._log(f'使用显式映射: {len(self.mappings)} 个文件')
        elif spec.use_mapping_dialog:
            self.mappings = self._ask_mappings(files)
            if self.mappings is None:
                self._set_state('cancelled')
                return
        else:
            self.mappings, notes = stages.build_mappings(files, spec.header_row, spec.delimiter)
            for n in notes:
                self._log(n)
        if not self.mappings:
            self._log('没有有效的文件映射，流程终止')
            self._set_state('failed')
            self.failedRun.emit('没有有效的文件映射')
            return
        if self.cancelled():
            self._set_state('cancelled')
            return

        # ---- 2 scan ----
        self._set_state('scanning')
        shared_cache = ThreadSafeCache()
        # 内存/超大文件降并行度与超时（共享策略 services.batch_policy）
        # 旧版 v2.3 _adjust_for_memory/_clamp_workers_by_commit：用户配置 → psutil 可用内存
        # → 超大文件 → Windows 提交内存余量，逐级收敛并行度。
        self._plot_workers = _configured_plot_workers(self.config_manager)
        _scanw = _configured_scan_workers(self.config_manager)
        try:
            from services.batch_policy import (
                available_memory_bytes, maximum_file_size, resolve_worker_plan,
                windows_commit_free_gb)
            _plan = resolve_worker_plan(
                plot_workers=self._plot_workers,
                scan_workers=_scanw,
                maximum_size=maximum_file_size(list(self.mappings or {})),
                huge_file_size=200 * 1024 * 1024,
                available_bytes=available_memory_bytes(),
                commit_free_gb=windows_commit_free_gb())
            for _msg in _plan.messages:
                self._log(_msg)
            self._plot_workers = int(_plan.plot_workers)
            _scanw = int(_plan.scan_workers)
        except Exception as exc:
            log.warning("资源计划计算失败，沿用默认并发：%s", exc)
        self.summaries, _notes = stages.scan_all(
            self.mappings, shared_cache=shared_cache,
            workers=_scanw, cancel_event=self._cancel,
            log=self._log, progress=None)
        if self.cancelled():
            self._set_state('cancelled')
            return
        self._log(f'扫描完成，共 {len(self.summaries)} 个分组')
        if not self.summaries:
            self._set_state('failed')
            self.failedRun.emit('扫描完成但没有得到任何分组')
            return

        # ---- 3 preload ----
        self._set_state('preloading')
        self.data_provider = DataProvider(spec.csv_encoding)
        try:
            for (fp, sheet), df in shared_cache.items():
                self.data_provider.inject_raw_file(fp, sheet, df)
            self._log('已注入扫描缓存数据，避免重复读取。')
        except Exception as e:
            self._log(f'注入缓存失败（不影响继续）: {e}')
        if self.cancelled():
            self._set_state('cancelled')
            return

        # ---- 4 preview <-> confirm（可 「返回预览窗口」往返）----
        if not self._preview_confirm_loop():
            return

        if self.cancelled():
            self._set_state('cancelled')
            return

        # ---- 4c generate ----
        self._set_state('generating')
        paths, failed = self._generate_charts()
        self._after_generate(paths, failed)

    def _after_generate(self, paths, failed):
        self.failed_tasks.extend(failed)

        # 生成中点了取消：worker 会停，但 _generate_charts() 本身不检查取消；
        # 这里不拦截的话后面会继续出报告并 set_state('done')，让“取消”变成“成功”。
        if self.cancelled():
            self._log('已取消，不再生成报告')
            self._set_state('cancelled')
            return

        # 报告（与旧 MainWindow._on_generation_finished 同样走 services.export.generate_report）
        produced = [
            (self.summaries[int(idx)], path)
            for idx, path in (self.paths_by_index or {}).items()
            if 0 <= int(idx) < len(self.summaries)
        ]
        report_path = None
        try:
            report_path = generate_report(paths, self.failed_tasks, self.summaries,
                                          self.output_dir, self.filename_template,
                                          produced=produced)
        except Exception as e:
            self._log(f'报告生成失败: {e}')

        # 一张都没生成出来且确有失败项：日志明确失败，但仍走完成/重试握手。
        # 不能把状态设为 failed：完成页的「重试失败项」依赖 finishedRun；
        # 成功 0 张时的文案由 MainWindowTools/generation_report 按失败渲染。
        if not paths and self.failed_tasks:
            self._log(
                f'图表生成失败：共 {len(self.failed_tasks)} 项失败'
            )
        self._set_state('done')

        self.finishedRun.emit({
            'paths': paths,
            'failed': list(self.failed_tasks),
            'report': report_path,
            'output_dir': self.output_dir,
            'summaries': [stages.summary_to_dict(s) for s in self.summaries],
        })

    def _initial_preview_multiplier(self):
        """普通预览的初始倍率：恢复上次持久化的 last_multiplier。"""
        if self.config_manager is None:
            return 1.0

        try:
            return mult_input(
                self.config_manager.app_set('last_multiplier', 1.0)
            )
        except Exception:
            return 1.0

    def _run_retry(self, ctx):
        """重试失败项：装回上一次的上下文，只对失败的分组跑 _generate_charts（不弹映射/预览）。"""
        self.summaries = list(ctx.get('summaries') or [])
        self.data_provider = ctx.get('data_provider')
        self.plot_options = ctx.get('plot_options') or PlotOptions()
        self._highlight_flags = dict(ctx.get('highlight_flags') or {})
        self.global_multiplier = ctx.get('global_multiplier', 1.0)
        self.per_group_multiplier = dict(ctx.get('per_group_multiplier') or {})
        self.per_group_billing = dict(ctx.get('per_group_billing') or {})
        self.billing_dict = dict(ctx.get('billing_dict') or {})
        self.title_template = ctx.get('title_template', self.title_template)
        self.filename_template = ctx.get('filename_template', self.filename_template)
        self.output_dir = ctx.get('output_dir', self.output_dir)
        self.classify_by_asset = ctx.get('classify_by_asset', False)
        self.price_periods = ctx.get('price_periods', {}) or {}
        self.selected_indices = list(ctx.get('selected_indices') or [])

        self._set_state('generating')
        # 重试要保留上一轮已成功的产物与报告条目（旧实现只看重试子集，
        # 报告会被改写成只剩重试项）。
        self._retry_prior = dict(ctx.get('prior_paths_by_index') or {})
        paths, failed = self._generate_charts()
        full_paths = [p for p in (self.paths_by_index or {}).values() if p] or list(paths)
        self._after_generate(full_paths, failed)

    # ---- 预览 ↔ 确认循环 ----
    def _dialog_summaries(self):
        """预览与生成确认共用的分组数据（文件名上下文含 asset_value/month_str/sheet_name）。"""
        return [stages.summary_to_dict(s) for s in self.summaries]

    def _preview_confirm_loop(self):
        """预览与确认之间允许往返（「返回预览窗口」），不重复扫描与加载。"""
        summaries = self._dialog_summaries()
        resume_preview = False

        while True:
            if self.cancelled():
                self._set_state('cancelled')
                return False

            # ---- 4a preview ----
            self._set_state('preview')

            if (getattr(self.spec, "quick_mode", False)
                    and self.config_manager is not None):
                # 快速模式：跳过预览对话框（仍走导出确认）
                from core import models as _core_models
                from pro.pipeline.quick_mode import build_quick_settings
                qs = build_quick_settings(
                    self.config_manager, self.summaries,
                    self.output_dir, _core_models)
                self._apply_preview_settings(qs)
                # 快速模式结束也要回写偏好（倍率/标题模板等）——旧：持久化函数仅测试引用（v0.6.1 P-09）
                try:
                    from pro.pipeline.quick_mode import persist_preview_preferences
                    persist_preview_preferences(self.config_manager, qs, self.output_dir)
                except Exception as exc:
                    log.warning("保存快速模式预览偏好失败：%s", exc)
            else:
                preview_payload = {
                    'summaries': summaries,
                    'output_dir': self.output_dir,
                    'resume_preview': resume_preview,
                    # 普通预览也恢复上次倍率（显式 initial_multiplier 优先）。
                    'initial_multiplier': self._initial_preview_multiplier(),
                }
                if resume_preview:
                    preview_payload['highlight_flags'] = wire_map(self._highlight_flags)

                answer = self.channel.ask(KIND_PREVIEW, preview_payload)
                if (self.cancelled() or not isinstance(answer, dict)
                        or answer.get('__cancelled__')):
                    self._set_state('cancelled')
                    return False
                if answer.get('__timeout__'):
                    self._log('预览应答超时，流程终止')
                    self._set_state('failed')
                    self.failedRun.emit('预览应答超时')
                    return False

                self._apply_preview_settings(answer)

            if self.cancelled():
                self._set_state('cancelled')
                return False

            # ---- 4b export confirm ----
            self._set_state('confirm')
            confirm_payload = {
                'summaries': summaries,
                'selected_indices': list(self.selected_indices),
                'output_dir': self.output_dir,
                'filename_template': self.filename_template,
                'title_template': self.title_template,
                'classify_by_asset': self.classify_by_asset,
                'global_multiplier': self.global_multiplier,
                'per_group_multiplier': wire_map(self.per_group_multiplier),
                'per_group_billing': wire_map(self.per_group_billing),
                'billing_dict': wire_map(self.billing_dict),
                'highlight_flags': wire_map(self._highlight_flags),
                # 快速模式（跳过预览）：确认页不显示「返回预览窗口」（walkthrough #33）
                'quick_mode': bool(getattr(self.spec, 'quick_mode', False)),
            }
            answer2 = self.channel.ask(KIND_EXPORT_CONFIRM, confirm_payload)
            if (self.cancelled() or not isinstance(answer2, dict)
                    or answer2.get('__cancelled__')):
                self._set_state('cancelled')
                return False
            if answer2.get('__timeout__'):
                self._log('导出确认超时，流程终止')
                self._set_state('failed')
                self.failedRun.emit('导出确认超时')
                return False

            # 返回预览：只回传高亮；不应用确认清单里的倍率/容量/目录/勾选
            if answer2.get('__return_to_preview__'):
                if 'highlight_flags' in answer2:
                    self._highlight_flags = {
                        int(idx): bool(value)
                        for idx, value in int_key_map(answer2.get('highlight_flags')).items()
                    }
                    self.settings['highlight_flags'] = dict(self._highlight_flags)
                resume_preview = True
                self._log('已返回预览窗口。')
                continue

            self._apply_export_decision(answer2)
            if not self.selected_indices:
                self._log('未选择任何图表，取消生成。')
                self._set_state('cancelled')
                return False
            return True

    # ---- 设置回填 ----
    def _apply_preview_settings(self, settings):
        self.settings = dict(settings)
        self.plot_options = PlotOptions(
            show_daily=settings.get('show_daily', True),
            show_avg=settings.get('show_avg', True),
            show_max_demand=settings.get('show_max_demand', False),
            fit_types=settings.get('fit_types', []),
            highlight_mode=settings.get('highlight_mode', 'none'),
            show_weekend_bg=settings.get('show_weekend_bg', False),
            legend_position=settings.get('legend_position', 'right'),
            mark_anomalies=settings.get('mark_anomalies', False),
            dark_theme=settings.get('dark_theme', False),
        )
        self.global_multiplier = settings.get('global_multiplier', 1.0)
        self.per_group_multiplier = int_key_map(settings.get('per_group_multiplier'))
        self.per_group_billing = {
            int(idx): dict(value)
            for idx, value in int_key_map(settings.get('per_group_billing')).items()
            if value is not None
        }
        self.billing_dict = {
            int(idx): dict(value)
            for idx, value in int_key_map(settings.get('billing_dict')).items()
            if value is not None
        }
        self.title_template = settings.get('title_template', self.title_template)
        self.filename_template = settings.get('filename_template', self.filename_template)
        self.output_dir = settings.get('output_dir', self.output_dir) or self.output_dir
        self.classify_by_asset = settings.get('classify_by_asset', False)
        self.price_periods = settings.get('price_periods', {}) or {}
        self.selected_indices = [int(idx) for idx in settings.get('selected_indices', [])]
        flags = settings.get('highlight_flags')
        if flags is None:
            self._highlight_flags = {idx: True for idx in self.selected_indices}
        else:
            self._highlight_flags = {
                int(idx): bool(value)
                for idx, value in int_key_map(flags).items()
            }

    def _apply_export_decision(self, decision):
        if 'indices' in decision:
            self.selected_indices = [int(idx) for idx in decision.get('indices', [])]
        if 'multipliers' in decision:
            for idx, value in int_key_map(decision.get('multipliers')).items():
                self.per_group_multiplier[idx] = value
        if 'billings' in decision:
            # 确认清单的容量是「本次勾选图表的完整最终结果」——
            # 只 update 会让已清除的容量在生成时又冒出来，所以要按勾选集合整体重写。
            apply_confirm_billings(
                selected_indices=self.selected_indices,
                billings=decision.get('billings'),
                per_group_billing=self.per_group_billing,
                billing_dict=self.billing_dict,
            )
        if 'highlight_flags' in decision:
            self._highlight_flags = {
                int(idx): bool(value)
                for idx, value in int_key_map(decision.get('highlight_flags')).items()
            }
        if decision.get('output_dir'):
            self.output_dir = decision['output_dir']

    # ---- 生成 ----
    def _retry_snapshot(self):
        return {
            'summaries': list(self.summaries),
            'data_provider': self.data_provider,
            'plot_options': self.plot_options,
            'highlight_flags': dict(self._highlight_flags),
            'global_multiplier': self.global_multiplier,
            'per_group_multiplier': dict(self.per_group_multiplier),
            'per_group_billing': dict(self.per_group_billing),
            'billing_dict': dict(self.billing_dict),
            'title_template': self.title_template,
            'filename_template': self.filename_template,
            'output_dir': self.output_dir,
            'classify_by_asset': self.classify_by_asset,
            'price_periods': self.price_periods,
            'selected_indices': list(self.failed_indices),
            'prior_paths_by_index': dict(self.paths_by_index),
        }

    def _set_failed_indices(self, indices):
        """记录失败分组并刷新可重放快照；加载失败与绘图失败同等对待。"""
        self.failed_indices = sorted({
            int(i) for i in indices if i is not None
        })
        self.retry_context = (
            self._retry_snapshot() if self.failed_indices else None
        )

    def _kept_paths(self):
        return dict(getattr(self, '_retry_prior', None) or {})

    def _generate_charts(self):
        provider = self.data_provider
        tasks = []
        load_failed_indices = []

        for orig_idx in self.selected_indices:
            if self.cancelled():
                self.paths_by_index = self._kept_paths()
                self._set_failed_indices(load_failed_indices)
                return [], []

            summary = self.summaries[orig_idx]
            data = provider.get_group_data(summary)

            if data:
                mult = self.per_group_multiplier.get(orig_idx, self.global_multiplier)
                bill = self.per_group_billing.get(orig_idx) or self.billing_dict.get(orig_idx)
                tasks.append((orig_idx, data, mult, bill))
            else:
                err = provider.get_load_error(summary)
                self.failed_tasks.append(
                    f"{summary.asset_value or '未命名'} - {summary.month_str} ({err or '无数据'})")
                load_failed_indices.append(int(orig_idx))

        if not tasks:
            self._log('无有效数据，流程结束')
            # 加载失败同样要能「重试失败项」；返回值只携带绘图 worker 新产生的失败项。
            self.paths_by_index = self._kept_paths()
            self._set_failed_indices(load_failed_indices)
            return [], []

        worker_args = []
        indices = []
        for orig_idx, data, mult, bill in tasks:
            opts = self.plot_options
            if not self._highlight_flags.get(orig_idx, True):
                opts = PlotOptions(**{**opts.to_dict(), 'highlight_mode': 'none'})
            worker_args.append((data, self.title_template, self.filename_template,
                                self.output_dir, self.classify_by_asset, opts,
                                bill, self.price_periods, mult))
            indices.append(orig_idx)

        if self.cancelled():
            self.paths_by_index = self._kept_paths()
            self._set_failed_indices(load_failed_indices)
            return [], []

        total = len(worker_args)
        self.progressMax.emit(total)
        self.progress.emit(0)

        # Windows 上 mp.Queue / Event 必须经 Manager 代理才能传给子进程（同 Fusion 的做法）
        import multiprocessing as mp
        manager = None
        progress_queue = None
        mp_cancel = None
        try:
            manager = mp.Manager()
            progress_queue = manager.Queue()
            mp_cancel = manager.Event()
        except Exception as e:
            self._log(f'创建进度队列失败（不影响绘图）: {e}')
        self._mp_cancel = mp_cancel
        cancel_ev = mp_cancel if mp_cancel is not None else self._cancel
        try:
            # 先发布进程事件，再检查线程事件，覆盖 Manager 创建期间的取消。
            if self.cancelled():
                self.paths_by_index = self._kept_paths()
                self._set_failed_indices(load_failed_indices)
                return [], []

            paths, failed, failed_indexed, path_by_index = workers.run_plot_tasks(
                worker_args, cancel_ev, progress_queue, total,
                actual_workers=int(getattr(self, "_plot_workers", 0)
                                    or max(1, min(4, os.cpu_count() or 1))),
                log=self._log,
                progress=lambda c, t: self.progress.emit(c),
                eta=self.eta.emit,
                indices=indices)
        finally:
            self._mp_cancel = None
            if manager is not None:
                try:
                    manager.shutdown()
                except Exception:
                    pass

        # C2-5：权威的「组 → 实际落盘路径」表（报告不再靠 `_N` 后缀猜）
        self.paths_by_index = dict(path_by_index)
        if getattr(self, '_retry_prior', None):
            self.paths_by_index = {**self._retry_prior, **self.paths_by_index}

        # 重试失败项（GPT 设计）：带 index 的失败项 + 可重放快照（AppBridge 缓存）
        # 加载阶段失败（load_failed_indices）同样计入，重试时才不会遗漏。
        failed_set = set(load_failed_indices)
        failed_set.update(
            int(i) for i, _ in failed_indexed if i is not None
        )
        self._set_failed_indices(failed_set)
        return paths, failed
