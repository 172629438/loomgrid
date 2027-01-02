import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

StrategyWindow {
    property var host
    property var ref_grpWin: null
    id: timeWin

    transientParent: ref_grpWin

    title: qsTr("编辑时段")
    geometryKey: "PeriodEditDialog"

    width: 440
    height: 310
    minimumWidth: 400
    minimumHeight: 290

    property int editIndex: -1
    property bool completed: false

    blockEscape: typeInput.popup.visible

    function openPeriod(index) {
        editIndex = index
        completed = false

        const row = index >= 0 ? ref_grpWin.rows[index] : null

        startInput.text = row ? row.start : "08:00"
        endInput.text = row ? row.end : "11:00"

        // 保留旧 PeriodEditDialog 的实际类型初始化行为。
        // 本次重构仅调整界面，不改变其业务语义。
        typeInput.currentIndex = 0

        present()

        startInput.forceActiveFocus()
        startInput.selectAll()
    }

    function submit() {
        const result = host.bridge.edit("put", {
            index: editIndex,
            start: startInput.text,
            end: endInput.text,
            typeIndex: typeInput.currentIndex
        })

        if (!result.ok && !result.close) {
            report(result)
            return
        }

        completed = true

        if (result.ok)
            ref_grpWin.clearSelection()

        close()

        if (!result.ok) {
            Qt.callLater(function() {
                ref_grpWin.report(result)
            })
        }
    }

    onClosing: {
        if (!completed && ref_grpWin.draft.pending)
            ref_grpWin.cancelStep()
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.leftMargin: 20
            Layout.rightMargin: 20
            Layout.topMargin: 16
            Layout.bottomMargin: 12

            spacing: 7

            Cell {
                host: timeWin.host
                text: qsTr("开始时间 (例: 08:30 / 8.5 / 8 30 / 830):")

                textStyle: theme.fBodyStrong
                strong: true
            }

            StrategyWindow.Field {
                id: startInput

                Layout.fillWidth: true
                Layout.preferredHeight: theme.inputHeight

                Accessible.name: qsTr("开始时间")

                font: timeWin.face(theme.fMono)

                onAccepted: {
                    endInput.forceActiveFocus()
                    endInput.selectAll()
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 3

                spacing: 12

                Cell {
                    host: timeWin.host
                    text: qsTr("结束时间:")
                    textStyle: theme.fBodyStrong
                    strong: true
                }

                Cell {
                    host: timeWin.host
                    text: qsTr("类型:")
                    textStyle: theme.fBodyStrong
                    strong: true
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                StrategyWindow.Field {
                    id: endInput

                    Layout.fillWidth: true
                    Layout.preferredWidth: 100
                    Layout.preferredHeight: theme.inputHeight

                    Accessible.name: qsTr("结束时间")

                    font: timeWin.face(theme.fMono)

                    onAccepted: timeWin.submit()
                }

                LgCombo {
                    id: typeInput

                    Layout.fillWidth: true
                    Layout.preferredWidth: 100
                    Layout.preferredHeight: theme.controlHeight

                    model: host.bridge.typeLabels

                    Accessible.name: qsTr("类型")

                    font: timeWin.face(theme.fControl)
                }
            }

            Hint {
                host: timeWin.host
                Layout.topMargin: 5

                text: qsTr("支持格式: 08:30 / 8.5 / 8 30 / 830")
                color: theme.textTertiary
            }

            Item {
                Layout.fillHeight: true
                Layout.minimumHeight: 0
            }
        }

        Divider { host: timeWin.host }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 56

            color: theme.surfaceSubtle

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                Act {
                    host: timeWin.host
                    Layout.preferredWidth: 88
                    Layout.preferredHeight: theme.primaryHeight

                    text: qsTr("取消")

                    onClicked: timeWin.close()
                }

                Act {
                    host: timeWin.host
                    Layout.preferredWidth: 88
                    Layout.preferredHeight: theme.primaryHeight

                    text: qsTr("确定")
                    variant: "primary"

                    onClicked: timeWin.submit()
                }
            }
        }
    }
}
