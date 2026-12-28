# -*- coding: utf-8 -*-
# mypy: disable-error-code="no-redef"
# （上面这条：try/except 双向 import 是顶层直用模式的既定写法，不是真的重复定义）
"""
Charge / Discharge Space
========================

给定负荷曲线与时段策略，计算每个时段可充、可放的电量空间。

本文件由 LoomGrid 主程序剥离而来，保留原始逻辑，仅去除 GUI 依赖。
原始出处：负荷曲线批量生成Ultra.py v3.2

依赖：numpy
"""

from __future__ import annotations
try:  # v3.2.11: 重复 helper 已抽到 _common.py（3 份拷贝 → 1 份）
    from ._common import (  # noqa: F401
        PeriodType, LRUCache, TIME_CACHE, INVALID_MINUTES, MINUTES_PER_HOUR, MINUTES_PER_DAY,
        TIME_CACHE_MAXSIZE, _TIME_HHMM_RE, _TIME_T_SLOT_RE, _FULLWIDTH_TRANS_TABLE,
        _RE_TIME_CN_COLON, _RE_TIME_CN_HM, _RE_TIME_COLON_SUFFIX, _HHMM_RE_CACHED, _RE_AMPM,
        _normalize_time_key, _parse_min, _to_hour, _canon_period_type, _normalize_periods,
        _expand_overnight, _normalize_time_column_name,
    )
except ImportError:      # 顶层模块直用（examples / tests 的 sys.path 用法）
    from _common import (  # noqa: F401  # type: ignore[no-redef]
        PeriodType, LRUCache, TIME_CACHE, INVALID_MINUTES, MINUTES_PER_HOUR, MINUTES_PER_DAY,
        TIME_CACHE_MAXSIZE, _TIME_HHMM_RE, _TIME_T_SLOT_RE, _FULLWIDTH_TRANS_TABLE,
        _RE_TIME_CN_COLON, _RE_TIME_CN_HM, _RE_TIME_COLON_SUFFIX, _HHMM_RE_CACHED, _RE_AMPM,
        _normalize_time_key, _parse_min, _to_hour, _canon_period_type, _normalize_periods,
        _expand_overnight, _normalize_time_column_name,
    )
import numpy as np
import logging
import logging.handlers
log = logging.getLogger(__name__)


BESS_EFF_CHARGE = 0.93


CHARGING_EFFICIENCY = BESS_EFF_CHARGE


BESS_EFF_DISCHARGE = 0.93


DISCHARGING_EFFICIENCY = BESS_EFF_DISCHARGE














































def _compute_time_dt(hours, start_hour=None, end_hour=None):
    """v2.9a: 统一的时间步长计算,供所有空间计算函数共用.
    对内部点使用中点法,对边界点(如果提供 start/end)使用段端点补偿."""
    n = len(hours)
    dt = np.zeros(n)
    if n == 1:
        span = (end_hour or 24.0) - (start_hour or 0.0)
        dt[0] = max(span, 0.0)
        return dt
    # 边界处理
    if start_hour is not None:
        dt[0] = max(0.0, hours[0] - start_hour + (hours[1] - hours[0]) / 2.0)
    else:
        dt[0] = max(0.0, hours[1] - hours[0])
    if end_hour is not None:
        dt[-1] = max(0.0, end_hour - hours[-1] + (hours[-1] - hours[-2]) / 2.0)
    else:
        dt[-1] = max(0.0, hours[-1] - hours[-2])
    # 内部点: 中点法
    for i in range(1, n - 1):
        dt[i] = (hours[i + 1] - hours[i - 1]) / 2.0
    return np.maximum(dt, 0.0)


def compute_daily_spaces(load_array: np.ndarray, time_labels: list, periods: list,
                         billing: dict | None = None, mode: str = 'A',
                         rated_power: float | None = None,
                         ignore_negative: bool = False) -> tuple[np.ndarray, np.ndarray]:
    """v3.2.10: Mode A/B/C 每日充放电空间（与 compute_segmented_spaces 完全一致）.

    旧实现自带一套 dt（前向差分）与 searchsorted(side='left') 的边界处理，
    与 compute_segmented_spaces 的中点法差 1.3%（充电）/0.6%（放电）——
    同一输入两个函数给出两个答案。现在直接复用分段实现求和，消除双实现。
    """
    n_days, n_points = load_array.shape
    if n_points < 2:
        return np.zeros(n_days), np.zeros(n_days)
    try:
        from .periods import _segment_periods
    except ImportError:          # 作为顶层模块直接 import（examples 的用法）
        from periods import _segment_periods  # type: ignore[no-redef]
    segs = _segment_periods(periods) if periods else []
    if not segs:
        return np.zeros(n_days), np.zeros(n_days)
    cs, ds, _, _ = compute_segmented_spaces(load_array, time_labels, segs, billing=billing,
                                            mode=mode, rated_power=rated_power,
                                            ignore_negative=ignore_negative)
    charge = np.zeros(n_days)
    discharge = np.zeros(n_days)
    for arr in cs:
        charge += np.asarray(arr, dtype=float)
    for arr in ds:
        discharge += np.asarray(arr, dtype=float)
    return charge, discharge


def segment_weights(sub_hours, s_start, s_end):
    """段内各采样点的梯形积分权重（小时）。

    v2.3.17: 从 compute_segmented_spaces 里抽出来，供预览绘图共用。
    为什么必须共用：预览图上的填充面积积分，要能严格等于表格里的 kWh 值。
    如果预览另写一套权重，两边就会出现「面积看着对、数字对不上」这种
    最难查的不一致。

    首点吃半个间隔、末点吃半个间隔，中间取前后间隔均值——
    因此完整覆盖 [0,8] 的 33 个点加起来正好是 8.000 小时。
    """
    sub_hours = np.asarray(sub_hours, dtype=float)
    n = len(sub_hours)
    seg_dt = np.zeros(n, dtype=float)
    if n == 0:
        return seg_dt
    if n == 1:
        seg_dt[0] = s_end - s_start
    else:
        seg_dt[0] = (sub_hours[0] + sub_hours[1]) / 2.0 - s_start
        seg_dt[-1] = s_end - (sub_hours[-1] + sub_hours[-2]) / 2.0
        for i in range(1, n - 1):
            seg_dt[i] = (sub_hours[i + 1] - sub_hours[i - 1]) / 2.0
    return np.maximum(seg_dt, 0.0)


def segment_indices(hours, s_start, s_end):
    """时段在采样点数组中的切片区间 [left, right)。"""
    left = int(np.searchsorted(hours, s_start, side='left'))
    right = int(np.searchsorted(hours, s_end, side='right'))
    return left, right


def compute_segmented_spaces(load_array: np.ndarray, time_labels: list, segments: list,
                             billing: dict | None = None, mode: str = 'A',
                             rated_power: float | None = None,
                             ignore_negative: bool = False) -> tuple[list, list, list, list]:
    """v3.2fix: 分充放时段计算每日能量空间.
    ⚠️ 本函数 Pro(95行) 与 Ultra(200行) 独立实现, 修改任一侧需同步更新."""
    n_days, n_points = load_array.shape
    # v2.3.15fix: 全 NaN 输入必须报错，不能静默返回全 0。
    # 原实现下，整列选错 / 差分后全无效的数据会安静地算出「容量空间为 0」，
    # 用户看到的是「这个月没有充放空间」，而不是「数据有问题」。
    # 实测：2 天 96 点全 NaN → 四个返回列表全是 0，没有任何提示。
    if load_array.size and not np.isfinite(load_array).any():
        raise ValueError(
            "负荷数据全部无效（全为 NaN 或空），无法测算。"
            "请检查列映射是否选错、或该文件是否有有效数据")
    hours = np.array([_parse_min(_normalize_time_column_name(t)) / 60.0 for t in time_labels])
    # v2.3.5fix(C1): 无法识别的时间点原本会被静默丢弃。
    # _parse_min 解析失败返回 INVALID_MINUTES(9999)，/60 = 166.65；
    # 后面 np.diff 非单调触发 argsort 把它排到末尾，而所有时段都在 0~24 内，
    # searchsorted 永远找不到它 → 该点连同负荷数据一起静默消失，无任何提示。
    # 96 点里丢 1 点，曲线看不出缺口，但日均值已经偏了。
    # 改为：显式检出、计数、警告、从 hours 与 load_array 同步剔除。
    # ⚠️ Ultra 侧同名函数是独立实现（200 行），本次未同步，需人工对齐。
    invalid_mask = hours > 24.0
    if invalid_mask.any():
        n_invalid = int(invalid_mask.sum())
        log.warning(f"有 {n_invalid} 个时刻无法识别，这些点不参与测算（可能影响日均值）")
        keep_idx = np.where(~invalid_mask)[0]
        hours = hours[keep_idx]
        load_array = load_array[:, keep_idx]
        if hours.size == 0:
            log.error("所有时刻均无法识别，无法进行测算")
            raise ValueError("所有时刻均无法识别，无法进行测算")
    if not np.all(np.diff(hours) >= 0):
        sort_idx = np.argsort(hours)
        hours = hours[sort_idx]
        load_array = load_array[:, sort_idx]

    work_load = load_array.copy()
    if ignore_negative:
        work_load = np.maximum(work_load, 0.0)

    charge_segments = []
    discharge_segments = []
    charge_labels = []
    discharge_labels = []

    cap = billing.get('value') if billing and billing.get('value') else None

    for seg in segments:
        seg_start = seg['start']
        seg_end = seg['end']
        overnight = seg_start > seg_end
        sub_ranges = [(seg_start, 24.0), (0.0, seg_end)] if overnight else [(seg_start, seg_end)]
        space = np.zeros(n_days)

        for s_start, s_end in sub_ranges:
            left, right = segment_indices(hours, s_start, s_end)
            if left >= right:
                continue
            sub_hours = hours[left:right]
            sub_load = work_load[:, left:right]
            seg_dt = segment_weights(sub_hours, s_start, s_end)

            if seg['type'] in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
                if mode == 'A':
                    if cap is None:
                        space += np.zeros(n_days)
                    else:
                        space += np.nansum(np.maximum(cap - sub_load, 0) * seg_dt, axis=1)
                elif mode in ('B', 'C'):
                    if rated_power is None or rated_power <= 0:
                        space += np.zeros(n_days)
                    else:
                        neg_load = np.maximum(-sub_load, 0)
                        # v2.3.16fix: 空间不再乘效率。
                        # 业务口径：空间就是「负荷曲线里还剩多少能量可搬」——
                        # 纯物理量，能搬多少就显示多少。效率是另一层的事，
                        # 在专业模式窗口里以 DOD（可自定义 50%~100%）引入，
                        # 作用于容量（可用容量 = 安装容量 × DOD），不作用于空间。
                        charge_space = np.nansum(np.minimum(rated_power, neg_load) * seg_dt, axis=1)
                        # v3.0fix: Mode B/C 充电同时受容量线约束
                        if cap and cap > 0:
                            cap_space = np.nansum(np.maximum(cap - sub_load, 0) * seg_dt, axis=1)
                            charge_space = np.minimum(charge_space, cap_space)
                        space += charge_space
                else:
                    space += np.zeros(n_days)
            elif seg['type'] in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
                pos_sub_load = np.maximum(sub_load, 0)
                if mode == 'A':
                    if cap is None:
                        # v2.3.40：口径由用户明确——
                        # 放电空间 = 放电时段内「负荷曲线与 X 轴围成的面积」，
                        # 不依赖容量线。但无容量线时 Mode A 本身不成立
                        # （充电侧也是 0），保持两侧同时为 0。
                        space += np.zeros(n_days)
                    else:
                        # 原来写的是 np.minimum(pos_sub_load, cap)，
                        # 等于把「向下到 X 轴」改成「向下到容量线」，多封了一层顶。
                        # 实测：峰段负荷 100/300/800，容量线 300——
                        # 旧写法恒得 1187.5 kWh，与负荷完全无关；
                        # 按几何定义应为 412.5 / 1187.5 / 2962.5。
                        space += np.nansum(pos_sub_load * seg_dt, axis=1)
                elif mode in ('B', 'C'):
                    if rated_power is None or rated_power <= 0:
                        space += np.zeros(n_days)
                    else:
                        # 额定功率是物理功率上限，保留；
                        # 但容量线不限制放电——v2.3.40 去掉了原来的
                        # min(放电, Σ min(负荷, 容量线)) 那层约束。
                        discharge_space = np.nansum(np.minimum(rated_power, pos_sub_load) * seg_dt, axis=1)
                        space += discharge_space
                else:
                    space += np.zeros(n_days)
            else:
                # v2.3.1fix: 原为 else，非充非放的类型被当成放电段统计。
                # 与 Ultra 的 P-32 修复对齐：它既不属于充电也不属于放电。
                #
                # v2.3.9fix: 这个分支在当前枚举下不会执行——PeriodType 只有
                # charge / discharge（+两个标签别名），没有 flat；
                # _segment_periods 也不会把未配置时段填成平段。
                # 保留它是为了满足 N4「四个返回列表必须同长」，不是因为它能跑到。
                # 之前叫它「平段」，导致 C4 那次修复被误记成「平段不再占列」——
                # 实际修的是「非本方向的占位零不该显示成列」。
                space += np.zeros(n_days)

        # v3.2.5fix: 上面已用 nansum（一个 NaN 不再把整段归零）；这里只清掉残留 NaN，
        # 不再用 nan_to_num 把 ±inf 顺手变成巨大有限数。
        space = np.where(np.isnan(space), 0.0, space)
        # v2.3.1fix(N4): 四个列表必须同长（segs 与 labels 一一对应），
        # 原实现只向单侧追加，导致 charge/discharge 列表不等长，下游按索引取值错位。
        if seg['type'] in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL):
            charge_segments.append(space)
            charge_labels.append(seg['label'])
            discharge_segments.append(np.zeros(n_days))
            discharge_labels.append(seg['label'])
        elif seg['type'] in (PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL):
            discharge_segments.append(space)
            discharge_labels.append(seg['label'])
            charge_segments.append(np.zeros(n_days))
            charge_labels.append(seg['label'])
        else:
            charge_segments.append(np.zeros(n_days))
            discharge_segments.append(np.zeros(n_days))
            charge_labels.append(seg['label'])
            discharge_labels.append(seg['label'])

    return charge_segments, discharge_segments, charge_labels, discharge_labels
