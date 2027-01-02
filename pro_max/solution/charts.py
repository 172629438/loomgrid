# -*- coding: utf-8 -*-
"""负荷曲线出图（独立于既有渲染栈；只借用 plotting.fonts 的 CJK 字体查找）。"""
from __future__ import annotations

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from datetime import datetime, timedelta  # noqa: E402

from .contracts import LoadProfile  # noqa: E402


def _font():
    try:
        from plotting.fonts import _get_cached_font
        return _get_cached_font()
    except Exception:
        return "Microsoft YaHei"


def _style(ax, title, ylabel="有功功率 (kW)", xlabel="时间"):
    ax.set_title(title, fontsize=13)
    ax.set_ylabel(ylabel)
    ax.set_xlabel(xlabel)
    ax.grid(True, linestyle=":", alpha=0.5)
    ax.axhline(0, color="#999999", linewidth=0.8)


def _save(fig, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def monthly_curves(profile: LoadProfile, out_dir: str) -> list[str]:
    """每月一张 15 分钟负荷曲线 PNG。返回文件路径列表。"""
    if not profile.time_labels:
        return []
    labels = [datetime.strptime(t, "%Y-%m-%d %H:%M") for t in profile.time_labels]
    ys = profile.load_array
    by_month: dict[str, list] = {}
    for t, v in zip(labels, ys):
        st = t - timedelta(minutes=profile.interval_min)
        by_month.setdefault(st.strftime("%Y-%m"), []).append((st, v))
    out: list[str] = []
    plt.rcParams["font.sans-serif"] = [_font()]
    plt.rcParams["axes.unicode_minus"] = False
    for month in sorted(by_month):
        pts = by_month[month]
        xs = [p[0] for p in pts]
        yy = [p[1] for p in pts]
        fig, ax = plt.subplots(figsize=(12, 3.6), dpi=110)
        ax.plot(xs, yy, linewidth=0.9, color="#2f6f4f")
        _style(ax, f"{month} 15分钟负荷曲线" + (f" · 表号 {profile.meter_no}" if profile.meter_no else ""))
        fig.autofmt_xdate(rotation=25)
        path = os.path.join(out_dir, f"{month}_负荷曲线.png")
        _save(fig, path)
        out.append(path)
    return out


def overview_curve(profile: LoadProfile, out_dir: str) -> str:
    """24 小时平均负荷（近 3 个月按月线）概览图（给向导首屏/预览）。"""
    if not profile.hourly24:
        return ""
    plt.rcParams["font.sans-serif"] = [_font()]
    plt.rcParams["axes.unicode_minus"] = False
    fig, ax = plt.subplots(figsize=(10, 4.2), dpi=110)
    months = sorted(profile.hourly24)
    for m in months[-3:]:
        vals = profile.hourly24[m]
        ax.plot(range(24), vals, label=m, linewidth=1.2)
    _style(ax, "24 小时平均负荷（近 3 个月）", xlabel="小时")
    ax.legend(fontsize=8)
    path = os.path.join(out_dir, "24小时平均负荷.png")
    _save(fig, path)
    return path


def pair_curves(profile: LoadProfile, out_dir: str) -> list[str]:
    """PPT 的 6 页负荷曲线：每页两个月（上下两个子图），共 6 张。"""
    if not profile.time_labels:
        return []
    labels = [datetime.strptime(t, "%Y-%m-%d %H:%M") for t in profile.time_labels]
    ys = profile.load_array
    by_month: dict[str, list] = {}
    for t, v in zip(labels, ys):
        st = t - timedelta(minutes=profile.interval_min)
        by_month.setdefault(st.strftime("%Y-%m"), []).append((st, v))
    months = sorted(by_month)
    plt.rcParams["font.sans-serif"] = [_font()]
    plt.rcParams["axes.unicode_minus"] = False
    out: list[str] = []
    for k in range(0, len(months), 2):
        pair = months[k:k + 2]
        fig, axes = plt.subplots(len(pair), 1, figsize=(12, 5.6), dpi=110)
        if len(pair) == 1:
            axes = [axes]
        for ax, m in zip(axes, pair):
            pts = by_month[m]
            ax.plot([p[0] for p in pts], [p[1] for p in pts], linewidth=0.9, color="#2f6f4f")
            _style(ax, f"{m} 15分钟负荷曲线" + (f" · 表号 {profile.meter_no}" if profile.meter_no else ""))
        fig.autofmt_xdate(rotation=20)
        path = os.path.join(out_dir, f"负荷曲线_{k // 2 + 1}_{'_'.join(pair)}.png")
        _save(fig, path)
        out.append(path)
    return out


def hourly_mean(profile: LoadProfile) -> list[float]:
    """全期 24 小时平均负荷（用区间起点的 hour）。"""
    from datetime import datetime as _dt, timedelta as _td
    acc = [0.0] * 24
    cnt = [0] * 24
    for t, v in zip(profile.time_labels, profile.load_array):
        h = (_dt.strptime(t, "%Y-%m-%d %H:%M") - _td(minutes=profile.interval_min)).hour
        acc[h] += v
        cnt[h] += 1
    return [round(a / c, 1) if c else 0.0 for a, c in zip(acc, cnt)]
