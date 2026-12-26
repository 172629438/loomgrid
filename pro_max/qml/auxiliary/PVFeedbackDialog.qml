import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

AuxiliaryWindow {
    id: root

    dialogKind: "feedback"

    title: "☀️ 光伏返送详情"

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

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.contentPadding

        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            spacing: 12

            Label {
                text: "选择月份:"
                color: root.skin.text0

                font.pixelSize: root.skin.fsBody
            }

            ComboBox {
                id: monthCombo

                Layout.preferredWidth: 170
                Layout.minimumHeight: 36

                model: root.monthOptions

                font.pixelSize: root.skin.fsBody

                onActivated: {
                    root.sheet = root.api.feedbackSheet(currentText)
                    table.positionViewAtBeginning()
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: summaryText.implicitHeight + 28

            radius: root.skin.radMd

            color: root.skin.bg1
            border.color: root.skin.line0

            Label {
                id: summaryText

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin: 14
                anchors.rightMargin: 14

                text: root.sheet.summary || ""

                color: root.skin.accent

                wrapMode: Text.WordWrap

                font.pixelSize: root.skin.fsBody
                font.bold: true
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            radius: root.skin.radMd

            color: root.skin.bg1
            border.color: root.skin.line0

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 42

                    color: root.skin.bg2

                    Row {
                        anchors.fill: parent

                        Label {
                            width: parent.width * 0.32
                            height: parent.height

                            leftPadding: 16

                            text: "日期"
                            color: root.skin.text0

                            verticalAlignment: Text.AlignVCenter

                            font.pixelSize: root.skin.fsBody
                            font.bold: true
                        }

                        Label {
                            width: parent.width * 0.32
                            height: parent.height

                            rightPadding: 16

                            text: "返送电量 (kWh)"
                            color: root.skin.text0

                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter

                            font.pixelSize: root.skin.fsBody
                            font.bold: true
                        }

                        Label {
                            width: parent.width * 0.36
                            height: parent.height

                            rightPadding: 24

                            text: "最大返送功率 (kW)"
                            color: root.skin.text0

                            horizontalAlignment: Text.AlignRight
                            verticalAlignment: Text.AlignVCenter

                            font.pixelSize: root.skin.fsBody
                            font.bold: true
                        }
                    }
                }

                ListView {
                    id: table

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true

                    model: root.sheet.rows || []

                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Rectangle {
                        required property int index
                        required property var modelData

                        width: table.width
                        height: 38

                        color: index % 2 === 0
                               ? root.skin.bg1
                               : root.skin.bg2

                        Row {
                            anchors.fill: parent

                            Label {
                                width: parent.width * 0.32
                                height: parent.height

                                leftPadding: 16

                                text: modelData.date

                                color: root.skin.text0
                                elide: Text.ElideRight

                                verticalAlignment: Text.AlignVCenter

                                font.pixelSize: root.skin.fsBody
                            }

                            Label {
                                width: parent.width * 0.32
                                height: parent.height

                                rightPadding: 16

                                text: modelData.energy
                                color: root.skin.text0

                                horizontalAlignment: Text.AlignRight
                                verticalAlignment: Text.AlignVCenter

                                font.pixelSize: root.skin.fsBody
                            }

                            Label {
                                width: parent.width * 0.36
                                height: parent.height

                                rightPadding: 24

                                text: modelData.power
                                color: root.skin.text0

                                horizontalAlignment: Text.AlignRight
                                verticalAlignment: Text.AlignVCenter

                                font.pixelSize: root.skin.fsBody
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item {
                Layout.fillWidth: true
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.minimumWidth: 112
                Layout.minimumHeight: theme.ctlMd

                text: "确定"

                highlighted: true

                font.pixelSize: root.skin.fsBody
                font.bold: true

                onClicked: root.api.acceptFeedback()
            }
        }
    }
}
