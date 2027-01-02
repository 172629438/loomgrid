# -*- coding: utf-8 -*-
"""Pro Max 的唯一渲染源 —— Ultra v3.2.10 绘图栈（原样抽自 apps/负荷曲线批量生成Ultra.py）。

来源：`_draw_curves_core` / `_plot_curves` / `_plot_single_worker` 及其自由依赖（36 个函数 / 95 段）。
由 tools/extract_ultra_plot.py 生成（重跑可复现）。

2026-12-30 起：Pro Max 的导出、预览缩略图（imaging/render.py）、完整预览（render_worker）
与矢量导出全部走本模块的 `_draw_curves_core` —— 不再与 plotting.curves 形成两套渲染源。
"""
# ruff: noqa
from __future__ import annotations
from enum import Enum
from PySide6.QtWidgets import QApplication
import sys

import os

import re

import logging

import gc

import threading

import tempfile  # v2.27fix: _plot_curves使用tempfile.mkstemp

from datetime import datetime, time as dt_time, date, timedelta

from collections import OrderedDict, defaultdict, deque

import numpy as np

_plt = None

_mpl_lock = threading.Lock()

def _init_matplotlib():
    """线程安全的 matplotlib 延迟初始化,兼容旧代码中 plt/mpatches 引用.
    v2.15: 增加进程 PID 检测 - 每个子进程强制重新初始化,
    避免 ProcessPoolExecutor 中子进程共享父进程 rcParams 导致字体/backend 污染.
    v2.29: 全局变量 plt/mpatches/matplotlib 仅在本函数初始化后有效.
    所有新代码请使用 _get_plt()/_get_mpl()/_get_mpatches() 安全访问."""
    global _matplotlib, _plt, _mpatches, plt, mpatches, matplotlib  # [deprecated v2.28] 向后兼容旧引用,下个主版本移除,请改用 _get_plt()/_get_mpl()
    # 多进程安全:检测当前进程 PID,若与初始化时不同则强制重建
    _current_pid = os.getpid()
    with _mpl_lock:  # v2.23: PID判断移入锁内,防止多进程竞态
        if _plt is not None and getattr(_init_matplotlib, '_pid', None) != _current_pid:
            _matplotlib = _plt = _mpatches = None
    if _plt is None:
        with _mpl_lock:
            if _plt is None:
                import matplotlib as _mpl
                _mpl.use('Agg')
                import matplotlib.pyplot as _pyplt
                import matplotlib.patches as _mp
                _matplotlib = _mpl
                _plt = _pyplt
                _mpatches = _mp
                # 向后兼容旧引用(v2.23: 标记为deprecated,建议用 get_plt()/get_mpl())
                matplotlib = _mpl
                plt = _pyplt
                mpatches = _mp
                _plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Noto Sans CJK SC', 'DejaVu Sans']
                _plt.rcParams['axes.unicode_minus'] = False
                _init_matplotlib._pid = _current_pid

def _get_plt():
    """安全获取 pyplot 模块,自动触发延迟初始化"""
    _init_matplotlib()
    return _plt

from contextlib import contextmanager, suppress

from PySide6.QtGui import (
    QAction, QColor, QPixmap, QDragEnterEvent, QDropEvent,
    QBrush, QPen, QFont, QPainter, QPalette, QLinearGradient, QRadialGradient, QConicalGradient, QSyntaxHighlighter, QTextCharFormat,
    QPainterPath, QFontDatabase, QFontMetrics,
    QSurfaceFormat, QPolygon, QKeySequence  # v2.27fix: 全局导入
)

def get_font_metrics(app: QApplication | None = None):
    if app is None:
        app = QApplication.instance()
    if app:
        return QFontMetrics(app.font())
    return QFontMetrics(QFont())


def base_size(app: QApplication | None = None):
    fm = get_font_metrics(app)
    return max(fm.height() * 1.5, 24)  # 舒适统一的基础尺寸

def set_global_theme(theme: str):
    global _current_theme
    with _theme_lock:
        _current_theme = theme

_theme_lock = threading.Lock()  # v2.23: 主题变量线程安全锁（extract 漏带，2026-12-31 补回）
_current_theme = 'light'


def get_global_theme():
    with _theme_lock:
        return _current_theme

class DesignTokens:
    _qss_lock = threading.Lock()  # v2.23: QSS缓存线程安全锁
    _qss_cache: str = ""
    _qss_cache_key: tuple [object, ...] | None = None
    # ── 暖纸白 · Washi Ink v2(精炼浅色主题)──────────────────
    LIGHT = {
        'BG_MAIN': QColor("#F4F1EC"),        # 暖纸底(微调: 更柔和)
        'BG_PANEL': QColor("#FCFAF7"),       # 浅纸卡片
        'BG_CONTENT': QColor("#FFFFFF"),      # 纯白输入
        'BG_HEADER': QColor("#EDE9E2"),       # 略深纸色
        'BG_ACTIVITY': QColor("#E8E3DA"),     # 活动栏
        'BG_ACTIVITY_HOVER': QColor("#DDD7CC"),
        'BG_ACTIVITY_ACTIVE': QColor("#D6E8F5"),
        'BG_STEP_ACTIVE': QColor("#4A7FB5"),    # 墨蓝步骤
        'BG_STEP_PENDING': QColor("#D9D3C7"),
        'BG_STEP_DONE': QColor("#5A9E6F"),
        'TEXT_PRIMARY': QColor("#1E1A14"),     # 墨色(加深: 更易读)
        'TEXT_SECONDARY': QColor("#6E6558"),   # 淡墨
        'TEXT_DISABLED': QColor("#B8B2A8"),
        'BORDER': QColor("#D8D2C8"),           # 纸纹边框
        'BORDER_HOVER': QColor("#4A7FB5"),
        'BORDER_FOCUS': QColor("#4A7FB5"),
        'ACCENT': QColor("#5B8FB8"),          # v2.26: 柔和蓝
        'ACCENT_GRADIENT_END': QColor("#7BAED5"),
        'ACCENT_LIGHT': QColor("#EBF2F9"),
        'ACCENT_WARM': QColor("#C8815A"),
        'SUCCESS_COLOR': QColor("#5A9E6F"),
        'DANGER_COLOR': QColor("#C75B4A"),
        'BTN_BG': QColor("#FAF9F6"),  # v2.26: 微暖白
        'BTN_BG_HOVER': QColor("#F5F1EB"),
        'BTN_BG_PRESS': QColor("#EBE5DA"),
        'BTN_TEXT': QColor("#1E1A14"),
        'TABLE_ALT_BG': QColor("#F9F5F0"),
        'TABLE_HEADER_BG': QColor("#F0EBE3"),
        'PARTICLE_COLOR': QColor("#4A7FB5"),
        'DANGER_GRADIENT_END': QColor("#D57363"),  # v2.28: 手绘控件渐变终点
        'ACCENT_DARK': QColor("#4A7FB5"),           # v2.28: 进度条渐变深色端
        'PROGRESS_TRACK': QColor("#E0DBD0"),        # v2.28: 进度条轨道背景
        'SHADOW_CARD': (0, 2, 12, QColor(0, 0, 0, 6)),
        'SHADOW_BTN': (0, 1, 3, QColor(0, 0, 0, 8)),
        'RADIUS_CARD': 12,
        'RADIUS_BTN': 10,
        'RADIUS_INPUT': 10,
        'SPACING_XS': 4,
        'SPACING_SM': 8,
        'SPACING_MD': 16,
        'SPACING_LG': 24,
    }
    # ── Spectral Blueprint v2 · 深蓝仪器风(精炼深色主题)──────────────────
    DARK = {
        'BG_MAIN': QColor("#050C16"),
        'BG_PANEL': QColor("#0A1528"),
        'BG_CONTENT': QColor("#0D1C35"),
        'BG_HEADER': QColor("#102240"),
        'BG_ACTIVITY': QColor("#070E1C"),
        'BG_ACTIVITY_HOVER': QColor("#0E1C35"),
        'BG_ACTIVITY_ACTIVE': QColor("#132840"),
        'BG_STEP_ACTIVE': QColor("#5B9BD5"),
        'BG_STEP_PENDING': QColor("#1A2D4A"),
        'BG_STEP_DONE': QColor("#4DB8A0"),
        'TEXT_PRIMARY': QColor("#DDE4EE"),     # 提亮: 更好读
        'TEXT_SECONDARY': QColor("#8295A8"),
        'TEXT_DISABLED': QColor("#3D5068"),
        'BORDER': QColor("#1A3050"),
        'BORDER_HOVER': QColor("#5B9BD5"),
        'BORDER_FOCUS': QColor("#5B9BD5"),
        'ACCENT': QColor("#5B9BD5"),
        'ACCENT_GRADIENT_END': QColor("#85C8F0"),
        'ACCENT_LIGHT': QColor("#162D50"),
        'ACCENT_WARM': QColor("#E0A850"),
        'SUCCESS_COLOR': QColor("#4DB8A0"),
        'DANGER_COLOR': QColor("#E06C6C"),
        'BTN_BG': QColor("#112240"),
        'BTN_BG_HOVER': QColor("#183050"),
        'BTN_BG_PRESS': QColor("#0B1628"),
        'BTN_TEXT': QColor("#DDE4EE"),
        'TABLE_ALT_BG': QColor("#0D1E36"),
        'TABLE_HEADER_BG': QColor("#102540"),
        'PARTICLE_COLOR': QColor("#5B9BD5"),
        'DANGER_GRADIENT_END': QColor("#E88080"),  # v2.28: 手绘控件渐变终点
        'ACCENT_DARK': QColor("#3A6FA0"),           # v2.28: 进度条渐变深色端
        'PROGRESS_TRACK': QColor("#1A2D4A"),        # v2.28: 进度条轨道背景
        'SHADOW_CARD': (0, 2, 16, QColor(0, 0, 0, 100)),
        'SHADOW_BTN': (0, 1, 4, QColor(0, 0, 0, 80)),
        'RADIUS_CARD': 12,
        'RADIUS_BTN': 8,
        'RADIUS_INPUT': 8,
        'SPACING_XS': 4,
        'SPACING_SM': 8,
        'SPACING_MD': 16,
        'SPACING_LG': 24,
    }

    @classmethod
    def current_tokens(cls):
        return cls.DARK if get_global_theme() == 'dark' else cls.LIGHT

    @classmethod
    @classmethod
    def _qss_base(cls, tokens, bsize):
        radius_card = tokens['RADIUS_CARD']
        radius_btn = tokens['RADIUS_BTN']
        radius_input = tokens['RADIUS_INPUT']
        return f"""
        QMainWindow {{ background-color: {tokens['BG_MAIN'].name()}; }}
        QWidget {{
            font-size: 12px; color: {tokens['TEXT_PRIMARY'].name()};
            outline: none;
        }}
        QLineEdit {{
            border: 1px solid {tokens['BORDER'].name()};
            border-radius: {radius_input}px;
            padding: {bsize*0.12}px {bsize*0.2}px; background: {tokens['BG_CONTENT'].name()};
            color: {tokens['TEXT_PRIMARY'].name()}; selection-background-color: {tokens['ACCENT'].name()};
            min-height: {bsize*0.85}px;
        }}
        QLineEdit:focus {{ border-color: {tokens['BORDER_FOCUS'].name()}; }}
        QPushButton {{
            background: {tokens['BTN_BG'].name()}; color: {tokens['BTN_TEXT'].name()};
            border: none; border-radius: {radius_btn}px; padding: {bsize*0.1}px {bsize*0.4}px;
            min-height: {bsize*0.9}px;
        }}
        QPushButton:hover {{
            background: {tokens['BTN_BG_HOVER'].name()};
        }}
        QPushButton:focus {{
            background: {tokens['ACCENT_LIGHT'].name()};
        }}
        QPushButton:pressed {{ background: {tokens['BTN_BG_PRESS'].name()}; }}
        QPushButton:checked {{
            background: {tokens['ACCENT_LIGHT'].name()}; color: {tokens['ACCENT'].name()};
        }}
        QPushButton:disabled {{ color: {tokens['TEXT_DISABLED'].name()}; background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {tokens['BG_ACTIVITY'].name()}, stop:1 {tokens['BG_MAIN'].name()}); border: 1px solid {tokens['BORDER'].name()}; }}
        #start_btn:disabled {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {tokens['BG_ACTIVITY'].name()}, stop:1 {tokens['BG_HEADER'].name()}); color: {tokens['TEXT_DISABLED'].name()}; border: 1px solid {tokens['BORDER'].name()}; font-weight: normal; }}
        QPushButton#primary {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                           stop:0 {tokens['ACCENT'].name()}, stop:1 {tokens['ACCENT_GRADIENT_END'].name()});
            color: white; font-weight: bold;
            min-height: {bsize}px;
        }}
        QPushButton#primary:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {tokens['ACCENT'].name()}, stop:1 {tokens['ACCENT_GRADIENT_END'].name()}); }}
        QPushButton#danger {{
            background: {tokens['DANGER_COLOR'].name()}; color: white;
        }}
        QComboBox {{
            border: 1px solid {tokens['BORDER'].name()};
            border-radius: {radius_input}px;
            padding: {bsize*0.1}px {bsize*0.2}px;
            background: {tokens['BG_CONTENT'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            min-height: {bsize*0.85}px;
        }}
        QComboBox:hover {{ border-color: {tokens['BORDER_HOVER'].name()}; }}
        QComboBox:focus {{ border-color: {tokens['BORDER_FOCUS'].name()}; }}
        QComboBox::drop-down {{ border: none; width: 20px; }}
        QSpinBox, QDoubleSpinBox {{
            border: 1px solid {tokens['BORDER'].name()};
            border-radius: {radius_input}px;
            padding: {bsize*0.1}px {bsize*0.2}px;
            background: {tokens['BG_CONTENT'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            min-height: {bsize*0.85}px;
        }}
        QSpinBox:focus, QDoubleSpinBox:focus {{ border-color: {tokens['BORDER_FOCUS'].name()}; }}
        QProgressBar {{
            border: none; border-radius: {radius_input}px; background: {tokens['TABLE_ALT_BG'].name()};
            text-align: center; color: {tokens['TEXT_PRIMARY'].name()}; min-height: {bsize*0.65}px;
        }}
        QProgressBar::chunk {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                                        stop:0 {tokens['ACCENT'].name()}, stop:1 {tokens['ACCENT_GRADIENT_END'].name()});
            border-radius: {radius_input}px;
        }}
        QScrollBar:vertical {{
            border: none; background: transparent; width: 6px; margin: 0;
        }}
        QScrollBar::handle:vertical {{
            background: {tokens['BORDER'].name()}; border-radius: 3px; min-height: 20px;
        }}
        QScrollBar::handle:vertical:hover {{ background: {tokens['BORDER_HOVER'].name()}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar:horizontal {{
            border: none; background: transparent; height: 6px; margin: 0;
        }}
        QScrollBar::handle:horizontal {{
            background: {tokens['BORDER'].name()}; border-radius: 3px; min-width: 20px;
        }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
        QGroupBox {{
            border: 1px solid {tokens['BORDER'].name()}; border-radius: {radius_card}px;
            margin-top: {bsize*0.35}px; padding: {bsize*0.4}px {bsize*0.5}px {bsize*0.3}px {bsize*0.5}px;
            color: {tokens['TEXT_PRIMARY'].name()}; background: {tokens['BG_PANEL'].name()};
        }}
        QGroupBox::title {{
            subcontrol-origin: margin; left: {bsize*0.4}px; padding: 0 {bsize*0.15}px;
            color: {tokens['TEXT_SECONDARY'].name()}; font-size: 11px;
        }}
        """

    @classmethod
    def _qss_widgets(cls, tokens, bsize):
        radius_card = tokens['RADIUS_CARD']
        radius_btn = tokens['RADIUS_BTN']
        radius_input = tokens['RADIUS_INPUT']
        return f"""QListWidget {{
            border: 1px solid {tokens['BORDER'].name()}; border-radius: {radius_card}px;
            background: {tokens['BG_CONTENT'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            padding: 4px;
        }}
        QListWidget::item {{
            padding: {bsize*0.15}px {bsize*0.2}px; border-radius: {radius_input}px;
        }}
        QListWidget::item:selected {{
            background: {tokens['ACCENT_LIGHT'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
        }}
        QTableWidget {{
            gridline-color: {tokens['BORDER'].name()};
            background: {tokens['BG_CONTENT'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            alternate-background-color: {tokens['TABLE_ALT_BG'].name()};
            selection-background-color: {tokens['ACCENT_LIGHT'].name()};
            border: none; border-radius: {radius_card}px;
        }}
        QHeaderView::section {{
            background: {tokens['TABLE_HEADER_BG'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            border: none; border-bottom: 1px solid {tokens['BORDER'].name()}; padding: {bsize*0.12}px {bsize*0.2}px;
            font-size: 11px;
        }}
        QTableWidget::item:selected {{
            background: {tokens['ACCENT_LIGHT'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
        }}
        QTabWidget::pane {{ border: none; }}
        QTabBar::tab {{
            background: transparent; color: {tokens['TEXT_SECONDARY'].name()};
            border: none; padding: {bsize*0.15}px {bsize*0.35}px; margin-right: 2px;
            border-radius: {radius_btn}px; font-size: 11px;
        }}
        QTabBar::tab:selected {{
            background: {tokens['BG_CONTENT'].name()};
            color: {tokens['ACCENT'].name()};
        }}
        QToolTip {{
            background: {tokens['BG_PANEL'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            border: 1px solid {tokens['BORDER'].name()}; padding: {bsize*0.1}px; border-radius: {radius_input}px;
        }}
        QMenu {{
            background: {tokens['BG_CONTENT'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            border: none; border-radius: {radius_input}px; padding: 4px;
        }}
        QMenu::item:selected {{
            background: {tokens['BG_HEADER'].name()};
        }}
        QMenuBar {{
            background: {tokens['BG_MAIN'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            border-bottom: 1px solid {tokens['BORDER'].name()};
        }}
        QMenuBar::item:selected {{
            background: {tokens['BG_HEADER'].name()};
        }}
        QCheckBox, QRadioButton {{
            spacing: 10px;
        }}
        QCheckBox::indicator {{
            width: 16px; height: 16px;
        }}
        QLineEdit:disabled {{ background: {tokens['BG_ACTIVITY'].name()}; color: {tokens['TEXT_DISABLED'].name()}; }}
        QComboBox:disabled {{ background: {tokens['BG_ACTIVITY'].name()}; color: {tokens['TEXT_DISABLED'].name()}; }}
        QSpinBox:disabled, QDoubleSpinBox:disabled {{ background: {tokens['BG_ACTIVITY'].name()}; color: {tokens['TEXT_DISABLED'].name()}; }}
        QCheckBox:disabled, QRadioButton:disabled {{ color: {tokens['TEXT_DISABLED'].name()}; }}
        QToolBar {{
            background: {tokens['BG_PANEL'].name()};
            border-bottom: 1px solid {tokens['BORDER'].name()};
            spacing: 4px;
        }}
        QSplitter::handle {{
            background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                           stop:0 #FF6B6B, stop:0.25 #FFD93D, stop:0.5 #6BCB77, stop:0.75 #4D96FF, stop:1 #9B59B6);
            width: 4px; height: 4px;
            border-radius: 2px;
        }}
        QScrollArea {{ border: none; }}
        """


    @classmethod
    def _qss_components(cls, tokens, bsize):
        radius_card = tokens['RADIUS_CARD']
        radius_btn = tokens['RADIUS_BTN']
        radius_input = tokens['RADIUS_INPUT']
        return f"""/* ── 主操作按钮 ── */
        #start_btn {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                           stop:0 {tokens['ACCENT'].name()}, stop:1 {tokens['ACCENT_GRADIENT_END'].name()});
            color: white; font-weight: bold;
            border-radius: {radius_btn}px; padding: {bsize*0.12}px {bsize*0.5}px;
            min-height: {bsize}px;
        }}
        #start_btn:hover {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {tokens['ACCENT'].name()}, stop:1 {tokens['ACCENT_GRADIENT_END'].name()}); }}
        /* ── 活动栏导航 ── */
        #activityBar {{
            background: {tokens['BG_ACTIVITY'].name()}; border-right: 1px solid {tokens['BORDER'].name()};
        }}
        #activityBtn {{
            background: transparent; color: {tokens['TEXT_SECONDARY'].name()};
            border: none; border-radius: {radius_input}px;
            padding: {bsize*0.3}px {bsize*0.2}px;
            font-size: 11px;
        }}
        #activityBtn:hover {{ background: {tokens['BG_ACTIVITY_HOVER'].name()}; }}
        #activityBtn:checked, #activityBtn[active='true"] {{
            background: {tokens['BG_ACTIVITY_ACTIVE'].name()};
            color: {tokens['ACCENT'].name()};
            border-left: 2px solid {tokens['ACCENT'].name()};
        }}
        /* ── 卡片容器 ── */
        #cardWidget {{
            background: {tokens['BG_PANEL'].name()};
            border: 1px solid {tokens['BORDER'].name()};
            border-radius: {radius_card}px;
        }}
        /* ── 步骤指示器 ── */
        #stepDot {{
            border: none; border-radius: {bsize*0.35}px;
        }}
        /* ── 增强表格悬停 ── */
        QTableWidget::item:hover {{
            background: {tokens['ACCENT_LIGHT'].name()};
        }}
        /* ── 增强树控件 ── */
        QTreeWidget {{
            border: none; border-radius: {radius_card}px;
            background: {tokens['BG_CONTENT'].name()}; color: {tokens['TEXT_PRIMARY'].name()};
            outline: none;
        }}
        QTreeWidget::item {{
            padding: {bsize*0.15}px {bsize*0.2}px;
            border-radius: {radius_input}px;
        }}
        QTreeWidget::item:hover {{
            background: {tokens['ACCENT_LIGHT'].name()};
        }}
        QTreeWidget::item:selected {{
            background: {tokens['ACCENT'].name()}; color: white;
        }}
        /* ── 滑动面板动画 ── */
        #slidePanel {{
            background: {tokens['BG_PANEL'].name()}; border-radius: {radius_card}px;
        }}
        /* ── GSAP quickTo: 按钮 hover ── */
        QPushButton:!pressed:hover {{ background: {tokens['BTN_BG_HOVER'].name()}; }}
        /* ── 列表 hover 渐变 ── */
        QListWidget::item:hover {{ background: {tokens['ACCENT_LIGHT'].name()}; }}
        /* ── 菜单 polish ── */
        QMenu {{ border-radius: {radius_input}px; padding: 6px; }}
        QMenu::item {{ padding: 6px 24px; border-radius: 4px; }}
        QMenu::item:selected {{ background: {tokens['ACCENT_LIGHT'].name()}; }}
        QMenu::separator {{ height: 1px; background: {tokens['BORDER'].name()}; margin: 4px 8px; }}
        """

    @classmethod
    def generate_qss(cls, app: QApplication | None = None):
        # QSS 缓存:同一主题避免重复生成(v2.23: 加锁防竞态)
        cache_key = (get_global_theme(), app.objectName() if app and app.objectName() else (id(app) if app else None))
        with cls._qss_lock:
            if hasattr(cls, '_qss_cache') and cls._qss_cache_key == cache_key:
                return cls._qss_cache
        tokens = cls.current_tokens()
        bsize = base_size(app)
        result = (cls._qss_base(tokens, bsize) + cls._qss_widgets(tokens, bsize)
                   + cls._qss_components(tokens, bsize))
        # 缓存结果,避免重复字符串拼接(>50KB QSS)
        with cls._qss_lock:
            cls._qss_cache = result
            cls._qss_cache_key = cache_key
            return result

COLORBLIND_SAFE_PALETTE = [
    '#0072B2',  # 蓝
    '#E69F00',  # 橙
    '#009E73',  # 青绿
    '#F0E442',  # 黄
    '#56B4E9',  # 天蓝
    '#D55E00',  # 朱红
    '#CC79A7',  # 紫粉
    '#000000',  # 黑
    '#999999',  # 灰
    '#F5A623',  # 琥珀
]

INVALID_MINUTES = 9999

MAX_FILENAME_LEN = 50

RENDER_DPI = 200               # v2.28: 渲染DPI(预览+导出统一,不妥协质量)

EXPORT_DPI = RENDER_DPI         # v2.28fix: 别名,指向RENDER_DPI确保一致性

EXPORT_FIGSIZE = (16, 8)       # 导出渲染画布尺寸

WINDOW_MINUTES_DEFAULT = 15    # 滑动窗口默认值(分钟)

MINUTES_PER_HOUR = 60

MINUTES_PER_DAY = 1440

TIME_CACHE_MAXSIZE = 20000

DEFAULT_WEEKDAY_COLOR = '#1E88E5'

DEFAULT_WEEKEND_COLOR = '#F0A040'

DEFAULT_HOLIDAY_COLOR = '#E53935'

DEFAULT_WEEKEND_LINE_WIDTH = 1.8

DEFAULT_HOLIDAY_LINE_WIDTH = 2.0

WEEKEND_BG_ALPHA = 0.05

class PeriodType(str, Enum):
    CHARGE = 'charge'
    DISCHARGE = 'discharge'
    CHARGE_LABEL = '充电(低谷)'
    DISCHARGE_LABEL = '放电(高峰)'

class CurveLabel(str, Enum):
    """v2.29: 曲线标签枚举,继承str以保持向后兼容"""
    AVERAGE = '平均负荷'
    MAX_DEMAND = '当月最大需量'
    CAPACITY_LINE = '容量线'

class ColorConst(str, Enum):
    """v2.29: 颜色常量枚举,继承str以保持向后兼容"""
    CHARGE_BG = '#E8F5E9'
    DISCHARGE_BG = '#FFEBEE'
    CUSTOM_PARAM_BG = '#E8F0F7'
    READY_BG = '#E8F5E9'
    READY_FG = '#4A7C59'
    DISCHARGE_BG_ITEM = '#FFEBEE'
    DISCHARGE_FG = '#C0392B'
    HIGHLIGHT_BG = '#FFF9C4'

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

_ERROR_TRANSLATION = {
    "MemoryError": "系统内存不足,请关闭其他程序或减少同时处理的文件数量",
    "PermissionError": "文件写入权限不足,请更换输出目录(如桌面)或检查文件是否被其他程序占用",
    "FileNotFoundError": "文件未找到,请检查路径是否正确",
    "UnicodeDecodeError": "文件编码错误,请尝试切换编码格式(设置→CSV编码)",
    "IndexError": "数据索引越界,可能日期与时间点数量不匹配.请检查: ①日期列格式 ②时间列数量",
    "TypeError": "数据类型错误,请检查负荷列是否包含非数值文本",
    "OSError": "系统I/O错误,可能磁盘已满、路径无效或文件被占用",
    "BrokenPipeError": "多进程通信中断,请减少并行度(设置→绘图进程数→1)后重试",
    "RuntimeError": "运行时错误:{msg}",
    "BrokenProcessPool": "渲染工作进程意外退出,已自动重建.如反复出现请减少并行度",
    "ValueError": "数据值异常: {msg}",
    "KeyError": "缺失必需的配置项,请重新进行列映射",
    "NotImplementedError": "该功能在当前模式下不可用,请切换引擎模式",
    "ConnectionRefusedError": "多进程连接被拒绝,请关闭防火墙或安全软件后重试",
}

def _translate_error(exc_type, exc_msg):
    str_type = str(exc_type)
    # v2.23: KeyError精确处理优先--提取缺失列名,比通用模板更友好
    if "KeyError" in str_type:
        match = re.search(r"'([^']*)'", str(exc_msg))
        if match:
            return f'未找到列"{match.group(1)}",请检查列名是否存在多余空格或全角字符'
        return "未找到所需列,请检查列名是否有多余空格或全角符号"
    for tech, template in _ERROR_TRANSLATION.items():
        if tech in str_type:
            if tech == "RuntimeError":
                return template.replace("{msg}", str(exc_msg))
            return template
    if "could not convert" in str(exc_msg).lower():
        return "数据格式错误:无法将文本转换为数值,请检查数据中是否包含非数字字符(如'--'或'N/A')"
    if "cannot reindex" in str(exc_msg).lower():
        return "数据索引不匹配,可能是日期或时间列存在重复值.请检查: ①是否有重复日期 ②资产号是否混用"
    if "no numeric data" in str(exc_msg).lower():
        return "未找到可绘制的数值数据,请检查负荷列是否正确映射"
    if "broadcast" in str(exc_msg).lower():
        return "数据维度不匹配:可能多月份时间点数不同.请检查每个月份的时间列数量是否一致"
    if "shapes" in str(exc_msg).lower():
        return f"数据形状不匹配.请确认: ①所有月份时间点数一致 ②日期与数据行数对应.详情: {exc_msg}"
    if "permission" in str(exc_msg).lower():
        return "文件访问被拒绝,请更换输出目录到桌面或文档文件夹"
    return f"发生错误:{exc_msg}"

class LRUCache:
    """线程安全 LRU 缓存,含命中率统计"""
    __slots__ = ('cache', 'maxsize', '_lock', 'hits', 'misses', 'evictions')
    def __init__(self, maxsize=20000):
        self.cache = OrderedDict()
        self.maxsize = maxsize
        self._lock = threading.RLock()
        self.hits = 0
        self.misses = 0
        self.evictions = 0
    def get(self, key):
        with self._lock:
            if key in self.cache:
                self.cache.move_to_end(key)
                self.hits += 1
                return self.cache[key]
            self.misses += 1
            return None
    def put(self, key, value):
        with self._lock:
            # v2.23: 重复key先更新热key顺序,防止高频热key被误驱逐
            if key in self.cache:
                self.cache.move_to_end(key)
            self.cache[key] = value
            while len(self.cache) > self.maxsize:
                self.cache.popitem(last=False)
                self.evictions += 1
    def clear(self):
        with self._lock:
            self.cache.clear()
    @property
    def hit_rate(self):
        total = self.hits + self.misses
        return self.hits / total if total else 0.0
    def stats(self):
        return {'size': len(self.cache), 'maxsize': self.maxsize,
                'hits': self.hits, 'misses': self.misses, 'evictions': self.evictions,
                'hit_rate': f'{self.hit_rate:.1%}'}

TIME_CACHE = LRUCache(maxsize=TIME_CACHE_MAXSIZE)

_CLEAN_RE = re.compile(r'[\x00-\x1f\x7f]')

_TIME_HHMM_RE = re.compile(r'(\d{1,2}:\d{2})')

_TIME_T_SLOT_RE = re.compile(r'[TtPp](\d{1,2})')

_PATH_ILLEGAL_CHARS_RE = re.compile(r'[<>:"/\\|?*]')

_PATH_DOT_RE = re.compile(r'\.{2,}')

_RE_AMPM = re.compile(r'(\d{1,2}):(\d{2})(?:\s*)(AM|PM|am|pm)', re.IGNORECASE)

_RE_DIGITS_ALL = re.compile(r'\d+')

_RE_TIME_CN_COLON = re.compile(r'^(\d{1,2})\s*[时点](?:钟)?$')

_RE_TIME_CN_HM = re.compile(r'^(\d{1,2})\s*时\s*(\d{1,2})\s*分$')

_RE_TIME_COLON_SUFFIX = re.compile(r'^(\d{1,2})[:：](\d{2})(?:\s*[时分秒])?$')

_WINDOWS_RESERVED_NAMES = {
    'CON', 'PRN', 'AUX', 'NUL',
    'COM1', 'COM2', 'COM3', 'COM4', 'COM5', 'COM6', 'COM7', 'COM8', 'COM9',
    'LPT1', 'LPT2', 'LPT3', 'LPT4', 'LPT5', 'LPT6', 'LPT7', 'LPT8', 'LPT9'
}

def _clean_plot(s):
    return _CLEAN_RE.sub('', str(s)) if isinstance(s, str) else str(s)

_FULLWIDTH_TRANS_TABLE = str.maketrans(
    '０１２３４５６７８９：，　',
    '0123456789:, '
)

def _normalize_time_key(key: str) -> str:
    """合并全角转换+时间列规范化,一次字符串遍历 (OPT: 1.2 times faster than two-pass)"""
    k = key.strip()
    k = k.translate(_FULLWIDTH_TRANS_TABLE)
    m = _RE_TIME_CN_COLON.match(k)
    if m:
        return f"{int(m.group(1))}:00"
    m = _RE_TIME_CN_HM.match(k)
    if m:
        return f"{int(m.group(1))}:{int(m.group(2)):02d}"
    # v2.23: 补充"X点Y分"格式匹配
    _pt_match = re.match(r'^(\d{1,2})\s*点\s*(\d{1,2})\s*分$', k)
    if _pt_match:
        return f"{int(_pt_match.group(1))}:{int(_pt_match.group(2)):02d}"
    m = _RE_TIME_COLON_SUFFIX.match(k)
    if m:
        return f"{m.group(1)}:{m.group(2)}"
    return k

_HOLIDAY_AVAILABLE = False

_HOLIDAY_LOCK = threading.Lock()

try:
    from chinese_calendar import is_holiday, is_workday
    with _HOLIDAY_LOCK:
        _HOLIDAY_AVAILABLE = True
except ImportError:
    pass  # chinese_calendar 未安装,静默降级

def _is_holiday_available():
    with _HOLIDAY_LOCK:
        return _HOLIDAY_AVAILABLE

_HHMM_RE_CACHED = re.compile(r'^(\d{1,2}):(\d{2})$')

def _parse_min(t) -> int:
    """解析时间点为分钟数。
    解析优先级(6条路径,由上至下):
      PATH-1 datetime.time 对象 → 直接取 hour*60+minute
      PATH-2 ASCII HH:MM → str.split(':') 快速路径(覆盖95%+)
      PATH-3 全角/中文格式 → _normalize_time_key 归一化后 regex
      PATH-4 浮点数(0~24) → 小数转分钟
      PATH-5 AM/PM 格式 → 正则+12h制转换
      PATH-6 T/P 槽位格式 → T1=00:00, T96=23:45
    
    注意: Settlement模块有独立的 _parse_min_stl() 简化版,仅支持 HH:MM.
    如需修改时间解析逻辑,请确保两处保持行为一致."""
    # ═══ PATH-1: datetime.time 对象 ═══
    if isinstance(t, dt_time):
        minutes = t.hour * MINUTES_PER_HOUR + t.minute
        TIME_CACHE.put(str(t), (minutes, f"{t.hour:02d}:{t.minute:02d}"))
        return minutes
    key = str(t).strip()
    # ═══ PATH-2: ASCII HH:MM 纯 Python str.split(覆盖95%+调用) ═══
    if key.isascii():
        parts = key.split(':')
        if len(parts) == 2:
            try:
                h, minute = int(parts[0]), int(parts[1])
                if h == 24 and minute == 0:
                    return MINUTES_PER_DAY
                if 0 <= h < 24 and 0 <= minute < 60:
                    return h * MINUTES_PER_HOUR + minute
            except ValueError:
                pass
    # ═══ PATH-3: SLOW PATH 全角转半角+时间列规范化 ═══
    key = _normalize_time_key(key)
    # 快速路径:标准 HH:MM 格式直接解析
    m = _HHMM_RE_CACHED.match(key)
    if m:
        h, minute = int(m.group(1)), int(m.group(2))
        if h == 24 and minute == 0:
            minutes, lbl = MINUTES_PER_DAY, '24:00'
        elif 0 <= h < 24 and 0 <= minute < 60:
            minutes, lbl = h * MINUTES_PER_HOUR + minute, key
        else:
            minutes, lbl = INVALID_MINUTES, key
        TIME_CACHE.put(key, (minutes, lbl))
        return minutes
    # 缓存查询
    cached = TIME_CACHE.get(key)
    if cached is not None:
        return cached[0]
    if key == '24:00':
        TIME_CACHE.put(key, (MINUTES_PER_DAY, '24:00'))
        return MINUTES_PER_DAY
    # ═══ PATH-4: 浮点数格式(如14.5=14:30) ═══
    try:
        val = float(key)
        if 0 <= val <= 24:
            h = int(val)
            mins = int(round((val - h) * 60))
            if h == 24:
                minutes, lbl = MINUTES_PER_DAY, '24:00'
            else:
                minutes, lbl = h * MINUTES_PER_HOUR + mins, f"{h:02d}:{mins:02d}"
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes
        TIME_CACHE.put(key, (INVALID_MINUTES, key))
        return INVALID_MINUTES
    except ValueError:
        pass
    # ═══ PATH-5: AM/PM 格式 ═══
    amp_match = _RE_AMPM.search(key)
    if amp_match:
        h = int(amp_match.group(1))
        m_val = int(amp_match.group(2))
        is_pm = amp_match.group(3).upper() == 'PM'
        if is_pm and h != 12:
            h += 12
        elif not is_pm and h == 12:
            h = 0
        if 0 <= h < 24 and 0 <= m_val < 60:
            minutes = h * MINUTES_PER_HOUR + m_val
            TIME_CACHE.put(key, (minutes, f"{h:02d}:{m_val:02d}"))
            return minutes
    # v2.28fix: 负号前缀保护——防止"-1:00"被_TiME_HHMM_RE误匹配为"1:00"
    if key.startswith('-'):
        TIME_CACHE.put(key, (INVALID_MINUTES, key))
        return INVALID_MINUTES
    # HH:MM 含其他字符
    time_match = _TIME_HHMM_RE.search(key)
    if time_match:
        parts = time_match.group(1).split(':')
        try:
            h, m_val = int(parts[0]), int(parts[1])
            if h == 24:
                minutes, lbl = MINUTES_PER_DAY, '24:00'
            else:
                minutes, lbl = h * MINUTES_PER_HOUR + m_val, f"{h:02d}:{m_val:02d}"
            TIME_CACHE.put(key, (minutes, lbl))
            return minutes
        except (ValueError, IndexError):
            pass
    # T/P 槽位格式
    # ═══ PATH-6: T/P 槽位格式(T1=00:00..T96=23:45) ═══
    slot_match = _TIME_T_SLOT_RE.fullmatch(key)
    if slot_match:
        try:
            slot = int(slot_match.group(1))
            if 1 <= slot <= 96:
                minutes = (slot - 1) * 15
                lbl = f"{minutes // MINUTES_PER_HOUR:02d}:{minutes % MINUTES_PER_HOUR:02d}"
                TIME_CACHE.put(key, (minutes, lbl))
                return minutes
        except ValueError:
            pass
    TIME_CACHE.put(key, (INVALID_MINUTES, key))
    return INVALID_MINUTES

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

def _to_hour(v):
    """v3.2fix(P-30) / v3.2.31fix: 时段端点转小时数——委托 algorithms._common._to_hour。
    原本地副本忽略「下午/晚上」前缀、丢秒、「8点30分」→0.0，与 algorithms 层漂移。"""
    try:
        from algorithms._common import _to_hour as _shared_to_hour
        return _shared_to_hour(v)
    except Exception:
        return 0.0

def _normalize_periods(periods):
    """v3.2fix(P-30/P-32): 时段格式与类型词汇表归一化。

    格式三态（系统内并存）：
      ① dict  [{'start':8,'end':11,'type':'flat'}, ...]   ← 核心函数原本只吃这种
      ② 元组  [(8, 11, 'flat'), ...]
      ③ 字符串端点 [('08:00','11:00','flat'), ...]

    类型词表两套（同一个字段两种语义）：
      A. 充放电策略词表：charge / discharge / 充电(低谷) / 放电(高峰)
      B. 电价时段词表：valley / flat / peak / 低谷 / 高峰
    核心函数（_segment_periods / compute_*_spaces）只认 A，而省份电价库存 B。
    传 B 进去时充放判断恒假 → 充电空间和放电空间都是 0，不报错、静默算零。
    这里把 B 统一翻成 A（valley→charge, peak→discharge），flat 保留原样
    （平段既不属于充也不属于放，由下游显式跳过）。
    """
    if not periods:
        return []
    # v3.2.10: 分层季节格式 [((1,2,3), [(0,8,'valley'), ...]), ...] 是电价库的数据
    # 结构，本函数吃不了（原实现会静默 return [] → 静默算零）。现在明确报错。
    if (isinstance(periods, (tuple, list))
            and isinstance(periods[0], (tuple, list)) and len(periods[0]) >= 2
            and isinstance(periods[0][0], (tuple, list))
            and isinstance(periods[0][1], list)):
        raise ValueError(
            "分层(按月份分组)的时段格式不能直接传给算法层；"
            "请先按月份选出一套时段再展平为 [(start, end, type), ...]")
    out = []
    for p in periods:
        if isinstance(p, dict):
            s, e, t = p.get('start'), p.get('end'), p.get('type')
        elif isinstance(p, (list, tuple)) and len(p) >= 3:
            s, e, t = p[0], p[1], p[2]
        else:
            continue
        if t is None:
            continue
        out.append({'start': _to_hour(s), 'end': _to_hour(e), 'type': _canon_period_type(t)})
    return out

def _canon_period_type(t):
    """v3.2fix(P-32): 把一个时段类型词归一化到 PeriodType 词汇表。

    charge 系：charge / valley / deep_valley / 低谷 / 深谷 / 充电(低谷) / 充电
    discharge 系：discharge / peak / sharp_peak / 高峰 / 尖峰 / 放电(高峰) / 放电
    flat 及其他：保留原值（平段不参与充放，由下游跳过）
    """
    if t is None:
        return None
    s = str(t).strip()
    low = s.lower()
    if low in ('charge', 'valley', 'deep_valley') or s in ('低谷', '深谷', '充电', '充电(低谷)'):
        return PeriodType.CHARGE.value
    if low in ('discharge', 'peak', 'sharp_peak') or s in ('高峰', '尖峰', '放电', '放电(高峰)'):
        return PeriodType.DISCHARGE.value
    return t

def _expand_overnight(periods):
    periods = _normalize_periods(periods)
    res = []
    for p in periods:
        s, e, t = p["start"], p["end"], p["type"]
        if e < s:
            res.append({"start":s, "end":24.0, "type":t})
            res.append({"start":0.0, "end":e, "type":t})
        else:
            res.append({"start":s, "end":e, "type":t})
    return res

def _hour_x(h, pp):
    return h*pp

def _smooth_edge_safe(y, w):
    """移动平均：边界按最近值延展，NaN 不参与平均（与 plotting.curves._smooth_edge_safe 同款）。

    v3.2.31fix（F-PLOT-09）：原 `np.convolve(avg, ones(w)/w, mode='same')` 边界补零稀释
    （首尾 w//2 点偏低）且一个 NaN 扩散 w 点。"""
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n == 0 or w < 2:
        return y.copy()
    left = w // 2
    right = w - 1 - left
    yf = np.pad(y, (left, right), mode="edge")
    wts = np.isfinite(yf)
    vals = np.where(wts, yf, 0.0)
    kernel = np.ones(w, dtype=float)
    num = np.convolve(vals, kernel, mode="valid")
    den = np.convolve(wts.astype(float), kernel, mode="valid")
    return np.divide(num, den, out=np.full_like(num, np.nan), where=den > 0)


def _compute_fits(x, y, types):
    """对负荷矩阵进行多种曲线拟合.

    维度约定:x 长度必须等于 y.shape[1](天数维度).
    y 形状应为 (n_timepoints, n_days),使用 axis=0 取日均值后与 x 进行拟合.

    支持类型:poly2, poly3, moving_avg, gaussian(需scipy), spline(需scipy)
    """
    """计算多种拟合曲线,返回 {fit_name: (y_values, label)} 字典"""
    res = {}
    avg = np.nanmean(y, axis=0)
    n = y.shape[1]
    SCIPY = False
    try:
        from scipy import interpolate, ndimage
        SCIPY = True
    except ImportError:
        pass
    # 二次拟合
    if 'poly2' in types and n >= 3:
        v = ~np.isnan(avg)
        if np.sum(v) >= 3:
            try:
                c = np.polyfit(x[v], avg[v], 2)
                res['poly2'] = (np.poly1d(c)(x), '二次拟合')
            except Exception as _e:
                log.debug(f"二次拟合不可用: {_e}")
    # 三次拟合(独立检查,不再嵌套在 poly2 内)
    if 'poly3' in types and n >= 4:
        v = ~np.isnan(avg)
        if np.sum(v) >= 4:
            try:
                c = np.polyfit(x[v], avg[v], 3)
                res['poly3'] = (np.poly1d(c)(x), '三次拟合')
            except Exception as _e:
                log.debug(f"三次拟合不可用: {_e}")
    # 移动平均（v3.2.31fix F-PLOT-09：仅请求 moving_avg 也要算；边界/NaN 安全）
    if 'moving_avg' in types and n >= 5:
        w = min(5, n // 4)
        if w >= 2:
            res['moving_avg'] = (_smooth_edge_safe(avg, w), f'移动平均({w})')
    # 高斯平滑
    if 'gaussian' in types and SCIPY:
        try:
            res['gaussian'] = (ndimage.gaussian_filter1d(avg, 1.0), '高斯平滑')
        except Exception as _e:
            log.debug(f"高斯平滑不可用: {_e}")
    # 样条插值
    if 'spline' in types and SCIPY and n >= 4:
        v = ~np.isnan(avg)
        if np.sum(v) >= 4:
            try:
                tck = interpolate.splrep(x[v], avg[v], s=len(x)*0.1)
                res['spline'] = (interpolate.splev(x, tck), '样条插值')
            except Exception as _e:
                log.debug(f"样条插值不可用: {_e}")
    return res

FIT_ALGORITHM_NAMES = {
    'none': '不使用拟合',
    'percentile': '分位数包络 (P90)',
    'kmedoids': 'K-medoids 聚类',
    'gmm': '高斯混合模型 (GMM)',
    'svd': 'SVD 分解重构',
    'dtw_kmedoids': 'DTW + K-medoids',
    'ahc_dtw': '层次聚类 + DTW',
}

FIT_ALGORITHM_COLORS = {
    'percentile': ('#4A7FB5', '#C8815A', '#5A9E6F'),
    'kmedoids': ('#4A7FB5', '#C8815A', '#5A9E6F', '#9B6FB5', '#5A9EB5'),
    'gmm': ('#4A7FB5', '#C8815A', '#5A9E6F', '#9B6FB5', '#5A9EB5'),
    'svd': ('#4A7FB5', '#C8815A', '#5A9E6F'),
    'dtw_kmedoids': ('#4A7FB5', '#C8815A', '#5A9E6F', '#9B6FB5', '#5A9EB5'),
}

def _fit_percentile_envelope(load_array, percentile=90.0):
    """分位数包络法:逐时刻取分位数,构造代表性日曲线.

    Args:
        load_array: (n_days, n_points) 日负荷矩阵
        percentile: 分位数 (50/90/95)

    Returns:
        [(curve_array, label), ...]
    """
    arr = np.asarray(load_array, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] < 2:
        return []
    p50 = np.nanpercentile(arr, 50, axis=0)
    results = [(p50, 'P50 中位数日')]
    if percentile != 50:
        p_env = np.nanpercentile(arr, percentile, axis=0)
        results.append((p_env, f'P{int(percentile)} 上包络'))
    return results

def _fit_kmedoids(load_array, k=3, max_iter=100, random_state=42):
    """K-medoids (PAM) 聚类:质心为真实数据点,保留峰谷特征."""
    arr = np.asarray(load_array, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] < 2:
        return []
    n_days = arr.shape[0]
    k = min(k, n_days)
    if k < 1:
        return []

    rng = np.random.RandomState(random_state)
    medoid_indices = rng.choice(n_days, size=k, replace=False).tolist()

    dist_matrix = np.zeros((n_days, n_days))
    for i in range(n_days):
        diff = arr[i] - arr
        dist_matrix[i] = np.sqrt(np.nansum(diff * diff, axis=1))

    best_cost = np.inf
    best_medoids = medoid_indices[:]
    best_labels = None

    for _ in range(max_iter):
        medoid_dists = dist_matrix[:, medoid_indices]
        labels = np.argmin(medoid_dists, axis=1)
        new_medoids = []
        for ci in range(k):
            members = np.where(labels == ci)[0]
            if len(members) == 0:
                all_md = dist_matrix[:, medoid_indices].sum(axis=1)
                farthest = np.argmax(all_md)
                new_medoids.append(int(farthest))
            else:
                intra = dist_matrix[members][:, members].sum(axis=1)
                best_local = members[np.argmin(intra)]
                new_medoids.append(int(best_local))
        new_labels = np.argmin(dist_matrix[:, new_medoids], axis=1)
        cost = np.sum(dist_matrix[:, new_medoids][np.arange(n_days), new_labels])  # v2.29fix: 用medoid列索引
        if cost < best_cost:
            best_cost = cost
            best_medoids = new_medoids[:]
            best_labels = new_labels
        if set(new_medoids) == set(medoid_indices):
            break
        medoid_indices = new_medoids

    if best_labels is not None:
        sizes = [(best_labels == ci).sum() for ci in range(k)]
        sorted_c = sorted(range(k), key=lambda ci: sizes[ci], reverse=True)
    else:
        sorted_c = range(k)

    results = []
    for rank, ci in enumerate(sorted_c):
        curve = arr[best_medoids[ci]]
        n_m = (best_labels == ci).sum() if best_labels is not None else 1
        results.append((curve, f'K-medoids 簇{rank+1} ({n_m}天)'))
    return results

def _fit_gmm(load_array, k=3, max_iter=100, random_state=42, reg_covar=1e-6):
    """高斯混合模型 (GMM):EM 算法求解,对角协方差近似."""
    arr = np.array(load_array, dtype=np.float64, copy=True)  # v2.17fix: 确保可写
    if arr.ndim != 2 or arr.shape[0] < 2:
        return []
    n_days, n_points = arr.shape
    k = min(k, n_days)
    if k < 2:
        return [(np.nanmean(arr, axis=0), 'GMM 均值')]

    # v2.15: NaN 行预处理 - 用列均值填充,防止 GMM EM 迭代中全 NaN 传播
    # v3.2.31fix: 挪到 k-means++ 初始化之前（原在初始化之后，抽到全 NaN 行会 NaN 传播/报错）。
    nan_rows = np.all(np.isnan(arr), axis=1)
    if nan_rows.any():
        col_means = np.nanmean(arr, axis=0)
        arr[nan_rows] = col_means
        log.debug(f"GMM: {nan_rows.sum()} 个全 NaN 行已用列均值填充")
    arr = np.nan_to_num(arr, nan=0.0)

    rng = np.random.RandomState(random_state)
    means = np.zeros((k, n_points))
    first_idx = rng.randint(n_days)
    means[0] = arr[first_idx].copy()
    for ci in range(1, k):
        dists = np.min([np.nansum((arr - means[j])**2, axis=1) for j in range(ci)], axis=0)
        # v3.2.31fix: 重复/相同负荷日 dists 全 0 → probs 全 0 → rng.choice 抛 ValueError
        # （整次 GMM 返回空）。全 0 时回退随机选一天。
        if float(np.nansum(dists)) <= 1e-12:
            means[ci] = arr[rng.randint(n_days)].copy()
        else:
            probs = dists / float(np.nansum(dists))
            means[ci] = arr[rng.choice(n_days, p=probs)].copy()

    weights = np.ones(k) / k
    vars_diag = np.ones((k, n_points)) * max(np.nanvar(arr), 1.0) * 0.5 + reg_covar  # v2.29fix: 加floor防NaN数据导致方差退化
    resp = np.zeros((n_days, k))

    for _ in range(max_iter):
        for ci in range(k):
            diff = arr - means[ci]
            log_prob = -0.5 * np.nansum(diff * diff / (vars_diag[ci] + 1e-16), axis=1)
            log_prob -= 0.5 * np.nansum(np.log(2 * np.pi * (vars_diag[ci] + 1e-16)))
            log_prob += np.log(weights[ci] + 1e-16)
            resp[:, ci] = log_prob
        resp -= resp.max(axis=1, keepdims=True)
        resp = np.exp(resp)
        # v2.23: 检测全零行(EM退化)并均匀分配,防止NaN传播
        zero_rows = np.all(resp == 0, axis=1)
        if zero_rows.any():
            resp[zero_rows] = 1.0 / k
        resp /= (resp.sum(axis=1, keepdims=True) + 1e-16)

        nk = resp.sum(axis=0) + 1e-16
        weights = nk / n_days
        new_means = np.zeros_like(means)
        new_vars = np.zeros_like(vars_diag)
        mean_change = 0.0
        for ci in range(k):
            new_means[ci] = np.nansum(resp[:, ci:ci+1] * arr, axis=0) / nk[ci]
            diff = arr - new_means[ci]
            new_vars[ci] = np.nansum(resp[:, ci:ci+1] * diff * diff, axis=0) / nk[ci] + reg_covar
            mean_change = max(mean_change, np.max(np.abs(new_means[ci] - means[ci])))
        means, vars_diag = new_means, new_vars
        if mean_change < 1e-6:
            break

    sorted_idx = np.argsort(-weights)
    results = []
    for rank, ci in enumerate(sorted_idx):
        results.append((means[ci], f'GMM 分量{rank+1} ({weights[ci]:.0%})'))
    return results

def _fit_svd_reconstruct(load_array, n_components=0.90):
    """SVD 分解重构:自动提取数据的主要变异模式."""
    arr = np.asarray(load_array, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] < 2:
        return []
    n_days, n_points = arr.shape

    mean_curve = np.nanmean(arr, axis=0)
    arr_centered = arr - mean_curve
    nan_mask = np.isnan(arr_centered)
    # v2.15: 用列均值填充 NaN,替代填零以减少人工偏差
    col_means = np.nanmean(arr_centered, axis=0)
    for j in range(n_points):
        col_nan = nan_mask[:, j]
        if col_nan.any():
            arr_centered[col_nan, j] = col_means[j] if not np.isnan(col_means[j]) else 0.0

    U, S, Vt = np.linalg.svd(arr_centered, full_matrices=False)

    if isinstance(n_components, float) and 0 < n_components <= 1:
        var_ratio = np.cumsum(S**2) / np.sum(S**2)
        n_comp = int(np.searchsorted(var_ratio, n_components) + 1)
        n_comp = max(1, min(n_comp, len(S)))
    else:
        n_comp = max(1, min(int(n_components), len(S)))

    results = []
    pc1_curve = mean_curve + S[0] / np.sqrt(n_days) * Vt[0]
    var1 = S[0]**2 / np.sum(S**2) * 100
    results.append((pc1_curve, f'SVD PC1 ({var1:.0f}%方差)'))

    if n_comp > 1:
        # v3.2.31fix: 原式 (U·S·Vt).mean(axis=0) 恒等于 mean_curve（中心化后 1ᵀU=0），
        # 图例「SVD 重构」误导。改为取 |PC1 载荷| 最大那一天的低秩重建作代表曲线。
        _rep_idx = int(np.argmax(np.abs(U[:, 0])))
        _rep_scores = U[_rep_idx, :n_comp] * S[:n_comp]
        recon = mean_curve + _rep_scores @ Vt[:n_comp, :]
        cum_var = np.sum(S[:n_comp]**2) / np.sum(S**2) * 100
        results.append((recon, f'SVD 重构(代表日{_rep_idx + 1}, {n_comp}成分, {cum_var:.0f}%方差)'))

    return results

def _dtw_distance(s1, s2, window=None):
    """动态时间规整 (DTW) 距离."""
    n, m = len(s1), len(s2)
    if window is None:
        window = max(n, m)
    window = max(window, abs(n - m))
    dtw = np.full((n + 1, m + 1), np.inf)
    dtw[0, 0] = 0
    for i in range(1, n + 1):
        j_start = max(1, i - window)
        j_end = min(m, i + window) + 1
        for j in range(j_start, j_end):
            cost = abs(s1[i-1] - s2[j-1])
            dtw[i, j] = cost + min(dtw[i-1, j], dtw[i, j-1], dtw[i-1, j-1])
    return dtw[n, m]

def _fit_ahc_dtw(load_array, k=3, window_ratio=0.1, linkage='average'):
    """凝聚层次聚类 (AHC) + DTW 距离.
    使用真实数据点作为初始类中心,比随机初始化的 K-medoids 更稳定.

    Reference:
        Teeraratkul et al. (2023) MDPI Sustainability:
        "AHC-DTW outperformed K-means, K-medoids, and GMM"
    v2.27fix: 入口 NaN 检测,防止 NaN 传播至 DTW 距离矩阵.
    """
    # v3.2.31fix: copy —— 原先 asarray 后原地填 NaN 列均值，改坏调用方数组。
    arr = np.array(load_array, dtype=np.float64, copy=True)
    if arr.ndim != 2 or arr.shape[0] < 2:
        return []
    # v2.27fix: 含 NaN 的行用列均值填充,防止 DTW 距离计算返回 NaN
    nan_mask = np.any(np.isnan(arr), axis=1)
    if nan_mask.any():
        col_means = np.nanmean(arr, axis=0)
        col_means[np.isnan(col_means)] = 0.0
        arr[nan_mask] = col_means
        log.debug(f"AHC-DTW: {nan_mask.sum()} 个含 NaN 行已用列均值填充")
    n_days, n_points = arr.shape
    k = min(k, n_days)
    if k < 1:
        return []

    window = max(1, int(n_points * window_ratio))

    # v2.15: 大样本保护 - >200 天时降采样以避免 O(n2) DTW 阻塞
    if n_days > 200:
        step = max(1, n_days // 200)
        arr_sample = arr[::step]
        log.warning(f"AHC-DTW: {n_days} 天数据量过大,已降采样至 {len(arr_sample)} 天以避免长时间阻塞")
        # 递归调用降采样版本
        curves = _fit_ahc_dtw(arr_sample, k, window_ratio, linkage)
        return [(c, f"{lbl} (降采样 {step}:1)") for c, lbl in curves]

    # 计算 DTW 距离矩阵
    dist_matrix = np.zeros((n_days, n_days))
    for i in range(n_days):
        for j in range(i + 1, n_days):
            d = _dtw_distance(arr[i], arr[j], window=window)
            dist_matrix[i, j] = d
            dist_matrix[j, i] = d

    # 凝聚层次聚类
    try:
        from scipy.cluster.hierarchy import linkage as _scipy_linkage, fcluster
        condensed = dist_matrix[np.triu_indices(n_days, k=1)]
        Z = _scipy_linkage(condensed, method=linkage)  # linkage 参数是字符串,scipy 函数别名为 _scipy_linkage
        labels = fcluster(Z, k, criterion='maxclust')
        labels = labels - 1  # fcluster 输出 1-based
    except ImportError:
        # scipy 不可用时的回退:贪心凝聚(质量劣于标准 linkage,建议安装 scipy)
        log.warning("scipy 未安装,AHC-DTW 回退至贪心凝聚算法.聚类结果可能与标准 linkage 有差异,建议 pip install scipy.")
        labels = np.zeros(n_days, dtype=int)
        list(range(n_days))
        clusters = [[i] for i in range(n_days)]
        while len(clusters) > k:
            best_i, best_j, best_d = -1, -1, np.inf
            for a in range(len(clusters)):
                for b in range(a + 1, len(clusters)):
                    d = np.mean([dist_matrix[i, j] for i in clusters[a] for j in clusters[b]])
                    if d < best_d:
                        best_i, best_j, best_d = a, b, d
            clusters[best_i].extend(clusters[best_j])
            clusters.pop(best_j)
        for ci, cluster in enumerate(clusters):
            for idx in cluster:
                labels[idx] = ci

    # 每个簇选离其他成员总距离最小的真实曲线作为代表
    results = []
    unique_labels = sorted(set(labels))
    for li in unique_labels:
        members = np.where(labels == li)[0]
        if len(members) == 0:
            continue
        # 选出簇内总距离最小的点
        intra_dists = dist_matrix[members][:, members].sum(axis=1)
        best_local = members[np.argmin(intra_dists)]
        results.append((arr[best_local], f'AHC-DTW 簇{li+1} ({len(members)}天)'))

    # 按簇大小降序
    results.sort(key=lambda x: int(x[1].split('(')[1].split('天')[0]), reverse=True)
    return results

def _fit_dtw_kmedoids(load_array, k=3, max_iter=100, random_state=42, window_ratio=0.1):
    """DTW + K-medoids 聚类."""
    # v3.2.31fix: copy + NaN 行用列均值填充（原 asarray 不填 NaN → DTW 距离 NaN，
    # 簇退化为 1 天/簇）。
    arr = np.array(load_array, dtype=np.float64, copy=True)
    if arr.ndim != 2 or arr.shape[0] < 2:
        return []
    _nan_rows = np.any(np.isnan(arr), axis=1)
    if _nan_rows.any():
        _col_means = np.nanmean(arr, axis=0)
        _col_means[np.isnan(_col_means)] = 0.0
        arr[_nan_rows] = _col_means
    n_days, n_points = arr.shape
    k = min(k, n_days)
    if k < 1:
        return []

    rng = np.random.RandomState(random_state)
    window = max(1, int(n_points * window_ratio))

    # v2.15: 大样本保护 - >200 天时降采样以避免 O(n2) DTW 阻塞
    if n_days > 200:
        step = max(1, n_days // 200)
        arr_sample = arr[::step]
        log.warning(f"DTW-Kmedoids: {n_days} 天数据量过大,已降采样至 {len(arr_sample)} 天以避免长时间阻塞")
        curves = _fit_dtw_kmedoids(arr_sample, k, max_iter, random_state, window_ratio)
        return [(c, f"{lbl} (降采样 {step}:1)") for c, lbl in curves]

    dist_matrix = np.zeros((n_days, n_days))
    for i in range(n_days):
        for j in range(i + 1, n_days):
            d = _dtw_distance(arr[i], arr[j], window=window)
            dist_matrix[i, j] = d
            dist_matrix[j, i] = d

    medoid_indices = rng.choice(n_days, size=k, replace=False).tolist()
    best_cost = np.inf
    best_medoids = medoid_indices[:]
    best_labels = None

    for _ in range(max_iter):
        labels = np.argmin(dist_matrix[:, medoid_indices], axis=1)
        new_medoids = []
        for ci in range(k):
            members = np.where(labels == ci)[0]
            if len(members) == 0:
                farthest = np.argmax(dist_matrix[:, medoid_indices].sum(axis=1))
                new_medoids.append(int(farthest))
            else:
                intra = dist_matrix[members][:, members].sum(axis=1)
                new_medoids.append(int(members[np.argmin(intra)]))
        new_labels = np.argmin(dist_matrix[:, new_medoids], axis=1)
        cost = np.sum(dist_matrix[:, new_medoids][np.arange(n_days), new_labels])  # v2.29fix: DTW-Kmedoids同款修复
        if cost < best_cost:
            best_cost = cost
            best_medoids = new_medoids[:]
            best_labels = new_labels
        if set(new_medoids) == set(medoid_indices):
            break
        medoid_indices = new_medoids

    if best_labels is not None:
        sizes = [(best_labels == ci).sum() for ci in range(k)]
        sorted_c = sorted(range(k), key=lambda ci: sizes[ci], reverse=True)
    else:
        sorted_c = range(k)

    results = []
    for rank, ci in enumerate(sorted_c):
        curve = arr[best_medoids[ci]]
        n_m = (best_labels == ci).sum() if best_labels is not None else 1
        results.append((curve, f'DTW-KM 簇{rank+1} ({n_m}天)'))
    return results

def _silhouette_score(load_array, labels):
    """轮廓系数:衡量簇内紧密度 vs 簇间分离度.纯 NumPy 实现.
    值域 [-1, 1],越接近 1 越好."""
    arr = np.asarray(load_array, dtype=np.float64)
    n = arr.shape[0]
    unique_labels = np.unique(labels)
    if len(unique_labels) < 2:
        return 0.0
    # 成对欧氏距离矩阵
    dist = np.zeros((n, n))
    for i in range(n):
        diff = arr[i] - arr
        dist[i] = np.sqrt(np.nansum(diff * diff, axis=1))
    scores = np.zeros(n)
    for i in range(n):
        li = labels[i]
        same_cluster = np.where(labels == li)[0]
        if len(same_cluster) <= 1:
            scores[i] = 0.0
            continue
        a_i = np.mean(dist[i, same_cluster[same_cluster != i]])
        b_i = np.inf
        for other_label in unique_labels:
            if other_label == li:
                continue
            other_cluster = np.where(labels == other_label)[0]
            b_candidate = np.mean(dist[i, other_cluster])
            b_i = min(b_i, b_candidate)
        scores[i] = (b_i - a_i) / max(a_i, b_i) if max(a_i, b_i) > 0 else 0.0
    return float(np.mean(scores))

def _davies_bouldin_index(load_array, labels):
    """Davies-Bouldin 指数:衡量簇间相似度.值越小越好.纯 NumPy 实现."""
    arr = np.asarray(load_array, dtype=np.float64)
    unique_labels = np.unique(labels)
    k = len(unique_labels)
    if k < 2:
        return 0.0
    centroids = np.array([np.nanmean(arr[labels == li], axis=0) for li in unique_labels])
    # 每个簇的簇内平均距离
    intra_dists = np.zeros(k)
    for idx, li in enumerate(unique_labels):
        members = arr[labels == li]
        if len(members) <= 1:
            intra_dists[idx] = 0.0
            continue
        diff = members - centroids[idx]
        intra_dists[idx] = np.mean(np.sqrt(np.nansum(diff * diff, axis=1)))
    # 簇间距离
    dbi = 0.0
    for i in range(k):
        max_ratio = 0.0
        for j in range(k):
            if i == j:
                continue
            centroid_dist = np.sqrt(np.nansum((centroids[i] - centroids[j])**2))
            if centroid_dist > 0 and intra_dists[i] > 0:
                ratio = (intra_dists[i] + intra_dists[j]) / centroid_dist
                max_ratio = max(max_ratio, ratio)
        dbi += max_ratio
    return float(dbi / k)

def _auto_select_k(load_array, max_k=8, algorithm='kmedoids', metric='silhouette'):
    """自动聚类数选择:扫描 k=2..max_k,根据聚类评价指标选最佳 k.

    Returns:
        (best_k, scores_dict) - best_k 为最优簇数,scores_dict 为各 k 的指标值
    """
    arr = np.asarray(load_array, dtype=np.float64)
    n_days = arr.shape[0]
    max_k = min(max_k, n_days - 1, 10)
    if max_k < 2:
        return 2, {}
    best_k = 2
    best_score = -1.0 if metric == 'silhouette' else 1e9
    scores = {}
    for k in range(2, max_k + 1):
        try:
            if algorithm == 'kmedoids':
                fitted = _fit_kmedoids(arr, k=k, max_iter=50)
            elif algorithm == 'gmm':
                fitted = _fit_gmm(arr, k=k, max_iter=50)
            else:
                continue
            if not fitted:
                continue
            # 用拟合结果重新生成标签(最近质心分配)
            curves = np.array([c for c, _ in fitted])
            labels = np.argmin(
                np.array([np.nansum((arr - curves[ci])**2, axis=1) for ci in range(len(curves))]).T,
                axis=1
            )
            if metric == 'silhouette':
                score = _silhouette_score(arr, labels)
                scores[k] = score
                if score > best_score:
                    best_score = score
                    best_k = k
            else:  # DBI
                score = _davies_bouldin_index(arr, labels)
                scores[k] = score
                if score < best_score:
                    best_score = score
                    best_k = k
        except (ValueError, RuntimeError) as e:
            log.debug(f"自动选 k={k} 时算法失败: {e},跳过")
            continue
        except Exception as _e:
            log.debug(f"自动选 k={k} 时发生未预期错误: {_e},跳过")
            continue
    return best_k, scores

def compute_fitted_curves(load_array, algorithm='none', **kwargs):
    """统一的拟合曲线计算入口.v2.9 返回 (curves, metadata) 元组.

    Args:
        load_array: (n_days, n_points) 日负荷矩阵
        algorithm: 'percentile' | 'kmedoids' | 'gmm' | 'svd' | 'dtw_kmedoids' | 'ahc_dtw'
        **kwargs: 传递给具体算法的参数 + auto_k (bool, 自动选簇数)

    Returns:
        curves: [(curve_array, label), ...]
        metadata: {'algorithm': ..., 'weights': [...], 'silhouette': ..., 'dbi': ..., 'best_k': ...}
    """
    empty_meta = {'algorithm': algorithm, 'weights': [], 'silhouette': None, 'dbi': None, 'best_k': None,
                  'warnings': [], 'n_days': 0}
    if algorithm == 'none' or load_array is None:
        return [], empty_meta
    arr = np.asarray(load_array, dtype=np.float64)
    if arr.ndim != 2 or arr.shape[0] < 2:
        return [], empty_meta
    valid_cols = ~np.all(np.isnan(arr), axis=0)
    if not np.any(valid_cols):
        return [], empty_meta
    n_cols_full = arr.shape[1]
    arr = arr[:, valid_cols]

    def _restore_full_width(curves):
        """把拟合曲线放回原列位置；被剔除的全 NaN 时间列填 NaN，避免时间轴错位。"""
        restored = []
        for curve, label in curves:
            full = np.full(n_cols_full, np.nan, dtype=np.float64)
            full[valid_cols] = np.asarray(curve, dtype=np.float64).reshape(-1)
            restored.append((full, label))
        return restored

    n_days = arr.shape[0]
    empty_meta['n_days'] = n_days  # v2.9e: 在 n_days 可用后更新
    auto_k = kwargs.get('auto_k', False)

    # ── v2.9e: 防过拟合保护 ──
    MIN_DAYS_CLUSTER = 9     # 聚类最少需要 9 天(保证每簇 >= 3 天,k <= 3)
    MIN_DAYS_GMM = 15        # GMM 参数更多,最少 15 天(保证每簇 >= 3 天,k <= 5)
    MIN_DAYS_PERCENTILE = 5  # 分位数最少 5 天
    fit_warnings = []

    # 通用最小样本检查
    if n_days < 5:
        fit_warnings.append(f"仅 {n_days} 天数据,拟合结果统计不可靠(建议 >= 10 天)")

    # 聚类类算法: k <= n_days/3
    if algorithm in ('kmedoids', 'dtw_kmedoids', 'ahc_dtw'):
        if n_days < MIN_DAYS_CLUSTER:
            fit_warnings.append(f"仅 {n_days} 天数据,不建议使用聚类(最少需 {MIN_DAYS_CLUSTER} 天),建议先用分位数包络")
        max_k = max(1, n_days // 3)
        k_user = kwargs.get('fit_n_clusters', 3)
        if k_user > max_k:
            kwargs['fit_n_clusters'] = max_k
            fit_warnings.append(f"聚类数从 {k_user} 自动降至 {max_k}(每簇至少需 3 个样本,共 {n_days} 天)")
    elif algorithm == 'gmm':
        if n_days < MIN_DAYS_GMM:
            fit_warnings.append(f"仅 {n_days} 天数据,不建议使用 GMM(最少需 {MIN_DAYS_GMM} 天),建议先用 K-medoids 或分位数包络")
        max_k = max(1, n_days // 5)
        k_user = kwargs.get('fit_n_clusters', 3)
        if k_user > max_k:
            kwargs['fit_n_clusters'] = max_k
            fit_warnings.append(f"GMM 聚类数从 {k_user} 自动降至 {max_k}(GMM 参数多,每簇至少需 5 个样本,共 {n_days} 天)")
    elif algorithm == 'svd':
        max_comp = max(1, n_days // 2)
        nc_user = kwargs.get('fit_n_components', 0.90)
        if isinstance(nc_user, (int, float)) and nc_user > max_comp and nc_user < 1:
            kwargs['fit_n_components'] = float(max_comp) / n_days
            fit_warnings.append(f"SVD 成分数从 {nc_user} 自动降至等效 {max_comp} 成分(n_days={n_days})")
    elif algorithm == 'percentile':
        if n_days < MIN_DAYS_PERCENTILE:
            fit_warnings.append(f"仅 {n_days} 天数据,分位数包络可能不稳定(最少需 {MIN_DAYS_PERCENTILE} 天)")

    if fit_warnings:
        for w in fit_warnings:
            log.warning(f"拟合算法 [{algorithm}] 过拟合警告: {w}")
    # 将警告注入默认元数据
    empty_meta['warnings'] = fit_warnings
    # ── end v2.9e ──

    try:
        if algorithm == 'percentile':
            pct = kwargs.get('fit_percentile', 90.0)
            curves = _fit_percentile_envelope(arr, percentile=pct)
            w = [1.0 / len(curves)] * len(curves) if curves else []
            return _restore_full_width(curves), {**empty_meta, 'weights': w}

        if algorithm == 'kmedoids':
            k = kwargs.get('fit_n_clusters', 3)
            if auto_k and n_days >= 4:
                best_k, _ = _auto_select_k(arr, max_k=min(8, n_days-1), algorithm='kmedoids')
                k = best_k
            curves = _fit_kmedoids(arr, k=k)
            w = [1.0 / len(curves)] * len(curves) if curves else []
            # 计算评估指标
            sil, dbi = None, None
            if curves and len(curves) >= 2:
                c_arr = np.array([c for c, _ in curves])
                labels = np.argmin(np.array([np.nansum((arr-ci)**2, axis=1) for ci in c_arr]).T, axis=1)
                sil = float(round(_silhouette_score(arr, labels), 3))
                dbi = float(round(_davies_bouldin_index(arr, labels), 3))
            return _restore_full_width(curves), {**empty_meta, 'weights': w, 'silhouette': sil, 'dbi': dbi, 'best_k': k}

        if algorithm == 'gmm':
            k = kwargs.get('fit_n_clusters', 3)
            if auto_k and n_days >= 4:
                best_k, _ = _auto_select_k(arr, max_k=min(8, n_days-1), algorithm='gmm')
                k = best_k
            curves = _fit_gmm(arr, k=k)
            # 从 GMM 标签提取权重
            weights = _gmm_component_weights_from_labels(arr, curves)
            sil, dbi = None, None
            if curves and len(curves) >= 2:
                c_arr = np.array([c for c, _ in curves])
                labels = np.argmin(np.array([np.nansum((arr-ci)**2, axis=1) for ci in c_arr]).T, axis=1)
                sil = float(round(_silhouette_score(arr, labels), 3))
                dbi = float(round(_davies_bouldin_index(arr, labels), 3))
            return _restore_full_width(curves), {**empty_meta, 'weights': weights, 'silhouette': sil, 'dbi': dbi, 'best_k': k}

        if algorithm == 'svd':
            nc = kwargs.get('fit_n_components', 0.90)
            curves = _fit_svd_reconstruct(arr, n_components=nc)
            w = [1.0 / len(curves)] * len(curves) if curves else []
            return _restore_full_width(curves), {**empty_meta, 'weights': w}

        if algorithm == 'dtw_kmedoids':
            k = kwargs.get('fit_n_clusters', 3)
            if auto_k and n_days >= 4:
                best_k, _ = _auto_select_k(arr, max_k=min(8, n_days-1), algorithm='kmedoids')
                k = best_k
            curves = _fit_dtw_kmedoids(arr, k=k)
            w = [1.0 / len(curves)] * len(curves) if curves else []
            return _restore_full_width(curves), {**empty_meta, 'weights': w}

        if algorithm == 'ahc_dtw':
            k = kwargs.get('fit_n_clusters', 3)
            curves = _fit_ahc_dtw(arr, k=k)
            w = [1.0 / len(curves)] * len(curves) if curves else []
            return _restore_full_width(curves), {**empty_meta, 'weights': w}

        log.warning(f"未知拟合算法: {algorithm}")
        return [], empty_meta
    except ImportError as e:
        log.warning(f"拟合算法 '{algorithm}' 缺少依赖 ({e}),请安装必要库(如 scipy、scikit-learn)")
        return [], empty_meta
    except ValueError as e:
        log.warning(f"拟合算法 '{algorithm}' 参数错误: {e}")
        return [], empty_meta
    except Exception as e:
        log.exception(f"拟合算法 '{algorithm}' 执行异常: {e}")
        return [], empty_meta

def _gmm_component_weights_from_labels(arr, curves):
    """从 GMM 拟合结果基于最近质心分配计算各分量的权重."""
    if not curves:
        return []
    c_arr = np.array([c for c, _ in curves])
    labels = np.argmin(np.array([np.nansum((arr-ci)**2, axis=1) for ci in c_arr]).T, axis=1)
    weights = []
    n = len(labels)
    for ci in range(len(curves)):
        weights.append(float(np.sum(labels == ci)) / n)
    return weights

def parse_title_template(template, ctx):
    """模板字符串替换,使用一次 str.replace 链式调用"""
    for k in ('year_month', 'table_no', 'asset', 'sheet'):
        template = template.replace(f'{{{k}}}', str(ctx.get(k, '')))
    return _clean_plot(template.strip())

def generate_default_title(ctx):
    parts = []
    if ctx.get('table_no'):
        parts.append(f"表号{ctx['table_no']}")
    if ctx.get('asset'):
        parts.append(str(ctx['asset']))
    ym = ctx.get('year_month', '')
    # v2.29: 清理pd.to_datetime为无年份日期虚构的0001/1900年份
    ym = _clean_fabricated_year(ym)
    parts.append(ym)
    return '_'.join(parts)

def _clean_fabricated_year(ym: str) -> str:
    """v2.29: 清除pd.to_datetime为无年份日期虚构的0001/1900年份。
    输入'0001-01'→'01', '1900-06'→'06', '2025-03'→'2025-03'不变。"""
    import re
    m = re.match(r'(0001|1900)-(\d{2})', ym)
    if m:
        return m.group(2)  # 只保留月份
    return ym

def generate_filename(template, ctx, ext='.png'):
    raw = parse_title_template(template, ctx)
    return _sanitize_name(raw) + ext

from functools import lru_cache

def _parse_date_flexible(date_str: str):
    try:
        return datetime.strptime(date_str, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        pass
    for sep in ['/', '.', ' ']:
        if sep in date_str:
            parts = date_str.split(sep)
            if len(parts) == 3:
                try:
                    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
                    return date(y, m, d)
                except (ValueError, TypeError):
                    pass
    _s8 = str(date_str).strip()
    # v3.2.3fix(I2): 8 位纯数字日期（20261001）此前解析为 None——
    # 正则只切出一个 '20261001'，既不满 3 段也不满 2 段，直接落到 return None。
    if len(_s8) == 8 and _s8.isdigit():
        try:
            _d = date(int(_s8[:4]), int(_s8[4:6]), int(_s8[6:8]))
            return _d
        except (ValueError, TypeError):
            pass
    nums = _RE_DIGITS_ALL.findall(date_str)
    if len(nums) >= 3:
        try:
            y, m, d = int(nums[0]), int(nums[1]), int(nums[2])
            if 1 <= m <= 12 and 1 <= d <= 31:
                return date(y, m, d)
        except Exception:
            pass
    if len(nums) == 2:
        # v3.2fix: 日期列无年份时默认今年
        try:
            m, d = int(nums[0]), int(nums[1])
            if 1 <= m <= 12 and 1 <= d <= 31:
                return date(datetime.now().year, m, d)
        except Exception:
            pass
    return None

@lru_cache(maxsize=2048)
def _get_day_type(date_str: str, enable_holiday: bool = False) -> str:
    dt = _parse_date_flexible(date_str)
    if dt is None:
        return 'weekday'
    # v2.9b: 跨年自动过期 - 缓存 key 中加入年份避免旧年数据残留
    cache_year = getattr(_get_day_type, '_cache_year', 0)
    current_year = datetime.now().year
    if cache_year != current_year:
        _get_day_type.cache_clear()
        _get_day_type._cache_year = current_year  # type: ignore[attr-defined]
    if enable_holiday and _is_holiday_available():
        try:
            if is_workday(dt):
                return 'weekday'
            if is_holiday(dt):
                return 'holiday'
        except Exception as _e:
            log.debug(f"节假日查询异常: {_e}")
    if dt.weekday() >= 5:
        return 'weekend'
    return 'weekday'

def _calc_sliding_window_demand(load_array, time_labels, window_minutes=WINDOW_MINUTES_DEFAULT):
    """按区间平均功率计算完整滑动窗口的最大需量。

    v3.2.5fix: 原实现两个错 —— 窗口多含一个采样区间、不足完整窗宽的平均也参评。
    这里改为：标签=区间起点（区间平均功率），累计电量边界求值，
    只让「完整覆盖 window 且无缺失」的窗口参加最大值。
    """
    vals = np.asarray(load_array, dtype=np.float64)
    n_days, n_points = vals.shape
    daily_max = np.full(n_days, np.nan)

    window = float(window_minutes)
    if not np.isfinite(window) or window <= 0:
        raise ValueError("window_minutes 必须为正数")

    if len(time_labels) != n_points:
        raise ValueError("时间标签数量与负荷点数不一致")

    if n_points < 2 or n_days == 0:
        return 0.0, daily_max

    minutes = np.asarray(
        [_parse_min(t) for t in time_labels],
        dtype=np.float64,
    )

    # v3.2.31fix（F-PLOT-06）：_parse_min 对无法解析的标签返回 INVALID_MINUTES=9999（有限值）——
    # 原检查只 isfinite → 9999 当成合法时刻，滑窗需量偏大/错乱；>=MINUTES_PER_DAY 一律非法。
    if (not np.isfinite(minutes).all()) or bool((minutes >= MINUTES_PER_DAY).any()):
        raise ValueError("存在非法时间标签（无法解析或超出 24:00）")

    order = np.argsort(minutes, kind="stable")
    minutes = minutes[order]
    vals = vals[:, order]

    gaps = np.diff(minutes)
    if np.any(gaps <= 0):
        raise ValueError("时间标签存在重复时刻")

    # 最后一个采样区间沿用前一个采样间隔。
    edges = np.r_[minutes, minutes[-1] + gaps[-1]]
    widths = np.diff(edges)

    if edges[-1] - edges[0] < window:
        return 0.0, daily_max

    # 分段常功率下，窗口平均值的极值必出现在
    # 左边界或右边界与采样边界重合的位置。
    starts = np.unique(np.r_[edges, edges - window])
    starts = starts[
        (starts >= edges[0])
        & (starts + window <= edges[-1])
    ]
    ends = starts + window

    for d in range(n_days):
        row = vals[d]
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

        # 对累计量求区间差，不对功率做线性插值。
        amount = (
            np.interp(ends, edges, energy)
            - np.interp(starts, edges, energy)
        )
        missing_time = (
            np.interp(ends, edges, missing)
            - np.interp(starts, edges, missing)
        )

        complete = missing_time <= 1e-9
        if complete.any():
            daily_max[d] = max(
                0.0,
                float(np.max(amount[complete]) / window),
            )

    max_demand = (
        float(np.nanmax(daily_max))
        if np.isfinite(daily_max).any()
        else 0.0
    )
    return max_demand, daily_max


def _draw_curves_core(ax, dates, load_array, time_labels, title, opts=None, bill=None, periods=None,
                      precomputed_day_types=None, cancel_event=None):
    _init_matplotlib()
    if opts is None:
        opts = {}
    show_daily = opts.get('show_daily', True)
    show_avg = opts.get('show_avg', True)
    show_max_demand = opts.get('show_max_demand', False)
    fit_types = opts.get('fit_types', [])
    fit_algorithm = opts.get('fit_algorithm', 'none')
    enable_fit_overlay = opts.get('enable_fit_overlay', False)
    replace_with_fit = opts.get('replace_with_fit', False)
    show_fit_clusters = opts.get('show_fit_clusters', True)  # v2.28fix: 保存到变量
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
    # v2.27fix: day_types先赋值再校验维度(修正原bug:校验在赋值之前)
    if precomputed_day_types is None:
        enable_holiday = highlight_mode in ('holiday', 'grouped')
        day_types = [_get_day_type(d, enable_holiday=enable_holiday) for d in dates]
    else:
        day_types = precomputed_day_types
    # 维度一致性守卫
    if n_dates != len(dates):
        log.warning(f"_draw_curves_core: load_array天数({n_dates})与dates({len(dates)})不一致,已自动截断对齐")
        min_days = min(n_dates, len(dates))
        load_array = load_array[:min_days]
        dates = dates[:min_days]
        day_types = day_types[:min_days]
        n_dates = min_days
    if len(day_types) != n_dates:
        log.warning(f"_draw_curves_core: day_types({len(day_types)})与n_dates({n_dates})不一致,已截断")
        day_types = day_types[:n_dates]
    if n_times < 2:
        raise ValueError("时间点数量小于2,无法绘制有意义曲线")
    x = np.arange(n_times)
    pp = n_times / 24.0
    thresh = 300

    idx_down = np.linspace(0, n_times - 1, thresh, dtype=int) if n_times > thresh else None

    if dark_theme:
        ax.set_facecolor(DesignTokens.DARK['BG_CONTENT'].name())  # v2.28fix: 使用主题颜色
        ax.tick_params(colors='white')
        ax.xaxis.label.set_color('white')
        ax.yaxis.label.set_color('white')
        ax.title.set_color('white')
        for spine in ax.spines.values():
            spine.set_color('white')
        ax.grid(True, alpha=0.2, color='white')

    if periods:
        for p in _expand_overnight(periods):
            xs = _hour_x(p["start"], pp)
            xe = min(_hour_x(p["end"], pp), n_times)
            color = ColorConst.CHARGE_BG if p["type"] in (PeriodType.CHARGE, PeriodType.CHARGE_LABEL) else ColorConst.DISCHARGE_BG
            ax.axvspan(xs, xe, alpha=0.44, color=color, zorder=0)

    if show_weekend_bg and highlight_mode != 'none':
        has_weekend = any(dt in ('weekend', 'holiday') for dt in day_types)
        if has_weekend:
            ax.axvspan(0, n_times - 1, alpha=WEEKEND_BG_ALPHA, color='gray', zorder=1)

    too_many = False  # v3.2.5fix: replace_with_fit=True 时下面分支不赋值，后面的读取会 UnboundLocalError
    if show_daily and not replace_with_fit:
        too_many = n_dates > max_legend_dates and highlight_mode not in ('grouped', 'none')
        from matplotlib.collections import LineCollection
        # OPT: 批量 numpy 构建替代 per-curve extend,2. times 加速
        all_segs = []
        all_colors = []
        all_lws = []
        max_segments = 50000
        total_segs = 0
        for i in range(n_dates):
            # 优化:在循环内检查取消事件,支持提前退出
            if cancel_event is not None and cancel_event.is_set():
                return
            day_type = day_types[i]
            # v2.15: 统一 day_type 判断逻辑,消除重复分支
            if highlight_mode == 'grouped' or highlight_mode != 'none':
                if day_type == 'holiday':
                    color, lw = holiday_color, holiday_line_width
                elif day_type == 'weekend':
                    color, lw = weekend_color, weekend_line_width
                else:
                    color, lw = weekday_color, 1.5
            else:
                # v3.0fix: 色盲友好模式 (通过全局配置切换)
                if getattr(__builtins__, '_colorblind_mode', False):
                    color = COLORBLIND_SAFE_PALETTE[i % len(COLORBLIND_SAFE_PALETTE)]
                else:
                    color = _get_plt().cm.tab10(i % 10)
                lw = 1.5

            if idx_down is not None:
                x_plt = x[idx_down]
                y_plt = load_array[i][idx_down]
            else:
                x_plt, y_plt = x, load_array[i]
            points = np.column_stack((x_plt, y_plt))
            n_segs = len(points) - 1
            if total_segs + n_segs > max_segments:
                too_many = True
                break
            total_segs += n_segs
            # 批量构建段:无需中间 reshape+concatenate
            segs = np.empty((n_segs, 2, 2))
            segs[:, 0] = points[:-1]
            segs[:, 1] = points[1:]
            all_segs.append(segs)
            all_colors.append(color)
            all_lws.append(lw)

        if all_segs:
            segments = np.concatenate(all_segs, axis=0)
            # OPT v2.15: vectorized color/linewidth repeat (numpy.repeat 替代 Python 循环 + extend)
            seg_counts = np.array([len(s) for s in all_segs])
            # v2.22fix: 形状守卫 - 防止seg_counts与all_colors维度不匹配(如拟合曲线替换后日期数变化)
            if len(seg_counts) != len(all_colors):
                n_expected = len(all_colors)
                n_actual = len(seg_counts)
                # v2.22: 诊断形状不匹配根因
                diag_msg = (f"LineCollection形状不匹配: load_array.shape={load_array.shape}, "
                           f"n_dates={n_dates}, n_times={n_times}, "
                           f"len(all_segs)={len(all_segs)}, len(all_colors)={n_expected}, "
                           f"seg_counts前5={seg_counts[:5].tolist() if len(seg_counts)>=5 else seg_counts.tolist()}")
                log.warning(diag_msg)
                print(diag_msg, file=sys.stderr, flush=True)
                min_len = min(n_expected, n_actual)
                all_colors = all_colors[:min_len]
                all_lws = all_lws[:min_len]
                seg_counts = seg_counts[:min_len]
                # 重新截断segments
                total_segs_corrected = int(np.sum(seg_counts))
                segments = segments[:total_segs_corrected]
            colors = np.repeat(np.array(all_colors), seg_counts, axis=0).tolist()
            linewidths = np.repeat(np.array(all_lws), seg_counts, axis=0).tolist()
            lc = LineCollection(segments, colors=colors, linewidths=linewidths, alpha=0.75, zorder=10)
            ax.add_collection(lc)
            ax.autoscale_view()
        else:
            segments = []
            colors = []
            linewidths = []

        if highlight_mode != 'grouped' and not too_many:
            if highlight_mode == 'none':
                # 不突出日期时: 显示每一天的图例
                for i in range(n_dates):
                    # v3.0fix: 色盲友好模式
                    if getattr(__builtins__, '_colorblind_mode', False):
                        c = COLORBLIND_SAFE_PALETTE[i % len(COLORBLIND_SAFE_PALETTE)]
                    else:
                        c = _get_plt().cm.tab10(i % 10)
                    ax.plot([], [], color=c, lw=1.5, label=dates[i])
            else:
                first_color = colors[0] if colors else weekday_color
                first_lw = linewidths[0] if linewidths else 1.5
                ax.plot([], [], color=first_color, lw=first_lw, label=dates[0])

    anomaly_handle = None
    if mark_anomalies:
        # v2.15: vectorized anomaly detection - precompute all anomaly coords, single scatter
        # v2.21fix: 零负荷或极小负值是正常数据(光伏返送),仅< -1e-6 为异常
        anomaly_mask = load_array < -1e-6
        anomaly_rows, anomaly_cols = np.where(anomaly_mask)
        if len(anomaly_rows) > 0:
            # respect cancel in hot path
            if cancel_event is not None and cancel_event.is_set():
                return
            anomaly_handle = ax.scatter(x[anomaly_cols], load_array[anomaly_rows, anomaly_cols],
                      color='red', marker='x', s=30, zorder=50, label='_nolegend_')

    avg = np.nanmean(load_array, axis=0)
    if show_avg:
        if idx_down is not None:
            x_plt = x[idx_down]
            y_plt = avg[idx_down]
        else:
            x_plt, y_plt = x, avg
        ax.plot(x_plt, y_plt, label=CurveLabel.AVERAGE.value, color='black' if not dark_theme else 'white', ls='--', lw=2.0, zorder=20)

    if show_max_demand:
        if cancel_event is not None and cancel_event.is_set():
            return
        # 优化:统一使用滑动窗口需量,符合行业标准
        max_demand_val, _ = _calc_sliding_window_demand(load_array, time_labels)
        if max_demand_val > 0:
            ax.axhline(y=max_demand_val, color='blue' if not dark_theme else 'cyan', ls='--', lw=2.0,
                      label=f'{CurveLabel.MAX_DEMAND.value}({max_demand_val:.2f})', zorder=25)

    if fit_types:
        for _nm, (curve, lab) in _compute_fits(x, load_array, fit_types).items():
            if idx_down is not None:
                x_plt = x[idx_down]
                y_plt = curve[idx_down]
            else:
                x_plt, y_plt = x, curve
            ax.plot(x_plt, y_plt, label=lab, ls='-.', lw=2.0, zorder=20)

    # ── 算法拟合曲线渲染 (v2.8) ──
    if enable_fit_overlay and fit_algorithm != 'none' and fit_algorithm in FIT_ALGORITHM_NAMES:
        fitted, fit_meta = compute_fitted_curves(load_array, algorithm=fit_algorithm,
                                        fit_percentile=opts.get('fit_percentile', 90.0),
                                        fit_n_clusters=opts.get('fit_n_clusters', 3),
                                        fit_n_components=opts.get('fit_n_components', 0.90))
        colors = FIT_ALGORITHM_COLORS.get(fit_algorithm, ('#4A7FB5', '#C8815A', '#5A9E6F'))
        for i, (curve, lab) in enumerate(fitted):
            color = colors[i % len(colors)]
            # 对齐时间点:拟合曲线可能因 NaN 列裁剪而变短
            curve_len = len(curve)
            if curve_len < n_times:
                # 填充 NaN 以保持对齐
                padded = np.full(n_times, np.nan)
                padded[:curve_len] = curve
                curve = padded
            elif curve_len > n_times:
                curve = curve[:n_times]
            if idx_down is not None:
                x_plt = x[idx_down]
                y_plt = curve[idx_down]
            else:
                x_plt, y_plt = x, curve
            # v2.28fix: 深色主题下用QColor.lighter()提亮,替代硬编码RGB偏移
            if dark_theme:
                color = QColor(color).lighter(150).name()
            ax.plot(x_plt, y_plt, label=f'[拟合] {lab}', color=color, lw=2.8, ls='-', zorder=35, alpha=0.9)

    if bill and bill.get('type') == 'capacity' and bill.get('value'):
        ax.axhline(y=bill['value'], color='red' if not dark_theme else 'lightcoral', ls=':', lw=2.0,
                  label=f'{CurveLabel.CAPACITY_LINE.value}({bill["value"]:.2f})', zorder=30)

    # ── 图例渲染 ──
    handles, labels = ax.get_legend_handles_labels()
    filtered_handles, filtered_labels = [], []
    for handle, label in zip(handles, labels, strict=False):
        if label == '_nolegend_':
            continue
        filtered_handles.append(handle)
        filtered_labels.append(label)

    if show_daily and too_many:  # v2.28fix: 曲线过多时始终显示汇总图例,不依赖highlight_mode
        filtered_handles.append(mpatches.Patch(color=weekday_color, alpha=0.75, label=f'每日曲线({n_dates}条)'))
        filtered_labels.append(f'每日曲线({n_dates}条)')

    if periods:
        # v3.2.31fix（F-PLOT-07）：图例只列实际存在的类型（原无条件列充+放，只有充电也出现放电）。
        _types = {p["type"] for p in _expand_overnight(periods)}
        if _types & {PeriodType.CHARGE, PeriodType.CHARGE_LABEL}:
            filtered_handles.append(mpatches.Patch(color=ColorConst.CHARGE_BG, alpha=0.6,
                                                   label=PeriodType.CHARGE_LABEL.value))
            filtered_labels.append(PeriodType.CHARGE_LABEL.value)
        if _types & {PeriodType.DISCHARGE, PeriodType.DISCHARGE_LABEL}:
            filtered_handles.append(mpatches.Patch(color=ColorConst.DISCHARGE_BG, alpha=0.6,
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
        filtered_handles.append(mpatches.Patch(color='red', alpha=0.6, label='异常值(零/负)'))
        filtered_labels.append('异常值(零/负)')

    if filtered_handles or mark_anomalies:
        legend_kwargs = dict(handles=filtered_handles, labels=filtered_labels, fontsize=9)
        if dark_theme:
            legend_kwargs.update(facecolor='#333333', edgecolor='#666666', labelcolor='white')
        if legend_position == 'bottom':
            legend_kwargs.update(loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=4)
        else:
            legend_kwargs.update(bbox_to_anchor=(1.02, 1), loc='upper left')
        ax.legend(**legend_kwargs)

    # v2.22: 图表美化--网格、坐标轴、边框全面优化
    # v2.22: 同步旧版 v2.3 经典图表样式
    if title:
        ax.set_title(title, fontsize=16, fontweight='bold', pad=12)
    ax.set_xlabel('时间', fontsize=12)
    ax.set_ylabel('负荷值', fontsize=12)
    if n_times >= 25:
        step = max(1, n_times // 24)
        idxs = list(range(0, n_times, step))
        pp_val = n_times / 24.0 if n_times > 0 else 1
        # v3.2.31fix（F-PLOT-08）：n_times 非 24 整数倍时 int(i//pp) 会产生重复刻度
        # （100 点出现两个 00:00）；改四舍五入 + 去重。
        _idxs2, lbls, _seen = [], [], set()
        for i in idxs:
            lab = f"{int(round(i / pp_val)) % 24:02d}:00"
            if lab in _seen:
                continue
            _seen.add(lab)
            _idxs2.append(i)
            lbls.append(lab)
        ax.set_xticks(_idxs2)
        ax.set_xticklabels(lbls, rotation=45, fontsize=9)
    else:
        # v3.2.31fix（F-PLOT-05）：time_labels 与点数不一致时 set_xticklabels 长度不等会抛
        # ValueError（2 点 + 3 标签整图渲染失败）；按可用长度对齐，否则退回索引标签。
        label_count = len(time_labels) if time_labels is not None else 0
        if label_count >= n_times:
            _labels = [str(t)[:5] for t in list(time_labels)[:n_times]]
        else:
            _labels = [str(i) for i in range(n_times)]
        ax.set_xticks(range(n_times))
        ax.set_xticklabels(_labels, rotation=45, fontsize=9)
    ax.grid(True, alpha=0.3)

def _plot_curves(dates, load, time_labels, title, outpath, opts=None, bill=None, periods=None, ctitle=None, cancel_event=None, output_format='png'):
    _init_matplotlib()
    ext = f'.{output_format}'
    # 使用唯一临时文件,避免多进程冲突
    try:
        fd, tmp_path = tempfile.mkstemp(suffix=ext, prefix='loadcurve_', dir=os.path.dirname(outpath))
        os.close(fd)
    except Exception:
        tmp_path = outpath + '.tmp'
    fig = None
    try:
        with _get_plt().rc_context({'font.sans-serif': ['Microsoft YaHei', 'SimHei', 'Noto Sans CJK SC', 'DejaVu Sans'],
                             'axes.unicode_minus': False}):
            if opts is None:
                opts = {'show_daily': True, 'show_avg': True, 'fit_types': [], 'show_max_demand': False,
                        'highlight_mode': 'none', 'mark_anomalies': False, 'dark_theme': False}
            dark = opts.get('dark_theme', False)
            enable_holiday = opts.get('highlight_mode', 'none') in ('holiday', 'grouped')
            precomputed_day_types = [_get_day_type(d, enable_holiday=enable_holiday) for d in dates]
            fig, ax = _get_plt().subplots(figsize=EXPORT_FIGSIZE)
            if dark:
                fig.patch.set_facecolor('#1e1e1e')
                ax.set_facecolor('#2e2e2e')
            if cancel_event and cancel_event.is_set():
                return False
            # 传递 cancel_event 以实现绘图循环内提前退出
            _draw_curves_core(ax, dates, load, time_labels, ctitle or title, opts, bill, periods,
                              precomputed_day_types=precomputed_day_types, cancel_event=cancel_event)
            if cancel_event and cancel_event.is_set():
                return False
            fig.tight_layout()
            if cancel_event and cancel_event.is_set():
                return False
            os.makedirs(os.path.dirname(outpath), exist_ok=True)
            if cancel_event and cancel_event.is_set():
                return False
            # ✅ 优化:savefig 前再次检查取消,支持 SVG/PDF 等格式
            if cancel_event and cancel_event.is_set():
                return False
            fig.savefig(tmp_path, dpi=EXPORT_DPI, bbox_inches='tight', format=output_format)
            os.replace(tmp_path, outpath)
            return True
    except np.linalg.LinAlgError:
        raise RuntimeError("数据矩阵运算异常,可能包含无效值") from None
    except ValueError as e:
        raise RuntimeError(f"数据形状错误: {e}") from e
    except MemoryError:
        raise RuntimeError("绘图时内存不足,请减少数据量或关闭其他程序") from None
    except Exception as e:
        raise RuntimeError(f"绘图失败: {e}") from e
    finally:
        if fig is not None:
            _get_plt().close(fig)
        if os.path.exists(tmp_path):
            with suppress(Exception):
                os.remove(tmp_path)
        gc.collect()

def _plot_single_worker(data, title_template, filename_template, output_dir, classify, opts, bill, price_periods, multiplier, cancel_event=None, output_format='png'):
    reserved_path = None
    try:
        if cancel_event and cancel_event.is_set():
            return False, "已取消"
        ctx = {
            'year_month': data['month_str'],
            'table_no': data.get('table_no', '未命名'),
            'asset': data.get('asset', '未命名'),
            'sheet': data.get('sheet', '')
        }
        title = parse_title_template(title_template, ctx) if title_template else generate_default_title(ctx)
        fname = generate_filename(filename_template, ctx, ext=f'.{output_format}')
        asset_name = _sanitize_name(data.get('asset', '未命名'))
        out_dir = os.path.join(output_dir, asset_name) if classify else output_dir
        os.makedirs(out_dir, exist_ok=True)
        outpath = os.path.join(out_dir, fname)
        # 重名自动加序号（原子占位，移植自 Fusion v2.3.9fix P1-6）：
        # 原来用 os.path.exists 判断重名，两个绘图进程会同时认为同名文件不存在，
        # 后写者覆盖先写者（批量出图丢图）。改为 O_CREAT|O_EXCL 只有一个进程拿到该名。
        base, ext = os.path.splitext(outpath)
        reserved = None
        for counter in range(0, 1000):
            cand = outpath if counter == 0 else f"{base}_{counter}{ext}"
            try:
                fd = os.open(cand, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
            except FileExistsError:
                continue
            # 先记录占位文件，确保后续异常也能进入 finally 清理
            reserved_path = cand
            os.close(fd)
            reserved = cand
            break
        if reserved is None:
            return False, "文件名冲突已达上限，无法生成: " + outpath
        outpath = reserved
        dates = data['date_labels']
        load = np.asarray(data['load_array']) * multiplier
        time_labels = data['time_labels']

        periods = []
        month_str = data['month_str']
        if price_periods and month_str:
            m = month_str.split('-')[1] if '-' in month_str else month_str
            periods = price_periods.get(str(int(m)), [])

        success = _plot_curves(dates, load, time_labels, title, outpath,
                               opts.to_dict() if hasattr(opts, 'to_dict') else opts,
                               bill, periods, ctitle=title, cancel_event=cancel_event, output_format=output_format)
        if success:
            reserved_path = None
            return True, outpath
        return False, "绘图函数返回失败"
    except Exception as e:
        return False, _translate_error(type(e), str(e))
    finally:
        # 失败/取消时把占位的空文件清掉，不留 0 字节 png
        if reserved_path:
            with suppress(Exception):
                os.remove(reserved_path)

