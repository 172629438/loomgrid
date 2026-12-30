import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

ColumnLayout {
    id: metric

    required property string label
    required property string value

    property bool emphasized: false

    Layout.fillWidth: true
    Layout.preferredWidth: 1
    Layout.minimumWidth: 0

    spacing: 5

    Caption {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        text: metric.label
        elide: Text.ElideRight
    }

    Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        text: metric.value

        color: metric.emphasized
               ? theme.accent
               : theme.textPrimary

        font.pixelSize: theme.fMetric
        font.weight: Font.DemiBold

        minimumPixelSize: theme.fCaption
        fontSizeMode: Text.HorizontalFit

        textFormat: Text.PlainText
        elide: Text.ElideRight
    }
}
