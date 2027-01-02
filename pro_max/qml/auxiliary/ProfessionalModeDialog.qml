import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../../../qml_kit"

AuxiliaryWindow {
    id: root

    dialogKind: "mode"

    title: qsTr("选择专业分析模式")

    minimumWidth: 500
    minimumHeight: 400

    width: 640
    height: 580

    property var statusInfo: ({
        province: "",
        groupCount: qsTr("无"),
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

    // 每个分析场景将选项与对应说明组合为一个选择区域。
    component ModeOption: LgRadio {
        id: option

        required property string description

        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 1

        implicitHeight: Math.max(
            theme.controlHeight,
            implicitContentHeight + topPadding + bottomPadding
        )

        hoverEnabled: true

        leftPadding: indicator.width + theme.sp3 * 2
        rightPadding: theme.sp3
        topPadding: theme.sp3
        bottomPadding: theme.sp3

        font.pixelSize: theme.fBody
        font.weight: checked ? Font.DemiBold : Font.Normal

        Accessible.description: description

        indicator: Rectangle {
            implicitWidth: 18
            implicitHeight: 18

            x: theme.sp3
            y: Math.round((option.height - height) / 2)

            radius: width / 2

            color: {
                if (!option.enabled)
                    return theme.disabledBg

                if (option.checked)
                    return theme.accent

                return theme.surfaceInput
            }

            border.width: option.checked ? 0 : 1

            border.color: option.hovered
                          ? theme.accent
                          : theme.borderStrong

            Rectangle {
                anchors.centerIn: parent

                width: 8
                height: 8

                visible: option.checked

                radius: width / 2

                color: option.enabled
                       ? theme.onAccent
                       : theme.textDisabled
            }
        }

        contentItem: Column {
            spacing: theme.sp1

            Label {
                width: parent.width

                text: option.text

                color: {
                    if (!option.enabled)
                        return theme.textDisabled

                    return option.checked
                           ? theme.accent
                           : theme.textPrimary
                }

                font: option.font

                wrapMode: Text.WordWrap
            }

            Label {
                width: parent.width

                text: option.description

                color: option.enabled
                       ? theme.textSecondary
                       : theme.textDisabled

                font.pixelSize: theme.fCaption

                wrapMode: Text.WordWrap
            }
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (option.down)
                    return theme.surfacePressed

                if (option.checked) {
                    return option.hovered
                           ? theme.selectionHover
                           : theme.selection
                }

                return option.hovered
                       ? theme.surfaceHover
                       : theme.transparent
            }

            border.width: option.visualFocus ? 2 : 1

            border.color: {
                if (option.visualFocus)
                    return theme.focus

                return option.checked
                       ? theme.accent
                       : theme.transparent
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: theme.sp3

        ScrollView {
            id: scroll

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            clip: true

            rightPadding: effectiveScrollBarWidth

            contentWidth: availableWidth
            contentHeight: sections.implicitHeight

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            ColumnLayout {
                id: sections

                width: scroll.availableWidth

                spacing: theme.sp3

                Label {
                    Layout.fillWidth: true

                    text: qsTr("请选择分析场景:")
                    color: theme.textPrimary

                    font.pixelSize: theme.fSectionTitle
                    font.weight: Font.DemiBold
                }

                AuxiliaryWindow.Panel {
                    Layout.fillWidth: true

                    implicitHeight: modeContent.implicitHeight
                                    + theme.sp2 * 2

                    ColumnLayout {
                        id: modeContent

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.margins: theme.sp2

                        spacing: theme.sp1

                        ModeOption {
                            id: radioA

                            text: qsTr("A:需量管理 / 峰谷套利")

                            description:
                                qsTr("A:充放电时段+容量线,适用于需量管理/峰谷套利")

                            checked: true

                            ButtonGroup.group: modeGroup
                        }

                        ModeOption {
                            id: radioB

                            text: qsTr("B:纯光伏消纳")

                            description:
                                qsTr("B:仅光伏返送存电,无需充放策略和容量线,需输入储能额定功率")

                            ButtonGroup.group: modeGroup
                        }

                        ModeOption {
                            id: radioC

                            text: qsTr("C:光伏消纳 + 峰谷套利(混合)")

                            description:
                                qsTr("C:光伏充电+峰谷放电,需策略放电时段,可选容量限制")

                            ButtonGroup.group: modeGroup
                        }
                    }
                }

                AuxiliaryWindow.Panel {
                    Layout.fillWidth: true

                    implicitHeight: statusContent.implicitHeight
                                    + theme.sp4 * 2

                    ColumnLayout {
                        id: statusContent

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.margins: theme.sp4

                        spacing: theme.sp2

                        Label {
                            Layout.fillWidth: true

                            text: qsTr("当前参数状态")
                            color: theme.textPrimary

                            font.pixelSize: theme.fBodyStrong
                            font.weight: Font.DemiBold
                        }

                        AuxiliaryWindow.Divider {}

                        Label {
                            Layout.fillWidth: true

                            text: qsTr("当前省份:") + root.statusInfo.province

                            color: theme.textSecondary

                            font.pixelSize: theme.fBody

                            wrapMode: Text.WordWrap
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            spacing: theme.sp4

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1

                                text: qsTr("策略组数量:")
                                      + root.statusInfo.groupCount

                                color: theme.textSecondary

                                font.pixelSize: theme.fBody

                                wrapMode: Text.WordWrap
                            }

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 1

                                text: qsTr("容量线:")
                                      + (root.statusInfo.hasBilling
                                         ? qsTr("已设置")
                                         : qsTr("未设置"))

                                color: root.statusInfo.hasBilling
                                       ? theme.ok
                                       : theme.textSecondary

                                font.pixelSize: theme.fBody

                                wrapMode: Text.WordWrap
                            }
                        }
                    }
                }
            }
        }

        Label {
            Layout.fillWidth: true

            visible: root.warning.length > 0

            text: root.warning
            color: theme.danger

            leftPadding: theme.sp3
            rightPadding: theme.sp3
            topPadding: theme.sp2
            bottomPadding: theme.sp2

            font.pixelSize: theme.fBody
            font.weight: Font.DemiBold

            wrapMode: Text.Wrap

            background: Rectangle {
                radius: theme.radiusCtl

                color: theme.dangerBg
            }
        }

        AuxiliaryWindow.Divider {}

        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp2

            Item {
                Layout.fillWidth: true
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 100

                text: qsTr("取消")

                onClicked: root.cancelDialog()
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 140

                text: qsTr("进入分析")

                highlighted: true

                onClicked: {
                    root.warning = root.api.enterMode(
                        root.selectedMode()
                    )
                }
            }
        }
    }
}
