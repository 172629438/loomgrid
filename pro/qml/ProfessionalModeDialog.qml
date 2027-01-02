import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../../qml_kit"

Window {
    id: root

    required property var bridge

    property string selected: "A"

    readonly property var currentStatus: bridge.status || ({})

    readonly property bool hasStrategy: !!currentStatus.hasStrategy
    readonly property bool hasBilling: !!currentStatus.hasBilling

    readonly property string provinceText:
        currentStatus.province
        ? String(currentStatus.province)
        : qsTr("未选择")

    width: 600
    height: 560

    minimumWidth: 500
    minimumHeight: 420

    title: qsTr("选择专业分析模式")

    modality: Qt.ApplicationModal

    visible: false
    color: theme.bg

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

    onClosing: function(close) {
        bridge.cancel()
    }

    onVisibleChanged: {
        if (visible)
            windowFade.enter()
    }

    LgWindowFade {
        id: windowFade

        target: root.contentItem
        inDuration: 240
    }

    Shortcut {
        sequence: "Escape"

        onActivated: root.bridge.cancel()
    }

    component Caption: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fBody
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component Heading: Text {
        color: theme.textPrimary
        font.pixelSize: theme.fSectionTitle
        font.weight: Font.DemiBold
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // 标题区。
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 76
            Layout.minimumHeight: 76

            color: theme.surface

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: 24
                anchors.rightMargin: 24
                anchors.topMargin: 14
                anchors.bottomMargin: 12

                spacing: 4

                Text {
                    text: qsTr("请选择分析场景：")

                    color: theme.textPrimary

                    font.pixelSize: theme.fDialogTitle
                    font.weight: Font.DemiBold
                }

                Caption {
                    Layout.fillWidth: true

                    text: qsTr("根据负荷来源和储能用途选择分析模式。")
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

        // 中间内容可滚动，缩小窗口时不压缩按钮和警告。
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            color: theme.surface

            ScrollView {
                id: contentScroll

                anchors.fill: parent
                clip: true

                contentWidth: availableWidth
                contentHeight: form.implicitHeight + 32

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                ColumnLayout {
                    id: form

                    x: 24
                    y: 16

                    width: Math.max(0, contentScroll.availableWidth - 52)

                    spacing: 10

                    // 使用完整行 RadioButton。
                    // 整行可点击，保留标准键盘与无障碍语义。
                    Repeater {
                        model: [
                            {
                                code: "A",
                                title: qsTr("需量管理 / 峰谷套利"),
                                desc: qsTr("使用充放电时段和容量线，适用于需量管理及峰谷套利。")
                            },
                            {
                                code: "B",
                                title: qsTr("纯光伏消纳"),
                                desc: qsTr("仅利用光伏返送存电，无需充放策略和容量线，需输入储能额定功率。")
                            },
                            {
                                code: "C",
                                title: qsTr("光伏消纳 + 峰谷套利（混合）"),
                                desc: qsTr("光伏充电、峰谷放电，需配置放电时段，可选启用需量限制。")
                            }
                        ]

                        delegate: LgRadio {
                            id: option

                            required property var modelData

                            Layout.fillWidth: true
                            Layout.minimumWidth: 0

                            implicitHeight: Math.max(
                                72,
                                optionContent.implicitHeight + 20
                            )

                            leftPadding: 44
                            rightPadding: 14
                            topPadding: 10
                            bottomPadding: 10

                            hoverEnabled: true

                            checked: root.selected === modelData.code

                            text: modelData.title

                            Accessible.name: qsTr("模式 ")
                                             + modelData.code
                                             + "，"
                                             + modelData.title

                            Accessible.description: modelData.desc

                            onClicked: {
                                root.selected = modelData.code
                            }

                            indicator: Rectangle {
                                x: 15

                                y: Math.round(
                                    (option.height - height) / 2
                                )

                                width: 16
                                height: 16

                                radius: 8

                                color: option.checked
                                       ? theme.accent
                                       : theme.surfaceInput

                                border.width: 1

                                border.color: option.checked
                                              ? theme.accent
                                              : option.hovered
                                                ? theme.borderStrong
                                                : theme.border

                                Rectangle {
                                    anchors.centerIn: parent

                                    width: 6
                                    height: 6
                                    radius: 3

                                    visible: option.checked

                                    color: theme.onAccent
                                }
                            }

                            contentItem: ColumnLayout {
                                id: optionContent

                                spacing: 5

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10

                                    Text {
                                        text: qsTr("模式 ") + option.modelData.code

                                        color: option.checked
                                               ? theme.accent
                                               : theme.textSecondary

                                        font.pixelSize: theme.fCaption
                                        font.weight: Font.DemiBold
                                    }

                                    Text {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: option.modelData.title

                                        color: theme.textPrimary

                                        font.pixelSize: theme.fBodyStrong
                                        font.weight: Font.DemiBold

                                        wrapMode: Text.Wrap
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: option.modelData.desc

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fBody

                                    wrapMode: Text.Wrap
                                }
                            }

                            background: Rectangle {
                                radius: theme.radiusCtl

                                color: option.down
                                       ? theme.surfacePressed
                                       : option.checked
                                         ? theme.selection
                                         : option.hovered
                                           ? theme.surfaceHover
                                           : theme.surface

                                border.width: 1

                                border.color: option.visualFocus
                                              ? theme.focus
                                              : option.checked
                                                ? theme.accent
                                                : theme.borderSubtle

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.verticalCenter: parent.verticalCenter

                                    width: 3
                                    height: Math.max(0, parent.height - 24)

                                    visible: option.checked

                                    radius: 1.5
                                    color: theme.accent
                                }
                            }
                        }
                    }

                    // 参数状态是只读上下文，不使用高饱和状态卡。
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.topMargin: 4

                        implicitHeight: statusContent.implicitHeight + 24

                        color: theme.surfaceSubtle
                        radius: theme.radiusCtl

                        ColumnLayout {
                            id: statusContent

                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter

                            anchors.leftMargin: 14
                            anchors.rightMargin: 14

                            spacing: 9

                            Heading {
                                text: qsTr("当前参数状态")
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 12

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    Layout.minimumWidth: 0

                                    spacing: 4

                                    Text {
                                        text: qsTr("当前省份")

                                        color: theme.textSecondary
                                        font.pixelSize: theme.fCaption
                                    }

                                    Caption {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: root.provinceText

                                        color: theme.textPrimary
                                        elide: Text.ElideRight
                                    }
                                }

                                Rectangle {
                                    Layout.preferredWidth: 1
                                    Layout.preferredHeight: 30

                                    color: theme.border
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    Layout.minimumWidth: 0

                                    spacing: 4

                                    Text {
                                        text: qsTr("策略组数量")

                                        color: theme.textSecondary
                                        font.pixelSize: theme.fCaption
                                    }

                                    Caption {
                                        Layout.fillWidth: true

                                        text: root.hasStrategy
                                              ? String(root.currentStatus.groupCount)
                                              : qsTr("无")

                                        color: !root.hasStrategy
                                               && root.selected !== "B"
                                               ? theme.warn
                                               : theme.textPrimary
                                    }
                                }

                                Rectangle {
                                    Layout.preferredWidth: 1
                                    Layout.preferredHeight: 30

                                    color: theme.border
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    Layout.minimumWidth: 0

                                    spacing: 4

                                    Text {
                                        text: qsTr("容量线")

                                        color: theme.textSecondary
                                        font.pixelSize: theme.fCaption
                                    }

                                    Caption {
                                        Layout.fillWidth: true

                                        text: root.hasBilling
                                              ? qsTr("已设置")
                                              : qsTr("未设置")

                                        color: !root.hasBilling
                                               && root.selected === "A"
                                               ? theme.warn
                                               : theme.textPrimary
                                    }
                                }
                            }
                        }
                    }

                    // 模式依赖提示仅提供说明，不替代 bridge.enter 的校验。
                    Caption {
                        Layout.fillWidth: true

                        visible: !root.bridge.warning
                                 && text !== ""

                        text: root.selected === "B"
                              ? qsTr("此模式无需配置充放时段策略和容量线。")
                              : !root.hasStrategy
                                ? qsTr("当前未配置时段策略，请先检查时段策略设置。")
                                : root.selected === "A" && !root.hasBilling
                                  ? qsTr("当前未设置容量线，请检查需量管理参数。")
                                  : ""

                        color: root.selected === "B"
                               ? theme.textSecondary
                               : theme.warn

                        wrapMode: Text.Wrap
                    }

                    Rectangle {
                        Layout.fillWidth: true

                        visible: warningText.text !== ""

                        implicitHeight: warningText.implicitHeight + 20

                        color: theme.warnBg
                        radius: theme.radiusCtl

                        Text {
                            id: warningText

                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter

                            anchors.leftMargin: 12
                            anchors.rightMargin: 12

                            text: root.bridge.warning || ""

                            color: theme.warn

                            font.pixelSize: theme.fBody
                            textFormat: Text.PlainText

                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }

        // 常驻操作栏，保持原有进入和取消流程。
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 64
            Layout.minimumHeight: 64

            color: theme.surfaceSubtle

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1
                color: theme.borderSubtle
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 24
                anchors.rightMargin: 24

                spacing: 10

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: qsTr("取消")

                    onClicked: root.bridge.cancel()
                }

                LgButton {
                    text: qsTr("进入分析")

                    onClicked: root.bridge.enter(root.selected)
                }
            }
        }
    }
}
