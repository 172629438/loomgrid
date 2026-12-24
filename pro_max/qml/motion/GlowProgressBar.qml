import QtQuick
import QtQuick.Controls.Basic as B
import "Ink.js" as Ink

B.ProgressBar {
    id: root

    required property Motion motion

    readonly property var tk: motion.tokens

    property bool showText: true
    property string displayText: ""
    property bool animateHue: true

    readonly property real ratio:
        to > from
        ? Math.max(0, Math.min(1, (value - from) / (to - from)))
        : 0

    readonly property bool flowing:
        visible
        && enabled
        && motion.animated
        && ratio > 0
        && !indeterminate

    property real phase: 0

    from: 0
    to: 100

    padding: 0

    implicitWidth: 240
    implicitHeight: 20

    NumberAnimation {
        target: root
        property: "phase"

        running: root.flowing

        from: 0
        to: 1

        duration: Math.max(800, root.motion.d4 * 2)
        loops: Animation.Infinite

        easing.type: Easing.Linear
    }

    onPhaseChanged: {
        if (flowing)
            paintLayer.requestPaint()
    }

    onRatioChanged: paintLayer.requestPaint()

    onFlowingChanged: {
        if (!flowing)
            phase = 0

        paintLayer.requestPaint()
    }

    onAnimateHueChanged: paintLayer.requestPaint()

    background: Rectangle {
        color: root.tk.bgRaised
        radius: height / 2

        border.width: 1
        border.color: root.tk.lineSubtle
    }

    contentItem: Item {
        Canvas {
            id: paintLayer

            anchors.fill: parent
            antialiasing: true

            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()

            onPaint: {
                var ctx = getContext("2d")

                Ink.clear(ctx, width, height)

                if (root.indeterminate)
                    return

                var fillWidth = Math.floor(width * root.ratio)
                var radius = height / 2

                if (fillWidth <= radius)
                    return

                var shift = root.animateHue && root.flowing
                          ? 0.035 * Math.sin(root.phase * Math.PI * 2)
                          : 0

                var gradient = ctx.createLinearGradient(
                    0, 0, width, 0
                )

                gradient.addColorStop(
                    0,
                    Qt.hsla(0.58 + shift, 0.70, 0.55, 1)
                )

                gradient.addColorStop(
                    0.5,
                    Qt.hsla(0.70 + shift, 0.70, 0.55, 1)
                )

                gradient.addColorStop(
                    1,
                    Qt.hsla(0.82 + shift, 0.70, 0.50, 1)
                )

                ctx.save()

                Ink.rounded(
                    ctx, 0, 0,
                    fillWidth, height,
                    radius
                )

                ctx.clip()

                ctx.fillStyle = gradient
                ctx.fillRect(0, 0, fillWidth, height)

                if (root.flowing) {
                    var gx = Math.floor(
                        width * root.phase * 1.5
                    ) - 30

                    var glow = ctx.createLinearGradient(
                        gx, 0, gx + 60, 0
                    )

                    glow.addColorStop(
                        0,
                        Ink.rgba(255, 255, 255, 0)
                    )

                    glow.addColorStop(
                        0.5,
                        Ink.rgba(255, 255, 255, 70 / 255)
                    )

                    glow.addColorStop(
                        1,
                        Ink.rgba(255, 255, 255, 0)
                    )

                    ctx.fillStyle = glow
                    ctx.fillRect(0, 0, fillWidth, height)
                }

                ctx.restore()
            }
        }

        Rectangle {
            visible: root.indeterminate

            height: parent.height
            width: parent.width * 0.30

            radius: height / 2

            color: root.tk.accent

            x: root.motion.animated
               ? 0
               : (parent.width - width) / 2

            SequentialAnimation on x {
                running: root.indeterminate
                         && root.visible
                         && root.motion.animated

                loops: Animation.Infinite

                NumberAnimation {
                    from: 0
                    to: Math.max(0, paintLayer.width * 0.70)

                    duration: Math.max(500, root.motion.d4)
                    easing.type: Easing.InOutCubic
                }

                NumberAnimation {
                    from: Math.max(0, paintLayer.width * 0.70)
                    to: 0

                    duration: Math.max(500, root.motion.d4)
                    easing.type: Easing.InOutCubic
                }
            }
        }

        Text {
            anchors.centerIn: parent

            visible: root.showText
                     && !root.indeterminate
                     && root.ratio > 0

            text: root.displayText.length > 0
                  ? root.displayText
                  : Math.round(root.ratio * 100) + "%"

            font.pixelSize: root.tk.fs2
            font.bold: true

            // 中央文字确实落入填充区后才切换亮色。
            color: root.ratio >= 0.55
                   ? "white"
                   : root.tk.textSecondary

            textFormat: Text.PlainText
        }
    }
}
