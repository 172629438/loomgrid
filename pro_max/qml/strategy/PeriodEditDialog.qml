
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "PeriodEditDialog"

    title: "✏️ 编辑时段"

    minimumWidth: 400
    minimumHeight: 260

    initialWidth: 400
    initialHeight: 260

    property int editingIndex: -1

    signal periodSaved(var draftState)

    function openPeriod(index) {
        let result = run(
            "periodForm",
            { index: index }
        )

        if (!result) {
            return
        }

        let data = result.data

        editingIndex = data.index

        startField.text = data.start
        endField.text = data.end

        typeCombo.model = data.labels
        typeCombo.currentIndex = data.typeIndex

        present()

        startField.forceActiveFocus()
        startField.selectAll()
    }

    function submit() {
        let result = run(
            "putPeriod",
            {
                index: editingIndex,
                start: startField.text,
                end: endField.text,
                typeIndex: typeCombo.currentIndex
            }
        )

        if (!result) {
            return
        }

        periodSaved(result.data)
        close()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20

        spacing: 10

        GridLayout {
            Layout.fillWidth: true

            columns: 2

            columnSpacing: 14
            rowSpacing: 10

            Label {
                text: "⏱ 开始时间"

                color: root.textColor
                font.bold: true
            }

            TextField {
                id: startField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                placeholderText: "例: 08:30 / 8.5 / 8 30"

                selectByMouse: true

                onAccepted: {
                    endField.forceActiveFocus()
                    endField.selectAll()
                }
            }

            Label {
                text: "⏱ 结束时间"

                color: root.textColor
                font.bold: true
            }

            TextField {
                id: endField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                placeholderText: "例: 11:00 / 11.5"

                selectByMouse: true

                onAccepted: root.submit()
            }

            Label {
                text: "⚡ 类型"

                color: root.textColor
                font.bold: true
            }

            ComboBox {
                id: typeCombo

                Layout.fillWidth: true
                Layout.preferredHeight: 38
            }
        }

        Label {
            Layout.fillWidth: true

            text: "支持格式: 08:30 / 8.5 / 8 30 / 830"

            color: root.mutedColor
            font.pixelSize: root.fontSmall

            wrapMode: Text.WordWrap
        }

        Item {
            Layout.fillHeight: true
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            StrategyButton {
                skin: root.skin
                text: "取消"

                onClicked: root.close()
            }

            StrategyButton {
                skin: root.skin
                text: "确定"
                kind: "primary"

                onClicked: root.submit()
            }
        }
    }
}
