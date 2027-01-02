
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

AbstractButton {
    id: root

    property string helpKey: ""

    readonly property var spec:
        app.helpTexts[helpKey] || null

    visible: spec !== null

    implicitWidth: 15
    implicitHeight: 15

    Layout.preferredWidth: 15
    Layout.preferredHeight: 15

    Layout.minimumWidth: 15
    Layout.minimumHeight: 15

    hoverEnabled: true

    focusPolicy: Qt.StrongFocus

    Accessible.role: Accessible.Button

    Accessible.name: spec
                     ? (spec.title || qsTr("说明"))
                     : ""

    Accessible.description: spec
                            ? (spec.brief || "")
                            : ""

    background: Rectangle {
        radius: 7.5

        color: root.hovered || root.activeFocus
               ? "#b9b2a0"
               : "#d8d3c6"

        border.width: root.activeFocus ? 1 : 0
        border.color: "#5a5750"
    }

    contentItem: Text {
        text: "?"

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        color: root.hovered || root.activeFocus
               ? "#1c1c1a"
               : "#5a5750"

        font.pixelSize: 10
        font.bold: true
    }

    HoverHandler {
        cursorShape: Qt.WhatsThisCursor
    }

    ToolTip.visible: root.hovered
                     && root.visible
                     && !helpDlg.visible

    ToolTip.delay: 450
    ToolTip.timeout: 8000

    ToolTip.text: spec
                  ? (spec.brief || "")
                  : ""

    onClicked: {
        if (spec !== null)
            helpDlg.open()
    }

    Dialog {
        id: helpDlg
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true

        closePolicy: Popup.CloseOnEscape

        padding: 20

        width: Math.min(
            540,
            parent.width - 40
        )

        height: Math.min(
            parent.height - 40,
            Math.max(
                210,
                helpTitle.implicitHeight
                + helpDetail.implicitHeight
                + helpButton.implicitHeight
                + 94
            )
        )

        background: Rectangle {
            radius: theme.radiusCtl
            color: theme.bgPanel

            border.width: 1
            border.color: theme.lineStrong
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                id: helpTitle

                Layout.fillWidth: true

                text: root.spec
                      ? (root.spec.title || qsTr("说明"))
                      : qsTr("说明")

                color: theme.textPrimary

                font.pixelSize: theme.fs4
                font.bold: true

                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }

            Rectangle {
                Layout.fillWidth: true

                height: 1
                color: theme.lineSubtle
            }

            ScrollView {
                id: helpScroll

                Layout.fillWidth: true
                Layout.fillHeight: true

                clip: true

                contentWidth: availableWidth

                ScrollBar.horizontal.policy:
                    ScrollBar.AlwaysOff

                Text {
                    id: helpDetail

                    width: helpScroll.availableWidth

                    text: root.spec
                          ? (root.spec.detail || "")
                          : ""

                    color: theme.textSecondary
                    font.pixelSize: theme.fs3

                    wrapMode: Text.WrapAnywhere
                    textFormat: Text.PlainText
                }
            }

            LgButton {
                id: helpButton

                Layout.alignment: Qt.AlignRight

                text: qsTr("知道了")
                variant: "primary"

                onClicked: helpDlg.close()
            }
        }
    }
}
