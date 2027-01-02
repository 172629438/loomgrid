import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import "../../../qml_kit"
import ".."

Item {
    property var host
    property alias leftPaneRef: leftPane
    property alias searchFieldRef: searchField
    property alias sortComboRef: sortCombo
    property alias treeListRef: treeList
    property alias selectionMenuRef: selectionMenu
    property alias chartMenuRef: chartMenu
    property alias imageFlickRef: imageFlick
    property alias chartRef: chart
    property alias inspectionTabsRef: inspectionTabs
    property alias paramScrollRef: paramScroll
    property alias peakMenuRef: peakMenu
    property alias highlightComboRef: highlightCombo
    property alias legendComboRef: legendCombo
    property alias provinceComboRef: provinceCombo
    property alias templatePopupRef: templatePopup
    property alias templateComboRef: templateCombo
    property alias dataMenuRef: dataMenu
    property var importDialog: null
    id: keySurface

    anchors.fill: parent

    focus: true

    Keys.priority: Keys.AfterItem

    Keys.onPressed: function(event) {
        if (!host.workspaceShortcuts)
            return

        if (event.modifiers !== Qt.NoModifier)
            return

        if (event.key === Qt.Key_Left) {
            host.navigate(host.v.index - 1)
            event.accepted = true
        } else if (event.key === Qt.Key_Right) {
            host.navigate(host.v.index + 1)
            event.accepted = true
        }
    }

    ColumnLayout {
        anchors.fill: parent

        spacing: 0

        // =============================================================
        // 1. Workflow steps — 44
        // =============================================================

        Rectangle {
            id: workflowBar

            Layout.fillWidth: true
            Layout.preferredHeight: 44
            Layout.minimumHeight: 44
            Layout.maximumHeight: 44

            color: theme.surface

            RowLayout {
                anchors.centerIn: parent

                spacing: 14

                Repeater {
                    model: [
                        qsTr("字段映射"),
                        qsTr("曲线预览"),
                        qsTr("生成确认"),
                        qsTr("生成")
                    ]

                    delegate: RowLayout {
                        id: step

                        required property int index
                        required property string modelData

                        spacing: 8

                        Rectangle {
                            Layout.preferredWidth: 22
                            Layout.preferredHeight: 22

                            radius: 11

                            color: step.index === 1
                                ? theme.accent
                                : step.index === 0
                                  ? theme.selection
                                  : theme.surfaceSubtle

                            border.width: step.index > 1 ? 1 : 0
                            border.color: theme.border

                            Text {
                                anchors.centerIn: parent

                                text: String(step.index + 1)

                                color: step.index === 1
                                    ? theme.onAccent
                                    : step.index === 0
                                      ? theme.accent
                                      : theme.textSecondary

                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                            }
                        }

                        BodyLabel {
                            host: keySurface.host
                            text: step.modelData

                            color: step.index === 1
                                ? theme.accent
                                : step.index === 0
                                  ? theme.textPrimary
                                  : theme.textSecondary

                            font.weight: step.index === 1
                                ? Font.DemiBold
                                : Font.Normal
                        }

                        Rectangle {
                            visible: step.index < 3

                            Layout.leftMargin: 6

                            Layout.preferredWidth:
                                host.width >= 1200 ? 68 : 40

                            Layout.preferredHeight: 1

                            color: step.index === 0
                                ? theme.accent
                                : theme.border
                        }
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

        // =============================================================
        // 2. Group context and global commands — 44
        // =============================================================

        Rectangle {
            id: contextBar

            Layout.fillWidth: true
            Layout.preferredHeight: 44
            Layout.minimumHeight: 44
            Layout.maximumHeight: 44

            color: theme.surface

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 16
                anchors.rightMargin: 12

                spacing: 8

                enabled: !host.busy

                Label {
                    id: groupCaption

                    Layout.fillWidth: true
                    Layout.minimumWidth: 100

                    text: host.currentCaption
                    textFormat: Text.PlainText

                    color: theme.textPrimary

                    font.pixelSize: 16
                    font.weight: Font.DemiBold

                    elide: Text.ElideRight

                    verticalAlignment: Text.AlignVCenter

                    ToolTip.visible: captionHover.hovered && truncated
                    ToolTip.text: text
                    ToolTip.delay: 400

                    HoverHandler {
                        id: captionHover
                    }
                }

                B {
                    host: keySurface.host
                    text: "←"
                    displayText: qsTr("←  上一组")

                    quiet: true

                    hint: qsTr("上一组（←）")

                    enabled: host.v.index > 0

                    onClicked: host.navigate(host.v.index - 1)
                }

                BodyLabel {
                    host: keySurface.host
                    Layout.preferredWidth: 78

                    text: host.v.indexText || "0 / 0"

                    horizontalAlignment: Text.AlignHCenter

                    color: theme.textSecondary

                    font.weight: Font.Medium
                }

                B {
                    host: keySurface.host
                    text: "→"
                    displayText: qsTr("下一组  →")

                    quiet: true

                    hint: qsTr("下一组（→）")

                    enabled: host.v.index < host.v.count - 1

                    onClicked: host.navigate(host.v.index + 1)
                }

                VerticalRule {
                    host: keySurface.host
                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                }

                B {
                    host: keySurface.host
                    text: qsTr("专业分析")

                    hint: qsTr("进入专业分析模式（需量管理/峰谷套利/光伏消纳）　Ctrl+P")

                    onClicked: host.run("professional")
                }

                B {
                    host: keySurface.host
                    text: qsTr("设置")

                    displayText: host.settingsExpanded && !host.exportView
                        ? qsTr("设置")
                        : qsTr("设置")

                    selected: host.settingsExpanded && !host.exportView

                    hint: host.settingsExpanded && !host.exportView
                        ? qsTr("收起图表与输出设置")
                        : qsTr("展开图表与输出设置")

                    onClicked: host.toggleSettings()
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

        // =============================================================
        // 3. Data navigation / chart / settings
        // =============================================================

        RowLayout {
            id: workingArea

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            spacing: 0

            enabled: !host.busy

            SplitView {
                id: splitter

                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                orientation: Qt.Horizontal

                handle: Rectangle {
                    implicitWidth: 5

                    color: SplitHandle.pressed
                        ? theme.selection
                        : theme.transparent

                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        width: parent.SplitHandle.hovered
                               || parent.SplitHandle.pressed
                               ? 2 : 1

                        color: parent.SplitHandle.hovered
                               || parent.SplitHandle.pressed
                               ? theme.accent
                               : theme.borderSubtle
                    }
                }

                // -----------------------------------------------------
                // 3A. Navigation — 256–300
                // -----------------------------------------------------

                Rectangle {
                    id: leftPane

                    visible: !host.exportView

                    SplitView.preferredWidth: host.navigationDefaultWidth

                    SplitView.minimumWidth: 256
                    SplitView.maximumWidth: 300

                    color: theme.surface

                    ColumnLayout {
                        anchors.fill: parent

                        spacing: 0

                        ColumnLayout {
                            Layout.fillWidth: true

                            Layout.leftMargin: 12
                            Layout.rightMargin: 12
                            Layout.topMargin: 12
                            Layout.bottomMargin: 10

                            spacing: 8

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 8

                                SectionTitle {
                                    host: keySurface.host
                                    text: qsTr("分组")
                                }

                                Rectangle {
                                    Layout.preferredWidth:
                                        Math.max(28, groupCount.implicitWidth + 14)

                                    Layout.preferredHeight: 22

                                    radius: 11
                                    color: theme.surfaceSubtle

                                    Label {
                                        id: groupCount

                                        anchors.centerIn: parent

                                        text: String(host.v.count || 0)

                                        color: theme.textSecondary

                                        font.pixelSize:
                                            host.px(theme.fCaption, 12)

                                        font.weight: Font.Medium
                                    }
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                Muted {
                                    host: keySurface.host
                                    text: qsTr("状态")
                                }
                            }

                            Field {
                                host: keySurface.host
                                id: searchField

                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                placeholderText: qsTr("输入表号或月份关键字...")

                                rightPadding: clearSearch.visible ? 34 : 10

                                Accessible.name: qsTr("搜索:")

                                onTextEdited: {
                                    host.run("filter", {value: text})
                                }

                                Keys.onEscapePressed: function(event) {
                                    if (text.length > 0) {
                                        text = ""
                                        host.run("filter", {value: ""})
                                        Qt.callLater(host.revealCurrent)
                                    } else {
                                        keySurface.forceActiveFocus()
                                    }

                                    event.accepted = true
                                }

                                B {
                                    host: keySurface.host
                                    id: clearSearch

                                    anchors.right: parent.right
                                    anchors.rightMargin: 3
                                    anchors.verticalCenter: parent.verticalCenter

                                    visible: searchField.text.length > 0

                                    width: 26
                                    height: 26

                                    compactButton: true
                                    quiet: true

                                    text: "×"

                                    hint: qsTr("清除搜索")

                                    onClicked: {
                                        searchField.text = ""

                                        host.run("filter", {value: ""})

                                        searchField.forceActiveFocus()

                                        Qt.callLater(host.revealCurrent)
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 8

                                BodyLabel {
                                    host: keySurface.host
                                    text: qsTr("排序:")
                                    color: theme.textSecondary
                                }

                                Choice {
                                    host: keySurface.host
                                    id: sortCombo

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    model: [qsTr("按表号"), qsTr("按月份")]

                                    currentIndex: host.v.sortIndex || 0

                                    onActivated: function(index) {
                                        host.run("sort", {value: index})

                                        Qt.callLater(host.revealCurrent)
                                    }
                                }
                            }
                        }

                        Rule { host: keySurface.host }

                        ListView {
                            id: treeList

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 0

                            Layout.topMargin: 4
                            Layout.bottomMargin: 4

                            clip: true

                            model: host.bridge.tree

                            boundsBehavior: Flickable.StopAtBounds

                            keyNavigationEnabled: false

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: row

                                required property int index
                                required property bool parentRow
                                required property int groupIndex
                                required property string assetName
                                required property string labelText
                                required property int checkValue
                                required property bool canCheck
                                required property bool expandedRow
                                required property string statusText
                                required property bool currentRow
                                required property bool markedRow

                                readonly property string previewFailure:
                                    !parentRow
                                    && host.imageFailures[String(groupIndex)]
                                    ? String(
                                        host.imageFailures[String(groupIndex)]
                                    )
                                    : ""

                                readonly property bool failed:
                                    previewFailure.length > 0
                                    || statusText.indexOf(qsTr("错误")) === 0
                                    || statusText.indexOf(qsTr("失败")) >= 0

                                readonly property string shownStatus:
                                    previewFailure.length > 0
                                    ? qsTr("错误")
                                    : statusText

                                width: treeList.width

                                height: parentRow
                                    ? Math.max(34, theme.rowHeight)
                                    : theme.rowHeight

                                color: currentRow
                                    ? theme.selection
                                    : markedRow
                                      ? theme.selectionInactive
                                      : treeMouse.containsMouse
                                        ? theme.surfaceHover
                                        : theme.transparent

                                Component.onCompleted: {
                                    if (currentRow)
                                        host.rememberRow(row)
                                }

                                onCurrentRowChanged: {
                                    if (currentRow)
                                        host.rememberRow(row)
                                }

                                onLabelTextChanged: {
                                    if (currentRow)
                                        host.rememberRow(row)
                                }

                                onAssetNameChanged: {
                                    if (currentRow)
                                        host.rememberRow(row)
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.verticalCenter: parent.verticalCenter

                                    width: 3
                                    height: parent.height - 10

                                    radius: 1.5

                                    visible: row.currentRow
                                    color: theme.accent
                                }

                                RowLayout {
                                    anchors.fill: parent

                                    anchors.leftMargin: 5
                                    anchors.rightMargin: 12

                                    spacing: 2

                                    Item {
                                        Layout.preferredWidth:
                                            row.parentRow ? 20 : 32

                                        Layout.fillHeight: true

                                        B {
                                            host: keySurface.host
                                            anchors.centerIn: parent

                                            visible: row.parentRow

                                            width: 20
                                            height: 24

                                            leftPadding: 0
                                            rightPadding: 0

                                            compactButton: true
                                            quiet: true

                                            text: row.expandedRow
                                                ? "－" : "＋"

                                            hint: row.expandedRow
                                                ? qsTr("折叠分组") : qsTr("展开分组")

                                            onClicked: {
                                                host.run("expand", {
                                                    asset: row.assetName
                                                })

                                                keySurface.forceActiveFocus()
                                            }
                                        }
                                    }

                                    LgCheck {
                                        id: rowCheck

                                        Layout.preferredWidth: 25
                                        Layout.fillHeight: true

                                        leftPadding: 0
                                        rightPadding: 0

                                        topPadding: 0
                                        bottomPadding: 0

                                        enabled: row.canCheck

                                        tristate: row.parentRow

                                        checkState: row.checkValue

                                        Accessible.name: row.labelText

                                        nextCheckState: function() {
                                            return checkState === Qt.Checked
                                                ? Qt.Unchecked
                                                : Qt.Checked
                                        }

                                        onClicked: {
                                            host.run("check", {
                                                index: row.groupIndex,
                                                asset: row.assetName,
                                                checked:
                                                    checkState === Qt.Checked
                                            })

                                            // 勾选与当前预览分离：
                                            // 仅改变勾选状态，不执行 navigate。
                                            keySurface.forceActiveFocus()
                                        }
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.fillHeight: true

                                        RowLayout {
                                            anchors.fill: parent

                                            spacing: 4

                                            Label {
                                                id: rowLabel

                                                Layout.fillWidth: true
                                                Layout.minimumWidth: 18

                                                text: row.labelText
                                                textFormat: Text.PlainText

                                                font.pixelSize:
                                                    host.px(theme.fTable, 13)

                                                font.weight: row.parentRow
                                                    ? Font.DemiBold
                                                    : Font.Normal

                                                color: row.canCheck
                                                    ? theme.textPrimary
                                                    : theme.textTertiary

                                                verticalAlignment:
                                                    Text.AlignVCenter

                                                elide: Text.ElideRight
                                            }

                                            Rectangle {
                                                visible: row.failed

                                                Layout.preferredWidth: 6
                                                Layout.preferredHeight: 6

                                                radius: 3

                                                color: theme.danger
                                            }

                                            Label {
                                                id: rowStatus

                                                visible: text.length > 0

                                                Layout.preferredWidth:
                                                    Math.min(
                                                        implicitWidth,
                                                        row.parentRow
                                                        ? 70 : 76
                                                    )

                                                Layout.minimumWidth: 0

                                                text: row.shownStatus
                                                textFormat: Text.PlainText

                                                color: row.failed
                                                    ? theme.danger
                                                    : text === qsTr("已就绪")
                                                      ? theme.ok
                                                      : theme.textSecondary

                                                font.pixelSize:
                                                    host.px(
                                                        theme.fCaption, 12
                                                    )

                                                horizontalAlignment:
                                                    Text.AlignRight

                                                verticalAlignment:
                                                    Text.AlignVCenter

                                                elide: Text.ElideRight
                                            }
                                        }

                                        MouseArea {
                                            id: treeMouse

                                            anchors.fill: parent

                                            hoverEnabled: true

                                            onClicked: function(mouse) {
                                                host.run("rowSelect", {
                                                    row: row.index,
                                                    ctrl: !!(
                                                        mouse.modifiers
                                                        & Qt.ControlModifier
                                                    ),
                                                    shift: !!(
                                                        mouse.modifiers
                                                        & Qt.ShiftModifier
                                                    )
                                                })

                                                if (!row.parentRow) {
                                                    host.navigate(
                                                        row.groupIndex
                                                    )

                                                    host.rememberRow(row)
                                                }

                                                keySurface.forceActiveFocus()
                                            }

                                            onDoubleClicked: {
                                                if (row.parentRow) {
                                                    host.run("expand", {
                                                        asset: row.assetName
                                                    })
                                                }
                                            }

                                            ToolTip.visible:
                                                containsMouse
                                                && (!row.canCheck
                                                    || row.failed
                                                    || rowStatus.truncated
                                                    || rowLabel.truncated)

                                            ToolTip.delay: 400

                                            ToolTip.text: {
                                                if (row.previewFailure)
                                                    return row.labelText
                                                        + "\n"
                                                        + row.previewFailure

                                                if (!row.canCheck)
                                                    return row.labelText
                                                        + "\n"
                                                        + qsTr("该分组无有效数据，无法勾选")

                                                if (row.statusText)
                                                    return row.labelText
                                                        + "\n"
                                                        + row.statusText

                                                return row.labelText
                                            }
                                        }
                                    }
                                }
                            }

                            Column {
                                anchors.centerIn: parent

                                width: parent.width - 32

                                visible: treeList.count === 0

                                spacing: 6

                                BodyLabel {
                                    host: keySurface.host
                                    width: parent.width

                                    text: searchField.text.length > 0
                                        ? qsTr("没有匹配的分组")
                                        : qsTr("没有可预览的分组")

                                    horizontalAlignment: Text.AlignHCenter
                                }

                                Muted {
                                    host: keySurface.host
                                    width: parent.width

                                    text: searchField.text.length > 0
                                        ? qsTr("请尝试其他表号或月份")
                                        : qsTr("请检查数据及字段映射")

                                    horizontalAlignment: Text.AlignHCenter
                                }
                            }
                        }

                        Rule { host: keySurface.host }

                        ColumnLayout {
                            Layout.fillWidth: true

                            Layout.leftMargin: 12
                            Layout.rightMargin: 12
                            Layout.topMargin: 8
                            Layout.bottomMargin: 8

                            spacing: 5

                            Muted {
                                host: keySurface.host
                                Layout.fillWidth: true

                                visible: (host.v.search || "").length > 0
                                         || searchField.text.length > 0

                                text: qsTr("含筛选隐藏的分组")

                                color: theme.warn
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 6

                                B {
                                    host: keySurface.host
                                    text: qsTr("全选")

                                    hint: qsTr("勾选全部可用分组")

                                    onClicked: {
                                        host.run("allCheck", {
                                            value: true
                                        })

                                        keySurface.forceActiveFocus()
                                    }
                                }

                                B {
                                    host: keySurface.host
                                    id: selectionButton

                                    text: qsTr("选择")
                                    displayText: qsTr("选择")

                                    onClicked: selectionMenu.open()

                                    LgMenu {
                                        id: selectionMenu

                                        y: -height - 5
                                        width: 196

                                        LgMenuItem {
                                            text: qsTr("全选")

                                            onTriggered: host.run(
                                                "allCheck", {value: true}
                                            )
                                        }

                                        LgMenuItem {
                                            text: qsTr("全不选")

                                            onTriggered: host.run(
                                                "allCheck", {value: false}
                                            )
                                        }

                                        LgMenuItem {
                                            text: qsTr("↩ 恢复勾选")

                                            onTriggered: host.run(
                                                "undoCheck"
                                            )

                                            ToolTip.visible: hovered

                                            ToolTip.text:
                                                qsTr("恢复到最近一次全选/全不选前的状态")
                                        }

                                        MenuSeparator {}

                                        LgMenuItem {
                                            text: qsTr("按表号多选...")

                                            onTriggered: host.openAssets()
                                        }
                                    }
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                Muted {
                                    host: keySurface.host
                                    text: qsTr("已选 ")
                                        + (host.v.checkedCount || 0)

                                    wrapMode: Text.NoWrap
                                }
                            }
                        }
                    }
                }

                // -----------------------------------------------------
                // 3B. Chart workspace
                // -----------------------------------------------------

                Rectangle {
                    id: rightPane

                    SplitView.fillWidth: true
                    SplitView.minimumWidth: 365

                    color: theme.surface

                    ColumnLayout {
                        anchors.fill: parent

                        spacing: 0

                        // ---------------------------------------------
                        // Chart commands — 40
                        // ---------------------------------------------

                        Rectangle {
                            Layout.fillWidth: true

                            Layout.preferredHeight: 40
                            Layout.minimumHeight: 40
                            Layout.maximumHeight: 40

                            color: theme.surface

                            RowLayout {
                                anchors.fill: parent

                                anchors.leftMargin: 10
                                anchors.rightMargin: 10

                                spacing: 4

                                B {
                                    host: keySurface.host
                                    text: qsTr("适应窗口")

                                    quiet: true

                                    leftPadding: 8
                                    rightPadding: 8

                                    selected: Math.abs(
                                        host.zoomLevel - 1.0
                                    ) < 0.000001

                                    enabled: host.chartReady

                                    hint: qsTr("按画布大小等比例显示完整图表")

                                    onClicked: {
                                        keySurface.forceActiveFocus()
                                        host.fitImage()
                                    }
                                }

                                VerticalRule {
                                    host: keySurface.host
                                    Layout.leftMargin: 2
                                    Layout.rightMargin: 2
                                }

                                B {
                                    host: keySurface.host
                                    Layout.preferredWidth: 30

                                    text: "−"

                                    quiet: true

                                    leftPadding: 2
                                    rightPadding: 2

                                    font.pixelSize: 18

                                    enabled: host.chartReady
                                             && host.zoomLevel > 0.1

                                    hint: qsTr("缩小（Ctrl+滚轮）")

                                    onClicked: {
                                        keySurface.forceActiveFocus()
                                        host.zoomBy(1 / 1.2)
                                    }
                                }

                                BodyLabel {
                                    host: keySurface.host
                                    Layout.preferredWidth: 54

                                    text: Math.round(
                                        host.zoomLevel * 100
                                    ) + "%"

                                    horizontalAlignment: Text.AlignHCenter

                                    font.pixelSize:
                                        host.px(theme.fControl, 13)

                                    color: host.chartReady
                                        ? theme.textPrimary
                                        : theme.textTertiary
                                }

                                B {
                                    host: keySurface.host
                                    Layout.preferredWidth: 30

                                    text: "+"

                                    quiet: true

                                    leftPadding: 2
                                    rightPadding: 2

                                    font.pixelSize: 18

                                    enabled: host.chartReady
                                             && host.zoomLevel < 10

                                    hint: qsTr("放大（Ctrl+滚轮）")

                                    onClicked: {
                                        keySurface.forceActiveFocus()
                                        host.zoomBy(1.2)
                                    }
                                }

                                Item {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                }

                                B {
                                    host: keySurface.host
                                    text: host.exportView
                                        ? qsTr("退出查看") : qsTr("查看导出效果")

                                    quiet: true
                                    selected: host.exportView

                                    leftPadding: 7
                                    rightPadding: 7

                                    enabled: host.exportView
                                             || host.chartReady

                                    hint: host.exportView
                                        ? qsTr("返回完整工作区（Esc）")
                                        : qsTr("隐藏导航和数据检查区，集中查看当前预览")

                                    onClicked: host.toggleExportView()
                                }

                                B {
                                    host: keySurface.host
                                    id: chartMenuButton

                                    Layout.preferredWidth: 30

                                    quiet: true

                                    text: "…"

                                    leftPadding: 2
                                    rightPadding: 2

                                    font.pixelSize: 18

                                    hint: qsTr("更多图表操作")

                                    onClicked: chartMenu.open()

                                    LgMenu {
                                        id: chartMenu

                                        x: chartMenuButton.width - width
                                        y: chartMenuButton.height + 4

                                        width: 224

                                        LgMenuItem {
                                            text: qsTr("适应窗口")

                                            enabled: host.chartReady

                                            onTriggered: {
                                                keySurface.forceActiveFocus()
                                                host.fitImage()
                                            }
                                        }

                                        LgMenuItem {
                                            text: host.settingsExpanded
                                                  && !host.exportView
                                                ? qsTr("收起设置")
                                                : qsTr("展开设置")

                                            onTriggered: host.toggleSettings()
                                        }

                                        LgMenuItem {
                                            text: host.inspectionExpanded
                                                ? qsTr("折叠数据检查区")
                                                : qsTr("展开数据检查区")

                                            enabled: !host.exportView

                                            onTriggered: {
                                                host.inspectionExpanded =
                                                    !host.inspectionExpanded
                                            }
                                        }

                                        MenuSeparator {}

                                        LgMenuItem {
                                            text: qsTr("快捷键说明")

                                            onTriggered: host.info(
                                                qsTr("快捷键说明"),
                                                qsTr("← / → 切换分组　Ctrl+滚轮缩放　Ctrl+1～4 日期突出")
                                                + "\n\n"
                                                + qsTr("Ctrl+1　不突出")
                                                + qsTr("\nCtrl+2　突出周末")
                                                + qsTr("\nCtrl+3　突出周末+节假日")
                                                + qsTr("\nCtrl+4　统一分组(三色)")
                                                + qsTr("\nCtrl+P　专业分析")
                                                + "\n\n"
                                                + qsTr("日期突出与分组切换在预览工作区生效。")
                                                + qsTr("\n输入文字或操作设置控件时，不接管方向键。")
                                            )
                                        }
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

                        // ---------------------------------------------
                        // Chart canvas
                        // No nested card / no artificial black frame.
                        // ---------------------------------------------

                        Item {
                            id: chartCanvas

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 120

                            clip: true

                            readonly property int canvasMargin:
                                width < 600 ? 12 : 16

                            Flickable {
                                id: imageFlick

                                anchors.fill: parent
                                anchors.margins: chartCanvas.canvasMargin

                                clip: true

                                interactive: host.chartReady
                                             && (contentWidth > width + 1
                                                 || contentHeight > height + 1)

                                boundsBehavior: Flickable.StopAtBounds
                                boundsMovement: Flickable.StopAtBounds

                                flickableDirection:
                                    Flickable.HorizontalAndVerticalFlick

                                readonly property real naturalWidth:
                                    Math.max(1, chart.implicitWidth)

                                readonly property real naturalHeight:
                                    Math.max(1, chart.implicitHeight)

                                readonly property real fitScale: Math.min(
                                    Math.max(1, width) / naturalWidth,
                                    Math.max(1, height) / naturalHeight
                                )

                                // 仅对 image:// provider 提交目标像素尺寸。
                                // 普通文件、data URL 等沿用原始位图，
                                // 不通过重采样或改写 URL 冒充后端重绘。
                                readonly property bool providerSource:
                                    host.hasImage
                                    && String(
                                        host.bridge.imageUrl
                                    ).indexOf("image://") === 0

                                readonly property real displayDpr:
                                    host.screen
                                    ? Math.max(
                                        1,
                                        host.screen.devicePixelRatio
                                    )
                                    : 1

                                property size requestedPixels:
                                    Qt.size(-1, -1)

                                contentWidth: Math.max(width, chart.width)
                                contentHeight: Math.max(height, chart.height)

                                onWidthChanged: {
                                    providerResizeTimer.restart()
                                }

                                onHeightChanged: {
                                    providerResizeTimer.restart()
                                }

                                onDisplayDprChanged: {
                                    providerResizeTimer.restart()
                                }

                                onProviderSourceChanged: {
                                    if (providerSource)
                                        providerResizeTimer.restart()
                                    else
                                        requestedPixels = Qt.size(-1, -1)
                                }

                                ScrollBar.horizontal: ScrollBar {
                                    policy: ScrollBar.AsNeeded
                                }

                                ScrollBar.vertical: ScrollBar {
                                    policy: ScrollBar.AsNeeded
                                }

                                Image {
                                    id: chart

                                    source: host.bridge.imageUrl || ""

                                    sourceSize: imageFlick.providerSource
                                        ? imageFlick.requestedPixels
                                        : Qt.size(-1, -1)

                                    cache: false
                                    asynchronous: false

                                    smooth: true
                                    mipmap: true

                                    width: imageFlick.naturalWidth
                                           * imageFlick.fitScale
                                           * host.zoomLevel

                                    height: imageFlick.naturalHeight
                                            * imageFlick.fitScale
                                            * host.zoomLevel

                                    x: Math.max(
                                        0,
                                        (imageFlick.width - width) / 2
                                    )

                                    y: Math.max(
                                        0,
                                        (imageFlick.height - height) / 2
                                    )

                                    fillMode: Image.PreserveAspectFit

                                    visible: host.chartReady

                                    onStatusChanged: {
                                        Qt.callLater(
                                            host.updateImageFailure
                                        )
                                    }
                                }
                            }

                            Timer {
                                id: providerResizeTimer

                                interval: 180
                                repeat: false

                                onTriggered: {
                                    if (!host.visible
                                            || !imageFlick.providerSource
                                            || imageFlick.width < 1
                                            || imageFlick.height < 1)
                                        return

                                    const pixelWidth = Math.ceil(
                                        imageFlick.width
                                        * imageFlick.displayDpr
                                    )

                                    const pixelHeight = Math.ceil(
                                        imageFlick.height
                                        * imageFlick.displayDpr
                                    )

                                    if (imageFlick.requestedPixels.width
                                            !== pixelWidth
                                            || imageFlick.requestedPixels.height
                                            !== pixelHeight) {
                                        imageFlick.requestedPixels =
                                            Qt.size(
                                                pixelWidth,
                                                pixelHeight
                                            )
                                    }
                                }
                            }

                            // Pointer handlers 只覆盖图表，不接管整个窗口。
                            Item {
                                anchors.fill: imageFlick

                                TapHandler {
                                    enabled: !host.busy
                                             && !host.popupActive

                                    gesturePolicy:
                                        TapHandler.DragThreshold

                                    onTapped: {
                                        keySurface.forceActiveFocus()
                                    }
                                }

                                WheelHandler {
                                    target: null

                                    acceptedDevices:
                                        PointerDevice.Mouse
                                        | PointerDevice.TouchPad

                                    acceptedModifiers: Qt.ControlModifier

                                    enabled: host.chartReady
                                             && !host.busy
                                             && !host.popupActive
                                             && !host.editorFocused

                                    onWheel: function(event) {
                                        const delta =
                                            event.angleDelta.y !== 0
                                            ? event.angleDelta.y
                                            : event.pixelDelta.y

                                        if (delta === 0)
                                            return

                                        keySurface.forceActiveFocus()

                                        host.zoomBy(
                                            delta > 0 ? 1.1 : 1 / 1.1
                                        )

                                        event.accepted = true
                                    }
                                }
                            }

                            // Loading state
                            ColumnLayout {
                                anchors.centerIn: parent

                                visible: host.previewLoading

                                spacing: 10

                                BusyIndicator {
                                    Layout.alignment: Qt.AlignHCenter

                                    implicitWidth: 36
                                    implicitHeight: 36

                                    running: host.previewLoading
                                }

                                BodyLabel {
                                    host: keySurface.host
                                    Layout.alignment: Qt.AlignHCenter

                                    text: qsTr("正在生成预览…")

                                    color: theme.textSecondary
                                }
                            }

                            // Empty / failed state
                            ColumnLayout {
                                anchors.centerIn: parent

                                width: Math.max(
                                    0,
                                    Math.min(parent.width - 48, 480)
                                )

                                visible: !host.previewLoading
                                         && !host.chartReady

                                spacing: 10

                                Label {
                                    Layout.fillWidth: true

                                    text: {
                                        if ((host.v.count || 0) === 0)
                                            return qsTr("没有可预览的分组")

                                        if (!host.hasCurrent)
                                            return qsTr("请从左侧选择一个分组")

                                        if (host.imageProblem.length > 0)
                                            return qsTr("当前分组无法预览")

                                        return qsTr("请从左侧选择一个分组")
                                    }

                                    textFormat: Text.PlainText

                                    color: theme.textPrimary

                                    font.pixelSize:
                                        host.px(theme.fSectionTitle, 14)

                                    font.weight: Font.DemiBold

                                    horizontalAlignment: Text.AlignHCenter

                                    wrapMode: Text.Wrap
                                }

                                Label {
                                    Layout.fillWidth: true

                                    visible: text.length > 0

                                    text: {
                                        if (host.imageProblem.length > 0)
                                            return host.imageProblem

                                        if ((host.v.count || 0) === 0)
                                            return qsTr("未找到有效的负荷数据，请检查字段映射。")

                                        return ""
                                    }

                                    textFormat: Text.PlainText

                                    color: host.imageProblem.length > 0
                                        && host.imageProblem.indexOf(
                                            qsTr("无有效数据")
                                        ) < 0
                                        ? theme.danger
                                        : theme.textSecondary

                                    font.pixelSize:
                                        host.px(theme.fBody, 13)

                                    horizontalAlignment: Text.AlignHCenter

                                    wrapMode: Text.Wrap

                                    maximumLineCount: 4
                                    elide: Text.ElideRight

                                    ToolTip.visible:
                                        problemHover.hovered && truncated

                                    ToolTip.text: text

                                    HoverHandler {
                                        id: problemHover
                                    }
                                }

                                RowLayout {
                                    Layout.alignment: Qt.AlignHCenter

                                    visible: (host.v.count || 0) === 0
                                             || host.imageProblem.length > 0

                                    spacing: 8

                                    B {
                                        host: keySurface.host
                                        text: qsTr("重新映射")

                                        onClicked: host.showRemap()
                                    }

                                    B {
                                        host: keySurface.host
                                        visible: host.imageProblem.length > 0
                                                 && host.v.count > 1

                                        text: qsTr("下一组")

                                        enabled: host.v.index
                                                 < host.v.count - 1

                                        onClicked: host.navigate(
                                            host.v.index + 1
                                        )
                                    }
                                }
                            }
                        }

                        // ---------------------------------------------
                        // Data inspection — 112 / collapsed 36
                        // ---------------------------------------------

                        Rectangle {
                            id: inspectionPanel

                            visible: !host.exportView

                            Layout.fillWidth: true

                            Layout.preferredHeight:
                                host.inspectionExpanded ? 112 : 36

                            Layout.minimumHeight:
                                host.inspectionExpanded ? 112 : 36

                            Layout.maximumHeight:
                                host.inspectionExpanded ? 112 : 36

                            color: theme.surface

                            ColumnLayout {
                                anchors.fill: parent

                                spacing: 0

                                Rule { host: keySurface.host }

                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 35
                                    Layout.minimumHeight: 35
                                    Layout.maximumHeight: 35

                                    Layout.leftMargin: 6
                                    Layout.rightMargin: 8

                                    spacing: 4

                                    TabBar {
                                        id: inspectionTabs

                                        Layout.preferredWidth: 190
                                        Layout.preferredHeight: 35

                                        padding: 0
                                        spacing: 0

                                        currentIndex: 0

                                        background: Rectangle {
                                            color: theme.transparent
                                        }

                                        InspectionTab {
                                            host: keySurface.host
                                            width: 95

                                            text: qsTr("数据摘要")

                                            onClicked: {
                                                host.inspectionExpanded =
                                                    true
                                            }
                                        }

                                        InspectionTab {
                                            host: keySurface.host
                                            width: 95

                                            text: qsTr("日期状态")

                                            onClicked: {
                                                host.inspectionExpanded =
                                                    true
                                            }
                                        }
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                    }

                                    B {
                                        host: keySurface.host
                                        Layout.preferredWidth: 30

                                        compactButton: true
                                        quiet: true

                                        text: host.inspectionExpanded
                                            ? "－" : "＋"

                                        hint: host.inspectionExpanded
                                            ? qsTr("折叠数据检查区")
                                            : qsTr("展开数据检查区")

                                        onClicked: {
                                            host.inspectionExpanded =
                                                !host.inspectionExpanded
                                        }
                                    }
                                }

                                Item {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.minimumHeight: 0

                                    visible: host.inspectionExpanded

                                    clip: true

                                    ScrollView {
                                        id: summaryScroll

                                        anchors.fill: parent

                                        anchors.leftMargin: 12
                                        anchors.rightMargin: 12
                                        anchors.bottomMargin: 6

                                        visible: opacity > 0.01
                                        opacity:
                                            inspectionTabs.currentIndex
                                            === 0 ? 1 : 0

                                        Behavior on opacity {
                                            NumberAnimation {
                                                duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                                easing.type: Easing.OutCubic
                                            }
                                        }

                                        clip: true

                                        ScrollBar.horizontal.policy:
                                            ScrollBar.AlwaysOff

                                        TextArea {
                                            Accessible.name: qsTr("测算摘要")
                                            id: summaryPanel

                                            readOnly: true
                                            selectByMouse: true

                                            text: host.hasCurrent
                                                ? (host.v.infoHtml || "")
                                                : qsTr("请从左侧选择一个分组")

                                            textFormat: TextEdit.RichText
                                            wrapMode: TextEdit.Wrap

                                            color: theme.textPrimary

                                            font.pixelSize:
                                                host.px(theme.fBody, 13)

                                            leftPadding: 4
                                            rightPadding: 12
                                            topPadding: 5
                                            bottomPadding: 5

                                            background: null

                                            onTextChanged: {
                                                cursorPosition = 0
                                            }
                                        }
                                    }

                                    ScrollView {
                                        id: dateScroll

                                        anchors.fill: parent

                                        anchors.leftMargin: 12
                                        anchors.rightMargin: 12
                                        anchors.bottomMargin: 6

                                        visible: opacity > 0.01
                                        opacity:
                                            inspectionTabs.currentIndex
                                            === 1 ? 1 : 0

                                        Behavior on opacity {
                                            NumberAnimation {
                                                duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                                easing.type: Easing.OutCubic
                                            }
                                        }

                                        clip: true

                                        ScrollBar.horizontal.policy:
                                            ScrollBar.AlwaysOff

                                        TextArea {
                                            id: datePanel

                                            readOnly: true
                                            selectByMouse: true

                                            text: host.hasCurrent
                                                ? (host.bridge.dateHtml || "")
                                                : qsTr("请从左侧选择一个分组")

                                            textFormat: TextEdit.RichText
                                            wrapMode: TextEdit.Wrap

                                            font.family: "Consolas"
                                            font.pixelSize:
                                                host.px(theme.fMono, 12)

                                            color: theme.textPrimary

                                            leftPadding: 4
                                            rightPadding: 12
                                            topPadding: 5
                                            bottomPadding: 5

                                            background: null

                                            Accessible.name:
                                                qsTr("日期状态（当前分组）")

                                            onTextChanged: {
                                                cursorPosition = 0
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // ---------------------------------------------------------
            // 3C. Expandable settings — 288–304
            // ---------------------------------------------------------

            Rectangle {
                id: settingsPane

                visible: opacity > 0.01
                opacity: host.settingsExpanded && !host.exportView ? 1 : 0

                Behavior on opacity {
                    NumberAnimation {
                        duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                        easing.type: Easing.OutCubic
                    }
                }

                Layout.preferredWidth: host.settingsWidth
                Layout.minimumWidth: host.settingsWidth
                Layout.maximumWidth: host.settingsWidth

                Layout.fillHeight: true
                Layout.minimumHeight: 0

                color: theme.surface

                Rectangle {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom

                    width: 1

                    color: theme.borderSubtle
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 1

                    spacing: 0

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 40
                        Layout.minimumHeight: 40
                        Layout.maximumHeight: 40

                        Layout.leftMargin: 14
                        Layout.rightMargin: 8

                        spacing: 6

                        SectionTitle {
                            host: keySurface.host
                            Layout.fillWidth: true

                            text: qsTr("图表与输出设置")
                        }

                        B {
                            host: keySurface.host
                            Layout.preferredWidth: 30

                            quiet: true

                            text: "×"

                            font.pixelSize: 18

                            leftPadding: 2
                            rightPadding: 2

                            hint: qsTr("收起设置")

                            onClicked: host.toggleSettings()
                        }
                    }

                    Rule { host: keySurface.host }

                    ScrollView {
                        id: paramScroll

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        clip: true

                        contentWidth: availableWidth

                        contentHeight:
                            settingsColumn.implicitHeight + 28

                        ScrollBar.horizontal.policy:
                            ScrollBar.AlwaysOff

                        ScrollBar.vertical.policy:
                            ScrollBar.AsNeeded

                        ColumnLayout {
                            id: settingsColumn

                            x: 12
                            y: 12

                            width: Math.max(
                                0,
                                paramScroll.availableWidth - 30
                            )

                            spacing: 10

                            // -----------------------------------------
                            // Multiplier
                            // -----------------------------------------

                            SectionTitle {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("倍率设置")
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 6

                                BodyLabel {
                                    host: keySurface.host
                                    text: qsTr("倍率:")
                                }

                                PreviewNumber {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    minimum: 0.01
                                    maximum: 10000000

                                    decimals: 4
                                    step: 1

                                    value: host.v.mult === undefined
                                        ? 1.0 : host.v.mult

                                    customValue: !!host.v.customMult

                                    hint: qsTr("全局倍率，或当前分组的专属倍率")

                                    onCommitted: function(newValue) {
                                        host.run("mult", {
                                            value: newValue
                                        })
                                    }
                                }

                                HelpButton {
                                    host: keySurface.host
                                    onClicked: host.help("multiplier")
                                }
                            }

                            ScopeButtons {
                                host: keySurface.host
                                kind: "mult"
                            }

                            Warning {
                                host: keySurface.host
                                Layout.fillWidth: true

                                visible: !!host.v.customMult

                                text: qsTr("当前分组使用专属倍率")
                            }

                            Rule {
                                host: keySurface.host
                                Layout.topMargin: 3
                                Layout.bottomMargin: 3
                            }

                            // -----------------------------------------
                            // Billing capacity
                            // -----------------------------------------

                            SectionTitle {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("计费容量线")
                            }

                            Check {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("允许编辑容量线")

                                checked: !!host.v.billEnabled

                                onClicked: {
                                    host.run("billEnabled", {
                                        value: checked
                                    })
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 6

                                BodyLabel {
                                    host: keySurface.host
                                    text: qsTr("容量值:")
                                }

                                PreviewNumber {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    minimum: 0
                                    maximum: 10000000

                                    decimals: 2
                                    step: 1

                                    value: host.v.capacity || 0

                                    readOnly: !host.v.billEnabled

                                    customValue: !!host.v.customBill

                                    hint: qsTr("勾选后可编辑，取消勾选依然可以应用（清除容量线）")

                                    onCommitted: function(newValue) {
                                        host.run("capacity", {
                                            value: newValue
                                        })
                                    }
                                }

                                HelpButton {
                                    host: keySurface.host
                                    onClicked: host.help("bill_capacity")
                                }
                            }

                            ScopeButtons {
                                host: keySurface.host
                                kind: "bill"
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 6

                                B {
                                    host: keySurface.host
                                    id: peakButton

                                    Layout.fillWidth: true

                                    text: qsTr("一键最大需量")
                                    displayText: qsTr("一键最大需量")

                                    hint: qsTr("将分组的当月最大需量（负荷峰值）设为计费容量线")

                                    onClicked: peakMenu.open()

                                    LgMenu {
                                        id: peakMenu

                                        y: peakButton.height + 4

                                        width: Math.max(
                                            184, peakButton.width
                                        )

                                        LgMenuItem {
                                            text: qsTr("应用至当前分组")

                                            enabled: host.hasCurrent

                                            onTriggered: {
                                                host.run("peak", {
                                                    scope: "current"
                                                })
                                            }
                                        }

                                        LgMenuItem {
                                            text: qsTr("应用至勾选分组")

                                            onTriggered: {
                                                host.run("peak", {
                                                    scope: "selected"
                                                })
                                            }
                                        }

                                        LgMenuItem {
                                            text: qsTr("应用至全部分组")

                                            onTriggered: {
                                                host.run("peak", {
                                                    scope: "all"
                                                })
                                            }
                                        }
                                    }
                                }

                                HelpButton {
                                    host: keySurface.host
                                    onClicked: host.help("show_max_demand")
                                }
                            }

                            Warning {
                                host: keySurface.host
                                Layout.fillWidth: true

                                visible: !!host.v.customBill

                                text: qsTr("当前分组使用专属容量")
                            }

                            Rule {
                                host: keySurface.host
                                Layout.topMargin: 3
                                Layout.bottomMargin: 3
                            }

                            // -----------------------------------------
                            // Curve display
                            // -----------------------------------------

                            SectionTitle {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("曲线显示")
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 8

                                Check {
                                    host: keySurface.host
                                    Layout.fillWidth: true

                                    text: qsTr("每日曲线")

                                    checked:
                                        host.opts.show_daily !== false

                                    onClicked: {
                                        host.setOption(
                                            "show_daily", checked
                                        )
                                    }
                                }

                                Check {
                                    host: keySurface.host
                                    Layout.fillWidth: true

                                    text: qsTr("平均曲线")

                                    checked:
                                        host.opts.show_avg !== false

                                    onClicked: {
                                        host.setOption(
                                            "show_avg", checked
                                        )
                                    }
                                }
                            }

                            Check {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("显示最大需量")

                                checked: !!host.opts.show_max_demand

                                onClicked: {
                                    host.setOption(
                                        "show_max_demand", checked
                                    )
                                }

                                ToolTip.visible: hovered

                                ToolTip.text:
                                    qsTr("在图上标出这一天/月实际出现的最高负荷\n")
                                    + qsTr("注意：这是数据里实际出现的峰值，不是你要设定的目标\n")
                                    + qsTr("目标值在「计费容量线」里填。点问号看详释。")
                            }

                            Check {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("标记异常值（零/负）")

                                checked: !!host.opts.mark_anomalies

                                onClicked: {
                                    host.setOption(
                                        "mark_anomalies", checked
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 6

                                BodyLabel {
                                    host: keySurface.host
                                    text: qsTr("日期突出:")
                                }

                                Choice {
                                    host: keySurface.host
                                    id: highlightCombo

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    model: [
                                        qsTr("不突出"),
                                        qsTr("突出周末"),
                                        qsTr("突出周末+节假日"),
                                        qsTr("统一分组(三色)")
                                    ]

                                    currentIndex: host.v.highlightIndex || 0

                                    delegate: ItemDelegate {
                                        required property int index
                                        required property string modelData

                                        width: highlightCombo.width

                                        text: modelData

                                        font.pixelSize:
                                            host.px(theme.fControl, 13)

                                        enabled: index < 2
                                            || host.bridge.holidayAvailable

                                        highlighted:
                                            highlightCombo.highlightedIndex
                                            === index
                                    }

                                    onActivated: function(index) {
                                        host.selectHighlight(index)

                                        if (index >= 2
                                                && !host.bridge.holidayAvailable) {
                                            currentIndex = Qt.binding(
                                                function() {
                                                    return host.v.highlightIndex
                                                        || 0
                                                }
                                            )
                                        }
                                    }
                                }

                                HelpButton {
                                    host: keySurface.host
                                    onClicked: host.help("highlight_mode")
                                }
                            }

                            Muted {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("Ctrl+1～4 日期突出")
                            }

                            Rectangle {
                                Layout.fillWidth: true

                                Layout.preferredHeight:
                                    dependencyColumn.implicitHeight + 20

                                visible: !host.bridge.holidayAvailable

                                radius: theme.radiusCtl

                                color: theme.warnBg

                                ColumnLayout {
                                    id: dependencyColumn

                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.top: parent.top

                                    anchors.margins: 10

                                    spacing: 8

                                    Warning {
                                        host: keySurface.host
                                        Layout.fillWidth: true

                                        text: host.bridge.installText || ""
                                    }

                                    B {
                                        host: keySurface.host
                                        Layout.alignment: Qt.AlignLeft

                                        text: host.bridge.installing
                                            ? qsTr("安装中…") : qsTr("点击安装")

                                        enabled: !host.bridge.installing

                                        onClicked: {
                                            host.ask(
                                                qsTr("安装依赖"),
                                                qsTr("是否现在安装 chinesecalendar？")
                                                + qsTr("程序需要网络连接，安装过程约需几秒。"),
                                                "installHoliday",
                                                {}
                                            )
                                        }
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 4

                                Muted {
                                    host: keySurface.host
                                    text: qsTr("工作日:")
                                }

                                ColorChip {
                                    host: keySurface.host
                                    chipColor:
                                        host.opts.weekday_color
                                        || "#FFFFFF"

                                    hint: qsTr("选择工作日颜色")

                                    onClicked: host.chooseColor(
                                        "weekday_color",
                                        qsTr("选择工作日颜色")
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                }

                                Muted {
                                    host: keySurface.host
                                    text: qsTr("周末:")
                                }

                                ColorChip {
                                    host: keySurface.host
                                    chipColor:
                                        host.opts.weekend_color
                                        || "#E8F4FF"

                                    hint: qsTr("选择周末颜色")

                                    onClicked: host.chooseColor(
                                        "weekend_color",
                                        qsTr("选择周末颜色")
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                }

                                Muted {
                                    host: keySurface.host
                                    text: qsTr("节假日:")
                                }

                                ColorChip {
                                    host: keySurface.host
                                    chipColor:
                                        host.opts.holiday_color
                                        || "#FFE8E8"

                                    hint: qsTr("选择节假日颜色")

                                    onClicked: host.chooseColor(
                                        "holiday_color",
                                        qsTr("选择节假日颜色")
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 8

                                BodyLabel {
                                    host: keySurface.host
                                    Layout.preferredWidth: 90

                                    text: qsTr("周末线宽:")
                                }

                                PreviewNumber {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    minimum: 0.5
                                    maximum: 5

                                    step: 0.1
                                    decimals: 2

                                    value:
                                        host.opts.weekend_line_width || 1

                                    onCommitted: function(newValue) {
                                        host.setOption(
                                            "weekend_line_width",
                                            newValue
                                        )
                                    }
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 8

                                BodyLabel {
                                    host: keySurface.host
                                    Layout.preferredWidth: 90

                                    text: qsTr("节假日线宽:")
                                }

                                PreviewNumber {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    minimum: 0.5
                                    maximum: 5

                                    step: 0.1
                                    decimals: 2

                                    value:
                                        host.opts.holiday_line_width || 1

                                    onCommitted: function(newValue) {
                                        host.setOption(
                                            "holiday_line_width",
                                            newValue
                                        )
                                    }
                                }
                            }

                            Check {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("周末浅灰背景")

                                checked: !!host.opts.show_weekend_bg

                                onClicked: {
                                    host.setOption(
                                        "show_weekend_bg", checked
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 8

                                BodyLabel {
                                    host: keySurface.host
                                    text: qsTr("图例位置:")
                                }

                                Choice {
                                    host: keySurface.host
                                    id: legendCombo

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    model: [qsTr("右"), qsTr("底")]

                                    currentIndex:
                                        host.opts.legend_position
                                        === "bottom" ? 1 : 0

                                    onActivated: function(index) {
                                        host.setOption(
                                            "legend_position",
                                            index === 0
                                            ? "right" : "bottom"
                                        )
                                    }
                                }
                            }

                            Check {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("暗色图表背景")

                                checked: !!host.opts.dark_theme

                                onClicked: {
                                    host.setOption(
                                        "dark_theme", checked
                                    )
                                }
                            }

                            Rule {
                                host: keySurface.host
                                Layout.topMargin: 3
                                Layout.bottomMargin: 3
                            }

                            // -----------------------------------------
                            // Province and professional tools
                            // -----------------------------------------

                            SectionTitle {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("省份与策略")
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 6

                                BodyLabel {
                                    host: keySurface.host
                                    text: qsTr("省份:")
                                }

                                Choice {
                                    host: keySurface.host
                                    id: provinceCombo

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    model: host.v.provinces || [qsTr("无")]

                                    currentIndex: host.v.provinceIndex || 0

                                    onActivated: function(index) {
                                        host.run("province", {
                                            value: index
                                        })
                                    }
                                }

                                HelpButton {
                                    host: keySurface.host
                                    onClicked: host.help("province")
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 6

                                B {
                                    host: keySurface.host
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: qsTr("管理策略")

                                    onClicked: host.run("manage")
                                }

                                B {
                                    host: keySurface.host
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: qsTr("专业模式")

                                    hint: qsTr("进入专业分析模式（需量管理/峰谷套利/光伏消纳）　Ctrl+P")

                                    onClicked: host.run("professional")
                                }
                            }

                            Rule {
                                host: keySurface.host
                                Layout.topMargin: 3
                                Layout.bottomMargin: 3
                            }

                            // -----------------------------------------
                            // Output directory
                            // -----------------------------------------

                            SectionTitle {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("输出设置")
                            }

                            BodyLabel {
                                host: keySurface.host
                                text: qsTr("输出目录:")
                            }

                            Field {
                                host: keySurface.host
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                readOnly: true

                                text: host.v.outputDir || ""

                                ToolTip.visible:
                                    hovered && text.length > 0

                                ToolTip.text: text
                                ToolTip.delay: 400
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 5

                                B {
                                    host: keySurface.host
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    compactButton: true

                                    text: qsTr("浏览...")

                                    onClicked: host.browseOutput()
                                }

                                B {
                                    host: keySurface.host
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    compactButton: true

                                    text: qsTr("新建文件夹")

                                    onClicked: {
                                        host.input(
                                            "newFolder",
                                            qsTr("新建文件夹"),
                                            qsTr("新输出目录")
                                        )
                                    }
                                }

                                B {
                                    host: keySurface.host
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    compactButton: true

                                    text: qsTr("打开")

                                    onClicked: host.run("openOutput")
                                }
                            }

                            Check {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("按表号创建子文件夹")

                                checked: !!host.v.classify

                                onClicked: {
                                    host.run("classify", {
                                        value: checked
                                    })
                                }
                            }

                            Rule {
                                host: keySurface.host
                                Layout.topMargin: 3
                                Layout.bottomMargin: 3
                            }

                            // -----------------------------------------
                            // Title and filename templates
                            // -----------------------------------------

                            TemplateEditor {
                                host: keySurface.host
                                id: titleEdit

                                operation: "title"

                                heading: qsTr("图表标题模板")

                                currentValue: host.v.title || ""
                            }

                            Muted {
                                host: keySurface.host
                                Layout.fillWidth: true

                                visible: text.length > 0

                                text: host.v.titlePreview || ""
                            }

                            Rule {
                                host: keySurface.host
                                Layout.topMargin: 3
                                Layout.bottomMargin: 3
                            }

                            TemplateEditor {
                                host: keySurface.host
                                id: filenameEdit

                                operation: "filename"

                                heading: qsTr("输出文件名模板")

                                currentValue: host.v.filename || ""
                            }

                            Warning {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: host.v.filenameWarning || ""

                                visible: text.length > 0

                                font.weight: Font.DemiBold
                            }
                        }
                    }
                }
            }
        }

        // =============================================================
        // 4. Persistent bottom actions — 56
        // =============================================================

        Rectangle {
            id: actionBar

            Layout.fillWidth: true

            Layout.preferredHeight: 56
            Layout.minimumHeight: 56
            Layout.maximumHeight: 56

            color: theme.surface

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1
                color: theme.border
            }

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 16
                anchors.rightMargin: 16

                spacing: 10

                BodyLabel {
                    host: keySurface.host
                    text: qsTr("已选择 ")
                        + (host.v.checkedCount || 0)
                        + qsTr(" 组")

                    font.weight: Font.DemiBold
                }

                VerticalRule {
                    host: keySurface.host
                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                }

                // -----------------------------------------------------
                // Template menu
                // -----------------------------------------------------

                B {
                    host: keySurface.host
                    id: templateButton

                    text: qsTr("模板")
                    displayText: qsTr("模板")

                    enabled: !host.busy

                    hint: host.v.templateName
                        ? qsTr("当前模板：") + host.v.templateName
                        : qsTr("参数模板")

                    onClicked: templatePopup.open()

                    Popup {
                        id: templatePopup

                        x: 0
                        y: -height - 7

                        width: 308

                        implicitHeight:
                            templateContent.implicitHeight
                            + topPadding
                            + bottomPadding

                        padding: 14

                        modal: false
                        focus: true

                        closePolicy: Popup.CloseOnEscape
                                     | Popup.CloseOnPressOutside

                        background: Rectangle {
                            color: theme.surfaceRaised

                            radius: theme.radiusMenu

                            border.width: 1
                            border.color: theme.border
                        }

                        contentItem: ColumnLayout {
                            id: templateContent

                            spacing: 9

                            SectionTitle {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("参数模板:")
                            }

                            Choice {
                                host: keySurface.host
                                id: templateCombo

                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                model: host.v.templates || [""]

                                currentIndex: host.v.templateIndex || 0

                                onActivated: function(index) {
                                    const name = textAt(index)

                                    templatePopup.close()

                                    host.run("loadTemplate", {
                                        value: name
                                    })
                                }
                            }

                            Rule { host: keySurface.host }

                            B {
                                host: keySurface.host
                                Layout.fillWidth: true

                                text: qsTr("保存为模板")

                                onClicked: {
                                    templatePopup.close()

                                    host.input(
                                        "saveTemplate",
                                        qsTr("保存参数模板"),
                                        ""
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 6

                                B {
                                    host: keySurface.host
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: qsTr("导入模板...")

                                    onClicked: {
                                        templatePopup.close()
                                        importDialog.open()
                                    }
                                }

                                B {
                                    host: keySurface.host
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: qsTr("导出模板...")

                                    onClicked: {
                                        templatePopup.close()
                                        host.exportCurrentTemplate()
                                    }
                                }
                            }
                        }
                    }
                }

                // -----------------------------------------------------
                // Data tools menu
                // -----------------------------------------------------

                B {
                    host: keySurface.host
                    id: dataButton

                    text: qsTr("数据工具")
                    displayText: qsTr("数据工具")

                    enabled: !host.busy

                    onClicked: dataMenu.open()

                    LgMenu {
                        id: dataMenu

                        y: -height - 7

                        width: 270

                        LgMenuItem {
                            text: qsTr("扫描摘要")

                            onTriggered: host.run("summary")
                        }

                        MenuSeparator {}

                        LgMenuItem {
                            text: qsTr("导出中间宽表 (检查数据透视)")

                            enabled: host.v.index >= 0

                            onTriggered: host.run("midwide")
                        }
                    }
                }

                // -----------------------------------------------------
                // Lightweight status
                // -----------------------------------------------------

                Label {
                    id: cacheStatus

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: !host.busy

                    text: host.bridge.cacheText || ""

                    textFormat: Text.PlainText

                    color: theme.ok

                    font.pixelSize: host.px(theme.fStatus, 12)

                    elide: Text.ElideRight

                    verticalAlignment: Text.AlignVCenter

                    ToolTip.visible:
                        cacheHover.hovered && truncated

                    ToolTip.text: text

                    HoverHandler {
                        id: cacheHover
                    }
                }

                BusyIndicator {
                    Layout.preferredWidth: 24
                    Layout.preferredHeight: 24

                    running: host.busy
                    visible: running
                }

                Muted {
                    host: keySurface.host
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: host.busy

                    text: qsTr("正在处理数据…")

                    wrapMode: Text.NoWrap

                    elide: Text.ElideRight
                }

                Muted {
                    host: keySurface.host
                    visible: host.width >= 1180 && !host.busy

                    text: qsTr("下一步：生成确认")

                    wrapMode: Text.NoWrap
                }

                // -----------------------------------------------------
                // Navigation actions
                // -----------------------------------------------------

                B {
                    host: keySurface.host
                    Layout.preferredWidth: 82

                    text: qsTr("上一步")

                    quiet: true

                    enabled: !host.busy

                    hint: qsTr("退出当前预览，返回主窗口重新进行字段映射")

                    onClicked: host.showRemap()
                }

                B {
                    host: keySurface.host
                    Layout.preferredWidth: 82

                    text: qsTr("取消")

                    onClicked: host.finish(false)
                }

                B {
                    host: keySurface.host
                    id: generateButton

                    Layout.preferredWidth: 112

                    text: qsTr("生成图表")

                    primary: true

                    enabled: !host.busy

                    hint: qsTr("下一步：生成确认")

                    onClicked: host.finish(true)
                }
            }
        }
    }
}
