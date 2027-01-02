import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"

CheckBox {
    Accessible.name: String(text || "").replace(/&/g, "")
    property var host
    property var hostAlias: host
id: checkControl

implicitHeight: host.skin.controlHeight

padding: 0

leftPadding: host.skin.sp2
rightPadding: host.skin.sp2

spacing: host.skin.sp2

hoverEnabled: true

readonly property bool hasMark:
    checkState !== Qt.Unchecked

indicator: Rectangle {
    id: checkBoxShape

    implicitWidth: 16
    implicitHeight: 16

    x: checkControl.leftPadding

    y: Math.round(
        (checkControl.height - height) / 2
    )

    radius: Math.min(4, host.skin.radiusCtl)

    color: {
        if (!checkControl.enabled) {
            return host.skin.disabledBg
        }

        if (checkControl.hasMark) {
            if (checkControl.down) {
                return host.skin.accentPressed
            }

            if (checkControl.hovered) {
                return host.skin.accentHover
            }

            return host.skin.accent
        }

        if (checkControl.down) {
            return host.skin.surfacePressed
        }

        return host.skin.surfaceInput
    }

    border.width: 1

    border.color: {
        if (!checkControl.enabled) {
            return host.skin.border
        }

        if (checkControl.hasMark) {
            return color
        }

        return checkControl.hovered
                ? host.skin.accent
                : host.skin.borderStrong
    }

    Item {
        anchors.centerIn: parent

        width: 12
        height: 12

        visible: checkControl.checkState === Qt.Checked

        Rectangle {
            x: 0.8
            y: 5.9

            width: 5.5
            height: 1.8

            radius: 0.9

            rotation: 45

            color: host.skin.onAccent
        }

        Rectangle {
            x: 3.4
            y: 5.0

            width: 8.5
            height: 1.8

            radius: 0.9

            rotation: -48

            color: host.skin.onAccent
        }
    }

    Rectangle {
        anchors.centerIn: parent

        width: 9
        height: 2

        radius: 1

        visible: checkControl.checkState
                 === Qt.PartiallyChecked

        color: host.skin.onAccent
    }
}

contentItem: UiText {
    host: hostAlias
    leftPadding: checkControl.indicator.width
                 + checkControl.spacing

    text: checkControl.text

    typeToken: host.skin.fControl

    color: checkControl.enabled
           ? host.skin.textPrimary
           : host.skin.textDisabled
}

background: Rectangle {
    radius: host.skin.radiusCtl

    color: {
        if (!checkControl.enabled) {
            return host.skin.transparent
        }

        if (checkControl.down) {
            return host.skin.surfacePressed
        }

        if (checkControl.hovered) {
            return host.skin.surfaceHover
        }

        return host.skin.transparent
    }

    border.width: checkControl.visualFocus ? 2 : 0
    border.color: host.skin.focus
}
    }
