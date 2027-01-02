# -*- coding: utf-8 -*-
"""负荷曲线绘制、拟合、降采样与单图任务。

本模块从 Fusion v2.3.9 单文件原样搬出，函数体一字未改。
搬移依据：`tools/analyze_deps.py --group plotting` 实测闭包 22 符号 / 472 行。

这一块是本层唯一允许依赖 matplotlib 的地方（plotting/ 的职责就是出图）。
_draw_curves_core 208 行，2026-10 审查确认过以下边界，搬移勿动：
  n_times<2 抛 ValueError · 降采样阈值 500 · X 轴标签两种策略 · 图例过滤 _nolegend_
"""
from __future__ import annotations

import logging
import os
import threading

import matplotlib
import numpy as np

from core.models import (
    ColorConst, CurveLabel, PeriodType, PlotOptions,
    DEFAULT_WEEKDAY_COLOR, DEFAULT_WEEKEND_COLOR, DEFAULT_HOLIDAY_COLOR,
    DEFAULT_WEEKEND_LINE_WIDTH, DEFAULT_HOLIDAY_LINE_WIDTH,
)
from core.timegrid import (
    _clean_plot, _expand_overnight, _get_day_type, _hour_x, _is_holiday_available,
)
from plotting.naming import (
    MAX_FILENAME_ATTEMPTS, _sanitize_name, generate_default_title,
    generate_filename, parse_title_template,
)

# 服务端出图必须用无界面后端。
# 不设的话，uvicorn 的同步端点跑在线程池而非主线程，matplotlib 会警告
# 「Starting a Matplotlib GUI outside of the main thread」；换台机器或
# 后端解析顺序一变就可能挂或泄漏。
# 本模块只做 fig.savefig，不显示窗口，Agg 完全够用。
# 必须在 import pyplot 之前设置。
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import patches as mpatches  # noqa: E402
from plotting.fonts import _get_cached_font, _setup_font  # noqa: E402

log = logging.getLogger(__name__)

__all__ = ["_draw_curves_core", "_plot_curves", "_plot_single_worker",
           "_compute_fits", "_downsample"]


WEEKEND_BG_ALPHA = 0.08


def _downsample_indices(n, target):
    """生成等距采样索引；无需采样时返回 None。"""
    if n <= target:
        return None
    return np.linspace(0, n - 1, target, dtype=int)


def _downsample(x, y, target=500):
    idx = _downsample_indices(len(x), target)
    if idx is None:
        return x, y
    return x[idx], y[idx]


def _smooth_edge_safe(y, w):
    """移动平均，边界按最近值延展，NaN 不参与平均。

    v2.3.26：原来直接 `np.convolve(avg, np.ones(w)/w, mode='same')`。
    numpy 的 same 模式在边界外**补零**，于是首尾各 w//2 个点被稀释。
    实测（真实负荷恒为 500，w=5）：

        首=300.00  中=500.00  尾=300.00   首偏差 -200（-40%）

    用户看到的是「凌晨第一点突然很低、末点也很低」——那是假谷。

    另一条：avg 里只要有 1 个 NaN，convolve 会把它扩散成 w 个。
    用权重归一化（只对有效点求均值）就不会。
    """
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n == 0 or w < 2:
        return y.copy()
    # valid 卷积要求总填充量恰好为 w - 1，才能保证输出长度为 n。
    # 偶数窗口左侧多取一个点，与 numpy 的 same 对齐方向一致。
    left = w // 2
    right = w - 1 - left
    yf = np.pad(y, (left, right), mode="edge")

    wts = np.isfinite(yf)
    vals = np.where(wts, yf, 0.0)
    kernel = np.ones(w, dtype=float)
    num = np.convolve(vals, kernel, mode="valid")
    den = np.convolve(wts.astype(float), kernel, mode="valid")
    return np.divide(
        num, den,
        out=np.full_like(num, np.nan),
        where=den > 0,
    )


def _finite_column_mean(y):
    """按列统计有限值均值；无有效样本的列保留 NaN，不产生空切片告警。"""
    y = np.asarray(y)
    valid = np.isfinite(y)
    counts = np.count_nonzero(valid, axis=0)
    totals = np.sum(y, axis=0, dtype=np.float64, where=valid)
    return np.divide(
        totals, counts,
        out=np.full(totals.shape, np.nan, dtype=np.float64),
        where=counts > 0,
    )


def _compute_fits(x, y, types):
    if not types:
        return {}
    return _compute_fits_from_avg(x, _finite_column_mean(y), types)


def _compute_fits_from_avg(x, avg, types):
    """使用已计算的平均负荷拟合，避免重新扫描原始负荷矩阵。"""
    res = {}
    n = len(avg)

    SCIPY = False
    if 'gaussian' in types or 'spline' in types:
        try:
            from scipy import interpolate, ndimage
            SCIPY = True
        except ImportError:
            log.debug("scipy 未安装，部分拟合功能不可用。")
    if 'poly2' in types and n>=3:
        v = ~np.isnan(avg)
        if np.sum(v)>=3:
            try:
                c = np.polyfit(x[v],avg[v],2)
                res['poly2'] = (np.poly1d(c)(x),'二次拟合')
            except Exception:
                log.debug("二次拟合失败", exc_info=True)
    if 'poly3' in types and n>=4:
        v = ~np.isnan(avg)
        if np.sum(v)>=4:
            try:
                c = np.polyfit(x[v],avg[v],3)
                res['poly3'] = (np.poly1d(c)(x),'三次拟合')
            except Exception:
                log.debug("三次拟合失败", exc_info=True)
    if 'moving_avg' in types:
        w = max(2, min(5, n // 4))
        # 边界按最近值延展，非有限值不参与平均，输出长度始终与 x 一致。
        res['moving_avg'] = (_smooth_edge_safe(avg, w), f'移动平均({w})')
    if 'gaussian' in types and SCIPY:
        try:
            _g = np.array(avg, dtype=float)
            _nan = np.isnan(_g)
            if _nan.any() and not _nan.all():
                # 先把 NaN 用相邻有效值补上再平滑，避免整段被污染
                _idx = np.arange(len(_g))
                _g[_nan] = np.interp(_idx[_nan], _idx[~_nan], _g[~_nan])
            res['gaussian'] = (ndimage.gaussian_filter1d(_g, 1.0), '高斯平滑')
        except Exception:
            log.debug("高斯平滑失败", exc_info=True)
    if 'spline' in types and SCIPY and n>=4:
        v = ~np.isnan(avg)
        if np.sum(v)>=4:
            try:
                tck = interpolate.splrep(x[v],avg[v],s=len(x)*0.1)
                res['spline'] = (interpolate.splev(x,tck),'样条插值')
            except Exception:
                log.debug("样条插值失败", exc_info=True)
    return res


def _draw_curves_core(ax, dates, load_array, time_labels, title, opts=None, bill=None, periods=None):
    """
    在已有的 Axes 上绘制负荷曲线，不创建 Figure。
    支持暗色主题、异常值标记。
    """
    if opts is None:
        opts = {}
    show_daily = opts.get('show_daily', True)
    show_avg = opts.get('show_avg', True)
    show_max_demand = opts.get('show_max_demand', False)
    fit_types = opts.get('fit_types', [])
    highlight_mode = opts.get('highlight_mode', 'none')
    weekday_color = opts.get('weekday_color', DEFAULT_WEEKDAY_COLOR)
    weekend_color = opts.get('weekend_color', DEFAULT_WEEKEND_COLOR)
    holiday_color = opts.get('holiday_color', DEFAULT_HOLIDAY_COLOR)
    weekend_line_width = opts.get('weekend_line_width', DEFAULT_WEEKEND_LINE_WIDTH)
    holiday_line_width = opts.get('holiday_line_width', DEFAULT_HOLIDAY_LINE_WIDTH)
    show_weekend_bg = opts.get('show_weekend_bg', False)
    legend_position = opts.get('legend_position', 'right')
    mark_anomalies = opts.get('mark_anomalies', False)
    dark_theme = opts.get('dark_theme', False)
    max_legend_dates = 5

    n_dates, n_times = load_array.shape
    if n_times < 2:
        raise ValueError("时间点数量小于2，无法绘制有意义曲线")

    # 日期与负荷矩阵按位置对应，不能依赖 Series 的整数标签索引。
    if show_daily or (show_weekend_bg and highlight_mode != 'none'):
        dates = list(dates) if dates is not None else []
        if len(dates) < n_dates:
            raise ValueError(
                f"日期标签数量不足：负荷数据有{n_dates}行，"
                f"日期标签只有{len(dates)}个"
            )
        if len(dates) > n_dates:
            dates = dates[:n_dates]

    x = np.arange(n_times)
    pp = n_times / 24.0
    thresh = 500

    # 暗色主题
    if dark_theme:
        ax.set_facecolor('#2e2e2e')
        ax.tick_params(colors='white')
        ax.xaxis.label.set_color('white')
        ax.yaxis.label.set_color('white')
        ax.title.set_color('white')
        ax.spines['bottom'].set_color('white')
        ax.spines['top'].set_color('white')
        ax.spines['left'].set_color('white')
        ax.spines['right'].set_color('white')
        ax.grid(True, alpha=0.2, color='white')

    # 充放策略背景
    if periods:
        for p in _expand_overnight(periods):
            xs = _hour_x(p["start"], pp)
            xe = min(_hour_x(p["end"], pp), n_times - 1)
            color = ColorConst.CHARGE_BG if p["type"] in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL) else ColorConst.DISCHARGE_BG
            ax.axvspan(xs, xe, alpha=0.15, color=color, zorder=0)

    # 周末背景阴影
    if show_weekend_bg and highlight_mode != 'none':
        has_weekend = any(
            _get_day_type(d, enable_holiday=(highlight_mode in ('holiday','grouped'))) in ('weekend', 'holiday')
            for d in dates
        )
        if has_weekend:
            ax.axvspan(0, n_times - 1, alpha=WEEKEND_BG_ALPHA, color='gray', zorder=1)

    # 日负荷曲线：同一张图共享采样位置与 X 坐标。
    if show_daily:
        daily_idx = _downsample_indices(n_times, thresh)
        daily_x = x if daily_idx is None else x[daily_idx]
        too_many = n_dates > max_legend_dates and highlight_mode not in ('grouped', 'none')
        if highlight_mode == 'grouped':
            holiday_available = _is_holiday_available()
            for i in range(n_dates):
                day_type = _get_day_type(dates[i], enable_holiday=holiday_available)
                if day_type == 'holiday':
                    color = holiday_color
                elif day_type == 'weekend':
                    color = weekend_color
                else:
                    color = weekday_color
                lw = holiday_line_width if day_type == 'holiday' else (weekend_line_width if day_type == 'weekend' else 1.5)
                daily_y = load_array[i]
                if daily_idx is not None:
                    daily_y = daily_y[daily_idx]
                ax.plot(daily_x, daily_y, color=color, alpha=0.6, lw=lw, zorder=10, label='_nolegend_')
        else:
            for i in range(n_dates):
                if highlight_mode != 'none':
                    day_type = _get_day_type(dates[i], enable_holiday=(highlight_mode == 'holiday'))
                    if day_type == 'holiday':
                        color = holiday_color
                        lw = holiday_line_width
                    elif day_type == 'weekend':
                        color = weekend_color
                        lw = weekend_line_width
                    else:
                        color = weekday_color
                        lw = 1.5
                else:
                    color = plt.cm.tab10(i % 10)
                    lw = 1.5
                if too_many and highlight_mode != 'none':
                    label = '_nolegend_'
                else:
                    label = dates[i]
                daily_y = load_array[i]
                if daily_idx is not None:
                    daily_y = daily_y[daily_idx]
                ax.plot(daily_x, daily_y, label=label, color=color, alpha=0.75, lw=lw, zorder=10)

    # 异常数据标记
    anomaly_handle = None
    if mark_anomalies:
        for i in range(n_dates):
            y = load_array[i]
            mask = (y <= 0)
            if np.any(mask):
                ax.scatter(x[mask], y[mask], color='red', marker='x', s=30, zorder=50, label='_nolegend_')
                if anomaly_handle is None:
                    anomaly_handle = True

    # 平均曲线与所有拟合共享一份统计结果。
    if show_avg or fit_types:
        avg = _finite_column_mean(load_array)
    if show_avg:
        xp, yp = (_downsample(x, avg, thresh) if n_times > thresh else (x, avg))
        ax.plot(xp, yp, label=CurveLabel.AVERAGE, color='black', ls='--', lw=2.0, zorder=20)

    # 当月最大需量
    if show_max_demand:
        # initial=0 与原有“只绘制正最大需量”的规则一致。
        max_val = np.max(
            load_array,
            where=np.isfinite(load_array),
            initial=0,
        )
        if max_val > 0:
            ax.axhline(y=max_val, color='blue', ls='--', lw=2.0, label=f'{CurveLabel.MAX_DEMAND}({max_val:.2f})', zorder=25)

    # 拟合曲线
    if fit_types:
        for nm, (curve, lab) in _compute_fits_from_avg(x, avg, fit_types).items():
            xp, yp = (_downsample(x, curve, thresh) if n_times > thresh else (x, curve))
            ax.plot(xp, yp, label=lab, ls='-.', lw=2.0, zorder=20)

    # 计费容量线
    if bill and bill.get('type') == 'capacity' and bill.get('value'):
        ax.axhline(y=bill['value'], color='red', ls=':', lw=2.0, label=f'{CurveLabel.CAPACITY_LINE}({bill["value"]:.2f})', zorder=30)
    elif bill and bill.get('value') and not bill.get('type'):
        # v2.3.15fix: 传了 value 但漏传 type 时，容量线会静默不画——
        # 调用方以为标了，看图时才发现没有。不改行为（只认 capacity），但要说一声。
        log.warning("bill 传了 value=%s 但缺 type，容量线不会绘制（需 type='capacity'）",
                    bill.get('value'))

    # 坐标轴设置
    ax.set_title(_clean_plot(title), fontsize=16)
    ax.set_xlabel('时间', fontsize=12)
    ax.set_ylabel('负荷值', fontsize=12)

    if n_times >= 25:
        step = max(1, n_times // 24)
        idxs = list(range(0, n_times, step))
        # v3.2.31fix（F-PLOT-08）：非 24 整数倍点数时 int(i // pp) 会重复刻度 → 四舍五入 + 去重
        _idxs2, lbls, _seen = [], [], set()
        for i in idxs:
            lab = _clean_plot(f"{int(round(i / pp)) % 24:02d}:00" if pp > 0 else f"{i}")
            if lab in _seen:
                continue
            _seen.add(lab)
            _idxs2.append(i)
            lbls.append(lab)
        ax.set_xticks(_idxs2)
        ax.set_xticklabels(lbls, rotation=45, fontsize=9)
    else:
        # v2.3.26：time_labels 与数据点数不一致时（数据被截断、标签没截），
        # set_xticks(range(n)) 与 set_xticklabels(...) 长度不等会抛
        # ValueError: The number of FixedLocator locations (n) ... does not
        # match the number of labels (m)。实测 2 点数据 + 96 个标签就崩。
        # 按可用长度对齐，不一致时退回按索引生成。
        label_count = len(time_labels) if time_labels is not None else 0
        if label_count >= n_times:
            # 使用迭代顺序，兼容非默认索引的 Series 和 numpy 数组。
            labels = []
            for lb in time_labels:
                labels.append(_clean_plot(lb))
                if len(labels) == n_times:
                    break
        else:
            labels = [
                _clean_plot(f"{int(i // pp):02d}:00" if pp > 0 else f"{i}")
                for i in range(n_times)
            ]

        ax.set_xticks(range(n_times))
        ax.set_xticklabels(labels, rotation=45, fontsize=9)

    ax.grid(True, alpha=0.3)

    # 图例整理
    handles, labels = ax.get_legend_handles_labels()
    filtered_handles, filtered_labels = [], []
    for h, label in zip(handles, labels):
        if label == '_nolegend_':
            continue
        filtered_handles.append(h)
        filtered_labels.append(label)

    if show_daily and too_many and highlight_mode != 'none':
        filtered_handles.append(mpatches.Patch(color=weekday_color, alpha=0.75, label=f'每日曲线({n_dates}条)'))
        filtered_labels.append(f'每日曲线({n_dates}条)')

    if periods:
        # v2.3.26：这里原来传的是枚举成员本身，而 matplotlib 的 label= 走 __str__，
        # 于是图例上写的是「PeriodType.CHARGE_LABEL」而不是「充电(低谷)」。
        # PeriodType 是 str 子类，Qt 控件拿底层 str 值不会出问题，但
        # f-string / str() / matplotlib 都会走 Enum.__str__。
        # Ultra 版（L9444）早就用了 .value，Fusion 这边漏了。
        # 同一处还修了一件事：原来无条件列「充电」「放电」两个色块，
        # 而西藏丰水期那段政策原文写明「无高峰时段」——只有充电没有放电，
        # 图例里却两个都在，看图的人会去图里找不存在的放电段。
        _types = {p["type"] for p in _expand_overnight(periods)}
        _has_charge = bool(_types & {PeriodType.CHARGE, PeriodType.CHARGE_LABEL})
        _has_discharge = bool(_types & {PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL})
        if _has_charge:
            filtered_handles.append(mpatches.Patch(
                color=ColorConst.CHARGE_BG, alpha=0.3,
                label=PeriodType.CHARGE_LABEL.value))
            filtered_labels.append(PeriodType.CHARGE_LABEL.value)
        if _has_discharge:
            filtered_handles.append(mpatches.Patch(
                color=ColorConst.DISCHARGE_BG, alpha=0.3,
                label=PeriodType.DISCHARGE_LABEL.value))
            filtered_labels.append(PeriodType.DISCHARGE_LABEL.value)

    if highlight_mode == 'grouped':
        filtered_handles.extend([
            mpatches.Patch(color=weekday_color, alpha=0.6, label='工作日'),
            mpatches.Patch(color=weekend_color, alpha=0.6, label='周末'),
        ])
        filtered_labels.extend(['工作日', '周末'])
        if _is_holiday_available():
            filtered_handles.append(mpatches.Patch(color=holiday_color, alpha=0.6, label='节假日'))
            filtered_labels.append('节假日')
    elif highlight_mode == 'weekend':
        filtered_handles.extend([
            mpatches.Patch(color=weekday_color, alpha=0.6, label='工作日'),
            mpatches.Patch(color=weekend_color, alpha=0.6, label='周末')
        ])
        filtered_labels.extend(['工作日', '周末'])
    elif highlight_mode == 'holiday':
        filtered_handles.extend([
            mpatches.Patch(color=weekday_color, alpha=0.6, label='工作日'),
            mpatches.Patch(color=weekend_color, alpha=0.6, label='周末'),
            mpatches.Patch(color=holiday_color, alpha=0.6, label='节假日')
        ])
        filtered_labels.extend(['工作日', '周末', '节假日'])

    if show_weekend_bg and highlight_mode != 'none':
        filtered_handles.append(mpatches.Patch(color='gray', alpha=WEEKEND_BG_ALPHA, label='周末背景'))
        filtered_labels.append('周末背景')

    if mark_anomalies and anomaly_handle is not None:
        filtered_handles.append(
            mpatches.Patch(color='red', alpha=0.6, label='异常值(零/负)')
        )
        filtered_labels.append('异常值(零/负)')

    if filtered_handles or mark_anomalies:
        if legend_position == 'bottom':
            ax.legend(handles=filtered_handles, labels=filtered_labels, loc='upper center',
                      bbox_to_anchor=(0.5, -0.15), ncol=4, fontsize=9)
        else:
            ax.legend(handles=filtered_handles, labels=filtered_labels, bbox_to_anchor=(1.02, 1),
                      loc='upper left', fontsize=9)


def _plot_curves(dates, load, time_labels, title, outpath, opts=None, bill=None, periods=None, ctitle=None, cancel_event=None):
    """
    绘制负荷曲线图并保存到文件。返回 True 表示成功，False 表示取消，异常则抛出。
    支持 cancel_event 在耗时操作前检查。
    """
    with plt.rc_context({'font.sans-serif': [_get_cached_font()], 'axes.unicode_minus': False}):
        if opts is None:
            opts = {'show_daily': True, 'show_avg': True, 'fit_types': [], 'show_max_demand': False,
                    'highlight_mode': 'none', 'mark_anomalies': False, 'dark_theme': False}
        dark = opts.get('dark_theme', False)
        fig, ax = plt.subplots(figsize=(16, 8))
        if dark:
            fig.patch.set_facecolor('#1e1e1e')
            ax.set_facecolor('#2e2e2e')
        try:
            if cancel_event and cancel_event.is_set():
                plt.close(fig)
                return False
            _draw_curves_core(ax, dates, load, time_labels, ctitle or title, opts, bill, periods)
            fig.tight_layout()
            if cancel_event and cancel_event.is_set():
                plt.close(fig)
                return False
            parent_dir = os.path.dirname(outpath)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            if cancel_event and cancel_event.is_set():
                plt.close(fig)
                return False
            fig.savefig(outpath, dpi=200, bbox_inches='tight', format='png')
            return True
        except np.linalg.LinAlgError:
            raise RuntimeError("数据矩阵运算异常，可能包含无效值")
        except ValueError as e:
            raise RuntimeError(f"数据形状错误: {e}")
        except MemoryError:
            raise RuntimeError("绘图时内存不足，请减少数据量或关闭其他程序")
        except Exception as e:
            raise RuntimeError(f"绘图失败: {e}")
        finally:
            plt.close(fig)
            # sprint8：每张图一次 gc.collect() 是批量导出的主要重复开销（v0.6.1 去掉；
            # fig 已 close，循环引用由分代 GC 回收）


def _reserve_output_path(outpath):
    """原子占用一个输出路径，返回 (实际路径, 错误信息)。

    v2.3.9fix(P1-6): 原实现用 os.path.exists 判断后直接写，两个绘图进程会
    同时认为同名文件不存在，后写者覆盖先写者；两者还共用同一个 `.tmp`，
    一个进程的清理会把另一个的临时文件删掉。
    改为 O_CREAT|O_EXCL 原子占位：只有真正创建成功的进程使用该文件名，
    其余进程顺延到 `_1`、`_2`……
    """
    base, ext = os.path.splitext(outpath)
    for counter in range(1, MAX_FILENAME_ATTEMPTS + 1):
        try:
            fd = os.open(outpath, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            outpath = f"{base}_{counter}{ext}"
            continue
        except OSError as e:
            return None, f"无法创建输出文件: {outpath} ({e})"
        os.close(fd)
        return outpath, None
    return None, f"文件名冲突已达上限（{MAX_FILENAME_ATTEMPTS}次），无法生成: {outpath}"


def _plot_single_worker(data, title_template, filename_template,
                        output_dir, classify_by_asset, plot_options,
                        actual_billing, price_periods, actual_multiplier, progress_queue, cancel_event):
    # 准备阶段也必须遵守 worker 的 (成功标记, 路径或错误信息) 返回协议。
    outpath = output_dir
    try:
        if cancel_event and cancel_event.is_set():
            return False, "已取消"

        _setup_font()
        ctx = {
            'year_month': data.get('month_str', ''),
            'table_no': data.get('table_no', ''),
            'asset': data.get('asset', ''),
            'sheet': data.get('sheet', '')
        }
        title = parse_title_template(title_template, ctx) if title_template else generate_default_title(ctx)
        filename = generate_filename(filename_template, ctx)

        out_dir = output_dir
        if classify_by_asset:
            asset_name = _sanitize_name(data.get('asset', 'Other')) or 'Other'
            out_dir = os.path.join(out_dir, asset_name)

        outpath = os.path.join(out_dir, filename)
        os.makedirs(out_dir, exist_ok=True)

        load_array = np.array(data['load_array']) * actual_multiplier
        if load_array.ndim != 2:
            return False, "负荷数据不是二维数组，可能日期与时间点结构异常"
        if load_array.size == 0:
            return False, "负荷数据为空，无有效记录"

        month_str = data.get('month_str', '1')
        periods = []
        if isinstance(price_periods, dict):
            m = month_str.split('-')[1] if '-' in month_str else month_str
            try:
                month_int = int(m)
            except Exception:
                month_int = 1
            periods = price_periods.get(str(month_int), [])

        # 标准化 plot_options 为 PlotOptions 对象，提取字典
        if isinstance(plot_options, PlotOptions):
            opts_dict = plot_options.to_dict()
        elif isinstance(plot_options, dict):
            opts_dict = PlotOptions.from_dict(plot_options).to_dict()
        else:
            opts_dict = PlotOptions().to_dict()

        # v2.3.9fix(P1-6): 原子占位，避免两个绘图进程选中同一个文件名
        outpath, _reserve_err = _reserve_output_path(outpath)
        if _reserve_err:
            return False, _reserve_err
        # v2.3.9fix(P1-6): 临时文件名带进程/线程标识，两个 worker 不再共用同一个 .tmp
        tmp_path = f"{outpath}.{os.getpid()}.{threading.get_ident()}.tmp"
        _written = False
        try:
            # 传入取消事件，绘图函数内部会检查并返回 False
            success = _plot_curves(
                data.get('date_labels', []), load_array,
                data.get('time_labels', []), title, tmp_path,
                opts_dict, actual_billing, periods, cancel_event=cancel_event
            )
            if not success:
                return False, "已取消"
            os.replace(tmp_path, outpath)
            _written = True
        finally:
            if not _written:
                # 取消或失败：临时文件与占位空文件都清掉，不留 0 字节 png
                for _p in (tmp_path, outpath):
                    try:
                        os.remove(_p)
                    except FileNotFoundError:
                        # 文件尚未创建，或已由其他清理流程移除。
                        continue
                    except OSError:
                        # 不覆盖原始绘图错误，但必须留下残留文件的诊断信息。
                        log.warning("绘图失败后无法清理文件: %s", _p, exc_info=True)

        if progress_queue is not None:
            try:
                progress_queue.put(1)
            except (BrokenPipeError, EOFError, OSError):
                pass
        return True, outpath
    except RuntimeError as e:
        return False, str(e)
    except PermissionError:
        return False, f"写入权限被拒绝: {outpath}"
    except OSError as e:
        return False, f"磁盘写入错误: {str(e)}"
    except MemoryError:
        return False, "内存不足，请减少数据量或关闭其他程序"
    except Exception as e:
        log.error(f"绘图异常: {e}", exc_info=True)
        return False, f"绘图错误: {str(e)}"

