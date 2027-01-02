# -*- coding: utf-8 -*-
"""数据提供：把扫描结果变成可取用的宽表，并做两层缓存。

本模块从 Fusion v2.3.9 单文件原样搬出，逻辑一字未改。
搬移依据：tools/analyze_class.py DataProvider —— 基类空、无 Qt 引用，
8 个实例属性全是缓存（file_cache / file_mtimes / group_cache / load_errors
/ raw_file_cache / enc / lock / max_group_cache），跨方法共享，整类搬不移拆。

缓存分两层，别混：
  _raw_file_cache  MemoryLimitedCache  按内存占用淘汰，存原始 DataFrame
  _group_cache     OrderedDict LRU     按条数淘汰，存加工后的宽表

inject_raw_file 是外部注入入口（ProcessingThread 预加载后把 DataFrame 塞进来，
避免重复读盘）。它只写 _raw_file_cache，与 _group_cache 无关——
两个调用方之间不该有状态串用，这条在搬移后要单独验（见阶段报告）。
"""
from __future__ import annotations

import logging
import os
import sys
import threading
from collections import OrderedDict

import numpy as np
import pandas as pd

from core.ingest import (
    _extract_asset_from_name, _extract_ym, _mapping_is_long_shape, _normalize_asset,
    _parse_long_to_standard, _read_file_full, _resolve_col, _time_labels_for_cols,
    _valid_time_cols, _wide_row_accumulated_to_power,
)
from core.models import GroupSummary
from core.timegrid import _clean_series, _fmt_date, _fmt_time, _parse_min

log = logging.getLogger(__name__)

__all__ = ["DataProvider", "MemoryLimitedCache"]


DATA_CACHE_MAXSIZE = 60

FILE_CACHE_MAX_MEMORY = 512 * 1024 * 1024

class _InFlight:
    """一次单飞加载的共享结果：成功 data / 失败 error / 未捕获异常 exc。"""
    __slots__ = ("event", "data", "error", "exc", "waiters")

    def __init__(self):
        self.event = threading.Event()
        self.data = None
        self.error = None
        self.exc = None
        self.waiters = 0


class MemoryLimitedCache:
    """基于内存占用的 LRU 缓存，用于存储 DataFrame 等大对象"""
    def __init__(self, max_memory_bytes=FILE_CACHE_MAX_MEMORY):
        self.cache = OrderedDict()
        self.max_memory = max_memory_bytes
        self.current_memory = 0
        # 记录写入时的计费大小；淘汰时不再深度扫描 DataFrame。
        # cache 仍直接保存原对象，保持 get/items 的返回协议。
        self._sizes = {}
        self._lock = threading.RLock()

    @staticmethod
    def _sizeof(obj):
        if isinstance(obj, pd.DataFrame):
            return obj.memory_usage(deep=True).sum()
        return sys.getsizeof(obj)

    def get(self, key):
        with self._lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                return self.cache[key]
            return None

    def put(self, key, value):
        with self._lock:
            size = int(self._sizeof(value))

            # 覆盖写入先撤销旧计费；重新插入也会将该键更新为最近使用。
            if key in self.cache:
                self.cache.pop(key)
                self.current_memory -= self._sizes.pop(key)

            # 单个对象放不下时不缓存，也不淘汰其他仍可复用的对象。
            # 若为同键更新，上面的旧值必须移除，避免继续返回过期内容。
            if size > self.max_memory:
                return

            while self.current_memory + size > self.max_memory and self.cache:
                oldest_key, _ = self.cache.popitem(last=False)
                self.current_memory -= self._sizes.pop(oldest_key)

            self.cache[key] = value
            self._sizes[key] = size
            self.current_memory += size

    def remove(self, key):
        """安全移除缓存项，维护内存计数"""
        with self._lock:
            if key in self.cache:
                self.cache.pop(key)
                self.current_memory -= self._sizes.pop(key)

    def clear(self):
        with self._lock:
            self.cache.clear()
            self._sizes.clear()
            self.current_memory = 0

    def __contains__(self, key):
        with self._lock:
            return key in self.cache

    def items(self):
        with self._lock:
            return list(self.cache.items())

class DataProvider:
    def __init__(self, enc='auto', long_parser=None):
        self.enc = enc
        # 长表解析器可按实例注入（Pro Max 用 Ultra 口径）。默认保持
        # core.ingest 的实现，不在导入时改模块全局，避免污染同进程的
        # Pro/Fusion 侧。
        self._long_parser = long_parser
        self._group_cache = OrderedDict()
        self._max_group_cache = DATA_CACHE_MAXSIZE
        self._file_cache = MemoryLimitedCache(max_memory_bytes=FILE_CACHE_MAX_MEMORY)
        self._lock = threading.RLock()
        self._file_mtimes = {}
        self._load_errors = {}
        self._raw_file_cache = {}
        # v0.6.1：并发首访同一分组时的单飞表 key -> threading.Event（只有一个线程读盘）
        self._inflight = {}

    @staticmethod
    def _cache_key(fp, sheet, mapping):
        fmt = mapping.get('format_type', 'long')
        date_col = mapping.get('date_col', '')
        load = mapping.get('load_col', '')
        time_col = mapping.get('time_col') or ''
        # v2.3.8fix: 原为 mapping.get('hrow', 0)，但实际读文件用的是
        # mapping.get('header_row', 0)（L178 / L223）。两个键名不一致，
        # 于是「改表头行」永远不影响缓存键 → 改完仍拿到旧缓存。
        hrow = mapping.get('header_row', mapping.get('hrow', 0))
        delimiter = mapping.get('delimiter', ',')  # v2.3fix: 分隔符加入缓存键
        # v2.3.27：上面那轮修了 hrow/delimiter，但漏了三个字段。
        # `_load_group_data` 实际读 9 个字段，缓存键只盖了 6 个。实测后果：
        #   勾上 convert_accumulated（累计示数差分）→ 数值全相等
        #   （命中旧缓存，差分根本没做）；清缓存后结果才变。
        #   asset_col / transpose 同理。
        # 这三个都会改变返回的数据，必须进键。
        asset_col = mapping.get('asset_col') or ''
        convert_acc = bool(mapping.get('convert_accumulated', False)
                           or mapping.get('format_type') == 'accumulated')
        transpose = bool(mapping.get('transpose', False))
        # mapping.encoding（映射对话框选的编码）也影响读出的数据，必须进键；
        # 同时把 mtime 放回元组末尾——preload/_load 用 fkey[-1] 当 mtime 比较，
        # 旧的字段顺序让 fkey[-1] 变成 transpose，mtime 失效检查形同虚设。
        encoding = mapping.get('encoding') or ''
        if isinstance(load, list):
            # 列顺序参与取数语义：长表取首列，宽表按指定顺序选列、
            # 推算时间标签及执行累计示数差分，不能排序后作为缓存键。
            load = tuple(load)
        mtime = 0
        try:
            mtime = os.path.getmtime(fp)
        except Exception:
            pass
        return (fp, sheet, fmt, date_col, load, time_col, hrow, delimiter,
                asset_col, convert_acc, transpose, encoding, mtime)

    def _group_key(self, summary: GroupSummary):
        """v2.3.8fix: 分组缓存键必须包含列映射。

        原键是 (文件, 工作表, 月, 资产)，不含 mapping。后果：同一个 provider
        实例在用户改过列映射后再取同一分组，直接命中旧缓存——
        **列换了、图不变、测算不变**，而且没有任何提示。

        _cache_key 已经包含 format_type / date_col / load_col / time_col /
        mtime / header_row / delimiter，直接复用它。

        v2.3.34fix: 还得包含月份与资产——同一个文件同一张映射会拆出多个月份/资产的分组，
        只用文件级键会让它们抢同一个缓存槽（跨月/跨资产串数据）。
        """
        return (
            self._cache_key(summary.file_path, summary.sheet_name, summary.mapping),
            getattr(summary, 'month_str', None),
            getattr(summary, 'asset_value', None),
            # 24:00 的跨日归属影响长表解析、月份筛选及最终宽表，
            # 但不影响原始文件读取，因此只加入分组缓存键。
            summary.mapping.get('midnight_24_belongs_to', 'auto'),
        )

    def get_group_data(self, summary: GroupSummary):
        key = self._group_key(summary)
        # 单飞（v0.6.1）：缓存未命中时同一 key 只让一个线程去读大 xlsx，其余等它写完缓存。
        # 旧实现里 /preview 与 /calc/* 并发首访同一文件会各读一遍（几十 MB 的 xlsx 双份）。
        # v0.7 CORE-P2-6：失败/无数据也由这一次飞行共享（等待者不再醒来后逐个
        # 重新成为 owner 重读），异常同样传给所有等待者。
        with self._lock:
            if key in self._group_cache:
                self._group_cache.move_to_end(key)
                return self._group_cache[key]
            flight = self._inflight.get(key)
            if flight is None:
                flight = _InFlight()
                self._inflight[key] = flight
                owner = True
            else:
                flight.waiters += 1
                owner = False
        if not owner:
            flight.event.wait()
            if flight.exc is not None:
                raise flight.exc
            return flight.data
        try:
            data, error_msg = self._load_group_data(summary)
            if data:
                with self._lock:
                    while len(self._group_cache) >= self._max_group_cache:
                        self._group_cache.popitem(last=False)
                    self._group_cache[key] = data
                    self._load_errors.pop(key, None)
                flight.data = data
                return data
            if error_msg:
                with self._lock:
                    self._load_errors[key] = error_msg
                flight.error = error_msg
            return None
        except BaseException as exc:
            flight.exc = exc
            raise
        finally:
            # 先唤醒等待者、再摘掉 inflight：摘掉前新来的调用者仍会挂到这次飞行上，
            # 不会出现「owner 刚 pop、新线程又成为 owner 重读」的窗口。
            flight.event.set()
            with self._lock:
                self._inflight.pop(key, None)

    def get_load_error(self, summary: GroupSummary):
        key = self._group_key(summary)
        with self._lock:
            return self._load_errors.get(key, "未知加载错误")

    def preload_file(self, file_path, sheet_name, mapping, df=None):
        fkey = self._cache_key(file_path, sheet_name, mapping)
        with self._lock:
            if fkey in self._file_cache and self._file_mtimes.get(fkey) == fkey[-1]:
                return
            if fkey in self._file_cache:
                self._file_cache.remove(fkey)
                self._file_mtimes.pop(fkey, None)
        if df is not None:
            # v2.3fix: 写入缓存操作移入锁内
            with self._lock:
                self._file_cache.put(fkey, df)
                self._file_mtimes[fkey] = fkey[-1]
            return
        try:
            df_read = _read_file_full(file_path, sheet_name if sheet_name != "CSV文件" else None,
                                      mapping.get('header_row', 0),
                                      mapping.get('encoding') or self.enc,
                                      mapping.get('delimiter', ','))
            with self._lock:  # v2.3fix: 写入缓存操作加锁
                self._file_cache.put(fkey, df_read)
                self._file_mtimes[fkey] = fkey[-1]
        except Exception as e:
            log.error(f"预加载文件失败 {file_path}/{sheet_name}: {e}")

    def preload_all_groups(self, summaries, preloaded_dfs=None):
        unique = {}
        for s in summaries:
            fkey = self._cache_key(s.file_path, s.sheet_name, s.mapping)
            if fkey not in unique:
                unique[fkey] = (s.file_path, s.sheet_name, s.mapping)
        for fkey, (fp, sname, mapping) in unique.items():
            key = (fp, sname)
            if preloaded_dfs and key in preloaded_dfs:
                self.preload_file(fp, sname, mapping, df=preloaded_dfs[key])
            else:
                self.preload_file(fp, sname, mapping, df=None)

    def inject_raw_file(self, fp, sheet, df):
        with self._lock:
            self._raw_file_cache[(fp, sheet)] = df

    def _load_group_data(self, s: GroupSummary, cancel_event=None):
        mapping = s.mapping
        fkey = self._cache_key(s.file_path, s.sheet_name, mapping)
        with self._lock:
            df = self._file_cache.get(fkey)
            if df is not None and self._file_mtimes.get(fkey) != fkey[-1]:
                self._file_cache.remove(fkey)
                df = None
        if df is None:
            raw_key = (s.file_path, s.sheet_name)
            with self._lock:
                cached_df = self._raw_file_cache.get(raw_key)
            if cached_df is not None:
                df = cached_df
                with self._lock:
                    self._file_cache.put(fkey, df)
                    self._file_mtimes[fkey] = fkey[-1]
            else:
                try:
                    df = _read_file_full(
                        s.file_path,
                        s.sheet_name if s.sheet_name != "CSV文件" else None,
                        mapping.get('header_row', 0),
                        mapping.get('encoding') or self.enc,
                        mapping.get('delimiter', ',')
                    )
                    # v2.3fix: 缓存写入加锁
                    with self._lock:
                        self._file_cache.put(fkey, df)
                        self._file_mtimes[fkey] = fkey[-1]
                except Exception as e:
                    return None, f"读取文件失败: {e}"
        if cancel_event and cancel_event.is_set():
            return None, None
        try:
            date_col = mapping['date_col']
            time_col = mapping.get('time_col')
            asset_col = mapping.get('asset_col')
            if mapping.get('format_type') in ('wide', 'wide_transposed', 'accumulated') and not (
                    mapping.get('format_type') == 'accumulated' and _mapping_is_long_shape(mapping)):
                load_cols = mapping['load_col']
                if not isinstance(load_cols, list):
                    load_cols = [str(load_cols)]
                if mapping.get('transpose'):
                    trans_time_col = mapping.get('time_col')
                    resolved_time_col = _resolve_col(df, trans_time_col) if trans_time_col else None
                    if resolved_time_col is None:
                        return None, f"缺少时间列 {trans_time_col}"
                    trans_time_col = resolved_time_col
                    df_for_trans = df.copy(deep=True)
                    if df_for_trans[trans_time_col].duplicated().any():
                        log.warning(f"转置宽表时间列 {trans_time_col} 存在重复值，将聚合取均值。文件: {s.file_path}, 工作表: {s.sheet_name}")
                        num_cols = df_for_trans.select_dtypes(include=np.number).columns.tolist()
                        group_cols = [trans_time_col]
                        df_for_trans = df_for_trans.groupby(group_cols, as_index=False)[num_cols].mean()
                    df_trans = df_for_trans.set_index(trans_time_col).transpose()
                    yms = pd.Series(df_trans.index).apply(_extract_ym)
                    vcols = _valid_time_cols(df_trans.columns)
                    if not vcols:
                        return None, "转置后未找到有效时间列"
                    idxs = yms.groupby(yms).groups.get(s.month_str)
                    if idxs is None:
                        return None, f"未找到月份 '{s.month_str}' 的数据"
                    dates = list(df_trans.index[idxs])
                    ldf = df_trans[vcols].apply(pd.to_numeric, errors='coerce').values[idxs]
                    _tl_cols = list(vcols)   # v2.3.9fix(P2-15): 差分前的列，用于推算标签
                    if mapping.get('format_type') == 'accumulated':
                        ldf_df = pd.DataFrame(ldf, index=dates, columns=vcols)
                        ldf_df = _wide_row_accumulated_to_power(ldf_df, vcols)
                        vcols = list(ldf_df.columns)
                        ldf = ldf_df.values
                    # v2.3.9fix(P2-15): 点序号列名（1..96）按 24h/点数 推算标签；
                    # 除不尽时返回明确错误，不再让下游报「日期无法识别」。
                    time_labels, _tl_err = _time_labels_for_cols(_tl_cols)
                    if _tl_err:
                        return None, _tl_err
                    if len(time_labels) > len(vcols):
                        time_labels = time_labels[-len(vcols):]
                    return {'date_labels': dates, 'load_array': ldf, 'time_labels': time_labels,
                            'month_str': s.month_str, 'table_no': s.asset_value or '未命名',
                            'asset': s.asset_value, 'sheet': s.sheet_name}, None
                else:
                    needed = [date_col]
                    if time_col:
                        needed.append(time_col)
                    if asset_col:
                        needed.append(asset_col)
                    needed += list(load_cols)
                    resolved = {}
                    for c in needed:
                        if c not in resolved:
                            resolved[c] = _resolve_col(df, c)
                    missing = [c for c in needed if resolved.get(c) is None]
                    if missing:
                        return None, f"缺少列: {missing}"
                    r_date = resolved[date_col]
                    r_load_cols = list(dict.fromkeys(resolved[c] for c in load_cols))
                    dser = _clean_series(df[r_date])
                    sub_df = df[r_load_cols].copy().apply(pd.to_numeric, errors='coerce')
                    vcols = _valid_time_cols(list(sub_df.columns))
                    if not vcols:
                        return None, "没有有效的时间列（无法识别 HH:MM 格式的列头）"
                    # CORE-P2-1: 标签必须由「排序后的有效时间列」生成，与 vcols 同源同序；
                    # 旧实现用请求顺序的 load_cols（乱序/夹非时间列 'x' 时标签与数据错位）。
                    _tl_cols = list(vcols)
                    if mapping.get('format_type') == 'accumulated':
                        sub_df = _wide_row_accumulated_to_power(sub_df[vcols], vcols)
                        vcols = list(sub_df.columns)
                    yms = dser.apply(_extract_ym)
                    if asset_col:
                        asset_ser = df[resolved[asset_col]].apply(lambda x: _normalize_asset(x))
                    else:
                        # v2.3.1fix: 必须与 _scan_wide_chunk 的兜底保持同源。
                        # 扫描阶段用的是 _extract_asset_from_name，这里旧代码写死 '未命名'，
                        # 两边对不上就会整表筛空，报「未找到月份…且资产…的数据」。
                        asset_ser = pd.Series(
                            _extract_asset_from_name(s.file_path, s.sheet_name),
                            index=df.index)
                    mask = (yms == s.month_str) & (asset_ser == s.asset_value)
                    # 下游使用 iloc，必须传位置索引，不能传 df.index 的标签。
                    # 外部注入的 DataFrame 可能保留非连续、重复或字符串索引。
                    idxs = np.flatnonzero(mask.to_numpy(dtype=bool, na_value=False))
                    if idxs.size == 0:
                        return None, f"未找到月份 '{s.month_str}' 且资产 '{s.asset_value}' 的数据"
                    dates = [_fmt_date(value) for value in dser.iloc[idxs]]
                    sub = sub_df.iloc[idxs]
                    time_labels, _tl_err = _time_labels_for_cols(_tl_cols)
                    if _tl_err:
                        return None, _tl_err
                    if len(time_labels) > len(vcols):
                        time_labels = time_labels[-len(vcols):]
                    arr = sub[vcols].values
                    return {'date_labels': dates, 'load_array': arr, 'time_labels': time_labels,
                            'month_str': s.month_str, 'table_no': s.asset_value or '未命名',
                            'asset': s.asset_value, 'sheet': s.sheet_name}, None
            else:
                load_col = mapping['load_col']
                if isinstance(load_col, list):
                    if not load_col:
                        return None, "负荷列列表为空"
                    load_col = load_col[0]
                needed = [date_col, load_col] + ([time_col] if time_col else []) + ([asset_col] if asset_col else [])
                resolved = {}
                for c in needed:
                    if c not in resolved:
                        resolved[c] = _resolve_col(df, c)
                missing = [c for c in needed if resolved.get(c) is None]
                if missing:
                    return None, f"缺少列: {missing}"
                # 用解析后的真实列名取数（同日/时间同列时去重），再由 parser 归一。
                sel = []
                for c in needed:
                    r_c = resolved[c]
                    if r_c not in sel:
                        sel.append(r_c)
                sub_df = df[sel].copy()
                convert_accumulated = mapping.get('convert_accumulated', False) or mapping.get('format_type') == 'accumulated'
                parser = self._long_parser or _parse_long_to_standard
                df_clean, dropped_ratio = parser(
                    sub_df, date_col, time_col, load_col, 1.0, asset_col, cancel_event, convert_accumulated,
                    fallback_asset=_extract_asset_from_name(s.file_path, s.sheet_name),
                    midnight_24_belongs_to=mapping.get('midnight_24_belongs_to', 'auto'),
                )
                if df_clean.empty:
                    return None, "解析后无有效数据（可能日期或负荷列格式不正确）"
                if dropped_ratio > 0.2:
                    log.info(f"长表解析丢弃 {dropped_ratio:.1%} 行，请检查日期格式：{s.file_path}/{s.sheet_name}")

                if asset_col and '__asset__' in df_clean.columns:
                    asset_series = df_clean['__asset__']
                    grp = df_clean[(df_clean['__ym__'] == s.month_str) & (asset_series == s.asset_value)] if s.asset_value and s.asset_value != '未命名' else df_clean[df_clean['__ym__'] == s.month_str]
                    if grp.empty and s.asset_value != '未命名':
                        return None, f"资产号 '{s.asset_value}' 在月份 '{s.month_str}' 无数据"
                else:
                    grp = df_clean[df_clean['__ym__'] == s.month_str]
                if grp.empty:
                    return None, f"月份 '{s.month_str}' 无数据"
                grp_clean = grp[['__dt__', '__load__']].copy()
                grp_clean['__d__'] = grp_clean['__dt__'].dt.date
                grp_clean['__t__'] = grp_clean['__dt__'].dt.floor('min').dt.time
                # v3.2.31fix: prev_day 下跨月 24:00 只改了 __ym__（归上月），__dt__ 仍是
                # 次月 1 日 00:00 → 上月组多出「下月 1 日」幽灵日期行、24:00 值落进 00:00 槽。
                # 用「__ym__ ≠ __dt__ 的年-月」识别这些行，把物理日期归回前一天并保留 24:00 槽。
                if '__ym__' in grp.columns and len(grp):
                    _changed = grp['__ym__'].astype(str) != grp['__dt__'].dt.strftime('%Y-%m')
                    if bool(_changed.fillna(False).any()):
                        _mask = _changed.to_numpy(dtype=bool, na_value=False)
                        grp_clean['__t__'] = grp_clean['__t__'].astype(object)
                        grp_clean.loc[_mask, '__d__'] = (
                            grp['__dt__'].iloc[_mask] - pd.Timedelta(days=1)
                        ).dt.date.to_numpy()
                        grp_clean.loc[_mask, '__t__'] = '24:00'
                grp_agg = grp_clean.groupby(['__d__', '__t__'])['__load__'].mean().reset_index()
                piv = grp_agg.pivot(index='__d__', columns='__t__', values='__load__')
                dates = [d.strftime('%Y-%m-%d') if hasattr(d, 'strftime') else _fmt_date(d) for d in piv.index]
                scols = sorted(piv.columns, key=_parse_min)
                time_labels = [_fmt_time(x) for x in scols]
                arr = piv[scols].values
                return {'date_labels': dates, 'load_array': arr, 'time_labels': time_labels,
                        'month_str': s.month_str, 'table_no': s.asset_value or '未命名',
                        'asset': s.asset_value, 'sheet': s.sheet_name}, None
        except Exception as e:
            log.error(f"提取分组数据失败 {s.file_path}/{s.sheet_name}/{s.month_str}: {e}", exc_info=True)
            return None, str(e)

    def clear(self):
        with self._lock:
            self._group_cache.clear()
            self._file_cache.clear()
            self._file_mtimes.clear()
            self._load_errors.clear()
            self._raw_file_cache.clear()
