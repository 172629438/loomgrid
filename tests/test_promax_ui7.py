# -*- coding: utf-8 -*-
"""v0.7 动效重构回归：静默、确定、可降级。

覆盖：
- 粒子/波纹/旧 Canvas 转场已从 Pro Max motion 目录移除；
- Motion 只保留开关、语义时长与 reduced-motion；
- WindowAnimator 只做 opacity/微缩放 + 单次顶部光缝；
- Toast 悬停暂停、同文案去重、满三上限、无回弹；
- 在离屏 QQmlEngine 中真实加载 Motion/Effects/Toast 并跑进入/退出/降级。
"""
from __future__ import annotations

import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QML_ROOT = ROOT / 'pro_max' / 'qml'
MOTION_ROOT = QML_ROOT / 'motion'


class TestMotionSources(unittest.TestCase):
    def test_active_components_exist(self):
        for name in ('Motion.qml', 'Effects.qml', 'WindowAnimator.qml',
                     'Toast.qml', 'ToastManager.qml'):
            self.assertTrue((MOTION_ROOT / name).is_file(), name)

    def test_old_particle_stack_is_removed(self):
        for name in ('ParticleOverlay.qml', 'Ink.js', 'RippleButton.qml',
                     'AnimatedDialog.qml', 'SplashAnimation.qml',
                     'GlowProgressBar.qml', 'MappingProgressTransition.qml',
                     'BlueprintTransition.qml', 'TourOverlay.qml', 'Stage.qml'):
            self.assertFalse((MOTION_ROOT / name).exists(), name)

    def test_motion_has_no_particle_language(self):
        text = (MOTION_ROOT / 'Motion.qml').read_text(encoding='utf-8')
        for key in ('enabled', 'reduceMotion', 'animated', 'introEnabled',
                    'hoverMs', 'stateMs', 'enterMs', 'exitMs'):
            self.assertIn(key, text)
        self.assertNotIn('allowParticles', text)
        self.assertNotIn('particleLimit', text)

    def test_window_animator_is_quiet(self):
        text = (MOTION_ROOT / 'WindowAnimator.qml').read_text(encoding='utf-8')
        for key in ('surfaceOpacity', 'surfaceScale', 'enterWindow',
                    'leaveWindow', 'exitReady', 'seamSweep', 'motion.enterMs',
                    'motion.exitMs'):
            self.assertIn(key, text)
        self.assertNotIn('ParticleOverlay', text)
        self.assertNotIn('Canvas', text)
        self.assertNotIn('OutBack', text)

    def test_effects_only_wires_window_and_toast(self):
        text = (MOTION_ROOT / 'Effects.qml').read_text(encoding='utf-8')
        self.assertIn('WindowAnimator', text)
        self.assertIn('ToastManager', text)
        for old in ('MappingProgressTransition', 'BlueprintTransition', 'TourOverlay'):
            self.assertNotIn(old, text)

    def test_toast_is_polite(self):
        text = (MOTION_ROOT / 'Toast.qml').read_text(encoding='utf-8')
        for key in ('HoverHandler', 'timeout.stop()', 'timeout.restart()',
                    'motion.enterMs', 'motion.exitMs'):
            self.assertIn(key, text)
        self.assertNotIn('OutBack', text)

    def test_manager_dedupes_identical_toasts(self):
        text = (MOTION_ROOT / 'ToastManager.qml').read_text(encoding='utf-8')
        self.assertIn('existing.toastMessage === message', text)
        self.assertIn('existing.toastKind === category', text)

    def test_main_motion_wiring_uses_settings(self):
        text = (QML_ROOT / 'Main.qml').read_text(encoding='utf-8')
        for key in ('enabled: app.settings.enable_particles !== false',
                    'skipIntro: app.settings.skip_animation === true',
                    'fx.animator.surfaceScale', 'fx.animator.surfaceOpacity',
                    'fx.animator.enterWindow()'):
            self.assertIn(key, text)

    def test_buttons_no_longer_scale_on_press(self):
        for path in (ROOT / 'pro/qml/LgBtn.qml',
                     ROOT / 'pro_max/qml/LgButton.qml',
                     ROOT / 'pro_max/qml/Main.qml'):
            text = path.read_text(encoding='utf-8')
            self.assertNotIn('scale: enabled && down ? 0.985 : 1', text, path.name)
            self.assertIn('theme.pressShift', text, path.name)


HAS_QT = False
try:
    import shiboken6  # noqa: F401
    from PySide6.QtCore import QCoreApplication, QEvent, QUrl
    from PySide6.QtQml import QQmlComponent, QQmlEngine
    from PySide6.QtTest import QTest
    HAS_QT = True
except Exception:  # pragma: no cover
    pass


HARNESS = r'''
import QtQuick
import QtQuick.Controls
import "motion" as Fx

ApplicationWindow {
    id: win
    visible: true
    width: 900
    height: 640

    property var tokens: ({
        "bg": "#1B1B1B", "surface": "#232323", "surfaceRaised": "#2D2D2D",
        "surfaceHover": "#343434", "surfacePressed": "#3E3E3E",
        "borderSubtle": "#333333", "borderStrong": "#858585",
        "border": "#404040", "textPrimary": "#F2F2F2",
        "textSecondary": "#C5C5C5", "textTertiary": "#A6A6A6",
        "accent": "#60B6FF", "onAccent": "#101820",
        "ok": "#79D99A", "warn": "#FFD078", "danger": "#FF9991",
        "focus": "#8ACBFF", "selection": "#153C58",
        "selectionHover": "#1B4C6C", "selectionInactive": "#353535",
        "transparent": "#00000000",
        "rad1": 4, "rad2": 8, "rad3": 12, "rad4": 16,
        "fs3": 14, "fControl": 13,
        "dur1": 50, "dur2": 60, "dur3": 80, "dur4": 100,
        "motionHover": 20, "motionState": 30,
        "motionEnter": 80, "motionExit": 50, "motionLift": 6
    })

    property int exitReadyCount: 0
    property int sampledToastCount: -1
    property real sampledOpacity: -1
    property real sampledScale: -1

    Fx.Motion {
        id: motion
        tokens: win.tokens
    }

    Fx.Effects {
        id: fx
        parent: win.Overlay.overlay
        motion: motion
    }

    Connections {
        target: fx.animator
        function onExitReady() { win.exitReadyCount += 1 }
    }

    function resetWindow() { fx.animator.resetWindow() }
    function enterWindow() { fx.animator.enterWindow() }
    function leaveWindow() { fx.animator.leaveWindow() }
    function sampleWindow() {
        win.sampledOpacity = fx.animator.surfaceOpacity
        win.sampledScale = fx.animator.surfaceScale
    }
    function setReduced(value) { motion.reduceMotion = value }
    function setEnabled(value) { motion.enabled = value }
    function setSkipIntro(value) { motion.skipIntro = value }
    function triggerToast(text, lifetime) {
        return fx.toast(text, "info", lifetime === undefined ? 3000 : lifetime)
    }
    function burstToasts() {
        for (var i = 0; i < 4; ++i)
            fx.toast("提示 " + i, "info", 3000)
    }
    function duplicateToasts() {
        fx.toast("重复提示", "info", 3000)
        fx.toast("重复提示", "info", 3000)
    }
    function sampleToastCount() { win.sampledToastCount = fx.toasts.count }
}
'''


@unittest.skipUnless(HAS_QT, '需要 PySide6 与离屏 QML')
class TestMotionQml(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
        os.environ.setdefault('QSG_RHI_BACKEND', 'software')
        from PySide6.QtGui import QGuiApplication
        app = QCoreApplication.instance()
        if app is None:
            app = QGuiApplication(['test_promax_ui7'])
        if not isinstance(app, QGuiApplication):
            raise unittest.SkipTest('当前测试进程没有 QGuiApplication')
        cls.app = app
        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        self.engine = QQmlEngine()
        self.warnings = []
        self.engine.warnings.connect(
            lambda errors: self.warnings.extend(e.toString() for e in errors))
        self.component = QQmlComponent(self.engine)
        base = QUrl.fromLocalFile(str(QML_ROOT / '_motion_test_harness.qml'))
        self.component.setData(HARNESS.encode('utf-8'), base)
        self.assertFalse(self.component.isError(),
                         '\n'.join(e.toString() for e in self.component.errors()))
        self.window = self.component.create()
        self.assertIsNotNone(self.window)
        QTest.qWait(20)

    def tearDown(self):
        if self.window is not None:
            self.window.close()
            self.window.deleteLater()
            self.app.processEvents()
        self.engine.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        super().tearDown()

    def test_components_load_without_motion_warnings(self):
        relevant = [w for w in self.warnings if '/motion/' in w.replace('\\', '/')]
        self.assertEqual(relevant, [])

    def test_enter_and_exit_settle_to_rest_and_emit_once(self):
        self.window.resetWindow()
        self.window.enterWindow()
        QTest.qWait(140)
        self.window.sampleWindow()
        self.assertAlmostEqual(self.window.property('sampledOpacity'), 1.0, places=2)
        self.assertAlmostEqual(self.window.property('sampledScale'), 1.0, places=2)
        self.window.leaveWindow()
        QTest.qWait(110)
        self.assertEqual(self.window.property('exitReadyCount'), 1)

    def test_skip_intro_snaps_in(self):
        self.window.resetWindow()
        self.window.setSkipIntro(True)
        self.window.enterWindow()
        self.window.sampleWindow()
        self.assertEqual(self.window.property('sampledOpacity'), 1.0)
        self.assertEqual(self.window.property('sampledScale'), 1.0)

    def test_disabled_motion_leaves_immediately(self):
        self.window.resetWindow()
        self.window.setEnabled(False)
        self.window.leaveWindow()
        QTest.qWait(20)
        self.assertEqual(self.window.property('exitReadyCount'), 1)

    def test_reduced_motion_snaps_enter(self):
        self.window.resetWindow()
        self.window.setReduced(True)
        self.window.enterWindow()
        self.window.sampleWindow()
        self.assertEqual(self.window.property('sampledOpacity'), 1.0)

    def test_toast_limit_is_three(self):
        self.window.burstToasts()
        self.window.sampleToastCount()
        self.assertEqual(self.window.property('sampledToastCount'), 3)

    def test_duplicate_toast_is_collapsed(self):
        self.window.duplicateToasts()
        self.window.sampleToastCount()
        self.assertEqual(self.window.property('sampledToastCount'), 1)

    def test_toast_dismisses_when_motion_off(self):
        self.window.setReduced(True)
        self.window.triggerToast('短通知', 30)
        QTest.qWait(120)
        self.window.sampleToastCount()
        self.assertEqual(self.window.property('sampledToastCount'), 0)


if __name__ == '__main__':
    unittest.main()
