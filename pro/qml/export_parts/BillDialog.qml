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
    id: billDialog

    width: Math.min(430, host.width - 80)

    title: qsTr("批量设置容量")

    function submit() {
        // 保留后端已有的容量解析、清除与合法性判断。
        var result = host.api.batch(
            "billing",
            batchBillEdit.text
        )

        if (result === false)
            return

        close()
        host.scheduleScan()
    }

    contentItem: ColumnLayout {
        spacing: 12

        BodyText {
            host: billDialog.host
            Layout.fillWidth: true

            text: qsTr("输入容量值（留空表示删除容量）：")
        }

        CaptionText {
            host: billDialog.host
            Layout.fillWidth: true

            text: qsTr("将修改已选中的 ")
                  + host.api.markedCount
                  + qsTr(" 行，不改变生成勾选。")

            color: host.t.textSecondary
        }

        FormField {
            host: billDialog.host
            id: batchBillEdit

            Layout.fillWidth: true

            placeholderText: qsTr("留空清除容量")

            onAccepted: billDialog.submit()
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 6

            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("取消")
                variant: "secondary"

                onClicked: billDialog.close()
            }

            LgButton {
                text: qsTr("确定")
                variant: "primary"

                enabled: host.initialized
                         && host.api.markedCount > 0

                onClicked: billDialog.submit()
            }
        }
    }

    onOpened: {
        batchBillEdit.forceActiveFocus()
        batchBillEdit.selectAll()
    }

    onClosed: {
        if (host.initialized && !messageDialog.visible)
            table.forceActiveFocus()
    }
}
