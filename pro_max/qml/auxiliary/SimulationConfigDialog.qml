import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import ".."
import "../../../qml_kit"

AuxiliaryWindow {
    id: root

    dialogKind: "simulation"

    title: qsTr("负荷模拟配置")

    minimumWidth: 650
    minimumHeight: 460

    width: 760
    height: 690

    property var yearOptions: []
    property var strategyOptions: []

    property var gridData: ({
        rows: [],
        sources: [],
        hint: "",
        warning: ""
    })

    property bool canRestore: false

    function updateGrid(grid, showWarning) {
        if (!grid || grid.rows === undefined)
            return

        root.gridData = grid

        if (showWarning && grid.warning)
            root.notify(qsTr("警告"), grid.warning)
    }

    onStarting: function(snapshot) {
        root.yearOptions = snapshot.years
        root.strategyOptions = snapshot.strategies

        root.canRestore = snapshot.canRestore

        yearCombo.currentIndex = 0
        averageAll.checked = false

        root.updateGrid(snapshot.grid, false)

        gridScroll.contentItem.contentY = 0
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: theme.sp3

        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp3

            Label {
                text: qsTr("目标年份:")

                color: theme.textPrimary

                font.pixelSize: theme.fBody
                font.weight: Font.DemiBold
            }

            AuxiliaryWindow.FieldCombo {
                id: yearCombo

                Layout.preferredWidth: 210

                model: root.yearOptions

                onActivated: {
                    const grid = root.api.simulationYear(currentText)

                    root.updateGrid(grid, true)

                    gridScroll.contentItem.contentY = 0
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        AuxiliaryWindow.Panel {
            id: gridPanel

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            // 表头和编辑行使用完全相同的列宽与列间距。
            readonly property int monthColumnWidth: 64
            readonly property int statusColumnWidth: 92
            readonly property int sourceColumnWidth: 130

            readonly property int columnSpacing: theme.sp3
            readonly property int horizontalInset: theme.sp3

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.rowHeight
                                            + theme.sp1

                    topLeftRadius: Math.max(0, theme.radiusPanel - 1)
                    topRightRadius: Math.max(0, theme.radiusPanel - 1)

                    color: theme.surfaceSubtle

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: gridPanel.horizontalInset

                        anchors.rightMargin:
                            gridPanel.horizontalInset
                            + gridScroll.rightPadding

                        spacing: gridPanel.columnSpacing

                        Label {
                            Layout.preferredWidth:
                                gridPanel.monthColumnWidth

                            text: qsTr("月份")

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            verticalAlignment: Text.AlignVCenter
                        }

                        Label {
                            Layout.preferredWidth:
                                gridPanel.statusColumnWidth

                            text: qsTr("状态")

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0

                            text: qsTr("模拟策略")

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            verticalAlignment: Text.AlignVCenter

                            elide: Text.ElideRight
                        }

                        Label {
                            Layout.preferredWidth:
                                gridPanel.sourceColumnWidth

                            text: qsTr("源月份")

                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }

                AuxiliaryWindow.Divider {
                    color: theme.border
                }

                ScrollView {
                    id: gridScroll

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0

                    clip: true

                    rightPadding: effectiveScrollBarWidth

                    contentWidth: availableWidth
                    contentHeight: gridContent.implicitHeight

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    Column {
                        id: gridContent

                        width: gridScroll.availableWidth

                        spacing: 0

                        Label {
                            width: parent.width

                            visible: !!root.gridData.hint

                            text: root.gridData.hint || ""

                            color: theme.info

                            leftPadding: theme.sp4
                            rightPadding: theme.sp4
                            topPadding: theme.sp3
                            bottomPadding: theme.sp3

                            font.pixelSize: theme.fBody

                            wrapMode: Text.WordWrap

                            background: Rectangle {
                                color: theme.infoBg
                            }
                        }

                        Repeater {
                            model: root.gridData.rows || []

                            delegate: Rectangle {
                                id: monthRow

                                required property int index
                                required property var modelData

                                width: gridScroll.availableWidth

                                height: theme.inputHeight
                                        + theme.sp1 * 2

                                color: {
                                    if (monthHover.hovered)
                                        return theme.surfaceHover

                                    return index % 2 === 0
                                           ? theme.surface
                                           : theme.surfaceSubtle
                                }

                                HoverHandler {
                                    id: monthHover
                                }

                                RowLayout {
                                    anchors.fill: parent

                                    anchors.leftMargin:
                                        gridPanel.horizontalInset

                                    anchors.rightMargin:
                                        gridPanel.horizontalInset

                                    spacing: gridPanel.columnSpacing

                                    Label {
                                        Layout.preferredWidth:
                                            gridPanel.monthColumnWidth

                                        text: monthRow.modelData.month
                                              + qsTr("月")

                                        color: theme.textPrimary

                                        font.pixelSize: theme.fTable
                                        font.weight: Font.DemiBold

                                        verticalAlignment: Text.AlignVCenter

                                        elide: Text.ElideRight
                                    }

                                    Item {
                                        Layout.preferredWidth:
                                            gridPanel.statusColumnWidth

                                        Layout.fillHeight: true

                                        Rectangle {
                                            anchors.centerIn: parent

                                            width: Math.min(
                                                parent.width,
                                                statusLabel.implicitWidth
                                                + theme.sp3 * 2
                                            )

                                            height: Math.min(
                                                parent.height,
                                                statusLabel.implicitHeight
                                                + theme.sp1 * 2
                                            )

                                            radius: theme.radiusCtl

                                            color:
                                                monthRow.modelData.existing
                                                ? theme.okBg
                                                : theme.dangerBg

                                            Label {
                                                id: statusLabel

                                                anchors.centerIn: parent

                                                text:
                                                    monthRow.modelData.existing
                                                    ? qsTr("已有数据")
                                                    : qsTr("缺失")

                                                color:
                                                    monthRow.modelData.existing
                                                    ? theme.ok
                                                    : theme.danger

                                                font.pixelSize: theme.fCaption
                                                font.weight: Font.DemiBold

                                                horizontalAlignment:
                                                    Text.AlignHCenter

                                                verticalAlignment:
                                                    Text.AlignVCenter
                                            }
                                        }
                                    }

                                    AuxiliaryWindow.FieldCombo {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        enabled:
                                            !monthRow.modelData.existing

                                        model: root.strategyOptions

                                        currentIndex:
                                            monthRow.modelData.strategyIndex

                                        font.pixelSize: theme.fTable

                                        onActivated: {
                                            root.api.simulationStrategy(
                                                monthRow.modelData.month,
                                                currentIndex
                                            )
                                        }
                                    }

                                    AuxiliaryWindow.FieldCombo {
                                        Layout.preferredWidth:
                                            gridPanel.sourceColumnWidth

                                        model: root.gridData.sources || []

                                        currentIndex:
                                            monthRow.modelData.sourceIndex

                                        font.pixelSize: theme.fTable

                                        onActivated: {
                                            root.api.simulationSource(
                                                monthRow.modelData.month,
                                                currentIndex
                                            )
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
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.sp1
                }
            }
        }

        // 批量模拟操作与编辑表格相邻。
        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp4

            AuxiliaryWindow.ActionButton {
                text: qsTr("自动推荐")

                onClicked: {
                    const response = root.api.simulationRecommend()

                    if (!response || !response.grid)
                        return

                    root.updateGrid(response.grid, false)

                    root.notify(response.title, response.message)
                }
            }

            LgCheck {
                id: averageAll

                implicitHeight: theme.controlHeight

                text: qsTr("全部缺失月份使用平均曲线")

                hoverEnabled: true

                font.pixelSize: theme.fBody
                font.weight: Font.DemiBold

                palette.highlight: theme.accent
                palette.button: theme.surfaceInput
                palette.buttonText: theme.textPrimary
                palette.windowText: theme.textPrimary

                onToggled: {
                    const grid = root.api.simulationAverageAll(checked)

                    root.updateGrid(grid, true)
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        AuxiliaryWindow.Divider {}

        // 恢复操作与提交操作分置，降低误操作概率。
        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp2

            AuxiliaryWindow.ActionButton {
                text: qsTr("恢复原始数据")

                enabled: root.canRestore

                destructive: true

                onClicked: {
                    root.ask(
                        qsTr("确认"),
                        qsTr("确定要恢复为原始数据,清除所有模拟结果吗?"),
                        function() {
                            if (root.api.restoreSimulation())
                                root.canRestore = false
                        }
                    )
                }
            }

            Item {
                Layout.fillWidth: true
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 104

                text: qsTr("取消")

                onClicked: root.cancelDialog()
            }

            AuxiliaryWindow.ActionButton {
                Layout.minimumWidth: 104

                text: qsTr("确定")

                highlighted: true

                onClicked: {
                    const warning = root.api.acceptSimulation()

                    if (warning)
                        root.notify(qsTr("警告"), warning)
                }
            }
        }
    }
}
