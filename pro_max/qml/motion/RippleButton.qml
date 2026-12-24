import QtQuick
import QtQuick.Controls.Basic as B
import "Ink.js" as Ink

B.Button {
    id: root

    required property Motion motion

    readonly property var tk: motion.tokens

    property bool primary: true
    property bool danger: false

    readonly property bool filled: primary || danger

    readonly property real corner: Math.min(
        tk.rad3,
        Math.max(0, height / 3)
    )

    property real hoverAmount:
        enabled && hovered && motion.animated ? 1 : 0

    property real rippleAmount: 0
    property real rippleX: width / 2
    property real rippleY: height / 2

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

    implicitWidth: Math.max(88, contentItem.implicitWidth + 36)
    implicitHeight: Math.max(38, contentItem.implicitHeight + 18)

    leftPadding: 18
    rightPadding: 18
    topPadding: 9
    bottomPadding: 9

    function setDanger(value) {
        danger = value === undefined ? true : !!value
    }

    function playRipple(x, y) {
        if (!enabled || !motion.animated)
            return

        rippleX = x >= 0 && x <= width ? x : width / 2
        rippleY = y >= 0 && y <= height ? y : height / 2

        rippleAnim.stop()
        rippleAmount = 1
        rippleAnim.start()
    }

    onPressed: playRipple(pressX, pressY)

    onEnabledChanged: {
        if (!enabled) {
            rippleAnim.stop()
            rippleAmount = 0
        }
    }

    Behavior on hoverAmount {
        enabled: root.motion.animated

        NumberAnimation {
            duration: root.hovered
                      ? root.motion.d1
                      : root.motion.d2

            easing.type: Easing.Linear
        }
    }

    NumberAnimation {
        id: rippleAnim

        target: root
        property: "rippleAmount"

        from: 1
        to: 0

        duration: Math.max(root.motion.d3, 440)
        easing.type: Easing.OutExpo
    }

    Connections {
        target: root.motion

        function onReduceMotionChanged() {
            if (root.motion.reduceMotion) {
                rippleAnim.stop()
                root.rippleAmount = 0
            }
        }
    }

    HoverHandler {
        cursorShape: root.enabled
                     ? Qt.PointingHandCursor
                     : Qt.ArrowCursor
    }

    background: Rectangle {
        id: backgroundRect

        radius: root.corner

        color: !root.enabled
               ? root.tk.bgRaised
               : root.hovered
                 ? root.tk.bgRaised
                 : root.tk.bgPanel

        border.width: root.enabled && !root.filled ? 1 : 0
        border.color: root.tk.lineSubtle

        gradient: root.enabled && root.filled
                  ? buttonGradient
                  : null

        Gradient {
            id: buttonGradient

            orientation: Gradient.Horizontal

            GradientStop {
                position: 0
                color: root.danger
                       ? root.tk.danger
                       : root.tk.accent
            }

            GradientStop {
                position: 1

                color: Qt.darker(
                    root.danger
                    ? root.tk.danger
                    : root.tk.accent,
                    1.13
                )
            }
        }

        Rectangle {
            anchors.fill: parent
            radius: parent.radius

            color: root.filled ? "white" : "black"

            opacity: root.enabled
                     ? root.hoverAmount * (25 / 255)
                     : 0
        }

        Canvas {
            id: wave

            anchors.fill: parent

            visible: root.enabled
                     && root.motion.animated
                     && root.rippleAmount > 0.01

            antialiasing: true

            onVisibleChanged: {
                if (visible)
                    requestPaint()
            }

            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()

            onPaint: {
                var ctx = getContext("2d")

                Ink.clear(ctx, width, height)

                var amount = root.rippleAmount
                var radius = Math.max(width, height) * amount

                if (amount <= 0.01 || radius <= 0)
                    return

                ctx.save()

                Ink.rounded(
                    ctx, 0, 0,
                    width, height,
                    root.corner
                )

                ctx.clip()

                var gradient = ctx.createRadialGradient(
                    root.rippleX,
                    root.rippleY,
                    0,
                    root.rippleX,
                    root.rippleY,
                    radius
                )

                var intensity = root.filled ? 60 : 40

                gradient.addColorStop(
                    0,
                    Ink.rgba(255, 255, 255, intensity * amount / 255)
                )

                gradient.addColorStop(
                    1,
                    Ink.rgba(255, 255, 255, 0)
                )

                ctx.fillStyle = gradient
                ctx.fillRect(0, 0, width, height)

                ctx.restore()
            }

            Connections {
                target: root

                function onRippleAmountChanged() {
                    if (wave.visible)
                        wave.requestPaint()
                }
            }
        }

        Rectangle {
            anchors.fill: parent
            anchors.margins: -3

            visible: root.visualFocus && root.enabled

            color: "transparent"
            border.width: 2
            border.color: root.tk.accent

            radius: parent.radius + 3
        }
    }

    contentItem: Text {
        text: root.text

        font.pixelSize: root.tk.fs3
        font.bold: root.enabled

        color: !root.enabled
               ? root.tk.textTertiary
               : root.danger
                 ? "white"
                 : root.primary
                   ? root.tk.accentInk
                   : root.tk.textPrimary

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideRight
        textFormat: Text.PlainText
    }
}
