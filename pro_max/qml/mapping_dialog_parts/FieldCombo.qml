import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

LgCombo {
    Accessible.name: displayText.length > 0 ? displayText : qsTr("选项")
    property var host
id: fieldCombo

property bool invalid: false
property string hintText: ""

Layout.fillWidth: true
Layout.minimumWidth: 0
Layout.preferredWidth: 140

implicitHeight: host.controlHeight

hoverEnabled: true

contentItem: Label {
    leftPadding: 2
    rightPadding: fieldCombo.indicator.width
                  + fieldCombo.spacing

    text: fieldCombo.displayText
    font: fieldCombo.font

    color: fieldCombo.enabled ? host.ink : host.muted
    textFormat: Text.PlainText

    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
}

background: Rectangle {
    radius: Math.max(4, host.radius - 2)

    color: fieldCombo.enabled ? host.card : host.raised

    border.width: fieldCombo.invalid
                  || fieldCombo.visualFocus ? 2 : 1

    border.color: fieldCombo.invalid
                  ? host.danger
                  : fieldCombo.visualFocus || fieldCombo.hovered
                    ? host.accent
                    : host.line
}

ToolTip.visible: hovered
                 && (hintText.length > 0 || contentItem.truncated)
ToolTip.delay: 450
ToolTip.text: hintText.length > 0
              ? hintText
              : displayText
    }
