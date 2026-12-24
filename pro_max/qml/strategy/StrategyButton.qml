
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
        skin.text

    readonly property color lineColor:
        skin.line

    readonly property color surfaceColor:
        skin.bg2 ?? skin.bg

    readonly property color actionColor:
        kind === "danger"
        ? dangerColor
        : accentColor

    function tint(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    implicitHeight: 36
    implicitWidth: Math.max(68, label.implicitWidth + 24)

    leftPadding: 12
    rightPadding: 12
    topPadding: 7
    bottomPadding: 7

    hoverEnabled: true

    opacity: enabled ? 1 : 0.43

    contentItem: Text {
        id: label

        text: control.text

        color: control.kind === "primary"
               ? (control.skin.textOnAccent ?? control.skin.bg)
               : control.kind === "danger"
                 ? control.dangerColor
                 : control.mainText

        font.pixelSize: control.skin.fsMd ?? 14
        font.bold: control.kind === "primary"

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: control.skin.radMd ?? 7

        color: {
            if (control.kind === "primary") {
                return control.down
                        ? Qt.darker(control.accentColor, 1.13)
                        : control.hovered
                          ? Qt.lighter(control.accentColor, 1.08)
                          : control.accentColor
            }

            if (control.down) {
                return control.tint(control.actionColor, 0.20)
            }

            if (control.hovered) {
                return control.tint(control.actionColor, 0.12)
            }

            if (control.kind === "danger") {
                return control.tint(control.dangerColor, 0.07)
            }

            return control.surfaceColor
        }

        border.width: control.activeFocus ? 2 : 1

        border.color: {
            if (control.activeFocus || control.hovered) {
                return control.actionColor
            }

            if (control.kind === "danger") {
                return control.tint(control.dangerColor, 0.45)
            }

            if (control.kind === "primary") {
                return control.accentColor
            }

            return control.lineColor
        }
    }
}
