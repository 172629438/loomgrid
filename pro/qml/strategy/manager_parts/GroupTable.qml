pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

Panel {
    id: groupTable

    property var records: []
    property int currentIndex: -1
    property bool editor: false

    signal picked(int index)
    signal activated(int index)

    implicitHeight: 160

    function revealCurrent() {
        if (currentIndex >= 0 && currentIndex < groupView.count)
            groupView.positionViewAtIndex(
                currentIndex, ListView.Contain
            )
    }

    onCurrentIndexChanged: Qt.callLater(revealCurrent)

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 1
        spacing: 0

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: theme.rowHeight

            color: theme.surfaceSubtle

            GroupColumns {
                host: host
                anchors.fill: parent
                anchors.leftMargin: 14
                anchors.rightMargin: 22

                header: true
                editor: groupTable.editor
            }
        }

        Divider { host: host }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            ListView {
                id: groupView

                anchors.fill: parent

                clip: true
                activeFocusOnTab: true
                keyNavigationEnabled: false

                boundsBehavior: Flickable.StopAtBounds

                model: groupTable.records
                currentIndex: -1

                onCountChanged: Qt.callLater(groupTable.revealCurrent)

                ScrollBar.vertical: Basic.ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                Keys.onPressed: function(event) {
                    if (!count)
                        return

                    const current = groupTable.currentIndex

                    if (event.key === Qt.Key_Up
                            || event.key === Qt.Key_Down) {
                        const delta = event.key === Qt.Key_Up ? -1 : 1

                        const next = current < 0
                                     ? 0
                                     : Math.max(
                                           0,
                                           Math.min(
                                               count - 1,
                                               current + delta
                                           )
                                       )

                        groupTable.picked(next)
                        positionViewAtIndex(next, ListView.Contain)

                        event.accepted = true

                    } else if ((event.key === Qt.Key_Return
                                || event.key === Qt.Key_Enter)
                               && current >= 0) {
                        groupTable.activated(current)
                        event.accepted = true
                    }
                }

                delegate: Rectangle {
                    id: groupRow

                    required property int index
                    required property var modelData

                    readonly property bool chosen:
                        groupTable.currentIndex === index

                    width: groupView.width
                    height: theme.rowHeight

                    color: chosen
                           ? (rowMouse.containsMouse
                              ? theme.selectionHover : theme.selection)
                           : rowMouse.containsMouse
                             ? theme.surfaceHover : theme.transparent

                    Rectangle {
                        visible: groupRow.chosen

                        width: 3
                        height: 16
                        radius: 1.5

                        anchors.left: parent.left
                        anchors.leftMargin: 2
                        anchors.verticalCenter: parent.verticalCenter

                        color: theme.accent
                    }

                    GroupColumns {
                        host: host
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 22

                        record: groupRow.modelData
                    }

                    MouseArea {
                        id: rowMouse

                        anchors.fill: parent
                        anchors.rightMargin: 10

                        hoverEnabled: true

                        onClicked: {
                            groupView.forceActiveFocus()
                            groupTable.picked(groupRow.index)
                        }

                        onDoubleClicked: {
                            groupView.forceActiveFocus()
                            groupTable.activated(groupRow.index)
                        }
                    }
                }
            }

            EmptyState {
                host: host
                anchors.fill: parent
                visible: groupView.count === 0

                message: qsTr("此省份尚未配置策略组")
            }
        }
    }
}
