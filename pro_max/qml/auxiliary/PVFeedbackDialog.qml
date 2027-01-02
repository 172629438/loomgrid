import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "feedback"

    title: qsTr("光伏返送详情")

    minimumWidth: 700
    minimumHeight: 440

    width: 800
    height: 560

    property var sheet: ({
        summary: "",
        rows: []
    })

    property var monthOptions: []

    onStarting: function(snapshot) {
        root.monthOptions = snapshot.months
        root.sheet = snapshot.sheet

        monthCombo.currentIndex =
            snapshot.months.length > 0 ? 0 : -1

        table.positionViewAtBeginning()
    }

    // 表头和数据行共用列宽、对齐方式和内边距。
    component FeedbackLine: Row {
        id: line

        required property string dateText
        required property string energyText
        required property string powerText

        property bool isHeader: false

        property int endPadding: theme.sp5

        spacing: 0

        Label {
            width: line.width * 0.32
            height: line.height

            leftPadding: theme.sp4
            rightPadding: theme.sp2

            text: line.dateText

            color: line.isHeader
                   ? theme.textSecondary
                   : theme.textPrimary

            font.pixelSize: line.isHeader
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: line.isHeader
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignLeft
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        Label {
            width: line.width * 0.32
            height: line.height

            leftPadding: theme.sp2
            rightPadding: theme.sp4

            text: line.energyText

            color: line.isHeader
                   ? theme.textSecondary
                   : theme.textPrimary

            font.pixelSize: line.isHeader
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: line.isHeader
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignRight
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        Label {
            width: line.width * 0.36
            height: line.height

            leftPadding: theme.sp2
            rightPadding: line.endPadding

            text: line.powerText

            color: line.isHeader
                   ? theme.textSecondary
                   : theme.textPrimary

            font.pixelSize: line.isHeader
                            ? theme.fTableHeader
                            : theme.fTable

            font.weight: line.isHeader
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignRight
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: theme.sp3

        RowLayout {
            Layout.fillWidth: true

            spacing: theme.sp3

            Label {
                text: qsTr("选择月份:")
                color: theme.textPrimary

                font.pixelSize: theme.fBody
                font.weight: Font.DemiBold
            }

            AuxiliaryWindow.FieldCombo {
                id: monthCombo

                Layout.preferredWidth: 170

                model: root.monthOptions

                onActivated: {
                    root.sheet = root.api.feedbackSheet(currentText)
                    table.positionViewAtBeginning()
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        AuxiliaryWindow.Panel {
            Layout.fillWidth: true

            implicitHeight: summaryText.implicitHeight
                            + theme.sp3 * 2

            color: theme.infoBg

            Rectangle {
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom

                anchors.leftMargin: theme.sp3
                anchors.topMargin: theme.sp3
                anchors.bottomMargin: theme.sp3

                width: 3

                radius: width / 2

                color: theme.accent
            }

            Label {
                id: summaryText

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin: theme.sp3 * 2 + 3
                anchors.rightMargin: theme.sp4

                text: root.sheet.summary || ""

                color: theme.accent

                font.pixelSize: theme.fBodyStrong
                font.weight: Font.DemiBold

                wrapMode: Text.WordWrap
            }
        }

        AuxiliaryWindow.Panel {
            id: tablePanel

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            readonly property int lastColumnPadding:
                theme.sp4 + tableBar.width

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

                    FeedbackLine {
                        anchors.fill: parent

                        isHeader: true

                        dateText: qsTr("日期")
                        energyText: qsTr("返送电量 (kWh)")
                        powerText: qsTr("最大返送功率 (kW)")

                        endPadding: tablePanel.lastColumnPadding
                    }
                }

                AuxiliaryWindow.Divider {
                    color: theme.border
                }

                ListView {
                    id: table

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0

                    clip: true

                    model: root.sheet.rows || []

                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {
                        id: tableBar
                    }

                    delegate: Rectangle {
                        id: feedbackRow

                        required property int index
                        required property var modelData

                        width: table.width
                        height: theme.rowHeight

                        color: {
                            if (rowHover.hovered)
                                return theme.surfaceHover

                            return index % 2 === 0
                                   ? theme.surface
                                   : theme.surfaceSubtle
                        }

                        HoverHandler {
                            id: rowHover
                        }

                        FeedbackLine {
                            anchors.fill: parent

                            dateText: feedbackRow.modelData.date
                            energyText: feedbackRow.modelData.energy
                            powerText: feedbackRow.modelData.power

                            endPadding: tablePanel.lastColumnPadding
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

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.sp1
                }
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
                Layout.minimumWidth: 112

                text: qsTr("确定")

                highlighted: true

                onClicked: root.api.acceptFeedback()
            }
        }
    }
}
