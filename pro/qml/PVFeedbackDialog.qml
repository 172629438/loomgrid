import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

Dialog {
    id: root
    enter: LgPopupIn {}
    exit: LgPopupOut {}

    required property var bridge

    readonly property var dataView: bridge.pv || ({})
    readonly property var months: dataView.months || []

    readonly property bool hasMonths: months.length > 0

    title: qsTr("光伏返送详情")

    width: Math.min(800, parent.width - 36)
    height: Math.min(620, parent.height - 36)

    anchors.centerIn: parent

    modal: true
    focus: true

    padding: 0
    spacing: 0

    closePolicy: Popup.CloseOnEscape

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.alternateBase: theme.surfaceSubtle
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.border
    palette.dark: theme.borderStrong
    palette.light: theme.surfaceRaised
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.base: theme.disabledBg
    palette.disabled.button: theme.disabledBg

    background: Rectangle {
        color: theme.surface

        radius: theme.radiusPanel

        border.width: 1
        border.color: theme.border
    }

    function monthIndex() {
        if (!hasMonths)
            return -1

        const index = months.indexOf(dataView.month)
        return Math.max(0, index)
    }

    component Caption: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fBody
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    header: Item {
        implicitHeight: 62

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22

            spacing: 12

            Text {
                text: root.title

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold
            }

            Item {
                Layout.fillWidth: true
            }

            Caption {
                text: qsTr("选择月份")
            }

            LgCombo {
                id: monthSelector

                Layout.preferredWidth: 160
                Layout.preferredHeight: theme.controlHeight

                model: root.months

                currentIndex: root.monthIndex()

                enabled: root.hasMonths

                Accessible.name: qsTr("选择月份")

                onActivated: {
                    root.bridge.selectPVMonth(currentText)
                }
            }
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1
            color: theme.borderSubtle
        }
    }

    contentItem: Item {
        implicitWidth: 760
        implicitHeight: 490

        ColumnLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22
            anchors.topMargin: 16
            anchors.bottomMargin: 16

            spacing: 14

            // 后端汇总为完整工程文案，不自行拆字段或重算。
            Rectangle {
                Layout.fillWidth: true

                Layout.preferredHeight: Math.max(
                    64,
                    Math.min(104, summaryText.contentHeight + 44)
                )

                Layout.minimumHeight: 64
                Layout.maximumHeight: 104

                visible: root.hasMonths
                         && String(root.dataView.summary || "").length > 0

                color: theme.surfaceSubtle
                radius: theme.radiusCtl

                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    anchors.topMargin: 10
                    anchors.bottomMargin: 10

                    spacing: 5

                    Text {
                        text: qsTr("月度汇总")

                        color: theme.textSecondary

                        font.pixelSize: theme.fCaption
                        font.weight: Font.DemiBold
                    }

                    ScrollView {
                        id: summaryScroll

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        clip: true

                        contentWidth: availableWidth

                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded

                        TextArea {
                            Accessible.name: qsTr("测算摘要")
                            id: summaryText

                            width: summaryScroll.availableWidth

                            padding: 0

                            text: root.dataView.summary || ""

                            readOnly: true
                            selectByMouse: true

                            textFormat: TextEdit.PlainText
                            wrapMode: TextEdit.Wrap

                            font.pixelSize: theme.fBodyStrong
                            font.weight: Font.DemiBold

                            color: theme.textPrimary

                            selectionColor: theme.selection
                            selectedTextColor: theme.textPrimary

                            background: Item {}
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                visible: root.hasMonths

                spacing: 12

                Text {
                    text: qsTr("光伏返送明细")

                    color: theme.textPrimary

                    font.pixelSize: theme.fSectionTitle
                    font.weight: Font.DemiBold
                }

                Item {
                    Layout.fillWidth: true
                }

                Caption {
                    text: monthSelector.currentText

                    color: theme.textSecondary
                    font.pixelSize: theme.fCaption
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                clip: true

                ProfessionalTable {
                    anchors.fill: parent

                    visible: root.hasMonths

                    table: root.dataView

                    dateWidth: 180
                    normalWidth: 220
                    lastWidth: 240
                }

                ColumnLayout {
                    anchors.centerIn: parent

                    width: Math.max(0, parent.width - 48)

                    visible: !root.hasMonths

                    spacing: 8

                    Text {
                        Layout.fillWidth: true

                        text: qsTr("暂无可查看的光伏返送数据")

                        color: theme.textPrimary

                        font.pixelSize: theme.fSectionTitle
                        font.weight: Font.DemiBold

                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }

                    Caption {
                        Layout.fillWidth: true

                        text: root.dataView.summary
                              || qsTr("当前负荷数据中没有可供查看的月份。")

                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }
                }
            }
        }
    }

    footer: Item {
        implicitHeight: 62

        Rectangle {
            anchors.fill: parent

            color: theme.surfaceSubtle
            radius: theme.radiusPanel

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: parent.radius

                color: theme.surfaceSubtle
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1

                color: theme.borderSubtle
            }
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("确定")

                onClicked: root.accept()
            }
        }
    }
}
