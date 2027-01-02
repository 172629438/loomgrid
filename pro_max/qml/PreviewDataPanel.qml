pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

Control {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v

    readonly property bool narrow: width < 244

    readonly property int statusWidth:
        narrow ? 52 : 66

    readonly property bool hasFilter:
        (v.filterText || "").length > 0

    readonly property bool hasInfo:
        Boolean(v.info)

    function face(token, strong) {
        if (typeof token !== "number")
            return token

        return Qt.font({
            pixelSize: token,
            weight: strong ? Font.DemiBold : Font.Normal
        })
    }

    clip: true

    leftPadding: theme.sp2
    rightPadding: theme.sp2
    topPadding: theme.sp2
    bottomPadding: theme.sp2

    font: root.face(theme.fControl, false)

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.mid: theme.border
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary

    palette.disabled.text: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.button: theme.disabledBg

    background: Rectangle {
        color: theme.surface
    }

    component PanelButton: Button {
        id: button

        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 1

        implicitHeight: theme.controlHeight

        leftPadding: theme.sp1
        rightPadding: theme.sp1
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        font: root.face(
            root.narrow ? theme.fCaption : theme.fControl,
            false
        )

        contentItem: Text {
            text: button.text
            font: button.font

            color: button.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 56

            radius: theme.radiusCtl

            color: !button.enabled
                   ? theme.disabledBg
                   : button.down
                     ? theme.surfacePressed
                     : button.hovered
                       ? theme.surfaceHover
                       : theme.surfaceRaised

            border.width: button.visualFocus ? 2 : 1

            border.color: button.visualFocus
                          ? theme.focus
                          : button.hovered
                            ? theme.borderStrong
                            : theme.border
        }

        ToolTip.visible: hovered && contentItem.truncated
        ToolTip.delay: 450
        ToolTip.text: text
    }

    component Caption: Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        font: root.face(theme.fCaption, false)

        color: theme.textSecondary

        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    contentItem: ColumnLayout {
        id: layout

        spacing: theme.sp2

        // ---------------------------------------------------------
        // 分组搜索
        // ---------------------------------------------------------

        LgTextField {
            id: search

            Layout.fillWidth: true
            Layout.minimumWidth: 0

            implicitHeight: theme.inputHeight

            leftPadding: theme.sp2

            rightPadding: search.text.length > 0
                          ? clearSearch.width + theme.sp1
                          : theme.sp2

            placeholderText: qsTr("搜索表号或月份…")

            selectByMouse: true
            hoverEnabled: true

            font: root.face(theme.fControl, false)

            color: theme.textPrimary
            placeholderTextColor: theme.textTertiary

            selectionColor: theme.selection
            selectedTextColor: theme.textPrimary

            background: Rectangle {
                radius: theme.radiusCtl

                color: theme.surfaceInput

                border.width: search.activeFocus ? 2 : 1

                border.color: search.activeFocus
                              ? theme.focus
                              : search.hovered
                                ? theme.borderStrong
                                : theme.border
            }

            onTextEdited: root.b.filterTree(text)

            ToolButton {
                id: clearSearch

                anchors.right: parent.right
                anchors.rightMargin: theme.sp1
                anchors.verticalCenter: parent.verticalCenter

                width: 24
                height: 24

                visible: search.text.length > 0

                hoverEnabled: true

                Accessible.name: qsTr("清空搜索")

                ToolTip.visible: hovered
                ToolTip.delay: 450
                ToolTip.text: qsTr("清空搜索")

                background: Rectangle {
                    radius: theme.radiusCtl

                    color: clearSearch.down
                           ? theme.surfacePressed
                           : clearSearch.hovered
                             ? theme.surfaceHover
                             : theme.transparent

                    border.width: clearSearch.visualFocus ? 1 : 0
                    border.color: theme.focus
                }

                contentItem: Item {
                    Rectangle {
                        anchors.centerIn: parent

                        width: 11
                        height: 1.5

                        radius: 0.75
                        rotation: 45

                        color: theme.textSecondary
                    }

                    Rectangle {
                        anchors.centerIn: parent

                        width: 11
                        height: 1.5

                        radius: 0.75
                        rotation: -45

                        color: theme.textSecondary
                    }
                }

                onClicked: {
                    search.clear()
                    root.b.filterTree("")
                    search.forceActiveFocus()
                }
            }
        }

        // ---------------------------------------------------------
        // 分组数量、排序和状态列
        // ---------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            spacing: theme.sp1

            Label {
                text: qsTr("分组")

                font: root.face(theme.fBodyStrong, true)
                color: theme.textPrimary
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: String(root.v.count || 0)

                font: root.face(theme.fCaption, false)
                color: theme.textSecondary

                elide: Text.ElideRight
            }

            LgCombo {
                Accessible.name: qsTr("排序方式")
                id: sort

                Layout.preferredWidth: root.narrow ? 86 : 96
                Layout.minimumWidth: 76

                implicitHeight: theme.controlHeight

                model: [qsTr("按表号"), qsTr("按月份")]

                hoverEnabled: true

                font: root.face(theme.fControl, false)

                background: Rectangle {
                    radius: theme.radiusCtl

                    color: sort.down
                           ? theme.surfacePressed
                           : sort.hovered
                             ? theme.surfaceHover
                             : theme.surfaceInput

                    border.width: sort.visualFocus ? 2 : 1

                    border.color: sort.visualFocus
                                  ? theme.focus
                                  : sort.hovered
                                    ? theme.borderStrong
                                    : theme.border
                }

                onActivated: root.b.sortTree(currentText)
            }

            Label {
                Layout.preferredWidth: root.statusWidth

                text: qsTr("状态")

                font: root.face(theme.fCaption, false)
                color: theme.textSecondary

                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
        }

        // ---------------------------------------------------------
        // 分组树：勾选和浏览保持为两类独立操作
        // ---------------------------------------------------------

        Rectangle {
            id: treeFrame

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumWidth: 0
            Layout.minimumHeight: 80

            color: theme.surface

            radius: theme.radiusPanel
            border.color: theme.borderSubtle

            clip: true

            ListView {
                id: tree

                anchors.fill: parent
                anchors.margins: theme.sp1

                clip: true

                reuseItems: true
                spacing: 1

                model: root.b.treeModel

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {
                    id: treeScroll

                    policy: ScrollBar.AsNeeded
                }

                delegate: Rectangle {
                    id: row

                    required property var node

                    readonly property bool isAsset:
                        node.kind === "asset"

                    readonly property bool current:
                        !isAsset
                        && node.groupIndex === root.v.current

                    readonly property bool available:
                        Boolean(node.checkable)

                    readonly property string statusText:
                        node.status || ""

                    readonly property bool hasError:
                        statusText.indexOf(qsTr("错误")) === 0

                    readonly property bool ready:
                        statusText === qsTr("已就绪")

                    width: Math.max(
                        0,
                        tree.width
                        - (treeScroll.visible ? treeScroll.width : 0)
                    )

                    height: row.isAsset
                            ? theme.rowHeight + theme.sp1
                            : theme.rowHeight

                    radius: theme.radiusCtl

                    color: row.current
                           ? rowHover.hovered
                             ? theme.selectionHover
                             : theme.selection
                           : rowHover.hovered
                             ? theme.surfaceHover
                             : row.isAsset
                               ? theme.surfaceSubtle
                               : theme.transparent

                    HoverHandler {
                        id: rowHover
                    }

                    Rectangle {
                        visible: row.current

                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter

                        width: 3
                        height: Math.max(12, parent.height - 12)

                        radius: 1.5
                        color: theme.accent
                    }

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: theme.sp1
                        anchors.rightMargin: theme.sp1

                        spacing: 1

                        // 展开入口仅用于表号节点，月份节点保留层级缩进。
                        Item {
                            Layout.preferredWidth:
                                row.isAsset ? 20 : 14

                            Layout.fillHeight: true

                            ToolButton {
                                id: expandAsset

                                anchors.centerIn: parent

                                visible: row.isAsset

                                width: 20
                                height: 24

                                hoverEnabled: true

                                Accessible.name: row.node.expanded
                                                 ? qsTr("收起分组")
                                                 : qsTr("展开分组")

                                background: Rectangle {
                                    radius: theme.radiusCtl

                                    color: expandAsset.down
                                           ? theme.surfacePressed
                                           : expandAsset.hovered
                                             ? theme.surfaceHover
                                             : theme.transparent

                                    border.width:
                                        expandAsset.visualFocus ? 1 : 0

                                    border.color: theme.focus
                                }

                                contentItem: Item {
                                    Rectangle {
                                        anchors.centerIn: parent

                                        width: 10
                                        height: 1.5

                                        radius: 0.75
                                        color: theme.textSecondary
                                    }

                                    Rectangle {
                                        anchors.centerIn: parent

                                        visible: !row.node.expanded

                                        width: 1.5
                                        height: 10

                                        radius: 0.75
                                        color: theme.textSecondary
                                    }
                                }

                                onClicked: root.b.toggleAsset(
                                    row.node.asset
                                )
                            }
                        }

                        LgCheck {
                            id: check

                            Layout.preferredWidth: 26
                            Layout.preferredHeight: theme.rowHeight

                            padding: 0
                            spacing: 0

                            enabled: row.available

                            tristate: row.isAsset
                            checkState: row.node.checkState

                            Accessible.name: row.node.label

                            nextCheckState: function() {
                                return check.checkState === Qt.Checked
                                    ? Qt.Unchecked
                                    : Qt.Checked
                            }

                            onClicked: {
                                if (row.isAsset) {
                                    root.b.checkAsset(
                                        row.node.asset,
                                        checkState === Qt.Checked
                                    )
                                } else {
                                    root.b.checkGroup(
                                        row.node.groupIndex,
                                        checkState === Qt.Checked
                                    )

                                    // 勾选只改变选中状态，不触发分组跳转。
                                }
                            }
                        }

                        Label {
                            id: nodeLabel

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumWidth: 0

                            text: row.node.label || ""

                            font: root.face(
                                row.isAsset || row.current
                                    ? theme.fBodyStrong
                                    : theme.fBody,
                                row.isAsset || row.current
                            )

                            color: row.available
                                   ? theme.textPrimary
                                   : theme.textDisabled

                            textFormat: Text.PlainText

                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideMiddle

                            HoverHandler {
                                id: labelHover

                                cursorShape: Qt.PointingHandCursor
                            }

                            ToolTip.visible: labelHover.hovered
                                             && nodeLabel.truncated

                            ToolTip.delay: 400
                            ToolTip.text: nodeLabel.text

                            TapHandler {
                                onTapped: {
                                    if (row.isAsset) {
                                        root.b.toggleAsset(
                                            row.node.asset
                                        )
                                    } else {
                                        root.b.navigate(
                                            row.node.groupIndex
                                        )
                                    }
                                }
                            }
                        }

                        Label {
                            id: nodeStatus

                            Layout.preferredWidth: root.statusWidth
                            Layout.minimumWidth: 0
                            Layout.fillHeight: true

                            text: row.statusText

                            font: root.face(theme.fCaption, false)

                            color: row.hasError
                                   ? theme.danger
                                   : row.ready
                                     ? theme.ok
                                     : row.available
                                       ? theme.textSecondary
                                       : theme.textDisabled

                            textFormat: Text.PlainText

                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter

                            elide: Text.ElideRight

                            HoverHandler {
                                id: statusHover

                                cursorShape: row.isAsset
                                             ? Qt.ArrowCursor
                                             : Qt.PointingHandCursor
                            }

                            ToolTip.visible: statusHover.hovered
                                             && (!row.available
                                                 || row.statusText.length > 0)

                            ToolTip.delay: 400

                            ToolTip.text: row.available
                                          ? row.statusText
                                          : qsTr("该分组无有效数据，无法勾选")

                            TapHandler {
                                onTapped: {
                                    if (!row.isAsset) {
                                        root.b.navigate(
                                            row.node.groupIndex
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Label {
                anchors.centerIn: parent

                width: Math.max(
                    0,
                    parent.width - theme.sp3 * 2
                )

                visible: tree.count === 0
                         && root.hasFilter

                text: qsTr("未找到匹配的分组")

                font: root.face(theme.fBody, false)
                color: theme.textSecondary

                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter

                wrapMode: Text.Wrap
            }
        }

        // ---------------------------------------------------------
        // 批量选择与历史操作
        // ---------------------------------------------------------

        GridLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            columns: 3

            columnSpacing: theme.sp1
            rowSpacing: theme.sp1

            uniformCellWidths: true

            PanelButton {
                text: qsTr("全选")

                onClicked: root.b.selectAll(true)
            }

            PanelButton {
                text: qsTr("全不选")

                onClicked: root.b.selectAll(false)
            }

            PanelButton {
                text: qsTr("恢复勾选")

                onClicked: root.b.undoSelection()
            }

            PanelButton {
                text: qsTr("重做")

                onClicked: root.b.redoSelection()
            }

            PanelButton {
                text: qsTr("按表号")

                onClicked: root.dialogs.selectAssets()
            }

            PanelButton {
                text: qsTr("扫描摘要")

                onClicked: root.b.showScanSummary()
            }
        }

        Caption {
            visible: root.hasFilter

            text: qsTr("全选 / 全不选 含筛选隐藏的分组")

            color: theme.warn
        }

        // ---------------------------------------------------------
        // 缓存与后台加载状态
        // ---------------------------------------------------------

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            visible: cacheStatus.visible || thumbnailHint.visible

            spacing: theme.sp1

            Label {
                id: cacheStatus

                Layout.fillWidth: true
                Layout.minimumWidth: 0

                visible: text.length > 0

                text: root.b.cacheProgress || ""

                font: root.face(theme.fBodyStrong, true)
                color: theme.accent

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            Caption {
                id: thumbnailHint

                visible: (root.v.count || 0) > 20

                text: qsTr("正在后台加载缩略图，浏览可能会延迟…")
            }
        }

        // ---------------------------------------------------------
        // 可收起的数据摘要，优先保证分组树的可用高度。
        // ---------------------------------------------------------

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            visible: root.hasInfo

            spacing: theme.sp1

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1

                color: theme.borderSubtle
            }

            ToolButton {
                id: infoToggle

                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredHeight: theme.controlHeight

                checkable: true
                checked: true

                hoverEnabled: true

                text: qsTr("数据摘要")

                leftPadding: theme.sp1
                rightPadding: theme.sp1

                Accessible.name: text

                background: Rectangle {
                    radius: theme.radiusCtl

                    color: infoToggle.down
                           ? theme.surfacePressed
                           : infoToggle.hovered
                             ? theme.surfaceHover
                             : theme.transparent

                    border.width: infoToggle.visualFocus ? 1 : 0
                    border.color: theme.focus
                }

                contentItem: RowLayout {
                    spacing: theme.sp2

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: infoToggle.text

                        font: root.face(theme.fBodyStrong, true)
                        color: theme.textPrimary

                        elide: Text.ElideRight
                    }

                    Item {
                        Layout.preferredWidth: 16
                        Layout.preferredHeight: 16

                        Rectangle {
                            anchors.centerIn: parent

                            width: 10
                            height: 1.5

                            radius: 0.75
                            color: theme.textSecondary
                        }

                        Rectangle {
                            anchors.centerIn: parent

                            visible: !infoToggle.checked

                            width: 1.5
                            height: 10

                            radius: 0.75
                            color: theme.textSecondary
                        }
                    }
                }
            }

            ScrollView {
                id: infoScroll

                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                Layout.preferredHeight: Math.min(
                    175,
                    root.availableHeight * 0.22,
                    info.implicitHeight + theme.sp2
                )

                visible: infoToggle.checked

                clip: true

                leftPadding: theme.sp1
                rightPadding: Math.max(
                    theme.sp1,
                    effectiveScrollBarWidth
                )

                topPadding: theme.sp1
                bottomPadding: theme.sp1

                contentWidth: availableWidth
                contentHeight: info.implicitHeight

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                Label {
                    id: info

                    width: infoScroll.availableWidth

                    text: root.v.info || ""

                    font: root.face(theme.fBody, false)
                    color: theme.textSecondary

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
            }
        }
    }

    Connections {
        target: root.b

        function onLocateRow(position) {
            if (position >= 0) {
                tree.positionViewAtIndex(
                    position,
                    ListView.Contain
                )
            }
        }

        function onActiveChanged() {
            if (root.b.active) {
                search.clear()
                sort.currentIndex = 0
                tree.positionViewAtBeginning()
            }
        }
    }
}
