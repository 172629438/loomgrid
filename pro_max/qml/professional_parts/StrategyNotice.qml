import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

import "../../../qml_kit"

Rectangle {
    property var host
    id: strategyNotice

    Layout.fillWidth: true
    Layout.minimumWidth: 0

    visible: host.strategyPending

    implicitHeight: strategyRow.implicitHeight + 16

    color: theme.warnBg
    radius: theme.radiusCtl

    RowLayout {
        id: strategyRow

        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter

        anchors.leftMargin: 12
        anchors.rightMargin: 8

        spacing: 10

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: host.notices.strategy.length > 0
                  ? host.notices.strategy[0]
                  : qsTr("当前月份尚未配置充放时段。")

            color: theme.warn

            font.pixelSize: theme.fCaption
            textFormat: Text.PlainText

            wrapMode: Text.Wrap
            maximumLineCount: 2
            elide: Text.ElideRight
        }

        ActionButton {
            text: qsTr("查看配置")

            enabled: !host.busy

            onClicked: host.revealGroup(1, scheduleGroup)
        }

        ActionButton {
            visible: strategyNotice.width >= 790

            text: qsTr("策略配置说明…")
            subtle: true

            onClicked: strategyDialog.open()
        }
    }
}
