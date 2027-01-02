import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

ColumnLayout {
    id: homeRoot
    property var host
    property alias moreMenuRef: moreMenu
    property alias provinceSearchRef: provinceSearch
    property alias generatorPanelRef: generatorPanel
    anchors.fill: parent
    spacing: 0

    // --------------------------------------------------------
    // 顶部工具条
    // --------------------------------------------------------

    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: theme.toolbarHeight
        Layout.minimumHeight: theme.toolbarHeight

        color: theme.surface

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 16

            spacing: 6

            Act {
                host: homeRoot.host
                text: qsTr("策略管理")
                variant: host.generatorMode ? "quiet" : "primary"

                onClicked: host.leaveGenerator()
            }

            Act {
                host: homeRoot.host
                text: qsTr("充放策略生成器")
                variant: host.generatorMode ? "primary" : "quiet"

                onClicked: host.openGenerator("")
            }

            VDivider {
                host: homeRoot.host
                Layout.leftMargin: 2
                Layout.rightMargin: 2
            }

            Act {
                host: homeRoot.host
                text: qsTr("新建省份")
                variant: "quiet"
                leadingPlus: true

                onClicked: host.newProvince()
            }

            Act {
                host: homeRoot.host
                text: qsTr("重命名")
                variant: "quiet"

                onClicked: host.renameProvince()
            }

            Act {
                host: homeRoot.host
                text: qsTr("编辑省份")
                variant: "quiet"

                enabled: !!host.provinceData && !host.readingPreview

                onClicked: host.editProvince()
            }

            VDivider {
                host: homeRoot.host
                Layout.leftMargin: 4
                Layout.rightMargin: 4
            }

            Act {
                host: homeRoot.host
                id: moreButton

                text: qsTr("更多")
                variant: "quiet"

                rightPadding: 32

                enabled: (host.bridge.tree || []).length > 0

                onClicked: moreMenu.open()

                Chevron {
                    host: homeRoot.host
                    anchors.right: parent.right
                    anchors.rightMargin: 9
                    anchors.verticalCenter: parent.verticalCenter

                    width: 14
                    height: 14

                    expanded: true

                    strokeColor: moreButton.enabled
                                 ? theme.textSecondary
                                 : theme.textDisabled
                }

                LgMenu {
                    id: moreMenu

                    x: 0
                    y: moreButton.height + 4

                    implicitWidth: 148
                    padding: 4

                    background: Rectangle {
                        color: theme.surfaceRaised
                        radius: theme.radiusMenu
                        border.color: theme.border
                    }

                    LgMenuItem {
                        text: qsTr("全部展开")
                        implicitHeight: theme.rowHeight

                        onTriggered: host.expandAll()
                    }

                    LgMenuItem {
                        text: qsTr("全部折叠")
                        implicitHeight: theme.rowHeight

                        onTriggered: host.collapseAll()
                    }
                }
            }

            Item {
                Layout.fillWidth: true
            }
        }
    }

    Divider { host: homeRoot.host }

    // --------------------------------------------------------
    // 主工作区：左侧导航 / 右侧只读详情
    // --------------------------------------------------------

    RowLayout {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 0
        visible: !host.generatorMode

        spacing: 0

        Rectangle {
            id: navigationPane

            Layout.fillHeight: true
            Layout.minimumWidth: 216
            Layout.maximumWidth: 248

            Layout.preferredWidth: Math.max(
                216,
                Math.min(248, Math.round(host.width * 0.25))
            )

            color: theme.surfaceSubtle

            ColumnLayout {
                anchors.fill: parent
                anchors.topMargin: 12
                anchors.bottomMargin: 8

                spacing: 8

                StrategyWindow.Field {
                    id: provinceSearch

                    Layout.fillWidth: true
                    Layout.leftMargin: 12
                    Layout.rightMargin: 12
                    Layout.preferredHeight: 32

                    placeholderText: qsTr("搜索省份...")
                    Accessible.name: qsTr("搜索省份")

                    rightPadding: clearSearch.visible ? 34 : 10

                    onTextEdited: {
                        if (host.selectedProvince
                                && !host.matchesProvince(
                                    host.selectedProvince
                                )) {
                            host.resetSelection()
                        }
                    }

                    Basic.ToolButton {
                        id: clearSearch

                        visible: provinceSearch.text.length > 0

                        anchors.right: parent.right
                        anchors.rightMargin: 3
                        anchors.verticalCenter: parent.verticalCenter

                        width: 26
                        height: 26

                        focusPolicy: Qt.NoFocus
                        hoverEnabled: true

                        Accessible.name: qsTr("清除搜索")

                        background: Rectangle {
                            radius: theme.radiusCtl

                            color: clearSearch.hovered
                                   ? theme.surfaceHover
                                   : theme.transparent
                        }

                        contentItem: Item {
                            Rectangle {
                                width: 11
                                height: 1.5
                                radius: 0.75

                                anchors.centerIn: parent
                                rotation: 45

                                color: theme.textSecondary
                                antialiasing: true
                            }

                            Rectangle {
                                width: 11
                                height: 1.5
                                radius: 0.75

                                anchors.centerIn: parent
                                rotation: -45

                                color: theme.textSecondary
                                antialiasing: true
                            }
                        }

                        onClicked: {
                            provinceSearch.clear()
                            provinceSearch.forceActiveFocus()
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0

                    Basic.ScrollView {
                        id: provinceScroll

                        anchors.fill: parent
                        anchors.leftMargin: 6
                        anchors.rightMargin: 3

                        clip: true

                        contentWidth: availableWidth
                        contentHeight: treeColumn.implicitHeight

                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded

                        Column {
                            id: treeColumn

                            width: Math.max(
                                0,
                                provinceScroll.availableWidth - 8
                            )

                            spacing: 2

                            Repeater {
                                model: host.bridge.tree || []

                                delegate: Column {
                                    id: provinceNode

                                    required property var modelData

                                    readonly property string name:
                                        String(modelData.name)

                                    readonly property bool expanded:
                                        host.isExpanded(name)

                                    readonly property bool selected:
                                        host.selectedProvince === name

                                    readonly property var nodeGroups:
                                        modelData.groups || []

                                    width: treeColumn.width
                                    spacing: 0

                                    visible: host.matchesProvince(name)

                                    NavRow {
                                        host: homeRoot.host
                                        width: provinceNode.width

                                        text: provinceNode.name

                                        province: true

                                        expandable:
                                            provinceNode.nodeGroups.length > 0

                                        expanded: provinceNode.expanded

                                        chosen: provinceNode.selected
                                                && (host.selectedGroup < 0
                                                    || !expanded)

                                        onToggleRequested: {
                                            host.setExpanded(
                                                provinceNode.name,
                                                !provinceNode.expanded
                                            )
                                        }

                                        onClicked: {
                                            host.selectNode(
                                                provinceNode.name, -1
                                            )
                                        }

                                        onDoubleClicked: {
                                            host.selectNode(
                                                provinceNode.name, -1
                                            )

                                            host.editProvince()
                                        }
                                    }

                                    Repeater {
                                        model: provinceNode.expanded
                                               ? provinceNode.nodeGroups
                                               : []

                                        delegate: NavRow {
                                            host: homeRoot.host
                                            id: groupNode

                                            required property int index
                                            required property var modelData

                                            width: provinceNode.width

                                            text: String(modelData.name)

                                            chosen:
                                                provinceNode.selected
                                                && host.selectedGroup === index

                                            onClicked: {
                                                host.selectNode(
                                                    provinceNode.name,
                                                    groupNode.index
                                                )
                                            }

                                            onDoubleClicked: {
                                                host.selectNode(
                                                    provinceNode.name,
                                                    groupNode.index
                                                )

                                                host.editProvince()
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }

                    EmptyState {
                        host: homeRoot.host
                        anchors.fill: parent

                        visible: host.matchedProvinceCount === 0

                        message: host.searchKeyword
                                 ? qsTr("未找到匹配的省份")
                                 : qsTr("尚未配置省份")

                        explanation: host.searchKeyword
                                     ? ""
                                     : qsTr("点击「新建省份」开始配置")
                    }
                }
            }
        }

        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 1

            color: theme.border
        }

        Rectangle {
            id: detailPane

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumWidth: 0

            color: theme.surface

            EmptyState {
                host: homeRoot.host
                anchors.fill: parent

                visible: !host.provinceData

                message: qsTr("选择左侧省份，查看充放时段")
            }

            ColumnLayout {
                id: detailLayout

                anchors.fill: parent
                spacing: 0

                visible: !!host.provinceData

                // ------------------------------------------------
                // 上半区：省份概览、月份覆盖、策略组列表
                // ------------------------------------------------

                Item {
                    Layout.fillWidth: true

                    Layout.minimumHeight: 160

                    Layout.preferredHeight: Math.max(
                        160,
                        Math.round(detailPane.height * 0.46)
                    )

                    ColumnLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 20
                        anchors.rightMargin: 20
                        anchors.topMargin: 12
                        anchors.bottomMargin: 12

                        spacing: 5

                        Cell {
                            host: homeRoot.host
                            Layout.fillWidth: true
                            Layout.preferredHeight: 25

                            text: host.selectedProvince

                            textStyle: theme.fDialogTitle
                            strong: true
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 20

                            spacing: 12

                            Cell {
                                host: homeRoot.host
                                Layout.fillWidth: false
                                Layout.preferredWidth: implicitWidth

                                text: host.groups.length
                                      + qsTr(" 个策略组 · 覆盖 ")
                                      + host.coveredMonthCount
                                      + qsTr(" 个月")

                                textStyle: theme.fBody
                                color: theme.textSecondary
                            }

                            Hint {
                                host: homeRoot.host
                                visible: host.groups.length > 0
                                         && host.missingMonths.length > 0

                                text: qsTr("未覆盖：")
                                      + host.missingMonths.join("、")
                                      + qsTr(" 月")

                                color: theme.warn
                            }

                            Item {
                                Layout.fillWidth: true
                                visible: host.groups.length === 0
                                         || !host.missingMonths.length
                            }
                        }

                        GroupTable {
                            host: homeRoot.host
                            id: managerGroupTable

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 0
                            Layout.topMargin: 3

                            records: host.groups
                            currentIndex: host.previewGroupIndex

                            onPicked: function(index) {
                                host.selectNode(
                                    host.selectedProvince, index
                                )
                            }

                            onActivated: function(index) {
                                host.selectNode(
                                    host.selectedProvince, index
                                )

                                host.editProvince()
                            }
                        }
                    }
                }

                Divider { host: homeRoot.host }

                // ------------------------------------------------
                // 下半区：时段时间轴和只读明细
                // ------------------------------------------------

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 180

                    EmptyState {
                        host: homeRoot.host
                        anchors.fill: parent

                        visible: !host.previewGroup

                        message: qsTr("此省份尚未配置策略组")
                        explanation: qsTr("点击「编辑省份」添加策略组")
                    }

                    ColumnLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 20
                        anchors.rightMargin: 20
                        anchors.topMargin: 12
                        anchors.bottomMargin: 12

                        spacing: 7

                        visible: !!host.previewGroup

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 24

                            spacing: 12

                            SectionTitle {
                                host: homeRoot.host
                                text: host.previewGroup
                                      ? host.previewGroup.name
                                        + qsTr(" · 充放时段")
                                      : ""
                            }

                            Hint {
                                host: homeRoot.host
                                Layout.fillWidth: false
                                Layout.preferredWidth: implicitWidth

                                visible: host.previewRows.length > 0

                                text: host.previewRows.length + qsTr(" 个时段")
                            }
                        }

                        Cell {
                            host: homeRoot.host
                            Layout.fillWidth: true
                            Layout.preferredHeight: 20

                            visible: host.previewConflict.length > 0

                            text: host.previewConflict
                            textStyle: theme.fBodyStrong

                            color: theme.danger
                            strong: true
                        }

                        EmptyState {
                            host: homeRoot.host
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 0

                            visible: host.previewError.length > 0

                            message: qsTr("暂时无法显示时段")
                            explanation: host.previewError
                        }

                        Timeline {
                            host: homeRoot.host
                            id: managerTimeline

                            Layout.fillWidth: true
                            Layout.preferredHeight: 40
                            Layout.minimumHeight: 32

                            visible: !host.previewError
                                     && host.previewRows.length > 0

                            rows: host.previewRows
                        }

                        Hint {
                            host: homeRoot.host
                            Layout.preferredHeight: 18

                            visible: !host.previewError
                                     && managerTimeline.incomplete

                            text: qsTr("部分时段请以明细中的起止时间为准")
                        }

                        PeriodPreviewTable {
                            host: homeRoot.host
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 0

                            visible: !host.previewError

                            rows: host.previewRows
                        }
                    }
                }
            }
        }
    }

    Divider { host: homeRoot.host }

    // --------------------------------------------------------
    // 底部操作栏
    // --------------------------------------------------------

    Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 56
        Layout.minimumHeight: 56
        visible: !host.generatorMode

        color: theme.surfaceSubtle

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 20

            spacing: 8

            Act {
                host: homeRoot.host
                text: qsTr("删除省份")
                variant: "quiet"

                enabled: !!host.provinceData && !host.readingPreview

                onClicked: host.deleteProvince()
            }

            Item {
                Layout.fillWidth: true
            }

            Act {
                host: homeRoot.host
                Layout.preferredWidth: 88
                Layout.preferredHeight: theme.primaryHeight

                text: qsTr("取消")
                onClicked: host.close()
            }

            Act {
                host: homeRoot.host
                Layout.preferredWidth: 88
                Layout.preferredHeight: theme.primaryHeight

                text: qsTr("确定")
                variant: "primary"

                enabled: !host.readingPreview

                onClicked: host.acceptManager()
            }
        }
    }

    // --------------------------------------------------------
    // 充放策略生成器：嵌在同一窗口里的第二模式（同一策略桥）
    // --------------------------------------------------------

    StrategyStudio {
        id: generatorPanel

        Layout.fillWidth: true
        Layout.fillHeight: true
        visible: host.generatorMode
        bridge: app.strategy.studio
    }
}
