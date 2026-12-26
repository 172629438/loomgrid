# LoomGrid 模块深度进化 · 批 5：plotting（曲线的绘制 / 字体 / 命名）

你是 LoomGrid Pro Max（PySide6+QML 的负荷曲线 + 储能分析平台）的资深工程师。
下面 4 个文件是仓库的绘图层（纯 matplotlib，禁止依赖 UI 框架；分层依赖由 tools/check_layering.py 校验）：
- plotting/curves.py   曲线绘制、拟合、降采样、单图任务
- plotting/fonts.py    中文字体探测与设置
- plotting/naming.py   文件名 / 标题生成与清洗（Windows 保留名、非法字符）
- plotting/__init__.py 包导出（只允许 __all__，不要在这里加逻辑）

仓库有 1349 条 pytest + e2e（9 + 8 场景）+ 对拍；改动必须保持公开签名/协议，不引入新依赖。

## 任务：全面深度进化这 4 个文件
逐维度找「真问题 + 可落地代码级改进」：
1. 正确性 / 边界（空数据、异常值、边界条件：空 Series、全 NaN、单点、重复时间戳、字体缺失、Windows 保留名…）
2. 性能（O(n²)、重复拷贝、重复构造、循环内重复计算）
3. 健壮性 / 错误信息（异常吞掉、静默失败、日志级别）
4. 可维护性

## 输出格式
每一条：
- 【编号】PLT-01 之类
- 【为什么】现状（文件名 + 函数 + 行号区间）
- 【改动】「旧代码 → 新代码」精确替换（旧文须与下文逐字一致、唯一）
- 【风险】改坏了测什么能兜住
最多 8 条，按价值/风险排序。不要重写整个文件、不要改公开签名、不要改 plotting/__init__.py 的导出集合。

---


## plotting/curves.py（550 行）

```python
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
import gc
import os
import threading

import matplotlib

# 服务端出图必须用无界面后端。
# 不设的话，uvicorn 的同步端点跑在线程池而非主线程，matplotlib 会警告
# 「Starting a Matplotlib GUI outside of the main thread」；换台机器或
# 后端解析顺序一变就可能挂或泄漏。
# 本模块只做 fig.savefig，不显示窗口，Agg 完全够用。
# 必须在 import pyplot 之前设置。
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np
log = logging.getLogger(__name__)
from matplotlib import patches as mpatches

from core.models import (
    ColorConst, CurveLabel, PeriodType, PlotOptions,
    DEFAULT_WEEKDAY_COLOR, DEFAULT_WEEKEND_COLOR, DEFAULT_HOLIDAY_COLOR,
    DEFAULT_WEEKEND_LINE_WIDTH, DEFAULT_HOLIDAY_LINE_WIDTH,
)
from core.timegrid import (
    _clean_plot, _expand_overnight, _get_day_type, _hour_x, _is_holiday_available,
)
from plotting.fonts import _get_cached_font, _setup_font
from plotting.naming import (
    MAX_FILENAME_ATTEMPTS, _sanitize_name, generate_default_title,
    generate_filename, parse_title_template,
)

__all__ = ["_draw_curves_core", "_plot_curves", "_plot_single_worker",
           "_compute_fits", "_downsample"]


WEEKEND_BG_ALPHA = 0.08


def _downsample(x, y, target=500):
    if len(x)<=target:
        return x,y
    idx = np.linspace(0,len(x)-1,target,dtype=int)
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
    pad = w // 2
    if pad > 0:
        yf = np.concatenate([np.full(pad, y[0]), y, np.full(pad, y[-1])])
    else:
        yf = y
    wts = ~np.isnan(yf)
    vals = np.where(wts, yf, 0.0)
    num = np.convolve(vals, np.ones(w), mode="valid")
    den = np.convolve(wts.astype(float), np.ones(w), mode="valid")
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(den > 0, num / den, np.nan)


def _compute_fits(x, y, types):
    res = {}
    avg = np.nanmean(y,axis=0)
    n = y.shape[1]
    try:
        from scipy import interpolate, ndimage
        SCIPY = True
    except ImportError:
        SCIPY = False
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
        w = min(5, n//4) if n>=5 else 2
        if w>=2:
            # v2.3.26：边界不再零填充，NaN 也不参与平均（见 _smooth_edge_safe）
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

    # 日负荷曲线
    if show_daily:
        too_many = n_dates > max_legend_dates and highlight_mode not in ('grouped', 'none')
        if highlight_mode == 'grouped':
            for i in range(n_dates):
                day_type = _get_day_type(dates[i], enable_holiday=_is_holiday_available())
                if day_type == 'holiday':
                    color = holiday_color
                elif day_type == 'weekend':
                    color = weekend_color
                else:
                    color = weekday_color
                lw = holiday_line_width if day_type == 'holiday' else (weekend_line_width if day_type == 'weekend' else 1.5)
                xp, yp = (_downsample(x, load_array[i], thresh) if n_times > thresh else (x, load_array[i]))
                ax.plot(xp, yp, color=color, alpha=0.6, lw=lw, zorder=10, label='_nolegend_')
        else:
            for i in range(n_dates):
                day_type = _get_day_type(dates[i], enable_holiday=(highlight_mode == 'holiday'))
                if highlight_mode != 'none':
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
                xp, yp = (_downsample(x, load_array[i], thresh) if n_times > thresh else (x, load_array[i]))
                ax.plot(xp, yp, label=label, color=color, alpha=0.75, lw=lw, zorder=10)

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

    # 平均曲线
    avg = np.nanmean(load_array, axis=0)
    if show_avg:
        xp, yp = (_downsample(x, avg, thresh) if n_times > thresh else (x, avg))
        ax.plot(xp, yp, label=CurveLabel.AVERAGE, color='black', ls='--', lw=2.0, zorder=20)

    # 当月最大需量
    if show_max_demand:
        max_val = np.nanmax(load_array) if load_array.size > 0 else 0
        if max_val > 0:
            ax.axhline(y=max_val, color='blue', ls='--', lw=2.0, label=f'{CurveLabel.MAX_DEMAND}({max_val:.2f})', zorder=25)

    # 拟合曲线
    if fit_types:
        for nm, (curve, lab) in _compute_fits(x, load_array, fit_types).items():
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
        lbls = [_clean_plot(f"{int(i // pp):02d}:00" if pp > 0 else f"{i}") for i in idxs]
        ax.set_xticks(idxs)
        ax.set_xticklabels(lbls, rotation=45, fontsize=9)
    else:
        # v2.3.26：time_labels 与数据点数不一致时（数据被截断、标签没截），
        # set_xticks(range(n)) 与 set_xticklabels(...) 长度不等会抛
        # ValueError: The number of FixedLocator locations (n) ... does not
        # match the number of labels (m)。实测 2 点数据 + 96 个标签就崩。
        # 按可用长度对齐，不一致时退回按索引生成。
        if len(time_labels) == n_times:
            ax.set_xticks(range(n_times))
            ax.set_xticklabels([_clean_plot(lb) for lb in time_labels],
                               rotation=45, fontsize=9)
        else:
            _n = min(n_times, len(time_labels)) if time_labels else 0
            if _n == n_times:
                ax.set_xticks(range(n_times))
                ax.set_xticklabels([_clean_plot(lb) for lb in time_labels[:_n]],
                                   rotation=45, fontsize=9)
            else:
                ax.set_xticks(range(n_times))
                ax.set_xticklabels(
                    [_clean_plot(f"{int(i // pp):02d}:00" if pp > 0 else f"{i}")
                     for i in range(n_times)],
                    rotation=45, fontsize=9)

    ax.grid(True, alpha=0.3)

    # 图例整理
    handles, labels = ax.get_legend_handles_labels()
    filtered_handles, filtered_labels = [], []
    for h, l in zip(handles, labels):
        if l == '_nolegend_':
            continue
        filtered_handles.append(h)
        filtered_labels.append(l)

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
            os.makedirs(os.path.dirname(outpath), exist_ok=True)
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
            gc.collect()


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
    os.makedirs(out_dir, exist_ok=True)
    outpath = os.path.join(out_dir, filename)

    try:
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
                        if os.path.exists(_p):
                            os.remove(_p)
                    except Exception:
                        pass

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


```

## plotting/fonts.py（166 行）

```python
# -*- coding: utf-8 -*-
"""中文字体探测与 matplotlib 字体设置。

本模块从 Fusion v2.3.9 单文件原样搬出，函数体一字未改。
搬移依据：`tools/analyze_deps.py --group plotting` 的依赖闭包切片。

字体回退链：_CJK_FONT_CANDIDATES 逐个尝试 → 关键词兜底 → DejaVu + 明确 warning。
这条链路 2026-10 的审查确认三层完整，搬移时勿改判定顺序。
"""
from __future__ import annotations

import logging
import os
import sys
import threading

import matplotlib.pyplot as plt
log = logging.getLogger(__name__)

# 字体管理器。原主程序在模块级用 try-import 引入，形如：
#     try: from matplotlib.font_manager import fontManager
#     except ImportError: sys.exit(1)
# 闭包分析器当时只扫顶层 Import、漏了 Try 里的 import（已修），
# 导致搬移后 _find_cjk_font 直接 NameError。
# 这里改为抛异常而非 sys.exit：plotting 是被 import 的库，不应该杀掉进程。
try:
    from matplotlib.font_manager import fontManager
except ImportError as _e:  # pragma: no cover
    raise ImportError("matplotlib 未安装，绘图功能不可用") from _e

__all__ = ["_find_cjk_font", "_get_cached_font", "_setup_font"],


_CJK_FONT_CANDIDATES = [
    # v2.3.22：自带的 OFL 开源字体，优先于系统商业字体
    "Noto Sans SC", "Noto Sans CJK SC",
    'SimHei', 'Microsoft YaHei', 'STHeiti', 'STSong', 'SimSun',
    'FangSong', 'KaiTi', 'YouYuan', 'NSimSun',
    'Noto Sans CJK SC', 'Noto Sans CJK TC', 'WenQuanYi Micro Hei',
    'WenQuanYi Zen Hei', 'Source Han Sans SC', 'Source Han Sans CN',
    'AR PL UMing CN', 'AR PL UKai CN', 'Droid Sans Fallback'
]


_FONT_LOCK = threading.Lock()
# 字体名缓存。原在主程序 L263，闭包分析器把 `global` 声明的变量当成局部变量、
# 漏算了它；实际搬移时报 NameError 才发现。缓存函数与字面常量必须同居。
_FONT_NAME = None
# v2.3.21：True 表示没找到中文字体，图表会显示方块。
# 主窗口启动后读这个标记，弹一次提示。
CJK_FONT_MISSING = False


def _font_dirs():
    """字体可能放的位置：程序目录 + 程序目录下的 fonts/ 子目录。

    v2.3.21：打包后程序目录是 exe 所在目录；源码运行时是仓库根。
    用户把字体文件丢进这两处之一，程序就能用上——不需要装到系统里。
    这对「没有管理员权限」「不想污染系统字体」的场景很实用。
    """
    if getattr(sys, "frozen", False):
        base = os.path.dirname(os.path.abspath(sys.executable))
    else:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    dirs = [base, os.path.join(base, "fonts")]
    # v2.3.22：仓库自带的开源字体在 assets/fonts/（源码运行时用）。
    # 打包时 pack_release 会把它复制到产物根的 fonts/，那一处已在上面覆盖。
    dirs.append(os.path.join(base, "assets", "fonts"))
    return dirs


def _register_local_fonts():
    """把程序目录里的字体文件注册给 matplotlib。

    返回注册成功的字体名列表。找不到文件不算错，返回空列表。
    """
    added = []
    for d in _font_dirs():
        if not os.path.isdir(d):
            continue
        try:
            for fn in os.listdir(d):
                if not fn.lower().endswith((".ttf", ".otf", ".ttc")):
                    continue
                fp = os.path.join(d, fn)
                try:
                    fontManager.addfont(fp)
                    added.append(fn)
                    log.info(f"已加载程序目录字体: {fp}")
                except Exception as e:
                    log.debug(f"字体加载失败 {fp}: {e}")
        except OSError:
            continue
    if added:
        # v2.3.22：**千万不要在这里调 fontManager.__init__()**。
        # 实测：addfont 把 ttflist 从 380 推到 381、Noto Sans SC 可查；
        # 再跑一行 __init__()，ttflist 变 386 但 Noto 没了——
        # __init__ 是整表重建（扫缓存+系统目录），会把 addfont 的丢掉。
        # 需要刷新时用 addfont，不要用 __init__。
        log.debug(f"已注册 {len(added)} 个本地字体，不重建索引")
    return added


def _find_cjk_font():
    """查找可用的中文字体。

    顺序：① 系统已安装的（fontManager.ttflist）
          ② 程序目录里放的字体文件（自动注册后重查）
    两处都没有才降级成 DejaVu Sans 并打标记，由主窗口提示用户。
    """
    try:
        fontManager.__init__()
    except Exception:
        log.debug("fontManager 初始化异常，继续尝试查找字体。", exc_info=True)

    # v2.3.22：**先注册自带字体再用**。
    # 原来顺序反过来——系统里只要有中文字体就直接返回，自带的 Noto Sans SC
    # 永远没机会。后果是同一份数据在不同人电脑上图里的字宽不一样（各系统
    # 字体不同），对照截图时会让人怀疑数据变了。
    # 自带字体保证存在、跨机器一致，所以优先。
    local = _register_local_fonts()

    name = _pick_from_installed()
    if name:
        if local:
            log.info(f"使用中文字体: {name}（本次已额外加载 {len(local)} 个自带字体）")
        else:
            log.info(f"使用系统中文字体: {name}")
        return name

    global CJK_FONT_MISSING
    CJK_FONT_MISSING = True
    log.warning("未找到任何中文字体！图表中文将显示为方框。"
                "把任意 .ttf/.otf 中文字体放到程序目录或程序目录的 fonts/ 下即可。")
    return 'DejaVu Sans'


def _pick_from_installed():
    """从已注册字体里按候选表挑一个中文字体，找不到返回 None。"""
    available = {f.name for f in fontManager.ttflist}
    for name in _CJK_FONT_CANDIDATES:
        if name in available:
            return name
    for f in fontManager.ttflist:
        if any(k in f.name.lower() for k in
               ['cjk', 'chinese', 'simhei', 'simsun', 'yahei', 'songti', 'hei', 'kai']):
            return f.name
    return None

def _get_cached_font():
    global _FONT_NAME
    if _FONT_NAME:
        return _FONT_NAME
    with _FONT_LOCK:
        if _FONT_NAME is None:
            _FONT_NAME = _find_cjk_font()
        return _FONT_NAME


def _setup_font():
    font_name = _get_cached_font()
    plt.rcParams['font.sans-serif'] = [font_name]
    plt.rcParams['axes.unicode_minus'] = False
    log.info(f"matplotlib 中文字体设置为: {font_name}")


```

## plotting/naming.py（81 行）

```python
# -*- coding: utf-8 -*-
"""文件名与标题生成、字符串清洗。

本模块从 Fusion v2.3.9 单文件原样搬出，函数体一字未改。

注意 _sanitize_name 的两层防护：
  1. _CLEAN_RE（控制字符）—— 来自 core.timegrid
  2. _PATH_ILLEGAL_CHARS_RE + Windows 保留设备名 —— 本模块内
两层都不能省：第一层防日志/报告被控制字符打断，第二层防写盘失败。
"""
from __future__ import annotations

import logging
import os
import re

log = logging.getLogger(__name__)

from core.timegrid import _CLEAN_RE, _clean_plot
from core.timegrid import _clean_series  # noqa: F401  （已归位到 core，此处保留兼容旧引用）

__all__ = ["_sanitize_name", "generate_filename",
           "generate_default_title", "parse_title_template"]


MAX_FILENAME_LEN = 50


MAX_FILENAME_ATTEMPTS = 1000


_PATH_ILLEGAL_CHARS_RE = re.compile(r'[<>:"/\\|?*]')


_PATH_DOT_RE = re.compile(r'\.{2,}')


_WINDOWS_RESERVED_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL',
    'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
    'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
}


def _sanitize_name(s, max_len=MAX_FILENAME_LEN):
    if not s:
        s = "未命名"
    s = _CLEAN_RE.sub('', str(s)).strip()
    s = _PATH_ILLEGAL_CHARS_RE.sub('_', s)
    s = _PATH_DOT_RE.sub('_', s)
    s = s.lstrip('.')
    if not s:
        s = "未命名"
    base, ext = os.path.splitext(s)
    if base.upper() in _WINDOWS_RESERVED_NAMES:
        s = base + '_' + ext
    return s[:max_len-3]+"..." if len(s) > max_len else s


def generate_filename(template, ctx, ext='.png'):
    raw = parse_title_template(template, ctx)
    return _sanitize_name(raw) + ext


def generate_default_title(ctx):
    parts = []
    if ctx.get('table_no'):
        parts.append(f"表号{ctx['table_no']}")
    if ctx.get('asset'):
        parts.append(str(ctx['asset']))
    parts.append(ctx.get('year_month',''))
    return '_'.join(parts)


def parse_title_template(template, ctx):
    for k,v in {'year_month':ctx.get('year_month',''),'table_no':ctx.get('table_no',''),
                'asset':ctx.get('asset',''),'sheet':ctx.get('sheet','')}.items():
        template = template.replace(f'{{{k}}}',str(v))
    return _clean_plot(template.strip())


```

## plotting/__init__.py（14 行）

```python
# -*- coding: utf-8 -*-
"""绘图层：允许依赖 matplotlib，不允许依赖 UI 框架。

分层规则见仓库根 AGENTS.md「分层依赖禁令」，用 tools/check_layering.py 校验。

模块划分：
    fonts.py   中文字体探测与设置
    naming.py  文件名 / 标题生成与清洗
    curves.py  曲线绘制、拟合、降采样、单图任务
"""
from __future__ import annotations

__all__ = ["fonts", "naming", "curves"]

```
