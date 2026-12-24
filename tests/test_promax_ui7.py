from __future__ import annotations

import importlib.util
import os
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
QML_ROOT = ROOT / "pro_max" / "qml"
MOTION_ROOT = QML_ROOT / "motion"

HAS_QT = importlib.util.find_spec("PySide6") is not None


class TestProMaxMotionSources(unittest.TestCase):
    def test_required_components_exist(self):
        files = (
            "Motion.qml",
            "Ink.js",
            "RippleButton.qml",
            "GlowProgressBar.qml",
            "ParticleOverlay.qml",
            "WindowAnimator.qml",
            "AnimatedDialog.qml",
            "Toast.qml",
            "ToastManager.qml",
            "Stage.qml",
            "MappingProgressTransition.qml",
            "BlueprintTransition.qml",
            "Splash.js",
            "SplashAnimation.qml",
            "TourOverlay.qml",
            "Effects.qml",
        )

        for name in files:
            with self.subTest(name=name):
                path = MOTION_ROOT / name

                self.assertTrue(path.is_file(), path)
                self.assertTrue(
                    path.read_text(encoding="utf-8").strip()
                )

    def test_no_widget_or_python_dependency_in_motion(self):
        forbidden = (
            "PySide6",
            "QWidget",
            "QPainter",
            "QOpenGLWidget",
            "QEventLoop",
            "processEvents(",
            "gc.disable(",
        )

        for path in MOTION_ROOT.iterdir():
            if path.suffix not in {".qml", ".js"}:
                continue

            text = path.read_text(encoding="utf-8")

            for token in forbidden:
                with self.subTest(file=path.name, token=token):
                    self.assertNotIn(token, text)

    def test_particle_budget_declared(self):
        text = (
            MOTION_ROOT / "Motion.qml"
        ).read_text(encoding="utf-8")

        self.assertIn("particleLimit: 70", text)
        self.assertIn("toastLimit: 3", text)

    def test_no_extra_qml_effects_dependency(self):
        for path in MOTION_ROOT.glob("*.qml"):
            text = path.read_text(encoding="utf-8")

            with self.subTest(file=path.name):
                self.assertNotIn(
                    "import Qt5Compat.GraphicalEffects",
                    text,
                )

                self.assertNotIn(
                    "import QtQuick.Particles",
                    text,
                )


@unittest.skipUnless(HAS_QT, "UI 测试需要现有 PySide6")
class TestProMaxMotionQml(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        os.environ.setdefault("QSG_RHI_BACKEND", "software")

        from PySide6.QtCore import QCoreApplication
        from PySide6.QtWidgets import QApplication

        existing = QCoreApplication.instance()

        if existing is not None and not isinstance(
            existing, QApplication
        ):
            from PySide6.QtGui import QGuiApplication

            if not isinstance(existing, QGuiApplication):
                raise unittest.SkipTest(
                    "当前测试进程只有 QCoreApplication，"
                    "请独立执行 UI 测试"
                )

        cls.app = existing or QApplication(
            ["test_promax_ui7"]
        )

        cls.app.setQuitOnLastWindowClosed(False)

    def setUp(self):
        from PySide6.QtCore import QUrl
        from PySide6.QtQml import QQmlComponent, QQmlEngine

        self.engine = QQmlEngine()
        self.warnings = []

        def collect_warnings(errors):
            self.warnings.extend(
                error.toString() for error in errors
            )

        self.engine.warnings.connect(collect_warnings)

        self.component = QQmlComponent(self.engine)

        source = r"""
import QtQuick
import QtQuick.Controls
import "motion" as Fx
import "motion/Splash.js" as Splash

ApplicationWindow {
    id: win

    visible: true

    width: 1000
    height: 720

    property int mappingFinished: 0
    property int mappingAborted: 0
    property int splashFinished: 0
    property int blueprintFinished: 0
    property int tourFinished: 0
    property int acceptedCount: 0
    property int rejectedCount: 0

    property int lastTicket: -1

    property bool firstTour: false
    property bool duplicateTour: false

    property bool firstReport: false
    property bool staleReport: true

    property real sampledProgress: -1
    property real sampledSoc: -1

    property int curveCount: -1
    property int pointCount: -1
    property int pulseCount: -1
    property int particleBudget: -1

    property int crystalNodes: -1
    property int crystalEdges: -1

    property int sampledToastCount: -1
    property int sampledParticleCount: -1

    property bool sampledPlaying: false
    property bool sampledFlowing: false

    property real sampledRatio: -1

    QtObject {
        id: theme

        property color bgBase: "#F3F6FA"
        property color bgPanel: "#FFFFFF"
        property color bgRaised: "#E6EDF5"

        property color textPrimary: "#152030"
        property color textSecondary: "#52657B"
        property color textTertiary: "#8795A8"

        property color accent: "#3478D5"
        property color accentInk: "#FFFFFF"

        property color lineSubtle: "#DCE3EC"
        property color danger: "#C74747"

        property int fs1: 10
        property int fs2: 12
        property int fs3: 14
        property int fs4: 16
        property int fs5: 18
        property int fs6: 21
        property int fs7: 25
        property int fs8: 32

        property int dur1: 40
        property int dur2: 60
        property int dur3: 80
        property int dur4: 100

        property int rad1: 4
        property int rad2: 6
        property int rad3: 10
        property int rad4: 14
    }

    Fx.Motion {
        id: motion

        tokens: theme
    }

    Fx.Effects {
        id: fx

        parent: win.Overlay.overlay

        motion: motion
    }

    Fx.RippleButton {
        id: ripple

        x: 80
        y: 100

        width: 160
        height: 44

        motion: motion

        text: "测试按钮"
    }

    Fx.GlowProgressBar {
        id: progress

        x: 80
        y: 180

        width: 320
        height: 24

        motion: motion

        value: 50
    }

    Fx.AnimatedDialog {
        id: dialog

        motion: motion
        animator: fx.animator

        width: 360
        height: 220

        onAccepted: ++win.acceptedCount
        onRejected: ++win.rejectedCount
    }

    Fx.SplashAnimation {
        id: splash

        motion: motion

        seed: 42

        onFinished: ++win.splashFinished
    }

    Connections {
        target: fx.mapping

        function onFinished() {
            ++win.mappingFinished
        }

        function onAborted() {
            ++win.mappingAborted
        }
    }

    Connections {
        target: fx.blueprint

        function onFinished() {
            ++win.blueprintFinished
        }
    }

    Connections {
        target: fx.tour

        function onFinished() {
            ++win.tourFinished
        }
    }

    function reduced() {
        motion.reduceMotion = true
    }

    function animated() {
        motion.reduceMotion = false
        motion.particles = true
    }

    function toastBurst() {
        for (var i = 0; i < 8; ++i)
            fx.toast("通知 " + i, "info", 10000)

        sampledToastCount = fx.toasts.count
    }

    function shortToast() {
        fx.toasts.clear()
        fx.toast("短通知", "success", 30)
    }

    function sampleToastCount() {
        sampledToastCount = fx.toasts.count
    }

    function startMapping() {
        lastTicket = fx.startMapping(true)
    }

    function reportProgress() {
        firstReport = fx.mapping.report(lastTicket, 70)

        fx.mapping.report(lastTicket, 20)

        sampledProgress = fx.mapping.percentage
    }

    function finishMapping() {
        fx.mapping.report(lastTicket, 100)
        fx.mapping.report(lastTicket, 100)
    }

    function abortMapping() {
        fx.mapping.fail(lastTicket)
    }

    function checkStaleMapping() {
        var oldTicket = lastTicket

        lastTicket = fx.startMapping(true)

        staleReport = fx.mapping.report(oldTicket, 100)

        sampledProgress = fx.mapping.percentage
    }

    function startTour() {
        firstTour = fx.showTourGuide({
            "file_list": ripple
        })

        duplicateTour = fx.showTourGuide({
            "file_list": ripple
        })
    }

    function finishTour() {
        fx.tour.skip()
        fx.tour.skip()
    }

    function testTourFallback() {
        fx.tour.nextStep()
        fx.tour.nextStep()
        fx.tour.nextStep()
        fx.tour.nextStep()
    }

    function startSplash() {
        splash.startAnimation()
    }

    function finishSplash() {
        splash.finishEarly()
        splash.finishEarly()
    }

    function testBlueprint() {
        fx.blueprint.buildCrystal()

        crystalNodes = fx.blueprint.nodes.length
        crystalEdges = fx.blueprint.edges.length

        fx.startBlueprint([])
    }

    function startParticles() {
        fx.animator.startAssembly(
            Qt.rect(0, 0, 5000, 5000),
            theme.accent
        )

        sampledParticleCount = fx.animator.particleCount
        sampledPlaying = fx.animator.playing
    }

    function sampleParticles() {
        sampledParticleCount = fx.animator.particleCount
        sampledPlaying = fx.animator.playing
    }

    function disableParticles() {
        motion.particles = false
    }

    function sampleProgressBar() {
        sampledRatio = progress.ratio
        sampledFlowing = progress.flowing
    }

    function zeroRange() {
        progress.from = 0
        progress.to = 0

        sampledRatio = progress.ratio
    }

    function openDialog() {
        dialog.open()
    }

    function acceptDialog() {
        dialog.accept()
    }

    function rejectDialog() {
        dialog.reject()
    }

    function inspectSplashScene() {
        var scene = Splash.createScene(
            42,
            999,
            false,
            new Date(2025, 5, 1)
        )

        curveCount = scene.curves.length
        pointCount = scene.curves[0].length
        pulseCount = scene.pulses.length
        particleBudget = scene.particles.length

        sampledSoc = Splash.timeline(6100).soc
    }

    function cleanup() {
        motion.reduceMotion = true

        fx.reset()

        if (splash.running)
            splash.finishEarly()

        if (dialog.visible)
            dialog.close()

        close()
    }
}
"""

        base_url = QUrl.fromLocalFile(
            str(QML_ROOT / "_motion_test_harness.qml")
        )

        self.component.setData(
            source.encode("utf-8"),
            base_url,
        )

        self.assertFalse(
            self.component.isError(),
            "\n".join(
                error.toString()
                for error in self.component.errors()
            ),
        )

        self.window = self.component.create()

        self.assertIsNotNone(
            self.window,
            "\n".join(
                error.toString()
                for error in self.component.errors()
            ),
        )

        self.wait(40)

    def tearDown(self):
        from PySide6.QtCore import QCoreApplication, QEvent

        window = getattr(self, "window", None)

        if window is not None:
            window.cleanup()
            window.deleteLater()

            self.app.processEvents()

        self.engine.deleteLater()

        QCoreApplication.sendPostedEvents(
            None,
            QEvent.Type.DeferredDelete,
        )

        super().tearDown()

    def wait(self, milliseconds):
        from PySide6.QtTest import QTest

        QTest.qWait(milliseconds)

    def value(self, name):
        return self.window.property(name)

    def test_all_components_load(self):
        self.assertIsNotNone(self.window)

        relevant = [
            warning
            for warning in self.warnings
            if "/motion/" in warning.replace("\\", "/")
        ]

        self.assertEqual(relevant, [])

    def test_toast_limit(self):
        self.window.reduced()
        self.window.toastBurst()

        self.assertEqual(
            self.value("sampledToastCount"),
            3,
        )

    def test_toast_dismisses_without_animation(self):
        self.window.reduced()
        self.window.shortToast()

        self.wait(120)

        self.window.sampleToastCount()

        self.assertEqual(
            self.value("sampledToastCount"),
            0,
        )

    def test_progress_monotonic_and_finish_once(self):
        self.window.reduced()

        self.window.startMapping()
        self.window.reportProgress()

        self.assertTrue(
            self.value("firstReport")
        )

        self.assertEqual(
            self.value("sampledProgress"),
            70,
        )

        self.assertEqual(
            self.value("mappingFinished"),
            0,
        )

        self.window.finishMapping()
        self.wait(40)

        self.assertEqual(
            self.value("mappingFinished"),
            1,
        )

    def test_old_mapping_ticket_is_ignored(self):
        self.window.reduced()

        self.window.startMapping()
        self.window.abortMapping()

        self.wait(30)

        self.assertEqual(
            self.value("mappingAborted"),
            1,
        )

        self.window.checkStaleMapping()

        self.assertFalse(
            self.value("staleReport")
        )

        self.assertEqual(
            self.value("sampledProgress"),
            0,
        )

    def test_mapping_reduce_motion_mid_operation(self):
        self.window.animated()
        self.window.startMapping()

        self.window.reportProgress()
        self.window.reduced()

        self.wait(50)

        self.assertEqual(
            self.value("mappingFinished"),
            0,
        )

        self.window.finishMapping()
        self.wait(40)

        self.assertEqual(
            self.value("mappingFinished"),
            1,
        )

    def test_tour_lock_and_cleanup(self):
        self.window.reduced()

        self.window.startTour()
        self.wait(30)

        self.assertTrue(
            self.value("firstTour")
        )

        self.assertFalse(
            self.value("duplicateTour")
        )

        self.window.finishTour()
        self.wait(40)

        self.assertEqual(
            self.value("tourFinished"),
            1,
        )

        self.window.startTour()
        self.wait(30)

        self.assertTrue(
            self.value("firstTour")
        )

    def test_tour_missing_target_fallback(self):
        self.window.reduced()

        self.window.startTour()
        self.wait(40)

        self.window.testTourFallback()
        self.wait(40)

        self.assertEqual(
            self.value("tourFinished"),
            1,
        )

    def test_splash_reduced_motion_finishes_once(self):
        self.window.reduced()

        self.window.startSplash()
        self.window.finishSplash()

        self.wait(40)

        self.assertEqual(
            self.value("splashFinished"),
            1,
        )

    def test_splash_curve_structure(self):
        self.window.inspectSplashScene()

        self.assertEqual(self.value("curveCount"), 6)
        self.assertEqual(self.value("pointCount"), 96)
        self.assertEqual(self.value("pulseCount"), 25)
        self.assertEqual(self.value("particleBudget"), 36)

        self.assertAlmostEqual(
            self.value("sampledSoc"),
            0.05,
            places=5,
        )

    def test_blueprint_geometry(self):
        self.window.reduced()
        self.window.testBlueprint()

        self.assertEqual(
            self.value("crystalNodes"),
            19,
        )

        self.assertEqual(
            self.value("crystalEdges"),
            28,
        )

        self.assertEqual(
            self.value("blueprintFinished"),
            1,
        )

    def test_particle_limit(self):
        self.window.animated()
        self.window.startParticles()

        self.assertEqual(
            self.value("sampledParticleCount"),
            70,
        )

        self.assertTrue(
            self.value("sampledPlaying")
        )

    def test_disable_particles_while_playing(self):
        self.window.animated()
        self.window.startParticles()

        self.window.disableParticles()
        self.window.sampleParticles()

        self.assertFalse(
            self.value("sampledPlaying")
        )

        self.assertEqual(
            self.value("sampledParticleCount"),
            0,
        )

    def test_progress_reduce_motion(self):
        self.window.reduced()
        self.window.sampleProgressBar()

        self.assertAlmostEqual(
            self.value("sampledRatio"),
            0.5,
        )

        self.assertFalse(
            self.value("sampledFlowing")
        )

    def test_progress_zero_range(self):
        self.window.zeroRange()

        self.assertEqual(
            self.value("sampledRatio"),
            0,
        )

    def test_dialog_accept_reject(self):
        self.window.reduced()

        self.window.openDialog()
        self.wait(30)

        self.window.acceptDialog()
        self.wait(30)

        self.assertEqual(
            self.value("acceptedCount"),
            1,
        )

        self.window.openDialog()
        self.wait(30)

        self.window.rejectDialog()
        self.wait(30)

        self.assertEqual(
            self.value("rejectedCount"),
            1,
        )


if __name__ == "__main__":
    unittest.main()
