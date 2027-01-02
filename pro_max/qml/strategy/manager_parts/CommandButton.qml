import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../../../../qml_kit"


Button {
    Accessible.name: String(text || "").replace(/&/g, "")
id: command

required property var ui

property bool plusIcon: false
property bool menuIcon: false
property bool linkStyle: false
property bool menuOpened: false

hoverEnabled: true

implicitHeight: ui.skin.controlHeight ?? 32

leftPadding: 10
rightPadding: 10

topPadding: 0
bottomPadding: 0

readonly property color foreground:
    !enabled
    ? ui.disabledTextColor
    : linkStyle
      ? ui.accentColor
      : ui.textColor

contentItem: RowLayout {
    spacing: 7

    Item {
        visible: command.plusIcon

        Layout.preferredWidth: 14
        Layout.preferredHeight: 14

        Rectangle {
            anchors.centerIn: parent

            width: 13
            height: 1.6

            radius: 0.8

            color: command.enabled
                   ? command.ui.accentColor
                   : command.ui.disabledTextColor
        }

        Rectangle {
            anchors.centerIn: parent

            width: 1.6
            height: 13

            radius: 0.8

            color: command.enabled
                   ? command.ui.accentColor
                   : command.ui.disabledTextColor
        }
    }

    Label {
        Layout.fillWidth: true
        Layout.alignment: Qt.AlignVCenter

        text: command.text
        textFormat: Text.PlainText

        color: command.foreground

        font.pixelSize: command.ui.fontControl

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideRight
    }

    Chevron {
        visible: command.menuIcon

        Layout.preferredWidth: 12
        Layout.preferredHeight: 12

        stroke: command.foreground

        expanded: true
    }
}

background: Rectangle {
    radius: command.ui.radiusSmall

    color: {
        if (!command.enabled) {
            return "transparent"
        }

        if (command.down || command.menuOpened) {
            return command.ui.pressedColor
        }

        if (command.hovered) {
            return command.ui.hoverColor
        }

        return "transparent"
    }

    border.width: command.visualFocus ? 2 : 0
    border.color: command.ui.focusColor
}
    }
