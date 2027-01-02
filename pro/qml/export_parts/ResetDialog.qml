import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

ConfirmPopup {
    property var host
    property var table: null
    property var messageDialog: null
    host: root
    id: resetDialog

    width: Math.min(440, host.width - 80)

    title: qsTr("确认")

    contentItem: ColumnLayout {
        spacing: 14

        Text {
            Layout.fillWidth: true

            text: qsTr("清除选中行的所有自定义倍率和容量？")

            color: host.t.textPrimary

            font.pixelSize: host.t.fBodyStrong
            font.weight: Font.DemiBold

            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }

        Text {
            Layout.fillWidth: true

            text: qsTr("本次将重置 ")
                  + host.api.markedCount
                  + qsTr(" 行。生成勾选和高亮标记不会因本操作改变。")

            color: host.t.textSecondary

            font.pixelSize: host.t.fBody

            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("否")
                variant: "secondary"

                onClicked: resetDialog.close()
            }

            LgButton {
                text: qsTr("是")
                variant: "primary"

                enabled: host.initialized
                         && host.api.markedCount > 0

                onClicked: {
                    resetDialog.close()

                    host.api.resetCustom()
                    host.scheduleScan()
                }
            }
        }
    }

    onClosed: {
        if (host.initialized && !messageDialog.visible)
            table.forceActiveFocus()
    }
}
