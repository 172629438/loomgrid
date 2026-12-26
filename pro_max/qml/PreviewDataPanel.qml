import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        RowLayout {
            Layout.fillWidth: true

            TextField {
                id: search

                Layout.fillWidth: true
                Layout.minimumWidth: 100

                placeholderText: "搜索表号或月份…"

                onTextEdited: root.b.filterTree(text)
            }

            ComboBox {
                id: sort

                model: ["按表号", "按月份"]

                Layout.preferredWidth: 105

                onActivated: root.b.sortTree(currentText)
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Label {
                Layout.fillWidth: true

                text: "分组"
                color: root.ui.muted
                font.bold: true
            }

            Label {
                Layout.preferredWidth: 105

                text: "状态"
                color: root.ui.muted
                font.bold: true
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 100

            color: root.ui.bg

            radius: root.ui.radius
            border.color: root.ui.borderColor

            ListView {
                id: tree

                anchors.fill: parent
                anchors.margins: 4

                clip: true
                reuseItems: true

                model: root.b.treeModel

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {}

                delegate: Rectangle {
                    id: row

                    required property var node

                    readonly property bool isAsset:
                        node.kind === "asset"

                    readonly property bool current:
                        !isAsset
                        && node.groupIndex === root.v.current

                    width: ListView.view.width
                    height: 37

                    radius: 5

                    color: current
                           ? Qt.alpha(root.ui.accent, 0.16)
                           : isAsset
                             ? root.ui.raised
                             : "transparent"

                    RowLayout {
                        anchors.fill: parent
                        anchors.rightMargin: 5

                        spacing: 2

                        ToolButton {
                            implicitHeight: theme.ctlMd
                            Layout.preferredWidth: 24

                            text: row.isAsset
                                  ? (row.node.expanded ? "▾" : "▸")
                                  : ""

                            enabled: row.isAsset

                            onClicked: root.b.toggleAsset(
                                row.node.asset
                            )
                        }

                        CheckBox {
                            implicitHeight: theme.ctlSm
                            id: check

                            Layout.preferredWidth: 30

                            enabled: row.node.checkable

                            tristate: row.isAsset

                            checkState: row.node.checkState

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
                                    // 勾选只改变选中状态，不跳转（walkthrough #25，GPT A2-6）
                                }
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 30

                            text: row.node.label

                            font.bold: row.isAsset || row.current

                            color: row.node.checkable
                                   ? root.ui.fg
                                   : root.ui.muted

                            elide: Text.ElideMiddle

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
                            Layout.preferredWidth: 105

                            text: row.node.status

                            color: text.indexOf("错误") === 0
                                   ? root.ui.danger
                                   : text === "已就绪"
                                     ? root.ui.accent
                                     : root.ui.muted

                            elide: Text.ElideRight
                            font.pixelSize: root.ui.bodySize - 1

                            HoverHandler {
                                id: statusHover
                            }

                            ToolTip.visible: statusHover.hovered

                            ToolTip.text: row.node.checkable
                                          ? row.node.status
                                          : "该分组无有效数据，无法勾选"

                            TapHandler {
                                onTapped: {
                                    if (!row.isAsset)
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

        GridLayout {
            Layout.fillWidth: true

            columns: 3
            columnSpacing: 5
            rowSpacing: 5

            Button {
                implicitHeight: theme.ctlMd
                text: "全选"
                Layout.fillWidth: true
                onClicked: root.b.selectAll(true)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "全不选"
                Layout.fillWidth: true
                onClicked: root.b.selectAll(false)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "恢复勾选"
                Layout.fillWidth: true
                onClicked: root.b.undoSelection()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "重做"
                Layout.fillWidth: true
                onClicked: root.b.redoSelection()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "按表号"
                Layout.fillWidth: true

                onClicked: root.dialogs.selectAssets()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "扫描摘要"
                Layout.fillWidth: true

                onClicked: root.b.showScanSummary()
            }
        }

        Label {
            Layout.fillWidth: true
            visible: (root.v.filterText || "").length > 0
            text: "全选 / 全不选 含筛选隐藏的分组"
            color: root.ui.muted
            wrapMode: Text.Wrap
        }

        Label {
            Layout.fillWidth: true

            text: root.b.cacheProgress

            font.bold: true
            color: root.ui.accent

            wrapMode: Text.Wrap
        }

        Label {
            Layout.fillWidth: true

            visible: (root.v.count || 0) > 20

            text: "正在后台加载缩略图，浏览可能会延迟…"

            color: root.ui.muted
            wrapMode: Text.Wrap
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(
                175,
                info.implicitHeight + 12
            )

            clip: true

            Label {
                id: info

                width: parent.width

                text: root.v.info || ""

                color: root.ui.fg
                font.pixelSize: root.ui.bodySize

                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
        }
    }

    Connections {
        target: root.b

        function onLocateRow(position) {
            if (position >= 0)
                tree.positionViewAtIndex(
                    position,
                    ListView.Contain
                )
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
