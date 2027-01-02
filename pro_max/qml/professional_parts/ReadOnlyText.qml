import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"

ScrollView {
    id: textScroll

    property alias text: textArea.text
    property alias editor: textArea

    clip: true

    contentWidth: availableWidth

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    TextArea {
        Accessible.name: qsTr("只读文本")
        id: textArea

        width: textScroll.availableWidth

        readOnly: true
        selectByMouse: true

        wrapMode: TextEdit.Wrap
        textFormat: TextEdit.PlainText

        padding: 12

        color: theme.textPrimary
        font.pixelSize: theme.fBody

        background: Rectangle {
            color: theme.surfaceSubtle
            radius: theme.radiusCtl
        }
    }
}
