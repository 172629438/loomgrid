pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Panel {
    id: previewTable

    property var rows: []

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 1
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: theme.rowHeight

            color: theme.surfaceSubtle

            PeriodColumns {
                host: host
                anchors.fill: parent
                anchors.leftMargin: 14
                anchors.rightMargin: 22

                header: true
            }
        }

        Divider { host: host }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            ListView {
                id: previewList

                anchors.fill: parent

                clip: true
                boundsBehavior: Flickable.StopAtBounds

                model: previewTable.rows

                ScrollBar.vertical: Basic.ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                onModelChanged: positionViewAtBeginning()

                delegate: Rectangle {
                    id: previewRow

                    required property int index
                    required property var modelData

                    width: previewList.width
                    height: theme.rowHeight

                    color: previewHover.hovered
                           ? theme.surfaceHover : theme.transparent

                    PeriodColumns {
                        host: host
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 22

                        record: previewRow.modelData
                    }

                    HoverHandler {
                        id: previewHover
                    }
                }
            }

            EmptyState {
                host: host
                anchors.fill: parent
                visible: previewList.count === 0

                message: qsTr("此策略组尚未配置时段")
            }
        }
    }
}
