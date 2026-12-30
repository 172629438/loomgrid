import QtQuick

// 窗口入场/退场：只做整面淡入 + 极轻缩放 + 一次 1px 顶部光缝。
// 取代旧版全屏粒子聚合/拆散（随机、昂贵、与高密度工作台无关）。
Item {
    id: root

    required property Motion motion

    anchors.fill: parent
    enabled: false

    readonly property var tk: motion.tokens

    property real surfaceOpacity: 1
    property real surfaceScale: 1
    property bool exiting: false

    signal exitReady()

    function enterWindow() {
        fadeIn.stop()
        fadeOut.stop()
        seamSweep.stop()
        exiting = false
        seam.opacity = 0

        if (!motion.introEnabled) {
            surfaceOpacity = 1
            surfaceScale = 1
            return
        }

        surfaceOpacity = 0
        surfaceScale = 0.992
        fadeIn.start()
        seam.x = -seam.width
        seamSweep.start()
    }

    function leaveWindow() {
        if (exiting)
            return

        fadeIn.stop()
        fadeOut.stop()
        exiting = true

        if (!motion.animated) {
            completeExit()
            return
        }

        fadeOut.start()
    }

    function completeExit() {
        if (!exiting)
            return
        exiting = false
        surfaceOpacity = 0
        surfaceScale = 0.996
        exitReady()
    }

    function resetWindow() {
        fadeIn.stop()
        fadeOut.stop()
        seamSweep.stop()
        exiting = false
        surfaceOpacity = 1
        surfaceScale = 1
        seam.opacity = 0
    }

    // 唯一签名动作：入场时顶部一条细光缝横掠一次，不参与后续交互。
    Rectangle {
        id: seam
        y: 0
        width: Math.max(160, root.width * 0.26)
        height: 2
        radius: 1
        opacity: 0
        z: 100
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: root.tk.transparent }
            GradientStop { position: 0.38; color: root.tk.accentGlow || root.tk.accent }
            GradientStop { position: 0.55; color: root.tk.accentTop || root.tk.accent }
            GradientStop { position: 0.72; color: root.tk.accentGlow || root.tk.accent }
            GradientStop { position: 1.0; color: root.tk.transparent }
        }
    }

    ParallelAnimation {
        id: fadeIn
        NumberAnimation {
            target: root
            property: "surfaceOpacity"
            to: 1
            duration: root.motion.enterMs
            easing.type: Easing.OutCubic
        }
        NumberAnimation {
            target: root
            property: "surfaceScale"
            to: 1
            duration: root.motion.enterMs
            easing.type: Easing.OutCubic
        }
    }

    ParallelAnimation {
        id: fadeOut
        NumberAnimation {
            target: root
            property: "surfaceOpacity"
            to: 0
            duration: root.motion.exitMs
            easing.type: Easing.InCubic
        }
        NumberAnimation {
            target: root
            property: "surfaceScale"
            to: 0.996
            duration: root.motion.exitMs
            easing.type: Easing.InCubic
        }
        onFinished: root.completeExit()
    }

    SequentialAnimation {
        id: seamSweep
        ParallelAnimation {
            NumberAnimation {
                target: seam
                property: "x"
                to: root.width
                duration: root.motion.enterMs + 180
                easing.type: Easing.OutCubic
            }
            NumberAnimation {
                target: seam
                property: "opacity"
                from: 0
                to: 0.85
                duration: 70
            }
        }
        NumberAnimation {
            target: seam
            property: "opacity"
            to: 0
            duration: 160
            easing.type: Easing.OutCubic
        }
    }

    Connections {
        target: root.motion
        function settleForNoMotion() {
            if (root.motion.animated)
                return
            fadeIn.stop()
            fadeOut.stop()
            seamSweep.stop()
            seam.opacity = 0
            if (root.exiting)
                root.completeExit()
            else {
                root.surfaceOpacity = 1
                root.surfaceScale = 1
            }
        }
        function onReduceMotionChanged() { settleForNoMotion() }
        function onAnimatedChanged() { settleForNoMotion() }
    }
}
