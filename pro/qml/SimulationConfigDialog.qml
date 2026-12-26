import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root

    // 2026-12-27：palette 接主题（Basic ComboBox/CheckBox 以前在深色下发白）。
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

    readonly property var draft: bridge.simulation

    title: "负荷模拟配置"

    width: Math.min(760, parent.width - 36)
    height: Math.min(680, parent.height - 36)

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

    component LabelText: Text {
        font.pixelSize: theme.fs2
        color: theme.textSecondary
        verticalAlignment: Text.AlignVCenter
    }

    contentItem: ColumnLayout {
        spacing: 10

        RowLayout {
            Layout.fillWidth: true

            LabelText {
                text: "目标年份:"
            }

            ComboBox {
                Layout.preferredWidth: 180

                model: root.draft.years || []

                currentIndex: Math.max(
                    0,
                    (root.draft.years || []).indexOf(root.draft.year)
                )

                onActivated: {
                    root.bridge.simulationYear(currentText)
                }
            }

            Item { Layout.fillWidth: true }

            LgBtn {
                text: "自动推荐"
                onClicked: root.bridge.recommendSimulation()
            }
        }

        CheckBox {
            text: "全部缺失月份使用平均曲线"
            checked: root.draft.averageAll || false

            onClicked: {
                root.bridge.simulationAverage(checked)
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            color: theme.bgBase
            radius: theme.rad2
            border.color: theme.lineSubtle

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 8
                spacing: 5

                RowLayout {
                    Layout.fillWidth: true
                    visible: !root.draft.allYears

                    LabelText {
                        Layout.preferredWidth: 72
                        text: "月份"
                        font.bold: true
                    }

                    LabelText {
                        Layout.preferredWidth: 100
                        text: "状态"
                        font.bold: true
                    }

                    LabelText {
                        Layout.fillWidth: true
                        text: "模拟策略"
                        font.bold: true
                    }

                    LabelText {
                        Layout.preferredWidth: 150
                        text: "源月份"
                        font.bold: true
                    }
                }

                ListView {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    visible: !root.draft.allYears
                    clip: true
                    spacing: 4

                    model: root.draft.rows || []

                    ScrollBar.vertical: ScrollBar {}

                    delegate: RowLayout {
                        id: monthRow

                        required property var modelData

                        width: ListView.view.width - 14
                        height: 36

                        LabelText {
                            Layout.preferredWidth: 72
                            text: monthRow.modelData.month + "月"
                        }

                        LabelText {
                            Layout.preferredWidth: 100
                            text: monthRow.modelData.existing
                                  ? "已有数据" : "缺失"

                            color: monthRow.modelData.existing
                                   ? theme.textSecondary
                                   : theme.danger

                            font.bold: !monthRow.modelData.existing
                        }

                        ComboBox {
                            id: strategy

                            Layout.fillWidth: true
                            enabled: !monthRow.modelData.existing

                            model: root.draft.strategies || []
                            currentIndex: monthRow.modelData.strategy

                            onActivated: function(index) {
                                root.bridge.simulationEdit(
                                    monthRow.modelData.month,
                                    index,
                                    monthRow.modelData.sourceIndex
                                )
                            }
                        }

                        ComboBox {
                            Layout.preferredWidth: 150

                            enabled: !monthRow.modelData.existing
                                     && monthRow.modelData.strategy !== 0

                            model: monthRow.modelData.sources
                            currentIndex: monthRow.modelData.sourceIndex

                            onActivated: function(index) {
                                root.bridge.simulationEdit(
                                    monthRow.modelData.month,
                                    monthRow.modelData.strategy,
                                    index
                                )
                            }
                        }
                    }
                }

                LabelText {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    visible: root.draft.allYears || false
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap

                    text: "请先选择一个具体年份查看或设置配置。\n"
                          + "确认时将按各年份的配置补全所有年份。"
                }
            }
        }

        LabelText {
            Layout.fillWidth: true
            text: root.bridge.message
            wrapMode: Text.Wrap
        }

        RowLayout {
            Layout.fillWidth: true

            LgBtn {
                text: "恢复原始数据"
                enabled: root.bridge.state.simulated

                onClicked: restoreConfirm.open()
            }

            Item { Layout.fillWidth: true }

            LgBtn {
                text: "取消"
                onClicked: root.reject()
            }

            LgBtn {
                text: "确定"

                onClicked: {
                    if (root.bridge.applySimulation())
                        root.accept()
                }
            }
        }
    }

    // 注：原来是 Dialog 嵌套在 Dialog 里 → Qt Basic 样式会报 implicitWidth binding loop；
    // 改用 Popup（同样带 modal），警告消失。
    Popup {
        id: restoreConfirm

        modal: true
        focus: true
        padding: 16

        background: Rectangle {
            color: theme.bgRaised
            radius: theme.rad3
            border.color: theme.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 20

            LabelText {
                text: "确认"
                color: theme.textPrimary
                font.bold: true
            }

            LabelText {
                text: "确定要恢复为原始数据，清除所有模拟结果吗？"
                color: theme.textPrimary
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                LgBtn {
                    text: "取消"
                    onClicked: restoreConfirm.close()
                }

                LgBtn {
                    text: "确定"

                    onClicked: {
                        root.bridge.restoreOriginal()
                        restoreConfirm.close()
                    }
                }
            }
        }
    }
}
