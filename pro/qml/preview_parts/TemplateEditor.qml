pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"

ColumnLayout {
    property var host: null
    id: editor

    required property string operation
    required property string heading
    required property string currentValue

    Layout.fillWidth: true
    Layout.minimumWidth: 0

    spacing: 7

    BodyLabel {
        host: host
        Layout.fillWidth: true

        text: editor.heading
        font.weight: Font.DemiBold
    }

    Muted {
        host: host
        Layout.fillWidth: true

        text: "变量：{表号} {年月} {资产} {工作表}"
    }

    Field {
        host: host
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        text: editor.currentValue

        onTextEdited: {
            host.run(editor.operation, {value: text})
        }
    }

    RowLayout {
        Layout.fillWidth: true

        spacing: 6

        B {
            host: host
            Layout.fillWidth: true

            text: "表号-年月"

            onClicked: host.run(editor.operation, {
                value: host.defaultTemplate
            })
        }

        B {
            host: host
            Layout.fillWidth: true

            text: "年月"

            onClicked: host.run(editor.operation, {
                value: host.monthTemplate
            })
        }
    }
}
