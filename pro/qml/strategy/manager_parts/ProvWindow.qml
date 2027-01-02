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
    id: provWin

    transientParent: mgr

    property string provinceName: ""

    readonly property var provinceData: {
        const data = host.findProvince(provinceName)

        return data || {
            groups: [],
            covered: []
        }
    }

    readonly property bool groupSelected:
        groupList.currentIndex >= 0
        && groupList.currentIndex < provinceData.groups.length

    title: qsTr("编辑省份策略 — ") + provinceName
    geometryKey: "ProvinceStrategyEditDialog"

    width: 800
    height: 550
    minimumWidth: 750
    minimumHeight: 500

    function openProvince(name) {
        provinceName = name
        groupList.currentIndex = -1

        present()
    }

    function openGroup(name) {
        const result = host.bridge.beginGroup(provinceName, name)

        if (report(result))
            ref_grpWin.openEditor(name !== "")
    }

    function editGroup() {
        const index = groupList.currentIndex

        if (index < 0 || index >= provinceData.groups.length)
            return

        openGroup(provinceData.groups[index].name)
    }

    function deleteGroup() {
        const index = groupList.currentIndex

        if (index < 0 || index >= provinceData.groups.length)
            return

        const name = provinceData.groups[index].name

        ask(qsTr("删除策略组“") + name + "”？", function() {
            const result = host.bridge.deleteGroup(
                provWin.provinceName, name
            )

            if (provWin.report(result))
                groupList.currentIndex = -1
        })
    }

    onClosing: {
        host.resetSelection()

        const result = host.bridge.reload()

        if (!result.ok) {
            Qt.callLater(function() {
                host.report(result)
            })
        }
    }

    Connections {
        target: host.bridge

        function onStrategySaved(province) {
            if (province === provWin.provinceName) {
                groupList.currentIndex = -1
                host.resetSelection()
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            Layout.leftMargin: 20
            Layout.rightMargin: 20
            Layout.topMargin: 16
            Layout.bottomMargin: 16

            spacing: 12

            SectionTitle {
                host: provWin.host
                Layout.preferredHeight: 26

                text: qsTr("省份: ") + provWin.provinceName
                textStyle: theme.fDialogTitle
            }

            GroupTable {
                host: provWin.host
                id: groupList

                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 120

                records: provWin.provinceData.groups

                editor: true

                onPicked: function(index) {
                    currentIndex = index
                }

                onActivated: function(index) {
                    currentIndex = index
                    provWin.editGroup()
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Act {
                    host: provWin.host
                    text: qsTr("添加策略组")
                    leadingPlus: true

                    onClicked: provWin.openGroup("")
                }

                Act {
                    host: provWin.host
                    text: qsTr("编辑选中组")
                    enabled: provWin.groupSelected

                    onClicked: provWin.editGroup()
                }

                Act {
                    host: provWin.host
                    text: qsTr("删除选中组")
                    variant: "quiet"
                    enabled: provWin.groupSelected

                    onClicked: provWin.deleteGroup()
                }

                Item {
                    Layout.fillWidth: true
                }
            }

            Divider { host: provWin.host }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Cell {
                    host: provWin.host
                    text: qsTr("月份覆盖:")
                    textStyle: theme.fBodyStrong
                    strong: true
                }

                RowLayout {
                    spacing: 5

                    Rectangle {
                        width: 9
                        height: 9
                        radius: 2
                        color: theme.ok
                    }

                    Hint {
                        host: provWin.host
                        Layout.fillWidth: false
                        Layout.preferredWidth: implicitWidth

                        text: qsTr("已覆盖")
                    }
                }

                RowLayout {
                    spacing: 5

                    Rectangle {
                        width: 9
                        height: 9
                        radius: 2
                        color: theme.warn
                    }

                    Hint {
                        host: provWin.host
                        Layout.fillWidth: false
                        Layout.preferredWidth: implicitWidth

                        text: qsTr("未覆盖")
                    }
                }
            }

            GridLayout {
                Layout.fillWidth: true

                columns: 6
                rowSpacing: 6
                columnSpacing: 8

                Repeater {
                    model: 12

                    delegate: Rectangle {
                        id: coverage

                        required property int index

                        readonly property int month: index + 1

                        readonly property bool covered:
                            (provWin.provinceData.covered || [])
                            .indexOf(month) >= 0

                        Layout.fillWidth: true
                        Layout.preferredWidth: 100
                        Layout.preferredHeight: 30

                        radius: theme.radiusCtl

                        color: covered ? theme.okBg : theme.warnBg

                        Basic.Label {
                            anchors.centerIn: parent

                            text: coverage.month + qsTr("月")

                            color: coverage.covered
                                   ? theme.ok : theme.warn

                            font: provWin.face(
                                theme.fBodyStrong, Font.DemiBold
                            )
                        }

                        ToolTip.visible: coverageHover.hovered
                        ToolTip.delay: 350

                        ToolTip.text: month + qsTr("月 · ")
                                      + (covered ? qsTr("已覆盖") : qsTr("未覆盖"))

                        HoverHandler {
                            id: coverageHover
                        }
                    }
                }
            }
        }

        Divider { host: provWin.host }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 56

            color: theme.surfaceSubtle

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20

                Item {
                    Layout.fillWidth: true
                }

                Act {
                    host: provWin.host
                    Layout.preferredWidth: 88
                    Layout.preferredHeight: theme.primaryHeight

                    text: qsTr("关闭")
                    variant: "primary"

                    onClicked: provWin.close()
                }
            }
        }
    }
}
