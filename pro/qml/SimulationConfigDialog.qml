import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

Dialog {
    id: root
    enter: LgPopupIn {}
    exit: LgPopupOut {}

    required property var bridge

    readonly property var draft: bridge.simulation || ({})

    readonly property var years: draft.years || []
    readonly property var rows: draft.rows || []

    property string notice: ""

    title: qsTr("负荷模拟配置")

    width: Math.min(760, parent.width - 36)
    height: Math.min(704, parent.height - 36)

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

    onAboutToShow: {
        notice = ""
    }

    onAboutToHide: {
        if (restoreConfirm.visible)
            restoreConfirm.close()
    }

    Connections {
        target: root.bridge

        enabled: root.visible

        function onMessage(title, text) {
            const heading = String(title || "").trim()
            const body = String(text || "").trim()

            if (!heading) {
                root.notice = body
            } else if (!body || heading === body) {
                root.notice = heading
            } else {
                root.notice = heading + "：" + body
            }
        }
    }

    function yearIndex() {
        if (years.length === 0)
            return -1

        const directIndex = years.indexOf(draft.year)

        if (directIndex >= 0)
            return directIndex

        for (let i = 0; i < years.length; ++i) {
            if (String(years[i]) === String(draft.year))
                return i
        }

        return 0
    }

    component LabelText: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fBody
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component HeaderText: Text {
        color: theme.textSecondary

        font.pixelSize: theme.fTableHeader
        font.weight: Font.DemiBold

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

            LabelText {
                visible: !!root.bridge.state.simulated

                text: qsTr("已启用模拟")

                color: theme.info
                font.pixelSize: theme.fCaption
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
        implicitWidth: 720
        implicitHeight: 560

        ColumnLayout {
            anchors.fill: parent

            anchors.leftMargin: 22
            anchors.rightMargin: 22
            anchors.topMargin: 16
            anchors.bottomMargin: 12

            spacing: 12

            // ---------------------------------------------------------
            // 年份与批量操作。
            // ---------------------------------------------------------

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                LabelText {
                    text: qsTr("目标年份")
                }

                LgCombo {
                    Accessible.name: qsTr("目标年份")
                    Layout.preferredWidth: 180
                    Layout.preferredHeight: theme.controlHeight

                    model: root.years

                    currentIndex: root.yearIndex()

                    enabled: count > 0

                    onActivated: {
                        root.notice = ""
                        root.bridge.simulationYear(currentText)
                    }
                }

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: qsTr("自动推荐")

                    onClicked: {
                        root.notice = ""
                        root.bridge.recommendSimulation()
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                LgCheck {
                    text: qsTr("全部缺失月份使用平均曲线")

                    checked: !!root.draft.averageAll

                    onClicked: {
                        root.notice = ""
                        root.bridge.simulationAverage(checked)
                    }
                }

                Item {
                    Layout.fillWidth: true
                }
            }

            // ---------------------------------------------------------
            // 月份配置表。
            // ---------------------------------------------------------

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 120

                color: theme.surface

                radius: theme.radiusCtl

                border.width: 1
                border.color: theme.border

                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 1

                    spacing: 0

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 36
                        Layout.minimumHeight: 36

                        visible: !root.draft.allYears

                        color: theme.surfaceSubtle

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 26

                            spacing: 12

                            HeaderText {
                                Layout.preferredWidth: 64
                                Layout.minimumWidth: 64

                                text: qsTr("月份")
                            }

                            HeaderText {
                                Layout.preferredWidth: 90
                                Layout.minimumWidth: 90

                                text: qsTr("状态")
                            }

                            HeaderText {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                text: qsTr("模拟策略")
                            }

                            HeaderText {
                                Layout.preferredWidth: 148
                                Layout.minimumWidth: 148

                                text: qsTr("源月份")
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

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 0

                        ListView {
                            id: monthList

                            anchors.fill: parent

                            visible: !root.draft.allYears

                            model: root.rows

                            clip: true
                            spacing: 0

                            boundsBehavior: Flickable.StopAtBounds

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: monthRow

                                required property var modelData
                                required property int index

                                width: ListView.view.width
                                height: 42

                                color: rowHover.hovered
                                       ? theme.surfaceHover
                                       : theme.surface

                                HoverHandler {
                                    id: rowHover
                                }

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 12
                                    anchors.rightMargin: 26

                                    spacing: 12

                                    LabelText {
                                        Layout.preferredWidth: 64
                                        Layout.minimumWidth: 64

                                        text: monthRow.modelData.month + qsTr("月")

                                        color: theme.textPrimary
                                        font.pixelSize: theme.fTable
                                    }

                                    RowLayout {
                                        Layout.preferredWidth: 90
                                        Layout.minimumWidth: 90

                                        spacing: 6

                                        Rectangle {
                                            Layout.preferredWidth: 6
                                            Layout.preferredHeight: 6

                                            radius: 3

                                            color: monthRow.modelData.existing
                                                   ? theme.ok
                                                   : theme.warn
                                        }

                                        LabelText {
                                            Layout.fillWidth: true

                                            text: monthRow.modelData.existing
                                                  ? qsTr("已有数据")
                                                  : qsTr("缺失")

                                            color: monthRow.modelData.existing
                                                   ? theme.textSecondary
                                                   : theme.warn

                                            font.pixelSize: theme.fTable
                                        }
                                    }

                                    LgCombo {
                                        id: strategy

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredHeight: theme.controlHeight

                                        enabled: !monthRow.modelData.existing

                                        model: root.draft.strategies || []

                                        currentIndex:
                                            monthRow.modelData.strategy

                                        Accessible.name:
                                            monthRow.modelData.month + qsTr("月模拟策略")

                                        onActivated: function(index) {
                                            root.notice = ""

                                            root.bridge.simulationEdit(
                                                monthRow.modelData.month,
                                                index,
                                                monthRow.modelData.sourceIndex
                                            )
                                        }
                                    }

                                    LgCombo {
                                        Layout.preferredWidth: 148
                                        Layout.minimumWidth: 148
                                        Layout.preferredHeight: theme.controlHeight

                                        enabled:
                                            !monthRow.modelData.existing
                                            && monthRow.modelData.strategy !== 0

                                        model: monthRow.modelData.sources || []

                                        currentIndex:
                                            monthRow.modelData.sourceIndex

                                        Accessible.name:
                                            monthRow.modelData.month + qsTr("月源月份")

                                        onActivated: function(index) {
                                            root.notice = ""

                                            root.bridge.simulationEdit(
                                                monthRow.modelData.month,
                                                monthRow.modelData.strategy,
                                                index
                                            )
                                        }
                                    }
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom

                                    height: 1

                                    visible:
                                        monthRow.index < monthList.count - 1

                                    color: theme.borderSubtle
                                }
                            }
                        }

                        // 多年份模式不展示不可逐月编辑的空表。
                        ColumnLayout {
                            anchors.centerIn: parent

                            width: Math.max(0, parent.width - 56)

                            visible: !!root.draft.allYears

                            spacing: 10

                            Text {
                                Layout.fillWidth: true

                                text: qsTr("请选择一个具体年份")

                                color: theme.textPrimary

                                font.pixelSize: theme.fSectionTitle
                                font.weight: Font.DemiBold

                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.Wrap
                            }

                            LabelText {
                                Layout.fillWidth: true

                                text: qsTr("请先选择一个具体年份查看或设置配置。\n")
                                      + qsTr("确认时将按各年份的配置补全所有年份。")

                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.Wrap
                            }
                        }

                        LabelText {
                            anchors.centerIn: parent

                            width: Math.max(0, parent.width - 48)

                            visible: !root.draft.allYears
                                     && monthList.count === 0

                            text: qsTr("当前年份没有可配置的月份。")

                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }

            // 说明和后端消息共用一条轻量状态区。
            LabelText {
                id: simulationMessage

                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.maximumHeight: 54

                text: root.notice
                      || qsTr("已有数据的月份保持不变，仅对缺失月份设置模拟策略。")

                color: root.notice
                       ? theme.textPrimary
                       : theme.textSecondary

                font.pixelSize: theme.fCaption

                wrapMode: Text.Wrap

                maximumLineCount: 3
                elide: Text.ElideRight

                HoverHandler {
                    id: messageHover
                }

                ToolTip.visible: messageHover.hovered
                                 && simulationMessage.truncated

                ToolTip.text: simulationMessage.text
                ToolTip.delay: 350
            }
        }
    }

    // -------------------------------------------------------------
    // 固定底栏。
    // -------------------------------------------------------------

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

            LgButton {
                text: qsTr("恢复原始数据")

                enabled: !!root.bridge.state.simulated

                onClicked: restoreConfirm.open()
            }

            Item {
                Layout.fillWidth: true
            }

            LgButton {
                text: qsTr("取消")

                onClicked: root.reject()
            }

            LgButton {
                text: qsTr("确定")

                onClicked: {
                    root.notice = ""

                    if (root.bridge.applySimulation())
                        root.accept()
                }
            }
        }
    }

    // 使用 Popup 而不是嵌套 Dialog，避免 Basic 样式中的
    // implicitWidth 相互依赖。显式尺寸也避免依赖外层内容的隐式宽度。
    Popup {
        id: restoreConfirm

        parent: root.contentItem

        anchors.centerIn: parent

        width: Math.min(420, parent.width - 32)
        height: 190

        modal: true
        focus: true

        padding: 20

        closePolicy: Popup.CloseOnEscape

        background: Rectangle {
            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                Layout.fillWidth: true

                text: qsTr("确认")

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold
            }

            LabelText {
                Layout.fillWidth: true

                text: qsTr("确定要恢复为原始数据，清除所有模拟结果吗？")

                color: theme.textPrimary
                wrapMode: Text.Wrap
            }

            Item {
                Layout.fillHeight: true
                Layout.minimumHeight: 0
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: qsTr("取消")

                    onClicked: restoreConfirm.close()
                }

                LgButton {
                    text: qsTr("确定")

                    onClicked: {
                        root.notice = ""
                        root.bridge.restoreOriginal()
                        restoreConfirm.close()
                    }
                }
            }
        }
    }
}
