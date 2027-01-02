import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

Rectangle {
    property var host
    property var hostAlias: host
id: previewField

required property string fieldName
required property string columnText
required property string sampleText

property bool invalid: false

Layout.fillWidth: true

implicitHeight: previewFieldContent.implicitHeight + 22

radius: Math.max(4, host.radius - 2)
color: host.raised

border.width: 1
border.color: invalid ? host.danger : host.line

ColumnLayout {
    id: previewFieldContent

    anchors.left: parent.left
    anchors.right: parent.right
    anchors.top: parent.top
    anchors.margins: 11

    spacing: 6

    RowLayout {
        Layout.fillWidth: true
        spacing: 12

        Label {
            Layout.preferredWidth: 94

            text: previewField.fieldName

            color: previewField.invalid
                   ? host.danger
                   : host.ink

            font.bold: true
            textFormat: Text.PlainText
        }

        ValueLabel {
            host: hostAlias
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: previewField.columnText.length > 0
                  ? previewField.columnText
                  : qsTr("未选择")

            color: previewField.columnText.length > 0
                   ? host.accent
                   : host.muted
        }
    }

    HintLabel {
        host: hostAlias
        text: previewField.sampleText.length > 0
              ? previewField.sampleText
              : qsTr("暂无字段样例")

        color: previewField.sampleText.length > 0
               ? host.ink
               : host.muted
    }
}
    }
