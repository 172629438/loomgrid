import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "simulation"

    title: "🔮 负荷模拟配置"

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
            root.notify("警告", grid.warning)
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

        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            spacing: 12

            Label {
                text: "目标年份:"

                color: root.skin.text0

                font.pixelSize: root.skin.fsBody
            }

            ComboBox {
                id: yearCombo

                Layout.minimumHeight: 36
                Layout.preferredWidth: 210

                model: root.yearOptions

                font.pixelSize: root.skin.fsBody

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

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            color: root.skin.bg1

            radius: root.skin.radMd
            border.color: root.skin.line0

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 6

                spacing: 4

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 38

                    color: root.skin.bg2

                    radius: root.skin.radMd

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 10
                        anchors.rightMargin: 22

                        spacing: 12

                        Label {
                            Layout.preferredWidth: 64

                            text: "月份"
                            color: root.skin.text0

                            font.bold: true
                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            Layout.preferredWidth: 92

                            text: "状态"
                            color: root.skin.text0

                            font.bold: true
                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            Layout.fillWidth: true

                            text: "模拟策略"
                            color: root.skin.text0

                            font.bold: true
                            font.pixelSize: root.skin.fsBody
                        }

                        Label {
                            Layout.preferredWidth: 130

                            text: "源月份"
                            color: root.skin.text0

                            font.bold: true
                            font.pixelSize: root.skin.fsBody
                        }
                    }
                }

                ScrollView {
                    id: gridScroll

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true

                    contentWidth: availableWidth

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    Column {
                        width: gridScroll.availableWidth

                        spacing: 2

                        Label {
                            width: parent.width

                            visible: !!root.gridData.hint

                            text: root.gridData.hint || ""

                            color: root.skin.text1

                            padding: 18

                            wrapMode: Text.WordWrap

                            font.pixelSize: root.skin.fsBody
                        }

                        Repeater {
                            model: root.gridData.rows || []

                            delegate: Rectangle {
                                id: monthRow

                                required property int index
                                required property var modelData

                                width: gridScroll.availableWidth
                                height: 48

                                color: index % 2 === 0
                                       ? root.skin.bg1
                                       : root.skin.bg2

                                RowLayout {
                                    anchors.fill: parent

                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 10

                                    spacing: 12

                                    Label {
                                        Layout.preferredWidth: 64

                                        text: monthRow.modelData.month + "月"

                                        color: root.skin.text0

                                        font.pixelSize: root.skin.fsBody
                                    }

                                    Label {
                                        Layout.preferredWidth: 92

                                        text: monthRow.modelData.existing
                                              ? "已有数据"
                                              : "缺失"

                                        color: monthRow.modelData.existing
                                               ? root.skin.text1
                                               : root.skin.danger

                                        font.bold: !monthRow.modelData.existing

                                        font.pixelSize: root.skin.fsBody
                                    }

                                    ComboBox {
                                        Layout.fillWidth: true
                                        Layout.minimumHeight: 34

                                        enabled: !monthRow.modelData.existing

                                        model: root.strategyOptions

                                        currentIndex:
                                            monthRow.modelData.strategyIndex

                                        font.pixelSize: root.skin.fsBody

                                        onActivated: {
                                            root.api.simulationStrategy(
                                                monthRow.modelData.month,
                                                currentIndex
                                            )
                                        }
                                    }

                                    ComboBox {
                                        Layout.preferredWidth: 130
                                        Layout.minimumHeight: 34

                                        model: root.gridData.sources || []

                                        currentIndex:
                                            monthRow.modelData.sourceIndex

                                        font.pixelSize: root.skin.fsBody

                                        onActivated: {
                                            root.api.simulationSource(
                                                monthRow.modelData.month,
                                                currentIndex
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 14

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumHeight: theme.ctlMd

                text: "🤖 自动推荐"

                font.pixelSize: root.skin.fsBody

                onClicked: {
                    const response = root.api.simulationRecommend()

                    if (!response || !response.grid)
                        return

                    root.updateGrid(response.grid, false)

                    root.notify(response.title, response.message)
                }
            }

            CheckBox {
                implicitHeight: theme.ctlSm
                id: averageAll

                text: "全部缺失月份使用平均曲线"

                font.pixelSize: root.skin.fsBody
                font.bold: true

                onToggled: {
                    const grid = root.api.simulationAverageAll(checked)

                    root.updateGrid(grid, true)
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Button {
            implicitHeight: theme.ctlMd
            Layout.fillWidth: true
            Layout.minimumHeight: theme.ctlMd

            text: "🔄 恢复原始数据"

            enabled: root.canRestore

            font.pixelSize: root.skin.fsBody

            onClicked: {
                root.ask(
                    "确认",
                    "确定要恢复为原始数据,清除所有模拟结果吗?",
                    function() {
                        if (root.api.restoreSimulation())
                            root.canRestore = false
                    }
                )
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
                Layout.minimumWidth: 104
                Layout.minimumHeight: theme.ctlMd

                text: "取消"

                font.pixelSize: root.skin.fsBody

                onClicked: root.cancelDialog()
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumWidth: 104
                Layout.minimumHeight: theme.ctlMd

                text: "确定"

                highlighted: true

                font.pixelSize: root.skin.fsBody
                font.bold: true

                onClicked: {
                    const warning = root.api.acceptSimulation()

                    if (warning)
                        root.notify("警告", warning)
                }
            }
        }
    }
}
