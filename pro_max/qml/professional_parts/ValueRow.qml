import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

RowLayout {
    id: valueRow

    required property string label
    required property string value

    property bool emphasized: false

    Layout.fillWidth: true

    spacing: 12

    Caption {
        Layout.minimumWidth: 0
        Layout.preferredWidth: 112

        text: valueRow.label
        elide: Text.ElideRight
    }

    BodyLabel {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        text: valueRow.value

        color: valueRow.emphasized
               ? theme.accent
               : theme.textPrimary

        font.weight: valueRow.emphasized
                     ? Font.DemiBold
                     : Font.Normal

        horizontalAlignment: Text.AlignRight
        wrapMode: Text.Wrap
    }
}
