import QtQuick

ParticleOverlay {
    id: root

    property real surfaceOpacity: 1

    property bool exiting: false

    signal exitReady()

    function rectFor(item) {
        if (!item || !item.visible)
            return Qt.rect(0, 0, width, height)

        return item.mapToItem(
            root,
            0,
            0,
            item.width,
            item.height
        )
    }

    function appear(item) {
        if (!motion.allowParticles)
            return

        startAssembly(rectFor(item), tk.accent)
    }

    function disappear(item) {
        if (!motion.allowParticles)
            return

        startDisassembly(rectFor(item), tk.accent)
    }

    function enterWindow() {
        fadeOut.stop()
        fadeIn.stop()

        exiting = false

        if (!motion.animated) {
            surfaceOpacity = 1
            return
        }

        surfaceOpacity = 0

        fadeIn.start()

        if (motion.allowParticles) {
            startAssembly(
                Qt.rect(0, 0, width, height),
                tk.accent
            )
        }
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

        if (motion.allowParticles) {
            startDisassembly(
                Qt.rect(0, 0, width, height),
                tk.accent
            )
        }

        fadeOut.start()
    }

    function completeExit() {
        if (!exiting)
            return

        exiting = false
        surfaceOpacity = 0

        exitReady()
    }

    function resetWindow() {
        fadeIn.stop()
        fadeOut.stop()

        cancel()

        exiting = false
        surfaceOpacity = 1
    }

    NumberAnimation {
        id: fadeIn

        target: root
        property: "surfaceOpacity"

        to: 1

        duration: root.motion.d3
        easing.type: Easing.OutCubic
    }

    NumberAnimation {
        id: fadeOut

        target: root
        property: "surfaceOpacity"

        to: 0

        duration: root.motion.d3
        easing.type: Easing.InOutCubic

        onFinished: root.completeExit()
    }

    Connections {
        target: root.motion

        function onReduceMotionChanged() {
            if (!root.motion.reduceMotion)
                return

            fadeIn.stop()
            fadeOut.stop()

            if (root.exiting)
                root.completeExit()
            else
                root.surfaceOpacity = 1
        }
    }
}
