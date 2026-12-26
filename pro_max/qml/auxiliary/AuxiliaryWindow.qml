import QtQuick
import QtQuick.Window
import QtQuick.Controls
import QtQuick.Layouts

Window {
    id: root

    required property var api
    required property var skin
    required property string dialogKind

    property int contentPadding: 24

    signal starting(var snapshot)

    visible: false

    modality: Qt.WindowModal

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowCloseButtonHint

    color: skin.bg0

    palette.window: skin.bg0
    palette.windowText: skin.text0
    palette.base: skin.bg1
    palette.alternateBase: skin.bg2
    palette.text: skin.text0
    palette.button: skin.bg2
    palette.buttonText: skin.text0
    palette.highlight: skin.accent
    palette.highlightedText: skin.bg0
    palette.mid: skin.line0

    function centerOnOwner() {
        const owner = root.transientParent

        if (!owner)
            return

        root.x = Math.round(owner.x + (owner.width - root.width) / 2)
        root.y = Math.round(owner.y + (owner.height - root.height) / 2)
    }

    function notify(titleText, messageText) {
        noticePopup.heading = titleText
        noticePopup.message = messageText
        noticePopup.confirmAction = null
        noticePopup.open()
    }

    function ask(titleText, messageText, callback) {
        noticePopup.heading = titleText
        noticePopup.message = messageText
        noticePopup.confirmAction = callback
        noticePopup.open()
    }

    function cancelDialog() {
        if (root.api)
            root.api.cancel(root.dialogKind)
    }

    onClosing: function(close) {
        root.cancelDialog()
    }

    Shortcut {
        sequence: "Escape"

        enabled: root.visible && !noticePopup.visible

        onActivated: root.cancelDialog()
    }

    Connections {
        target: root.api

        function onOpened(kind, snapshot) {
            if (kind !== root.dialogKind)
                return

            root.starting(snapshot)
            root.centerOnOwner()
            root.show()
            root.raise()
            root.requestActivate()

            if (snapshot.grid && snapshot.grid.warning) {
                root.notify("警告", snapshot.grid.warning)
            }
        }

        function onDismissed(kind) {
            if (kind !== root.dialogKind)
                return

            noticePopup.close()
            root.hide()
        }
    }

    Popup {
        id: noticePopup

        property string heading: ""
        property string message: ""
        property var confirmAction: null

        parent: root.contentItem

        modal: true
        focus: true

        width: Math.min(root.width - 48, 430)

        x: Math.round((root.width - width) / 2)
        y: Math.round((root.height - height) / 2)

        padding: 20

        closePolicy: Popup.CloseOnEscape

        background: Rectangle {
            radius: root.skin.radMd
            color: root.skin.bg1
            border.color: root.skin.line0
            border.width: 1
        }

        contentItem: ColumnLayout {
            spacing: 16

            Label {
                Layout.fillWidth: true

                text: noticePopup.heading
                color: root.skin.text0

                font.pixelSize: root.skin.fsBody
                font.bold: true
            }

            Label {
                Layout.fillWidth: true

                text: noticePopup.message
                color: root.skin.text1

                wrapMode: Text.WordWrap
                font.pixelSize: root.skin.fsBody
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                Button {
                    implicitHeight: theme.ctlMd
                    visible: noticePopup.confirmAction !== null

                    text: "取消"

                    onClicked: noticePopup.close()
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "确定"
                    highlighted: true

                    onClicked: {
                        const action = noticePopup.confirmAction

                        noticePopup.close()

                        if (action)
                            action()
                    }
                }
            }
        }
    }
}
