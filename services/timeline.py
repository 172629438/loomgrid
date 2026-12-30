# -*- coding: utf-8 -*-
"""时间分辨率归一：把所有月份插值到点数最多的那个粒度。

来源
----
搬自 Fusion 主程序 `ProfessionalWindow._unify_time_resolution`（v2.3.9 L4464）。

⚠️ 两份实现必须同步（2026-11 补记）
--------------------------------------
v2.3.23 主程序侧改过一次：区间外从 `left/right=nan` 改成「最近有效值填充」。
理由：那些 NaN 是「插值区间外」造成的**假缺失**，不是真数据缺失；
而 `compute_segmented_spaces` 用 `np.nansum`，NaN 被当 0——
落在那个区间的充放时段空间会算成 0，容量建议跟着偏小。

本文件当时没同步，还停在旧写法（docstring 也还写着「特意保留 NaN 语义」）。
**现在与主程序对齐**。以后改任一侧，两边一起改。

为什么放在 services/ 而不是继续留在 UI
--------------------------------------
三个消费者：V4 月度表、V4 每日表、V5 导出。
留在 UI 层意味着 WinUI 迁移时要在 C# 重写一遍——那是第三份实现。
"""
from __future__ import annotations

import logging

import numpy as np

from core.timegrid import INVALID_MINUTES, _parse_min

log = logging.getLogger(__name__)

__all__ = ["unify_time_resolution"]


def unify_time_resolution(monthly_data: dict, *, timestamp_position: str = "start",
                          sample_semantics: str = "interval_average",
                          step_minutes: float | None = None) -> dict:
    """按区间平均功率进行电量守恒重采样，原地修改并返回。

    v3.2.5fix: 原实现只判点数、用 np.interp 线性插值（不保电量守恒）。
    现在：比较真实时间轴；同点数也不同轴要重采样；区间重叠法保总量。

    K2：timestamp_position='end'（终点标记）时，先把标签回移一个采样周期再对齐；
    默认 'start' 完全走旧逻辑。
    """
    if not monthly_data:
        return monthly_data

    if timestamp_position == "end":
        from core.timegrid import normalize_samples

    def _axis(data):
        arr = np.asarray(data["load_array"], dtype=float)
        labels = list(data["time_labels"])

        if arr.ndim != 2 or arr.shape[1] != len(labels):
            raise ValueError("负荷数组与时间标签数量不一致")

        times = [_parse_min(t) for t in labels]
        minutes = np.asarray(times, dtype=float)

        # CORE-P2-2: 非法标签返回 INVALID_MINUTES=9999，是有限数，旧的
        # np.isfinite 判据放它过门（会被当成 166.65 小时）。必须显式判定。
        if any(int(m) == INVALID_MINUTES for m in times):
            raise ValueError("存在非法时间标签")
        if not np.isfinite(minutes).all():
            raise ValueError("存在非法时间标签")

        # 只转换局部副本。所有月份校验通过之前，不修改调用方数据。
        if timestamp_position == "end" and labels:
            shifted, _ = normalize_samples(
                times, times, sample_semantics=sample_semantics,
                timestamp_position="end", step_minutes=step_minutes,
            )
            labels = [
                "%02d:%02d" % divmod(int(round(m)) % 1440, 60)
                for m in shifted
            ]
            if len(labels) != arr.shape[1]:
                raise ValueError("时间标签归一后与负荷数组长度不一致")
            minutes = np.asarray(
                [_parse_min(t) for t in labels],
                dtype=float,
            )
            if any(int(m) == INVALID_MINUTES for m in minutes):
                raise ValueError("存在非法时间标签")
            if not np.isfinite(minutes).all():
                raise ValueError("存在非法时间标签")

        # 常规有序时间轴不需要排序；乱序时仍使用稳定排序。
        delta = np.diff(minutes)
        if np.any(delta < 0):
            order = np.argsort(minutes, kind="stable")
            minutes = minutes[order]
            labels = [labels[i] for i in order]
            arr = arr[:, order]
            delta = np.diff(minutes)
        else:
            # 保留原有返回矩阵与输入矩阵相互独立的行为。
            arr = arr.copy()

        if np.any(delta == 0):
            raise ValueError("时间标签存在重复时刻")

        # 标签语义是「区间起点」时，尾部的 24:00 只是日终点边界（没有以它为
        # 起点的区间），不能当成第 97 个采样点占一个间隔：去掉它，电量才守恒
        # （恒 100kW 的 00:00..24:00 表应折成 96 点 = 2400kWh，而不是 2425）。
        # 终点标记模式（end）的 24:00 已在上方回移成一个周期，不受影响。
        if timestamp_position != "end" and len(minutes) > 1 and minutes[-1] >= 1440.0:
            arr = arr[:, :-1]
            labels = labels[:-1]
            minutes = minutes[:-1]

        return arr, labels, minutes

    def _edges(minutes):
        # 标签作为区间起点，末区间沿用末个采样间隔。
        # 但 24:00 本身就是日终点（最后一个采样点代表边界，不是新间隔），
        # 再加一个间隔会把 97 点月电量多算 1 个间隔（+1/96，实测 2425 vs 2400）。
        # 此时最后补一个同值边缘 → 末列宽度为 0，不占电量。
        if minutes[-1] >= 1440.0:
            return np.r_[minutes, minutes[-1]]
        return np.r_[
            minutes,
            minutes[-1] + minutes[-1] - minutes[-2],
        ]

    axes = {}
    for month, data in monthly_data.items():
        try:
            axes[month] = _axis(data)
        except ValueError as exc:
            raise ValueError(f"月份 {month}：{exc}") from exc

    ref_month = max(axes, key=lambda m: len(axes[m][2]))
    _, ref_labels, ref_minutes = axes[ref_month]

    if len(ref_minutes) < 2:
        # 原实现即使不重采样，也会对终点标记执行标签转换。
        if timestamp_position == "end":
            for month, data in monthly_data.items():
                data["time_labels"] = list(axes[month][1])
        return monthly_data

    target = _edges(ref_minutes)
    target_widths = np.diff(target)

    for month, data in monthly_data.items():
        arr, labels, minutes = axes[month]

        # 同点数也必须比较实际时间轴。
        if np.array_equal(minutes, ref_minutes):
            data["load_array"] = arr
            data["time_labels"] = list(ref_labels)
            continue

        new_arr = np.full(
            (arr.shape[0], len(ref_minutes)),
            np.nan,
            dtype=float,
        )

        if len(minutes) == 1:
            new_arr[:] = arr[:, :1]

        elif len(minutes) >= 2:
            source = _edges(minutes)
            widths = np.diff(source)

            periodic = (
                np.isclose(source[-1] - source[0], 1440.0)
                and np.isclose(target[-1] - target[0], 1440.0)
            )

            if periodic:
                # 允许完整日之间存在采样相位差。
                periods, offset = np.divmod(
                    target - source[0], 1440.0
                )
                sample_at = source[0] + offset
            else:
                sample_at = np.clip(
                    target, source[0], source[-1]
                )

            for i, row in enumerate(arr):
                valid = np.isfinite(row)
                if not valid.any():
                    continue

                energy = np.r_[
                    0.0,
                    np.cumsum(np.where(valid, row, 0.0) * widths),
                ]
                missing = np.r_[
                    0.0,
                    np.cumsum((~valid) * widths),
                ]

                # 插值对象是累计电量，不是平均功率。
                e = np.interp(sample_at, source, energy)
                m = np.interp(sample_at, source, missing)

                if periodic:
                    e += periods * energy[-1]
                    m += periods * missing[-1]
                else:
                    # 兼容旧版：源区间外按最近有效功率延伸。
                    good = row[valid]
                    e += np.minimum(
                        target - source[0], 0.0
                    ) * good[0]
                    e += np.maximum(
                        target - source[-1], 0.0
                    ) * good[-1]

                positive = target_widths > 1e-9
                complete = (np.diff(m) <= 1e-9) & positive
                new_arr[i, complete] = (
                    np.diff(e)[complete]
                    / target_widths[complete]
                )
                if (~positive).any():
                    # 0 宽目标列（24:00 边界点）：不占区间电量，取周期回绕的
                    # 00:00 值（非周期网格取末个有效值），不留 NaN。
                    _good = row[valid]
                    fill = float(_good[0]) if periodic else float(_good[-1])
                    new_arr[i, ~positive] = fill

        data["load_array"] = new_arr
        data["time_labels"] = list(ref_labels)
        log.info(
            "月份 %s 已按区间电量统一为 %d 点",
            month, len(ref_labels),
        )

    return monthly_data
