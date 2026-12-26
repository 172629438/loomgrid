import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "mode"

    title: "💼 选择专业分析模式"

    minimumWidth: 500
    minimumHeight: 400

    width: 640
    height: 580

    property var statusInfo: ({
        province: "",
        groupCount: "无",
        hasBilling: false
    })

    property string warning: ""

    onStarting: function(snapshot) {
        root.statusInfo = snapshot
        root.warning = ""

        radioA.checked = true
    }

    ButtonGroup {
        id: modeGroup
        exclusive: true
    }

    function selectedMode() {
        if (radioA.checked)
            return "A"

        if (radioB.checked)
            return "B"

        return "C"
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: 12

        ScrollView {
            id: scroll

            Layout.fillWidth: true
            Layout.fillHeight: true

            clip: true

            contentWidth: availableWidth

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            ColumnLayout {
                width: scroll.availableWidth
                spacing: 12

                Label {
                    Layout.fillWidth: true

                    text: "请选择分析场景:"
                    color: root.skin.text0

                    font.pixelSize: root.skin.fsBody
                    font.bold: true
                }

                Rectangle {
                    Layout.fillWidth: true

                    implicitHeight: modeContent.implicitHeight + 24

                    color: root.skin.bg1
                    border.color: root.skin.line0

                    radius: root.skin.radMd

                    ColumnLayout {
                        id: modeContent

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.margins: 12

                        spacing: 3

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            id: radioA

                            Layout.fillWidth: true

                            text: "A:需量管理 / 峰谷套利"

                            checked: true

                            ButtonGroup.group: modeGroup

                            font.pixelSize: root.skin.fsBody
                            font.bold: checked
                        }

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            id: radioB

                            Layout.fillWidth: true

                            text: "B:纯光伏消纳"

                            ButtonGroup.group: modeGroup

                            font.pixelSize: root.skin.fsBody
                            font.bold: checked
                        }

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            id: radioC

                            Layout.fillWidth: true

                            text: "C:光伏消纳 + 峰谷套利(混合)"

                            ButtonGroup.group: modeGroup

                            font.pixelSize: root.skin.fsBody
                            font.bold: checked
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 1

                            Layout.topMargin: 6
                            Layout.bottomMargin: 6

                            color: root.skin.line0
                        }

                        Repeater {
                            model: [
                                "A:充放电时段+容量线,适用于需量管理/峰谷套利",
                                "B:仅光伏返送存电,无需充放策略和容量线,需输入储能额定功率",
                                "C:光伏充电+峰谷放电,需策略放电时段,可选容量限制"
                            ]

                            delegate: Label {
                                required property string modelData

                                Layout.fillWidth: true

                                text: modelData
                                color: root.skin.text1

                                wrapMode: Text.WordWrap

                                font.pixelSize: root.skin.fsSmall
                            }
                        }
                    }
                }

                Rectangle {
                    Layout.fillWidth: true

                    implicitHeight: statusContent.implicitHeight + 28

                    color: root.skin.bg1

                    border.color: root.skin.line0

                    radius: root.skin.radMd

                    ColumnLayout {
                        id: statusContent

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.margins: 14

                        spacing: 8

                        Label {
                            text: "📊 当前参数状态"

                            color: root.skin.text0

                            font.pixelSize: root.skin.fsBody
                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true

                            text: "当前省份:" + root.statusInfo.province

                            color: root.skin.text1

                            wrapMode: Text.WordWrap

                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            text: "策略组数量:" + root.statusInfo.groupCount

                            color: root.skin.text1

                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            text: "容量线:"
                                  + (root.statusInfo.hasBilling
                                     ? "已设置"
                                     : "未设置")

                            color: root.skin.text1

                            font.pixelSize: root.skin.fsBody
                        }
                    }
                }

                Label {
                    Layout.fillWidth: true

                    visible: root.warning.length > 0

                    text: root.warning

                    color: root.skin.danger

                    wrapMode: Text.WordWrap

                    font.pixelSize: root.skin.fsBody
                    font.bold: true
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumHeight: theme.ctlMd
                Layout.minimumWidth: 100

                text: "❌ 取消"

                font.pixelSize: root.skin.fsBody

                onClicked: root.cancelDialog()
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumHeight: theme.ctlMd
                Layout.minimumWidth: 140

                text: "✅ 进入分析"

                highlighted: true

                font.pixelSize: root.skin.fsBody
                font.bold: true

                onClicked: {
                    root.warning = root.api.enterMode(
                        root.selectedMode()
                    )
                }
            }
        }
    }
}
