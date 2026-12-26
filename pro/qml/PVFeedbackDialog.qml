import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root

    // 2026-12-27：palette 接主题（Basic ComboBox 以前在深色下发白）。
    palette.window: theme.bgPanel
    palette.windowText: theme.textPrimary
    palette.base: theme.bgRaised
    palette.text: theme.textPrimary
    palette.button: theme.bgRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentInk
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.lineSubtle

    required property var bridge

    readonly property var dataView: bridge.pv

    title: "光伏返送详情"

    width: Math.min(800, parent.width - 36)
    height: Math.min(620, parent.height - 36)

    anchors.centerIn: parent

    modal: true
    focus: true
    padding: 16

    closePolicy: Popup.CloseOnEscape

    background: Rectangle {
        color: theme.bgPanel
        radius: theme.rad3
        border.color: theme.lineSubtle
    }

    contentItem: ColumnLayout {
        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            Text {
                text: "选择月份:"
                color: theme.textSecondary
                font.pixelSize: theme.fs2
            }

            ComboBox {
                Layout.preferredWidth: 160

                model: root.dataView.months || []

                currentIndex: Math.max(
                    0,
                    (root.dataView.months || []).indexOf(
                        root.dataView.month
                    )
                )

                onActivated: {
                    root.bridge.selectPVMonth(currentText)
                }
            }

            Item { Layout.fillWidth: true }
        }

        Text {
            Layout.fillWidth: true
            text: root.dataView.summary
            color: theme.accent
            font.pixelSize: theme.fs3
            font.bold: true
            wrapMode: Text.Wrap
        }

        ProfessionalTable {
            Layout.fillWidth: true
            Layout.fillHeight: true

            table: root.dataView

            dateWidth: 180
            normalWidth: 220
            lastWidth: 240
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            LgBtn {
                text: "确定"
                onClicked: root.accept()
            }
        }
    }
}
