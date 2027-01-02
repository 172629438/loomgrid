import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

Dialog {
    property var host
    id: noticeDlg
    enter: LgPopupIn {}
    exit: LgPopupOut {}

    property string noticeTitle: ""
    property string noticeText: ""

    parent: Overlay.overlay
    anchors.centerIn: parent

    modal: true
    focus: true

    width: Math.min(
        520,
        Math.max(260, parent.width - 40)
    )

    height: Math.min(
        Math.max(190, parent.height - 40),
        Math.max(
            182,
            noticeMessage.implicitHeight + 132
        )
    )

    padding: 18

    closePolicy: Popup.CloseOnEscape

    header: null
    footer: null

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary
    palette.window: theme.surface
    palette.base: theme.surfaceInput
    palette.button: theme.surfaceRaised
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent

    background: Rectangle {
        color: theme.surface

        radius: theme.radiusPanel

        border.width: 1
        border.color: theme.borderStrong
    }

    onOpened: {
        noticeScroll.contentItem.contentY = 0
    }

    contentItem: ColumnLayout {
        spacing: 14

        Text {
            Layout.fillWidth: true

            text: noticeDlg.noticeTitle

            color: theme.textPrimary

            font.pixelSize: theme.fDialogTitle
            font.weight: Font.DemiBold

            textFormat: Text.PlainText
            wrapMode: Text.Wrap
        }

        ScrollView {
            id: noticeScroll

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 0

            clip: true

            contentWidth: availableWidth
            contentHeight: noticeMessage.implicitHeight

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            Text {
                id: noticeMessage

                width: Math.max(
                    0,
                    noticeScroll.availableWidth - 8
                )

                text: noticeDlg.noticeText

                color: theme.textSecondary

                font.pixelSize: theme.fBody

                textFormat: Text.PlainText
                wrapMode: Text.WrapAnywhere
            }
        }

        LgButton {
            Layout.alignment: Qt.AlignRight

            text: qsTr("知道了")

            variant: "primary"

            onClicked: noticeDlg.close()
        }
    }
}
