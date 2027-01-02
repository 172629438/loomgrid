import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQml.Models
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

ConfirmPopup {
    property var host
    property var editor: null
    host: root
    id: messageDialog

    width: Math.min(460, host.width - 80)

    title: host.messageTitle

    contentItem: ColumnLayout {
        spacing: 18

        Flickable {
            Layout.fillWidth: true

            Layout.preferredHeight: Math.min(
                messageBody.implicitHeight,
                host.height * 0.45
            )

            contentWidth: width
            contentHeight: messageBody.implicitHeight

            clip: true

            boundsBehavior: Flickable.StopAtBounds

            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded
            }

            Text {
                id: messageBody

                width: Math.max(1, parent.width - 12)

                text: host.messageText

                color: host.t.textPrimary

                font.pixelSize: host.t.fBody

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("确定")
                variant: "primary"

                onClicked: messageDialog.close()
            }
        }
    }

    onClosed: {
        // start() 失败时，在告知用户之后关闭空窗口。
        if (host.token < 0
                && !host.initialized
                && host.visible) {
            host.hide()
            return
        }

        if (editor.editing && editor.invalid)
            Qt.callLater(editor.refocus)
    }
}
