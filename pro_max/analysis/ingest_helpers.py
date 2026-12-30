# -*- coding: utf-8 -*-
"""Ultra v3.2.10 的 8 个 ingest 补件（B1）——原样搬自 apps/负荷曲线批量生成Ultra.py。

core.ingest（Fusion 版）没有这 8 个：
  _detect_accumulated_pattern_core / _detect_accumulated_pattern_basic /
  _classify_check_accumulated / _smart_classify_columns_basic /
  _finalize_df_columns / _read_excel_full / _read_excel_chunked / _get_available_memory
"""
from __future__ import annotations

import gc
import logging
import os
import re
import time
from typing import TYPE_CHECKING

import numpy as np

from core.timegrid import _normalize_time_column_name, _parse_min, INVALID_MINUTES
from core.ingest import _extract_ym
from pro_max.plot.ultra_ingest import _get_pd, _clean_series, _to_dt

if TYPE_CHECKING:
    import pandas as pd

log = logging.getLogger(__name__)


def _detect_wide_matrix(df: 'pd.DataFrame', cols, max_sample=100):
    if df.empty:
        return None, None
    sample = df.head(max_sample)
    numeric_flags = {}
    for c in cols:
        s = sample[c].dropna()
        if len(s) == 0:
            numeric_flags[c] = 0.0
            continue
        try:
            ratio = _get_pd().to_numeric(s, errors='coerce').notna().mean()
        except Exception:
            ratio = 0.0
        numeric_flags[c] = ratio
    time_cols = []
    for c in cols:
        if numeric_flags.get(c, 0) >= 0.9:
            normalized = _normalize_time_column_name(c)
            mins = _parse_min(normalized)
            if mins != INVALID_MINUTES:
                time_cols.append((c, mins))
    # v2.27: HH:MM格式未命中时,检测纯数字序列作为时间列(如0,1,2,...,95)
    if len(time_cols) < 2:
        for c in cols:
            if numeric_flags.get(c, 0) >= 0.9 and c not in [tc[0] for tc in time_cols]:
                s = sample[c].dropna()
                if len(s) >= 24:
                    vals = _get_pd().to_numeric(s, errors='coerce').dropna().values
                    if len(vals) >= 24:
                        diffs = np.diff(vals)
                        if len(diffs) > 0 and np.std(diffs) < 1.5 and np.min(diffs) >= 0 and np.max(diffs) <= 5:
                            time_cols.append((c, vals[0]))
            if len(time_cols) >= 2:
                break
    if len(time_cols) < 2:
        return None, None
    best_start = 0
    best_len = 1
    cur_start = 0
    for i in range(1, len(time_cols)):
        if time_cols[i][1] >= time_cols[i-1][1]:
            if i - cur_start + 1 > best_len:
                best_len = i - cur_start + 1
                best_start = cur_start
        else:
            cur_start = i
    if best_len < 2:
        return None, None
    load_candidates = [tc[0] for tc in time_cols[best_start:best_start+best_len]]
    # v2.28fix: 检测是否存在其他独立的时间列段(如左侧15分钟列+右侧小时列)
    other_segments = []
    cur_seg_start = 0
    for i in range(1, len(time_cols)):
        if time_cols[i][1] < time_cols[i-1][1]:
            if i - cur_seg_start >= 2 and (cur_seg_start < best_start or cur_seg_start >= best_start + best_len):
                other_segments.append((cur_seg_start, i - cur_seg_start))
            cur_seg_start = i
    if len(time_cols) - cur_seg_start >= 2 and (cur_seg_start < best_start or cur_seg_start >= best_start + best_len):
        other_segments.append((cur_seg_start, len(time_cols) - cur_seg_start))
    if other_segments:
        seg_names = [
            f"列{time_cols[s][0]}({length}个时间点)"
            for s, length in other_segments
        ]
        log.warning(f"宽表检测到多组独立的时间列段:{', '.join(seg_names)}."
                    f"当前仅取最长段(列{load_candidates[0]},{best_len}个点),其他段数据将被忽略."
                    f"如需完整数据,请拆分为多个文件分别导入.")
    # v2.27: 扩展日期列检测——不只查左侧紧邻,遍历所有列找日期模式
    date_col = None
    left_idx = cols.index(load_candidates[0]) - 1
    if left_idx >= 0 and sample[cols[left_idx]].apply(_extract_ym).notna().any():
        date_col = cols[left_idx]
    if date_col is None:
        for c in cols:
            if c in load_candidates:
                continue
            try:
                vals = sample[c].dropna().head(5)
                if len(vals) > 0 and sum(1 for v in vals if _looks_like_date(str(v))) / len(vals) >= 0.6:
                    date_col = c
                    break
            except Exception:
                continue
    if date_col is None:
        date_keywords = ['日期', 'date', '时间戳', 'timestamp', 'dt', '读数日期', '数据日期', 'day', 'time']
        date_col = next((c for c in cols if any(k in c.lower() for k in date_keywords)), None)
    return date_col, load_candidates


def _detect_transposed_wide(df: 'pd.DataFrame', cols, max_sample=100):
    if len(cols) < 3:
        return None
    sample = df.head(max_sample)
    # v2.28: 扩大扫描范围从10到20列,覆盖有大量前导元数据的工业电表文件
    scan_limit = min(20, len(cols))
    for time_idx in range(scan_limit):
        time_col = cols[time_idx]
        time_vals = sample[time_col].dropna().apply(lambda x: _parse_min(_normalize_time_column_name(str(x))))
        if len(time_vals) == 0:
            continue
        valid_ratio = (time_vals != INVALID_MINUTES).mean()
        if valid_ratio >= 0.8:
            date_cols = []
            for c in cols[time_idx+1:]:
                # v3.2.5fix(P1): 纯时刻列名不是日期列。pd.to_datetime('00:15') 会成功
                # （自动补当天日期），导致普通宽表（日期列 + 96 个 HH:MM 时间列）被误判
                # 成 wide_transposed；此处用 fullmatch 只排纯时刻形态，不伤带日期的列名。
                if re.fullmatch(r'\d{1,2}:\d{2}(?::\d{2}(?:\.\d+)?)?', str(c).strip()):
                    continue
                try:
                    _get_pd().to_datetime(c, errors='raise')
                    date_cols.append(c)
                    continue
                except Exception:
                    pass
                top_vals = sample[c].dropna().head(5)
                # v3.2.2fix(N6): 数值列不当日期列。
                # 原逻辑直接对列内容跑 _extract_ym，而 pd.to_datetime(512.3) 会把数值
                # 按纳秒解释成 1970-01-01，导致负荷列被认成日期列（≥2 列就触发），
                # 「日期+时间+功率+无功+电流」这种多值列长表被整表误判成转置宽表。
                try:
                    if _get_pd().api.types.is_numeric_dtype(top_vals):
                        continue
                except Exception:
                    pass
                if top_vals.apply(_extract_ym).notna().any():
                    date_cols.append(c)
            if len(date_cols) >= 2:
                return {'date_cols': date_cols, 'time_col': time_col, 'transpose': True}
    return None


def _wide_row_accumulated_to_power(df, time_cols):
    col_times = {}
    for col in time_cols:
        norm_col = _normalize_time_column_name(str(col))
        mins = _parse_min(norm_col)
        if mins != INVALID_MINUTES:
            col_times[col] = mins / 60.0
    if len(col_times) < 2:
        return _get_pd().DataFrame(index=df.index)
    sorted_cols = sorted(col_times.keys(), key=lambda c: col_times[c])
    vals = df[sorted_cols].apply(_get_pd().to_numeric, errors='coerce')
    hours_arr = np.array([col_times[c] for c in sorted_cols])
    diff_hours = np.diff(hours_arr)
    if len(diff_hours) > 1:
        mean_diff = np.mean(diff_hours)
        std_diff = np.std(diff_hours)
        if std_diff / mean_diff > 0.2:
            log.warning("宽表累积示数时间列间隔不均匀,功率计算可能偏差.")
    diff_vals = vals.diff(axis=1).iloc[:, 1:]
    # v2.21fix: 形状安全守卫 - 防止转置宽表差分后列数与时间步数不匹配
    if diff_vals.shape[1] != len(diff_hours):
        log.error(f"宽表累积转换形状不匹配: diff_vals={diff_vals.shape}, diff_hours=({len(diff_hours)},). "
                  f"time_cols数量={len(time_cols)}, sorted_cols数量={len(sorted_cols)}. 跳过该工作表.")
        return _get_pd().DataFrame(index=df.index)
    # v2.28fix: 恢复除以时间间隔——非均匀间隔下示数差需换算为平均功率(kW)
    # 均匀间隔下(diff_hours全等)曲线形状不变;非均匀时用均值近似修正功率量级
    mean_h = diff_hours.mean() if len(diff_hours) > 0 else 1.0
    if np.std(diff_hours) / max(mean_h, 1e-6) < 0.05:
        safe_hours = np.where(diff_hours > 0, diff_hours, mean_h)
        power_arr = diff_vals.values / safe_hours.reshape(1, -1)
    else:
        power_arr = diff_vals.values / max(mean_h, 1e-6)
        log.warning(f"宽表示数时间间隔不均匀(CV={np.std(diff_hours)/max(mean_h,1e-6):.2f}),"
                    f"已用均值{mean_h:.2f}h近似换算功率,结果供参考.")
    # v2.23: 列名用起始时间--diff差值归属到区间起点,避免整条曲线右偏一个步长
    result_cols = sorted_cols[:-1]
    return _get_pd().DataFrame(power_arr, index=df.index, columns=result_cols)


def _looks_like_date(s):
    """判断字符串是否像日期.支持常见日期/日期时间格式."""
    if not s or not isinstance(s, str):
        return False
    s = s.strip()
    # 尝试直接解析datetime
    try:
        from datetime import datetime
        # 尝试常见格式
        for fmt in ['%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d', '%d-%m-%Y', '%d/%m/%Y',
                     '%Y-%m-%d %H:%M:%S', '%Y/%m/%d %H:%M:%S',
                     '%Y-%m-%d %H:%M', '%Y/%m/%d %H:%M',
                     '%m/%d/%Y', '%m-%d-%Y', '%Y年%m月%d日', '%Y%m%d',
                     '%m-%d', '%m/%d']:  # v2.29: 支持无年份MM-DD格式
            if len(s) < len(fmt):
                continue
            try:
                datetime.strptime(s[:len(fmt)], fmt)
                return True
            except (ValueError, IndexError):
                continue
    except Exception:
        pass
    # 回退: 正则模式匹配
    date_patterns = [
        r'^\d{4}[-/.]\d{1,2}[-/.]\d{1,2}',
        r'^\d{1,2}[-/.]\d{1,2}[-/.]\d{4}',
        r'^\d{4}年\d{1,2}月\d{1,2}日',
        r'^\d{8}$',
    ]
    for pat in date_patterns:
        if re.match(pat, s):
            try:
                nums = re.findall(r'\d+', s)
                if len(nums) >= 3:
                    y, m, d = int(nums[0]), int(nums[1]), int(nums[2])
                    if 2000 <= y <= 2100 and 1 <= m <= 12 and 1 <= d <= 31:
                        return True
            except (ValueError, IndexError):
                pass
    return False


def _detect_accumulated_pattern_core(vals, diffs, verbose=True):
    """v2.28fix: 累计示数检测公共核心——两版引擎共享,消除重复代码.
    提取归零重计/光伏排除/三因子判断/低量级模式四项公共逻辑."""
    if len(diffs) == 0:
        return False
    non_neg_ratio = np.sum(diffs >= 0) / len(diffs)
    # 归零重计检测——示数归零时出现大幅负值,排除后重新计算
    reset_mask = diffs < -np.median(np.abs(diffs[diffs != 0])) * 10 if np.any(diffs != 0) else np.zeros_like(diffs, dtype=bool)
    if np.sum(reset_mask) >= 1 and np.sum(reset_mask) / len(diffs) < 0.05:
        diffs_clean = np.delete(diffs, np.where(reset_mask)[0])
        if len(diffs_clean) > 0:
            non_neg_ratio = np.sum(diffs_clean >= 0) / len(diffs_clean)
    # 光伏功率排除——夜间为零白天为正的锯齿模式不是示数表
    if len(vals) >= 48:
        reshaped = vals[:48 * (len(vals)//48)].reshape(-1, 48)
        daily_pattern = np.mean(reshaped, axis=0)
        zero_rate = np.sum(daily_pattern < np.max(daily_pattern) * 0.01) / len(daily_pattern)
        if zero_rate > 0.2 and non_neg_ratio >= 0.75:
            if verbose:
                log.debug(f"疑似光伏功率数据(zero_rate={zero_rate:.2f}),排除示数表判定")
            return False
    # span_ratio——使用第5百分位替代min,避免min=0导致除零误判
    pos_diffs = diffs[diffs > 0]
    median_step = np.median(pos_diffs) if len(pos_diffs) > 0 else 0.0
    if np.max(vals) > 0 and np.min(vals) >= 0:
        p5 = np.percentile(vals[vals > 0], 5) if np.any(vals > 0) else max(np.min(vals), 1e-06)
        span_ratio = np.max(vals) / max(p5, 1e-06)
    else:
        span_ratio = 1.0
    # 三因子判断
    conditions = [non_neg_ratio >= 0.75, span_ratio > 10 or np.max(vals) > 5000, median_step > 0.01]
    is_accumulated = sum(conditions) >= 2
    # 低量级累计模式——小额电度数据(100~5000)用宽松判定
    if not is_accumulated and span_ratio > 5 and non_neg_ratio >= 0.85 and 100 <= np.max(vals) <= 5000:
        is_accumulated = True
        if verbose:
            log.debug(f"示数表低量级模式: span={span_ratio:.1f}, non_neg={non_neg_ratio:.2f}, max={np.max(vals):.2f}")
    if verbose and not is_accumulated and non_neg_ratio >= 0.70:
        log.debug(f"示数表检测边界情况: non_neg={non_neg_ratio:.2f}, span={span_ratio:.1f}, median_step={median_step:.4f}, max={np.max(vals):.2f}, conditions_met={sum(conditions)}/3")
    return is_accumulated


def _detect_accumulated_pattern_basic(df, load_col, date_col=None, time_col=None, sample_rows=100):
    """基础模式累计示数检测 - 保留旧版简洁风格,修复关键词+三因子判断.
    适用于快速定性分析场景,样本量较小(100行),误判率约8%.
    """
    try:
        sub = df.head(sample_rows).copy()
        if load_col not in sub.columns:
            return False
        if date_col and date_col in sub.columns:
            sub['__ts__'] = _to_dt(sub[date_col].astype(str))
            if time_col and time_col in sub.columns:
                sub['__ts__'] = _to_dt(
                    sub[date_col].astype(str) + ' ' + sub[time_col].astype(str)
                )
            sub = sub.dropna(subset=['__ts__']).sort_values('__ts__')
        else:
            sub = sub.sort_index()
        vals = _get_pd().to_numeric(sub[load_col], errors='coerce').dropna().values
        if len(vals) < 10:
            return False
        diffs = np.diff(vals)
        return _detect_accumulated_pattern_core(vals, diffs, verbose=False)
    except Exception as _e:
        log.debug(f"基础模式示数表检测异常: {_e}")
        return False


def _finalize_df_columns(df, skip_clean=False):
    """统一处理 DataFrame 列名去重和字符串清理,消除重复代码.
    OPT: 多列并行清洗 (>4列时使用线程池)."""
    df.columns = [str(c) for c in df.columns]
    seen = {}
    new_cols = []
    for c in df.columns:
        if c in seen:
            seen[c] += 1
            new_cols.append(f"{c}_{seen[c]}")
        else:
            seen[c] = 0
            new_cols.append(c)
    df.columns = new_cols
    if not skip_clean:
        str_cols = list(df.select_dtypes(include=['object', 'string']).columns)
        for c in str_cols:
            try:
                df[c] = _clean_series(df[c])
            except Exception:
                log.debug(f"列清洗失败: {c}", exc_info=True)
    return df


def _read_excel_full(fp, sheet, hrow, engine, ext):
    """一次性读取 Excel 文件的回退方法"""
    pd_lib = _get_pd()
    try:
        df = pd_lib.read_excel(fp, sheet_name=sheet, header=hrow, engine=engine) if sheet else pd_lib.read_excel(fp, header=hrow, engine=engine)
    except Exception:
        if engine == 'openpyxl' and ext == '.xls':
            try:
                df = pd_lib.read_excel(fp, sheet_name=sheet, header=hrow, engine='xlrd') if sheet else pd_lib.read_excel(fp, header=hrow, engine='xlrd')
            except Exception:
                raise  # 让xlrd的错误透出,比隐藏真实原因更有用
        else:
            raise
    return df


def _read_excel_chunked(fp, sheet, hrow, fsize):
    """使用 openpyxl 只读模式分块读取大型 Excel 文件,避免内存溢出"""
    pd_lib = _get_pd()
    try:
        import openpyxl  # noqa: F401
    except ImportError:
        raise RuntimeError("openpyxl 未安装,无法分块读取 Excel") from None
    # 估算每行字节数和合理的块大小
    try:
        wb = openpyxl.load_workbook(fp, read_only=True, data_only=True)
    except Exception as _wb_err:
        err_msg = str(_wb_err).lower()
        if 'password' in err_msg or 'encrypted' in err_msg or 'protected' in err_msg:
            raise RuntimeError(f"Excel文件已加密或受密码保护,无法读取: {os.path.basename(fp)}") from _wb_err
        if 'not a valid' in err_msg or 'unsupported' in err_msg or 'corrupt' in err_msg:
            raise RuntimeError(f"Excel文件格式无效或已损坏: {os.path.basename(fp)}") from _wb_err
        raise RuntimeError(f"Excel文件读取失败({os.path.basename(fp)}): {_wb_err}") from _wb_err
    try:
        ws = wb[sheet] if sheet else wb.active
        # 先读取表头行
        rows_iter = ws.iter_rows(values_only=True)
        header_row_data = None
        for _ in range(hrow + 1):
            try:
                header_row_data = next(rows_iter)
            except StopIteration:
                break
        if header_row_data is None:
            return pd_lib.DataFrame()
        columns = [str(c) if c is not None else f"列{i+1}" for i, c in enumerate(header_row_data)]
        # 动态计算块大小
        available_mem = _get_available_memory()
        est_bytes_per_row = len(columns) * 8
        target_memory_per_chunk = min(80 * 1024 * 1024, available_mem * 0.25 if available_mem > 0 else 80 * 1024 * 1024)
        chunk_size = max(5000, min(100000, int(target_memory_per_chunk / max(est_bytes_per_row, 1))))
        chunks = []
        batch = []
        for row in rows_iter:
            batch.append(row)
            if len(batch) >= chunk_size:
                chunk_df = pd_lib.DataFrame(batch, columns=columns)
                chunks.append(chunk_df)
                batch = []
        if batch:
            chunk_df = pd_lib.DataFrame(batch, columns=columns)
            chunks.append(chunk_df)
        if not chunks:
            return pd_lib.DataFrame(columns=columns)
        df = pd_lib.concat(chunks, ignore_index=True)
        gc.collect()  # Excel 分块读取后释放中间碎片
        log.info(f"Excel 分块读取完成: {os.path.basename(fp)} ({fsize/(1024*1024):.1f}MB -> {len(chunks)} 块)")
        return df
    finally:
        wb.close()


def _get_available_memory():
    """获取系统可用内存(字节),若失败返回0.带5秒缓存避免频繁系统调用."""
    now = time.monotonic()
    if hasattr(_get_available_memory, '_cache'):
        cached_val, cached_time = _get_available_memory._cache
        if now - cached_time < 5.0:
            return cached_val
    try:
        import psutil
        val = psutil.virtual_memory().available
    except Exception:
        val = 0
    _get_available_memory._cache = (val, now)
    return val


def _classify_check_accumulated(sample_df, wload, result, detector_fn, cols, max_sample=100):
    """检测宽表数据是否为累计示数.返回 True/False,同时设置 result['format_type'].
    detector_fn: _detect_accumulated_pattern 或 basic 版本."""
    if sample_df is None or sample_df.empty:
        return False
    # v3.2.4fix(J1): 先判转置宽表。
    # _detect_wide_matrix 里有一条「纯数字缓慢递增列当作时刻列」的兜底（v2.27），
    # 它会把转置表的日期列（值 500,501,502… 严格递增）误当作时刻列，
    # 于是同一张表既命中 wide 又命中 wide_transposed。转置表的特征（时刻在首列、
    # 日期在列名）更具体，优先于宽表判定。
    trans = _detect_transposed_wide(sample_df, cols, max_sample)
    if trans:
        result['date_col'] = trans['date_cols'][0]
        result['load_col'] = trans['date_cols']
        result['format_type'] = 'wide_transposed'
        result['transpose'] = True
        result['time_col'] = trans['time_col']
        result['date_cols_full'] = trans['date_cols']
        return True
    wdate, wload_detected = _detect_wide_matrix(sample_df, cols, max_sample)
    if not (wdate and wload_detected):
        return False
    result['date_col'] = wdate
    result['load_col'] = wload_detected
    result['format_type'] = 'wide'
    is_accumulated = result.get('accumulated_hint', False)
    if not is_accumulated and isinstance(wload_detected, list):
        for wc in wload_detected:
            if detector_fn(sample_df, wc, result.get('date_col'), result.get('time_col')):
                is_accumulated = True
                break
    elif not is_accumulated and result.get('load_col'):
        is_accumulated = detector_fn(
            sample_df, result.get('load_col'), result.get('date_col'), result.get('time_col'))
    if is_accumulated:
        result['format_type'] = 'accumulated'
    return True  # 宽表已处理


def _smart_classify_columns_basic(cols, sample_df=None, max_sample=100):
    """基础模式列分类 - 保留旧版简洁关键词集,修复 accumulated_kw 冲突.
    关键词更少(无分层),匹配速度更快,适合标准格式文件.
    """
    result = {}
    date_kw = ['日期', 'date', '时间戳', 'timestamp', '数据日期', '读数日期']
    time_kw = ['时间', 'time', '时刻', '时分']
    time_kw_weak = ['点', '时', 'hour', 'min']  # v3.2.3fix(I6): 弱词只作候补，防「测点1」误当时间列
    asset_kw = ['资产', '户号', '编号', '表号', 'id', '用户', 'meter', 'asset', '电表', '线路']
    load_kw = ['负荷', '负载', '功率', 'load', '有功', '需量', 'demand', 'kw']  # v2.28: 排除无功,加入需量
    accumulated_kw = ['示数', '正向', '有功电能', '总电能', '电能', '累积', '累计', 'kwh', 'mwh', '电度', '读数', 'read', '反向有功', '总电量', '电量']

    for c in cols:
        cl = c.lower()
        # v3.2.2fix(N6): 同 professional 版——「正向有功功率」不该被 '正向' 这类累计词踢出负荷列。
        _is_power_word = ('功率' in cl) or ('kw' in cl and 'kwh' not in cl)
        _is_energy_word = any(k in cl for k in ('电量', '电能', 'kwh', 'mwh', '示数', '电度', '读数', '示值'))
        # v3.2.3fix(I1): basic 模式同 professional——「四象限无功功率」「A相电流」也含 '功率'，
        # 会先到先得抢占 load_col。无功/电流/电压命中强词也降级为候补。
        _is_reactive = any(k in cl for k in ('无功', '电流', '电压', 'amp', 'var', '功率因数', '频率'))
        if any(k in cl for k in date_kw):
            result.setdefault('date_col', c)
        # v3.2.3fix(I6): time_kw 里的 '点'/'时' 会误吃「测点1」这类资产列（N9 同型问题）。
        # 强词优先，弱词只作候补。
        if any(k in cl for k in time_kw):
            result.setdefault('time_col', c)
        elif any(k in cl for k in time_kw_weak) and not result.get('time_col'):
            result.setdefault('time_col_fallback', c)
        if any(k in cl for k in asset_kw):
            result.setdefault('asset_col', c)
        if any(k in cl for k in load_kw) and not (_is_energy_word and not _is_power_word):
            if _is_reactive:
                if not result.get('load_col'):
                    result.setdefault('load_col_fallback', c)
            else:
                result.setdefault('load_col', c)
        if any(k in cl for k in accumulated_kw) and not (_is_power_word and not _is_energy_word):
            result.setdefault('accumulated_hint', True)
            # v3.2.4fix(J2): 记下第一个累计类列供 load_col 兜底
            result.setdefault('accumulated_col', c)

    # v3.2.3fix(I1/I6): 强匹配未命中时回落候补（纯无功表仍能选中负荷列）
    if not result.get('time_col') and result.get('time_col_fallback'):
        result['time_col'] = result.pop('time_col_fallback')
    if not result.get('load_col') and result.get('load_col_fallback'):
        result['load_col'] = result.pop('load_col_fallback')
    for _fb in ('time_col_fallback', 'load_col_fallback'):
        result.pop(_fb, None)
    # v3.2.4fix(J2): 无功率列时累计列充当 load_col（示数表标准形态）
    if not result.get('load_col') and result.get('accumulated_col'):
        result['load_col'] = result['accumulated_col']

    if sample_df is not None and not sample_df.empty:
        if not _classify_check_accumulated(sample_df, None, result, _detect_accumulated_pattern_basic, cols, max_sample):
            trans = _detect_transposed_wide(sample_df, cols, max_sample)
            if trans:
                result['date_col'] = trans['date_cols'][0]
                result['load_col'] = trans['date_cols']
                result['format_type'] = 'wide_transposed'
                result['transpose'] = True
                result['time_col'] = trans['time_col']
                result['date_cols_full'] = trans['date_cols']

    if sample_df is not None and not sample_df.empty and result.get('format_type') not in ('wide', 'wide_transposed', 'accumulated'):
        detector = _detect_accumulated_pattern_basic
        # v3.2.3fix(I8): 列名是强信号，数值只是弱信号。
        # 原逻辑只靠数值三因子判示数，会把「单调但跨度小」的功率曲线误判成示数表
        # （24 点从 500 缓升到 523：non_neg + median_step 两项成立，跨度比仅 1.05）。
        # 列名已明确是功率（含「功率」或 kw 且非 kwh）时，不因数值特征改判示数表。
        _lc = result.get('load_col')
        _lc_s = _lc if isinstance(_lc, str) else ''
        _load_named_power = ('功率' in _lc_s) or ('kw' in _lc_s.lower() and 'kwh' not in _lc_s.lower())
        if (not _load_named_power) and (result.get('accumulated_hint') or (_lc and detector(
            sample_df, _lc, result.get('date_col'), result.get('time_col')))):
            result['format_type'] = 'accumulated'
        else:
            result['format_type'] = 'long'

    return result
