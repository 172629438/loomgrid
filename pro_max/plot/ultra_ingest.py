# -*- coding: utf-8 -*-
"""Ultra v3.2.10 的扫描栈（长表 + 示数转换，原样抽自 apps/负荷曲线批量生成Ultra.py，勿手改）。

来源：`_scan_long_chunk` / `_convert_accumulated_to_power` 及其自由依赖（12 个函数 / 25 段）。
由 tools/extract_ultra_ingest.py 生成（重跑可复现）。
"""
# ruff: noqa
from __future__ import annotations
from enum import Enum
from PySide6.QtWidgets import QApplication
import sys

import os

import re

import logging

import threading

from datetime import datetime, time as dt_time, date, timedelta

import numpy as np

_pd = None

_pd_lock = threading.Lock()

def _get_pd():
    """线程安全的 pandas 延迟导入"""
    global _pd
    if _pd is None:
        with _pd_lock:
            if _pd is None:
                import pandas as _pandas
                _pd = _pandas
    return _pd

_LOG_DIR = "logs"

def _get_log_dir():
    return _LOG_DIR

try:
    from loguru import logger as log
    log.remove()
    log.add("logs/ultra_{time}.log", rotation="10 MB", retention="7 days", enqueue=True)
    # v3.2.8fix: windowed 打包后 sys.stderr 是 None，直接 log.add(sys.stderr)
    # 会在模块级抛 TypeError: Cannot log to objects of type 'NoneType'，
    # exe 双击无任何反应（无控制台就看不到错误）。所以先判空再挂控制台 sink。
    if sys.stderr is not None:
        log.add(sys.stderr, colorize=True, format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>", level="INFO")
except ImportError:
    log = logging.getLogger("ultra")  # type: ignore[assignment]
    log.setLevel(logging.INFO)  # type: ignore[attr-defined]
    if not log.handlers and sys.stderr is not None:  # type: ignore[attr-defined]
        _h = logging.StreamHandler(sys.stderr)
        _h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)-8s | %(name)s - %(message)s", "%H:%M:%S"))
        log.addHandler(_h)  # type: ignore[attr-defined]

_CLEAN_RE = re.compile(r'[\x00-\x1f\x7f]')

def _clean_series(s):
    pd_lib = _get_pd()
    if isinstance(s, pd_lib.DataFrame):
        if s.shape[1] > 0:
            s = s.iloc[:, 0]
        else:
            return pd_lib.Series(dtype=str)
    return s.astype(str).str.replace(_CLEAN_RE, '', regex=True).str.strip()

def _safe_get_col(df, col_name):
    """安全获取列.仅做全角字符规范化+精确匹配,不做模糊匹配.

    设计原则: 列映射中用户选择的列名必须原样使用,程序不自行替换.
    若列名不存在则直接报错,让上层决定如何处理.
    """
    normalized_col_name = _normalize_fullwidth_chars(str(col_name))
    if normalized_col_name in df.columns:
        return df[normalized_col_name]
    if col_name in df.columns:
        return df[col_name]
    raise KeyError(f"列 '{col_name}' 不存在,可用列: {list(df.columns)}")

_FULLWIDTH_TRANS_TABLE = str.maketrans(
    '０１２３４５６７８９：，　',
    '0123456789:, '
)

def _normalize_fullwidth_chars(s: str) -> str:
    """全角字符转半角,使用模块级预计算翻译表.
    注意:调用方应确保传入str类型,非str输入返回原值(调用方自行处理)."""
    if not isinstance(s, str):
        return s  # 调用方需自行类型守卫
    return s.strip().translate(_FULLWIDTH_TRANS_TABLE)

def _normalize_asset(val, fallback='未命名'):
    if val is None:
        return fallback
    if isinstance(val, float) and np.isnan(val):
        return fallback
    s = str(val).strip()
    if s.lower() in ('', 'nan', '<na>', 'null', 'none'):
        return fallback
    return s

def _convert_accumulated_to_power(df, date_col, time_col, load_col, asset_col=None, cancel_event=None):
    needed = [date_col, load_col]
    if time_col:
        needed.append(time_col)
    if asset_col:
        needed.append(asset_col)
    if any(c not in df.columns for c in needed):
        return df, False
    try:
        dt_series = df[date_col].astype(str)
        if time_col:
            dt_series = dt_series + ' ' + df[time_col].astype(str)
        # v2.20: 使用 _to_dt 加速日期解析(自动尝试常见格式,避免逐元素dateutil回退)
        df['__ts__'] = _to_dt(dt_series)
        df = df.dropna(subset=['__ts__']).sort_values(['__ts__'])

        # v2.9c: 检测是否为日重置示数表(每日期初读数应接近 0)
        load_num = _get_pd().to_numeric(df[load_col], errors='coerce')
        df['__date__'] = df['__ts__'].dt.date
        # v3.2.31fix: 用数值列做分组统计——原列可能是字符串 dtype（min 按字典序），
        # 与 float 中位数比较会 TypeError，整次转换失败。
        df['__load_num__'] = load_num
        daily_min = df.groupby('__date__')['__load_num__'].transform('min')
        # 如果某天的所有读数都 > 当天最小值的 50%(即不存在接近 0 的读数),判定为非日重置
        non_reset_days = (daily_min > load_num.median() * 0.3)
        if non_reset_days.mean() > 0.5:
            # v3.2.3fix(I5): 补本质判据——跨天是否回落。
            # 日累计表即便日初基准非 0（如每天从 1000 起），跨天也会回落；月累计表跨天连续递增。
            # 原判据只认「日初读数接近 0」，会把基准非 0 的日累计表误判成月累计而拒绝转换。
            _reset_like = False
            try:
                _first = df.groupby('__date__')['__load_num__'].first()
                _last = df.groupby('__date__')['__load_num__'].last()
                if len(_first) >= 2:
                    _cross = _first.values[1:] - _last.values[:-1]
                    _cross = _cross[~np.isnan(_cross)]
                    if len(_cross) and (np.sum(_cross < 0) / len(_cross)) > 0.5:
                        _reset_like = True
                else:
                    # v3.2.3fix(I9): 单日数据不存在跨天回落，差分必然正确——
                    # 原逻辑直接拒绝，导致「只导一天」这种最常见场景反而无法转换。
                    _reset_like = True
            except Exception:
                _reset_like = False
            if not _reset_like:
                log.error('示数表检测:数据可能为非日重置累积表(月度累计),无法通过差分计算功率.请改用「长表」格式.')
                df = df.drop(columns=['__ts__', '__date__'])
                return df, True  # 标记转换失败
        # v3.2.3fix(I7): 标记跨天边界。日重置表 23:45→次日 00:00 的回落是正常现象，
        # 原逻辑把它当「换表/清零」标记 NaN，等于每天丢一个点。
        # 注意用 shift(-1)：示数差经 raw_diff=loads.diff().shift(-1) 归属到「起始时间」，
        # 所以跨天回落落在当天最后一个点上，不是次日首点。
        # v3.2.31fix: 跨天标记挪到每个资产组内算（原先在全局排序上 shift，多资产会错位）。
        group_cols = [asset_col] if asset_col and asset_col in df.columns else []
        # v2.15: pandas 3.x 不再接受空列表 groupby,无分组时用单一伪分组迭代
        groups = df.groupby(group_cols) if group_cols else [((), df)]
        new_load = _get_pd().Series(index=df.index, dtype=float)
        conversion_failed = False
        for _, grp in groups:
            if cancel_event and cancel_event.is_set():
                return df, False
            grp = grp.sort_values('__ts__')
            crossday = grp['__date__'].ne(grp['__date__'].shift(-1))
            # v2.23: 多资产检测 - 无资产列时检查时间戳是否单调,重复时间戳可能意味着多个电表混在一起
            if not group_cols:
                ts = grp['__ts__']
                if len(ts) > 1:
                    non_monotonic = (ts.diff().dt.total_seconds() <= 0).sum()
                    if non_monotonic > len(ts) * 0.1:
                        log.warning(
                            f"检测到 {non_monotonic} 处时间戳非单调(占比{non_monotonic/len(ts):.1%}),"
                            f'可能为多电表混合数据.建议在列映射时指定资产列.'
                        )
            loads = _get_pd().to_numeric(grp[load_col], errors='coerce')
            times = grp['__ts__']
            # v2.28fix: 示数差除以时间间隔换算为平均功率(kW)
            # diff值前移一行:示数差归属到起始时间,避免整条曲线向右偏移一个步长
            raw_diff = loads.diff().shift(-1)
            # 时间间隔(小时)——用于将示数差换算为平均功率
            delta_hours = times.diff().dt.total_seconds() / 3600.0
            delta_hours_shifted = delta_hours.shift(-1)
            valid_delta = delta_hours[delta_hours > 0]
            if len(valid_delta) > 2:
                mean_delta = valid_delta.mean()
                std_delta = valid_delta.std()
                if std_delta / max(mean_delta, 1e-6) > 0.5:
                    log.warning(f"累计示数时间间隔不均匀(变异系数>{std_delta/max(mean_delta,1e-6):.1%}),"
                                "已逐点按实际时间间隔换算功率（>24h 的间隔置 NaN），结果供参考.")
                    conversion_failed = True
                # v3.2.31fix（F-INGEST-06）：逐点按实际间隔换算（均匀/不均匀同一套算法，原注释与实现不一致）；
                # 间隔 <=0 或 >24h 视为缺失（NaN），不再 clip 到 [0.05, 3] 硬压。
                safe_delta = delta_hours_shifted.where(
                    (delta_hours_shifted > 0) & (delta_hours_shifted <= 24.0))
                power = raw_diff / safe_delta
            else:
                # 样本太少（<=2 个有效间隔）：同样按真实间隔换算，不再把示数差直接当功率（kWh 当 kW）。
                safe_delta = delta_hours_shifted.where(delta_hours_shifted > 0)
                power = raw_diff / safe_delta
            # v3.2.31fix: 日复位表的跨天差值是「次日首点 − 当日末点」的巨幅负值，
            # 不能当功率（否则每天末点 −395kW）。置 NaN → 该行随后 dropna。
            power = power.mask(crossday, np.nan)
            # v2.9c: 检测换表/清零导致的大幅负跳变(负值超过日均耗电 5 倍)
            if len(power.dropna()) > 1:
                avg_step = max(power.dropna().abs().median(), 0.001)  # v2.28fix: 最小值保护防零值误标记
                negative_spikes = power[power < -5.0 * avg_step]
                if len(negative_spikes) > 0:
                    log.warning(f"检测到 {len(negative_spikes)} 处可能的换表/清零导致的负跳变,已标记为 NaN")
                    power[negative_spikes.index] = np.nan
                    conversion_failed = True
                # v2.23: 对称检测正跳变--异常大的正跳变可能是跨电表混合或示数跳变
                positive_spikes = power[power > 8.0 * avg_step]
                if len(positive_spikes) > 0 and not group_cols:
                    log.warning(
                        f"检测到 {len(positive_spikes)} 处异常大正跳变(>{8.0*avg_step:.0f}),"
                        f'可能为多电表混合数据或示数缺失.建议在列映射时指定资产列.'
                    )
            new_load[grp.index] = power
        df = df.dropna(subset=['__ts__']).copy()
        df[load_col] = new_load
        df = df.dropna(subset=[load_col])
        df = df.drop(columns=['__ts__', '__crossday__', '__date__', '__load_num__'], errors='ignore')
        log.info("累计示数已转换为示数差")
        return df, conversion_failed
    except Exception as e:
        log.exception(f"累计示数转换失败: {e}")
        # v2.15: 确保所有辅助列都被清理,不泄露到调用方
        for col in ['__ts__', '__date__']:
            if col in df.columns:
                df = df.drop(columns=[col])
        return df, True

def _parse_long_to_standard(df, date_col, time_col, load_col, multiplier=1.0, asset_col=None, cancel_event=None, convert_accumulated=False, midnight_24_belongs_to='auto'):
    needed_cols = [date_col, load_col]
    if time_col and time_col != date_col:
        needed_cols.append(time_col)
    if asset_col:
        needed_cols.append(asset_col)
    if any(c not in df.columns for c in needed_cols):
        missing = [c for c in needed_cols if c not in df.columns]
        raise KeyError(f"缺少列: {missing}")
    df = df[needed_cols].copy()
    conversion_failed = False
    if convert_accumulated:
        df, conversion_failed = _convert_accumulated_to_power(df, date_col, time_col, load_col, asset_col, cancel_event)
    date_series = _safe_get_col(df, date_col)
    if date_series.empty:
        # 日期列为空:无有效数据可返回,ratio=0(没有被丢弃的有效行)
        return _get_pd().DataFrame(), 0.0, conversion_failed
    df[date_col] = _clean_series(date_series)
    if time_col and time_col in df.columns:
        time_series = _safe_get_col(df, time_col)
        df[time_col] = _clean_series(time_series)
    combined = df[date_col].astype(str)
    if time_col and time_col != date_col:
        combined = combined + ' ' + df[time_col].astype(str)
    if isinstance(combined, _get_pd().DataFrame):
        combined = combined.iloc[:, 0]
    df['__dt__'] = _to_dt(combined)
    # K5 24:00 归月（口径接线补丁，extract_ultra_ingest.py 有同款后处理可重放）：
    # 默认 auto 与旧行为逐字等价；prev_day 只改 __ym__，物理时间不动。
    from core.timegrid import resolve_24h_ym as _resolve_24h_ym
    df['__ym__'] = _resolve_24h_ym(df['__dt__'], combined, midnight_24_belongs_to)
    load_series = _safe_get_col(df, load_col)
    before = len(df)
    df['__load__'] = _get_pd().to_numeric(load_series, errors='coerce') * multiplier
    # 保存丢弃前的数据用于审计
    invalid_mask = df['__dt__'].isna() | df['__load__'].isna()
    if invalid_mask.any():
        _audit_dropped_rows(df, invalid_mask, date_col, time_col, load_col, asset_col)
    df_clean = df.dropna(subset=['__dt__', '__load__'])
    dropped = before - len(df_clean)
    ratio = dropped / before if before > 0 else 0.0
    if dropped > 0:
        log.info(f"长表解析:{before}行,丢弃{dropped}行 ({ratio:.1%})")
    df_clean['__date__'] = df_clean['__dt__'].dt.date
    if asset_col and asset_col in df_clean.columns:
        df_clean['__asset__'] = df_clean[asset_col].apply(_normalize_asset)
    else:
        df_clean['__asset__'] = '未命名'
    return df_clean, ratio, conversion_failed

def _audit_dropped_rows(df, invalid_mask, date_col, time_col, load_col, asset_col):
    """将无效行记录到审计日志文件(默认最多输出前5条).
    v2.27fix: 追加大小限制10MB,超额截断保留后半,防止无限增长."""
    try:
        audit_dir = os.path.join(_get_log_dir(), "audit")
        os.makedirs(audit_dir, exist_ok=True)
        audit_path = os.path.join(audit_dir, "dropped_data.csv")
        dropped_df = df[invalid_mask].copy()
        sample_rows = min(5, len(dropped_df))
        log.warning(f"数据丢弃审计:共丢弃 {len(dropped_df)} 行,示例前 {sample_rows} 行:\n{dropped_df.head(sample_rows).to_string()}")
        # v2.27fix: 10MB大小限制,超额截断保留后半
        _MAX_AUDIT_BYTES = 10 * 1024 * 1024
        if os.path.exists(audit_path) and os.path.getsize(audit_path) > _MAX_AUDIT_BYTES:
            with open(audit_path, encoding='utf-8-sig') as f:
                lines = f.readlines()
            header_line = lines[0] if lines else ''
            keep_lines = lines[-5000:]  # 保留最后5000行
            with open(audit_path, 'w', encoding='utf-8-sig') as f:
                f.write(header_line)
                f.writelines(keep_lines)
        # 追加写入审计文件
        header = not os.path.exists(audit_path)
        dropped_df.to_csv(audit_path, mode='a', header=header, index=False, encoding='utf-8-sig')
    except Exception as e:
        log.exception(f"审计丢弃数据时出错: {e}")

def _to_dt(series, fmt=None):
    pd_lib = _get_pd()
    # v3.2fix: 日期列无年份时补今年
    if isinstance(series, pd_lib.Series):
        s_str = series.astype(str)
        needs_year = s_str.str.match(r'^\d{1,2}[-/.]\d{1,2}(\s+\d{1,2}:\d{2}(:\d{2})?)?$', na=False)
        if needs_year.any():
            series = series.copy()
            series[needs_year] = str(datetime.now().year) + '/' + s_str[needs_year]
    # v2.20: 优先尝试常见日期格式,避免逐元素dateutil回退(100x性能差异)
    if fmt is None:
        try:
            # 尝试常见中文日期格式:YYYY-MM-DD HH:MM / YYYY/MM/DD HH:MM
            sample_vals = series.dropna().astype(str).head(5)
            for try_fmt in ('%Y-%m-%d %H:%M', '%Y/%m/%d %H:%M', '%Y-%m-%d %H:%M:%S', '%Y/%m/%d %H:%M:%S',
                           '%Y-%m-%d', '%Y%m%d %H:%M', '%m/%d/%Y %H:%M', '%Y-%m-%dT%H:%M:%S'):
                try:
                    pd_lib.to_datetime(sample_vals, format=try_fmt, errors='raise')
                    dt_series = pd_lib.to_datetime(series, format=try_fmt, errors='coerce')
                    break
                except (ValueError, TypeError):
                    continue
            else:
                dt_series = pd_lib.to_datetime(series, format='mixed', errors='coerce')
        except Exception:
            dt_series = pd_lib.to_datetime(series, format='mixed', errors='coerce')
    else:
        dt_series = pd_lib.to_datetime(series, format=fmt, errors='coerce')
    if isinstance(series, pd_lib.Series):
        mask_24 = series.astype(str).str.contains(r'24:00', na=False)
        if mask_24.any():
            # v3.2.31fix: 原正则只认 YYYY-MM-DD，'2026/01/05 24:00' 的 date_part 为 NaN
            # → dt 被清成 NaT 整行丢弃。先把 / . 归一成 -，再允 1~2 位月日。
            _date_part = (
                series.astype(str)
                .str.replace(r'[/.]', '-', regex=True)
                .str.extract(r'(\d{4}-\d{1,2}-\d{1,2})')[0]
            )
            dt_24 = pd_lib.to_datetime(
                _date_part, format='mixed', errors='coerce'
            ) + pd_lib.Timedelta(days=1)
            dt_series[mask_24] = dt_24[mask_24]
    return dt_series

def _extract_asset_from_name(file_path, sheet_name):
    basename = os.path.splitext(os.path.basename(file_path))[0]
    m = re.search(r'表号[::\s]*(\d+)', basename)
    if m:
        return m.group(1)
    m = re.search(r'表号[::\s]*(\d+)', sheet_name)
    if m:
        return m.group(1)
    m = re.search(r'(\d{4,})', basename)
    if m:
        return m.group(1)
    return '未命名'

def _scan_long_chunk(fp, sheet, mapping, df, fallback, monthly_stats, cancel_event=None):
    date_col = mapping['date_col']
    time_col = mapping.get('time_col')
    asset_col = mapping.get('asset_col')
    load_col = mapping['load_col']
    if isinstance(load_col, list):
        load_col = load_col[0]
    if load_col not in df.columns:
        return

    convert_accumulated = mapping.get('convert_accumulated', False) or mapping.get('format_type') == 'accumulated'
    df_clean, dropped_ratio, conversion_failed = _parse_long_to_standard(
        df[list(set([date_col, load_col] + ([time_col] if time_col else []) + ([asset_col] if asset_col else [])))].copy(),
        date_col, time_col, load_col, 1.0, asset_col, cancel_event, convert_accumulated,
        midnight_24_belongs_to=mapping.get('midnight_24_belongs_to', 'auto'),
    )
    if df_clean.empty:
        return
    if dropped_ratio > 0.2:
        log.info(f"扫描阶段长表解析丢弃比例 {dropped_ratio:.1%},文件: {fp}/{sheet},请检查日期格式")

    g = ['__ym__']
    if asset_col and '__asset__' in df_clean.columns:
        g.insert(0, '__asset__')
    for keys, grp in df_clean.groupby(g):
        if cancel_event and cancel_event.is_set():
            return
        ym_val = keys[-1] if isinstance(keys, tuple) else keys
        ym = str(ym_val)
        asset_val = str(keys[0]) if asset_col and len(keys) > 1 else _extract_asset_from_name(fp, sheet) or '未命名'
        if ym == '未知月份':
            continue
        key = (ym, asset_val)
        grp_clean = grp[['__dt__', '__load__']].copy()
        grp_clean['__d__'] = grp_clean['__dt__'].dt.date
        grp_clean['__t__'] = grp_clean['__dt__'].dt.floor('min').dt.time
        # v3.2.31fix: prev_day 下跨月 24:00 的 __dt__ 仍是次月 1 日 00:00，归回前一天 + 24:00 槽。
        if '__ym__' in grp.columns and len(grp):
            _changed = grp['__ym__'].astype(str) != grp['__dt__'].dt.strftime('%Y-%m')
            if bool(_changed.fillna(False).any()):
                _mask = _changed.to_numpy(dtype=bool, na_value=False)
                _pdl = _get_pd()
                grp_clean['__t__'] = grp_clean['__t__'].astype(object)
                grp_clean.loc[_mask, '__d__'] = (
                    grp['__dt__'].iloc[_mask] - _pdl.Timedelta(days=1)
                ).dt.date.to_numpy()
                grp_clean.loc[_mask, '__t__'] = '24:00'
        grp_clean = grp_clean.drop_duplicates(subset=['__d__', '__t__'])
        if grp_clean.empty:
            continue
        dates = grp_clean['__d__'].unique()
        min_v = grp_clean['__load__'].min()
        max_v = grp_clean['__load__'].max()
        times = grp_clean['__t__'].unique()
        monthly_stats.setdefault(key, {'date_count': 0, 'min_val': np.inf, 'max_val': -np.inf, 'time_set': set(), 'dropped_ratio': 0.0, 'conversion_failed': False})
        monthly_stats[key]['date_count'] += len(dates)
        monthly_stats[key]['min_val'] = min(monthly_stats[key]['min_val'], min_v)
        monthly_stats[key]['max_val'] = max(monthly_stats[key]['max_val'], max_v)
        monthly_stats[key]['time_set'].update(times)
        monthly_stats[key]['dropped_ratio'] = dropped_ratio
        monthly_stats[key]['conversion_failed'] = conversion_failed
