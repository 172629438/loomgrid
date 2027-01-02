import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../../qml_kit"
import ".."

Dialog {
    property var host
    id: rawDlg
    enter: LgPopupIn {}
    exit: LgPopupOut {}

    parent: Overlay.overlay
    anchors.centerIn: parent

    modal: true
    focus: true

    padding: 18

    width: Math.min(
        1050,
        Math.max(280, parent.width - 56)
    )

    height: Math.min(
        390,
        Math.max(230, parent.height - 56)
    )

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

    contentItem: ColumnLayout {
        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            spacing: 12

            Text {
                text: qsTr("原始数据样例")

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold
            }

            CaptionText {
                host: rawDlg.host
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: host.ui.file_name || ""

                color: theme.textSecondary

                elide: Text.ElideMiddle
            }

            CaptionText {
                host: rawDlg.host
                text: host.cols.length + qsTr(" 列")
            }
        }

        CaptionText {
            host: rawDlg.host
            Layout.fillWidth: true

            text: qsTr("按工作表原始列顺序显示已读取的样例，")
                  + qsTr("最多展示 3 行。可横向滚动核对全部字段。")

            color: theme.textSecondary
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 0

            color: theme.surfaceInput

            radius: theme.radiusWork

            border.width: 1
            border.color: theme.border

            clip: true

            RowLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                // 左边固定工作表行号。
                Column {
                    Layout.preferredWidth: 72
                    Layout.fillHeight: true
                    Layout.alignment: Qt.AlignTop

                    clip: true

                    Rectangle {
                        width: 72
                        height: 36

                        color: theme.surfaceSubtle

                        Text {
                            anchors.centerIn: parent

                            text: qsTr("行号")

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold
                        }

                        Rectangle {
                            anchors.right: parent.right

                            width: 1
                            height: parent.height

                            color: theme.borderSubtle
                        }

                        Rectangle {
                            anchors.bottom: parent.bottom

                            width: parent.width
                            height: 1

                            color: theme.border
                        }
                    }

                    Repeater {
                        model: Math.min(3, host.sampleCount)

                        delegate: Rectangle {
                            required property int index

                            width: 72
                            height: 36

                            color: theme.surfaceSubtle

                            Text {
                                anchors.centerIn: parent

                                text: String(
                                    host.headerRow + index + 1
                                )

                                color: theme.textSecondary

                                font.pixelSize: theme.fTable
                            }

                            Rectangle {
                                anchors.right: parent.right

                                width: 1
                                height: parent.height

                                color: theme.borderSubtle
                            }

                            Rectangle {
                                anchors.bottom: parent.bottom

                                width: parent.width
                                height: 1

                                color: theme.borderSubtle
                            }
                        }
                    }
                }

                ListView {
                    id: rawColumns

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true

                    orientation: ListView.Horizontal

                    boundsBehavior: Flickable.StopAtBounds

                    reuseItems: true

                    model: host.cols.length

                    ScrollBar.horizontal: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    delegate: Item {
                        id: rawColumn

                        required property int index

                        readonly property string columnName:
                            index >= 0 && index < host.cols.length
                            ? String(host.cols[index])
                            : ""

                        readonly property var sourceRow:
                            host.rowForColumn(index)

                        width: 158
                        height: rawColumns.height

                        Column {
                            width: parent.width

                            Rectangle {
                                width: rawColumn.width
                                height: 36

                                color: theme.surfaceSubtle

                                Text {
                                    anchors.fill: parent
                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 10

                                    text: rawColumn.columnName

                                    color: theme.textPrimary

                                    font.pixelSize: theme.fTableHeader
                                    font.weight: Font.DemiBold

                                    verticalAlignment: Text.AlignVCenter
                                    textFormat: Text.PlainText
                                    elide: Text.ElideRight
                                }

                                Rectangle {
                                    anchors.right: parent.right

                                    width: 1
                                    height: parent.height

                                    color: theme.borderSubtle
                                }

                                Rectangle {
                                    anchors.bottom: parent.bottom

                                    width: parent.width
                                    height: 1

                                    color: theme.border
                                }

                                HoverHandler {
                                    id: rawHeadingHover
                                }

                                ToolTip.visible: rawHeadingHover.hovered
                                ToolTip.delay: 500
                                ToolTip.text: rawColumn.columnName
                            }

                            Repeater {
                                model: Math.min(3, host.sampleCount)

                                delegate: Rectangle {
                                    id: rawCell

                                    required property int index

                                    readonly property string value:
                                        host.sampleValue(
                                            rawColumn.sourceRow,
                                            index
                                        )

                                    width: rawColumn.width
                                    height: 36

                                    color: rawCellHover.hovered
                                           ? theme.surfaceHover
                                           : theme.surface

                                    Text {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 10

                                        text: rawCell.value

                                        color: theme.textPrimary

                                        font.pixelSize: theme.fTable

                                        verticalAlignment:
                                            Text.AlignVCenter

                                        textFormat: Text.PlainText
                                        elide: Text.ElideRight
                                    }

                                    Rectangle {
                                        anchors.right: parent.right

                                        width: 1
                                        height: parent.height

                                        color: theme.borderSubtle
                                    }

                                    Rectangle {
                                        anchors.bottom: parent.bottom

                                        width: parent.width
                                        height: 1

                                        color: theme.borderSubtle
                                    }

                                    HoverHandler {
                                        id: rawCellHover
                                    }

                                    ToolTip.visible:
                                        rawCellHover.hovered
                                        && rawCell.value.length > 0

                                    ToolTip.delay: 500
                                    ToolTip.text: rawCell.value
                                }
                            }
                        }
                    }
                }
            }

            CaptionText {
                host: rawDlg.host
                anchors.centerIn: parent

                visible: host.sampleCount === 0

                text: qsTr("暂无可显示的样例数据")
                color: theme.textTertiary
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("关闭")

                variant: "primary"

                onClicked: rawDlg.close()
            }
        }
    }
}
