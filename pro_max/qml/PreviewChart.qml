import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v

    property real zoomLevel: 1.0

    color: ui.surface
    radius: ui.radius
    border.color: ui.borderColor

    function fit() {
        zoomLevel = 1.0

        viewport.contentX = 0
        viewport.contentY = 0
    }

    function zoom(factor) {
        const next = zoomLevel * factor

        if (next < 0.1 || next > 10)
            return

        const cx = viewport.contentX + viewport.width / 2
        const cy = viewport.contentY + viewport.height / 2

        const rx = cx / Math.max(1, viewport.contentWidth)
        const ry = cy / Math.max(1, viewport.contentHeight)

        zoomLevel = next

        Qt.callLater(function() {
            viewport.contentX = Math.max(
                0,
                Math.min(
                    viewport.contentWidth - viewport.width,
                    rx * viewport.contentWidth - viewport.width / 2
                )
            )

            viewport.contentY = Math.max(
                0,
                Math.min(
                    viewport.contentHeight - viewport.height,
                    ry * viewport.contentHeight - viewport.height / 2
                )
            )
        })
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 8

        spacing: 6

        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight

            spacing: 5

            Button {
                implicitHeight: theme.ctlMd
                text: "◀"

                enabled: (root.v.current || 0) > 0
                         && !root.b.busy

                onClicked: root.b.move(-1)
            }

            Label {
                width: 96
                height: previousSize.height

                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter

                text: ((root.v.current || 0) + 1)
                      + " / " + (root.v.count || 0)

                color: root.ui.fg

                font.bold: true
            }

            Button {
                implicitHeight: theme.ctlMd
                id: previousSize

                text: "▶"

                enabled: (root.v.current || 0)
                         < (root.v.count || 0) - 1
                         && !root.b.busy

                onClicked: root.b.move(1)
            }

            SpinBox {
                id: jump

                width: 110

                editable: true

                from: 1
                to: Math.max(1, root.v.count || 1)

                value: (root.v.current || 0) + 1

                enabled: !root.b.busy

                ToolTip.visible: hovered
                ToolTip.text: "输入组号直接跳转"

                onValueModified: root.b.navigate(value - 1)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "重配映射"

                enabled: !root.b.busy

                onClicked: root.dialogs.confirm(
                    "重新配置映射",
                    "将关闭当前预览并重新开始文件映射，继续？",
                    function() {
                        root.b.remap()
                    }
                )
            }

            Button {
                implicitHeight: theme.ctlMd
                text: root.ui.compact
                      ? "展开面板"
                      : "专注模式"

                highlighted: root.ui.compact

                onClicked: root.ui.compact =
                    !root.ui.compact
            }

            Button {
                implicitHeight: theme.ctlMd
                text: root.ui.gridMode
                      ? "单张视图"
                      : "网格视图"

                highlighted: root.ui.gridMode

                onClicked: root.ui.switchGrid(
                    !root.ui.gridMode
                )
            }
        }

        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight

            spacing: 5

            Button {
                implicitHeight: theme.ctlMd
                text: "适应窗口"

                enabled: !root.ui.gridMode

                onClicked: root.fit()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "＋"

                enabled: !root.ui.gridMode
                         && root.zoomLevel < 10

                onClicked: root.zoom(1.2)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "－"

                enabled: !root.ui.gridMode
                         && root.zoomLevel > 0.1

                onClicked: root.zoom(1 / 1.2)
            }

            Label {
                height: fitHeight.height

                verticalAlignment: Text.AlignVCenter

                text: Math.round(root.zoomLevel * 100) + "%"

                color: root.ui.muted
            }

            Button {
                implicitHeight: theme.ctlMd
                id: fitHeight

                text: "交互模式"

                enabled: root.b.capabilities.plotly

                ToolTip.visible: hovered

                ToolTip.text:
                    "当前使用静态图预览；Plotly / WebEngine 尚未接入"
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "分析当前"

                enabled: root.b.capabilities.professional

                onClicked: root.b.invoke("analyze")
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "脱敏生成"

                enabled: root.b.capabilities.desensitize

                onClicked: root.b.invoke("desensitize")
            }
        }

        Rectangle {
            id: canvas

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 100

            color: root.ui.bg
            radius: root.ui.radius

            border.color: root.ui.borderColor

            clip: true

            Flickable {
                id: viewport

                anchors.fill: parent
                anchors.margins: 3

                visible: !root.ui.gridMode

                clip: true

                boundsBehavior: Flickable.StopAtBounds

                contentWidth: Math.max(
                    width,
                    chartImage.width
                )

                contentHeight: Math.max(
                    height,
                    chartImage.height
                )

                ScrollBar.vertical: ScrollBar {}
                ScrollBar.horizontal: ScrollBar {}

                Image {
                    id: chartImage

                    readonly property real originalWidth:
                        Math.max(1, sourceSize.width)

                    readonly property real originalHeight:
                        Math.max(1, sourceSize.height)

                    readonly property real fitScale:
                        Math.min(
                            viewport.width / originalWidth,
                            viewport.height / originalHeight
                        )

                    source: root.b.imageUrl

                    cache: false

                    asynchronous: true

                    smooth: true
                    mipmap: true

                    fillMode: Image.PreserveAspectFit

                    width: originalWidth
                           * fitScale
                           * root.zoomLevel

                    height: originalHeight
                            * fitScale
                            * root.zoomLevel

                    x: Math.max(
                        0,
                        (viewport.width - width) / 2
                    )

                    y: Math.max(
                        0,
                        (viewport.height - height) / 2
                    )

                    onSourceChanged: root.fit()
                }

                WheelHandler {
                    acceptedModifiers: Qt.NoModifier

                    onWheel: function(event) {
                        if (event.angleDelta.y === 0)
                            return

                        root.b.move(
                            event.angleDelta.y > 0 ? -1 : 1
                        )

                        event.accepted = true
                    }
                }

                WheelHandler {
                    acceptedModifiers: Qt.ControlModifier

                    onWheel: function(event) {
                        if (event.angleDelta.y === 0)
                            return

                        root.zoom(
                            event.angleDelta.y > 0 ? 1.1 : 0.9
                        )

                        event.accepted = true
                    }
                }

                TapHandler {
                    acceptedButtons: Qt.RightButton

                    onTapped: function(point, button) {
                        if (root.b.imageUrl)
                            chartMenu.popup()
                    }
                }
            }

            ColumnLayout {
                anchors.centerIn: parent

                visible: !root.ui.gridMode
                         && !root.b.imageUrl

                width: Math.min(
                    430,
                    parent.width - 30
                )

                BusyIndicator {
                    Layout.alignment: Qt.AlignHCenter

                    running: parent.visible
                             && root.b.chartMessage.indexOf(
                                 "正在"
                             ) === 0

                    visible: running
                }

                Label {
                    Layout.fillWidth: true

                    text: root.b.chartMessage

                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter

                    color: text.indexOf("渲染错误") === 0
                           ? root.ui.danger
                           : root.ui.muted

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText

                    font.pixelSize: root.ui.bodySize + 2
                }

                Button {
                    implicitHeight: theme.ctlMd
                    Layout.alignment: Qt.AlignHCenter

                    visible: root.b.chartMessage.indexOf(
                        "渲染错误"
                    ) === 0

                    text: "重新加载"

                    onClicked: root.b.retryCurrent()
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 8

                visible: root.ui.gridMode

                GridView {
                    id: grid

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true

                    cellWidth: width / 3

                    cellHeight: Math.max(
                        155,
                        Math.min(215, cellWidth * 0.72)
                    )

                    model: root.ui.gridMode
                           ? root.b.gridRows
                           : []

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Item {
                        id: tile

                        required property var modelData

                        width: grid.cellWidth
                        height: grid.cellHeight

                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: 5

                            color: root.ui.surface
                            radius: root.ui.radius

                            border.width:
                                tile.modelData.groupIndex
                                === root.v.current ? 2 : 1

                            border.color:
                                tile.modelData.groupIndex
                                === root.v.current
                                ? root.ui.accent
                                : root.ui.borderColor

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 6

                                Image {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true

                                    source: tile.modelData.url

                                    cache: false
                                    asynchronous: true
                                    smooth: true

                                    fillMode: Image.PreserveAspectFit
                                }

                                Label {
                                    Layout.fillWidth: true

                                    text:
                                        tile.modelData.url
                                        ? (
                                            (tile.modelData.groupIndex + 1)
                                            + " · "
                                            + tile.modelData.asset
                                            + " · "
                                            + tile.modelData.month
                                        )
                                        : tile.modelData.status

                                    horizontalAlignment:
                                        Text.AlignHCenter

                                    color: root.ui.fg

                                    elide: Text.ElideMiddle
                                }
                            }

                            HoverHandler {
                                cursorShape: Qt.PointingHandCursor
                            }

                            TapHandler {
                                onTapped: {
                                    root.ui.switchGrid(false)

                                    root.b.navigate(
                                        tile.modelData.groupIndex
                                    )
                                }
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter

                    Button {
                        implicitHeight: theme.ctlMd
                        text: "上一页"

                        enabled: root.b.gridPage > 0

                        onClicked: root.b.setGridPage(
                            root.b.gridPage - 1
                        )
                    }

                    Label {
                        text: (root.b.gridPage + 1)
                              + " / "
                              + root.b.gridPages
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        text: "下一页"

                        enabled: root.b.gridPage
                                 < root.b.gridPages - 1

                        onClicked: root.b.setGridPage(
                            root.b.gridPage + 1
                        )
                    }
                }
            }

            Menu {
                id: chartMenu

                MenuItem {
                    text: "复制图像"

                    onTriggered: root.b.copyImage()
                }

                MenuItem {
                    text: "另存为 PNG 图片…"

                    onTriggered: root.dialogs.saveChart("png")
                }

                MenuSeparator {}

                MenuItem {
                    text: "另存为 SVG…"

                    enabled: root.b.capabilities.vector

                    onTriggered: root.dialogs.saveChart("svg")
                }

                MenuItem {
                    text: "另存为 PDF…"

                    enabled: root.b.capabilities.vector

                    onTriggered: root.dialogs.saveChart("pdf")
                }

                MenuSeparator {}

                MenuItem {
                    text: "导出数据为 CSV…"

                    onTriggered: root.dialogs.saveChart("csv")
                }
            }
        }

        GroupBox {
            title: "日期状态（当前分组）"

            Layout.fillWidth: true

            Layout.preferredHeight: root.ui.compact
                                    ? 105 : 150

            ListView {
                anchors.fill: parent

                clip: true

                model: root.b.dateRows

                ScrollBar.vertical: ScrollBar {}

                delegate: RowLayout {
                    id: dateRow

                    required property var modelData

                    width: ListView.view.width
                    height: 23

                    Label {
                        text: dateRow.modelData.text

                        color: dateRow.modelData.color
                               || root.ui.fg

                        font.family: "Consolas"

                        font.pixelSize:
                            Math.max(11, root.ui.bodySize - 1)

                        font.bold:
                            Boolean(dateRow.modelData.tag)

                        textFormat: Text.PlainText
                    }

                    Label {
                        Layout.fillWidth: true

                        text: dateRow.modelData.tag
                              ? "（" + dateRow.modelData.tag + "）"
                              : ""

                        color: root.ui.muted
                    }
                }
            }
        }
    }
}
