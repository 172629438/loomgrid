pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Basic.ItemDelegate {
    property var host: null
    id: navRow

    property bool chosen: false
    property bool province: false
    property bool expandable: false
    property bool expanded: false

    signal toggleRequested()

    height: theme.rowHeight
    implicitHeight: theme.rowHeight

    leftPadding: province ? 32 : 44
    rightPadding: 10

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

    background: Rectangle {
        radius: theme.radiusCtl

        color: navRow.chosen
               ? (navRow.hovered
                  ? theme.selectionHover : theme.selection)
               : navRow.down
                 ? theme.surfacePressed
                 : navRow.hovered
                   ? theme.surfaceHover : theme.transparent

        border.width: navRow.visualFocus ? 1 : 0
        border.color: theme.focus

        Rectangle {
            visible: navRow.chosen

            width: 3
            height: 16
            radius: 1.5

            anchors.left: parent.left
            anchors.leftMargin: 2
            anchors.verticalCenter: parent.verticalCenter

            color: theme.accent
        }
    }

    contentItem: Cell {
        host: host
        text: navRow.text

        strong: navRow.province || navRow.chosen
        textStyle: navRow.province
                   ? theme.fBodyStrong : theme.fBody

        color: navRow.chosen || navRow.province
               ? theme.textPrimary : theme.textSecondary
    }

    Basic.ToolButton {
        id: expander

        visible: navRow.province && navRow.expandable

        width: 26
        height: 26

        anchors.left: parent.left
        anchors.leftMargin: 5
        anchors.verticalCenter: parent.verticalCenter

        hoverEnabled: true
        focusPolicy: Qt.NoFocus

        Accessible.name: navRow.expanded ? qsTr("折叠") : qsTr("展开")

        background: Rectangle {
            radius: theme.radiusCtl

            color: expander.down
                   ? theme.surfacePressed
                   : expander.hovered
                     ? theme.surfaceHover : theme.transparent
        }

        contentItem: Chevron {
            host: host
            expanded: navRow.expanded

            strokeColor: expander.hovered
                         ? theme.textPrimary
                         : theme.textSecondary
        }

        onClicked: navRow.toggleRequested()
    }
}
