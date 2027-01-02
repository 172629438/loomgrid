pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Item {
    property var host: null
    id: typeCell

    property bool header: false
    property var record: null

    Layout.fillWidth: true
    Layout.preferredWidth: 100
    Layout.minimumWidth: 0
    Layout.fillHeight: true

    Head {
        host: host
        visible: typeCell.header
        anchors.fill: parent

        text: qsTr("类型")
    }

    Rectangle {
        visible: !typeCell.header && typeCell.record !== null

        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter

        width: Math.min(
            parent.width,
            Math.max(52, typeText.implicitWidth + 18)
        )

        height: 22
        radius: theme.radiusCtl

        color: typeCell.record && typeCell.record.charge
               ? theme.okBg : theme.warnBg

        Cell {
            host: host
            id: typeText

            anchors.fill: parent
            anchors.leftMargin: 6
            anchors.rightMargin: 6

            horizontalAlignment: Text.AlignHCenter

            text: typeCell.record
                  ? String(typeCell.record.label || "") : ""

            textStyle: theme.fCaption
            strong: true

            color: typeCell.record && typeCell.record.charge
                   ? theme.ok : theme.warn
        }
    }
}
