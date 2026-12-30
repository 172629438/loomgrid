import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

RowLayout {
    id: section

    required property string title
    property string detail: ""

    Layout.fillWidth: true

    spacing: 12

    Heading {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        text: section.title
        elide: Text.ElideRight
    }

    Caption {
        visible: section.detail.length > 0
        text: section.detail
    }
}
