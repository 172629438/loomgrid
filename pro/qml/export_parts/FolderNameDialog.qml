import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

ConfirmPopup {
    property var host
    property var dirEdit: null
    id: folderNameDialog

    width: Math.min(430, host.width - 80)

    title: qsTr("新建文件夹")

    function submit() {
        if (folderNameEdit.text.length === 0) {
            close()
            return
        }

        if (host.api.createFolder(folderNameEdit.text)) {
            dirEdit.text = host.api.outputDir

            host.pathError = ""
            host.modelPathError = ""

            close()

            host.refreshDirectoryNow()
        }
    }

    contentItem: ColumnLayout {
        spacing: 14

        BodyText {
            host: folderNameDialog.host
            Layout.fillWidth: true

            text: qsTr("输入文件夹名称：")
        }

        FormField {
            host: folderNameDialog.host
            id: folderNameEdit

            Layout.fillWidth: true

            text: qsTr("子目录")

            placeholderText: qsTr("请输入文件夹名称")

            onAccepted: folderNameDialog.submit()
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4

            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("取消")
                variant: "secondary"

                onClicked: folderNameDialog.close()
            }

            LgButton {
                text: qsTr("确定")
                variant: "primary"

                onClicked: folderNameDialog.submit()
            }
        }
    }

    onOpened: {
        folderNameEdit.forceActiveFocus()
        folderNameEdit.selectAll()
    }
}
