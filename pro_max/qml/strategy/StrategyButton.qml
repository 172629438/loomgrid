import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.Button {
    id: control

    required property var skin

    // secondary | primary | danger
    property string kind: "secondary"

    readonly property color accentColor:
        skin.accent

    readonly property color dangerColor:
        skin.danger

    readonly property color mainText:
        skin.textPrimary

    readonly property color lineColor:
        skin.border

    readonly property color surfaceColor:
        skin.surfaceRaised

    readonly property color actionColor:
        kind === "danger"
        ? dangerColor
        : accentColor

    readonly property bool primaryButton:
        kind === "primary"

    readonly property bool dangerButton:
        kind === "danger"

    function tint(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    implicitHeight: primaryButton
                    ? skin.primaryHeight
                    : skin.controlHeight

    implicitWidth: Math.max(
        68,
        label.implicitWidth + leftPadding + rightPadding
    )

    leftPadding: skin.sp3
    rightPadding: skin.sp3
    topPadding: 0
    bottomPadding: 0

    hoverEnabled: true

    focusPolicy: Qt.StrongFocus

    font: {
        let token = control.skin.fControl

        if (typeof token === "number") {
            return Qt.font({
                pixelSize: token,
                weight: control.primaryButton
                        ? Font.DemiBold
                        : Font.Normal
            })
        }

        return token
    }

    contentItem: Text {
        id: label

        text: control.text

        textFormat: Text.PlainText

        font: control.font

        color: {
            if (!control.enabled) {
                return control.skin.textDisabled
            }

            if (control.primaryButton) {
                return control.skin.onAccent
            }

            if (control.dangerButton) {
                return control.down
                        ? control.skin.onDanger
                        : control.dangerColor
            }

            return control.mainText
        }

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: control.skin.radiusCtl

        color: {
            if (!control.enabled) {
                return control.skin.disabledBg
            }

            if (control.primaryButton) {
                if (control.down) {
                    return control.skin.accentPressed
                }

                if (control.hovered) {
                    return control.skin.accentHover
                }

                return control.accentColor
            }

            if (control.dangerButton) {
                if (control.down) {
                    return control.skin.dangerFill
                }

                if (control.hovered) {
                    return control.skin.dangerBg
                }

                return control.surfaceColor
            }

            if (control.down) {
                return control.skin.surfacePressed
            }

            if (control.hovered) {
                return control.skin.surfaceHover
            }

            return control.surfaceColor
        }

        border.width: control.enabled && control.visualFocus
                      ? 2
                      : 1

        border.color: {
            if (!control.enabled) {
                return control.skin.borderSubtle
            }

            if (control.visualFocus) {
                return control.skin.focus
            }

            if (control.primaryButton) {
                return color
            }

            if (control.dangerButton) {
                if (control.down) {
                    return control.skin.dangerFill
                }

                if (control.hovered) {
                    return control.dangerColor
                }

                return control.skin.border
            }

            if (control.hovered || control.down) {
                return control.skin.borderStrong
            }

            return control.lineColor
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            anchors.leftMargin: parent.radius
            anchors.rightMargin: parent.radius

            height: 1

            visible: control.enabled
                     && !control.primaryButton
                     && !control.down
                     && !control.visualFocus
                     && !control.hovered

            color: control.skin.borderStrong

            opacity: 0.35
        }
    }
}
