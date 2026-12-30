import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Rectangle {
    id: notice

    required property string message
    property bool warning: false

    Layout.fillWidth: true
    Layout.minimumWidth: 0

    implicitHeight: noticeLabel.implicitHeight + 22

    radius: theme.radiusCtl
    color: warning ? theme.warnBg : theme.infoBg

    Label {
        id: noticeLabel

        anchors.left: parent.left
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter

        anchors.leftMargin: 12
        anchors.rightMargin: 12

        text: notice.message

        color: notice.warning ? theme.warn : theme.info

        font.pixelSize: theme.fCaption
        textFormat: Text.PlainText

        wrapMode: Text.Wrap
    }
}
