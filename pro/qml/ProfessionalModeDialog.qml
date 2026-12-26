import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: root

    required property var bridge

    property string selected: "A"

    width: 590
    height: 530
    minimumWidth: 500
    minimumHeight: 420

    title: "选择专业分析模式"
    modality: Qt.ApplicationModal
    color: theme.bgBase
    visible: false

    // 2026-12-27：palette 接主题（Basic RadioButton 以前在深色下发白）。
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

    onClosing: function(close) {
        bridge.cancel()
    }

    Shortcut {
        sequence: "Escape"
        onActivated: root.bridge.cancel()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 12

        Text {
            text: "请选择分析场景："
            color: theme.textPrimary
            font.pixelSize: theme.fs5
            font.bold: true
        }

        Repeater {
            model: [
                {
                    code: "A",
                    title: "需量管理 / 峰谷套利",
                    desc: "A：充放电时段+容量线，适用于需量管理/峰谷套利"
                },
                {
                    code: "B",
                    title: "纯光伏消纳",
                    desc: "B：仅光伏返送存电，无需充放策略和容量线，需输入储能额定功率"
                },
                {
                    code: "C",
                    title: "光伏消纳 + 峰谷套利（混合）",
                    desc: "C：光伏充电+峰谷放电，需策略放电时段，可选容量限制"
                }
            ]

            delegate: Rectangle {
                id: option

                required property var modelData

                Layout.fillWidth: true
                implicitHeight: 68

                radius: theme.rad3
                color: theme.bgPanel

                border.width: root.selected === modelData.code ? 2 : 1
                border.color: root.selected === modelData.code
                              ? theme.accent : theme.lineSubtle

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 9
                    spacing: 8

                    RadioButton {
                        checked: root.selected === option.modelData.code

                        onClicked: {
                            root.selected = option.modelData.code
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4

                        Text {
                            Layout.fillWidth: true
                            text: option.modelData.title
                            font.pixelSize: theme.fs3
                            font.bold: true
                            color: theme.textPrimary
                        }

                        Text {
                            Layout.fillWidth: true
                            text: option.modelData.desc
                            font.pixelSize: theme.fs1
                            color: theme.textSecondary
                            wrapMode: Text.Wrap
                        }
                    }
                }

                TapHandler {
                    onTapped: root.selected = option.modelData.code
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: 90
            color: theme.bgRaised
            radius: theme.rad2

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 5

                Text {
                    text: "当前参数状态"
                    font.bold: true
                    font.pixelSize: theme.fs2
                    color: theme.textPrimary
                }

                Text {
                    text: "当前省份：" + root.bridge.status.province
                          + "　 策略组数量："
                          + (root.bridge.status.hasStrategy
                             ? root.bridge.status.groupCount : "无")

                    font.pixelSize: theme.fs2
                    color: theme.textSecondary
                }

                Text {
                    text: "容量线："
                          + (root.bridge.status.hasBilling
                             ? "已设置" : "未设置")

                    font.pixelSize: theme.fs2
                    color: root.bridge.status.hasBilling
                           ? theme.accent : theme.textSecondary
                }
            }
        }

        Text {
            Layout.fillWidth: true
            Layout.fillHeight: true

            text: root.bridge.warning
            wrapMode: Text.Wrap
            font.bold: true
            font.pixelSize: theme.fs2
            color: theme.danger
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            LgBtn {
                text: "取消"
                onClicked: root.bridge.cancel()
            }

            LgBtn {
                text: "进入分析"
                onClicked: root.bridge.enter(root.selected)
            }
        }
    }
}
