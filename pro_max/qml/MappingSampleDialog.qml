import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

Dialog {
    enter: LgPopupIn {}
    exit: LgPopupOut {}
    id: root

    required property var panel
    required property var api

    readonly property var v: api.state

    property bool visual: false
    property string mode: "date"
    property string formatType: "long"

    property string dateColumn: ""
    property string timeColumn: ""
    property string assetColumn: ""
    property var loadColumns: []

    property int rangeStart: -1

    readonly property int cellWidth: 158
    readonly property int cellHeight: 36

    parent: Overlay.overlay
    anchors.centerIn: parent

    width: Math.min(1200, panel.width - 48)
    height: panel.height - 64

    modal: true
    closePolicy: Popup.CloseOnEscape

    title: visual ? qsTr("可视化选列") : qsTr("数据预览")

    function begin(isVisual) {
        visual = isVisual

        formatType = v.format || "long"
        if (isVisual && v.wideDetected && formatType === "long")
            formatType = "wide"

        dateColumn = v.date || ""
        timeColumn = v.time || ""
        assetColumn = v.asset || ""

        loadColumns = v.multi
                      ? v.loads.slice()
                      : v.load ? [v.load] : []

        mode = formatType === "long" ? "date" : "load"
        rangeStart = -1

        table.contentX = 0
        table.contentY = 0
        open()
    }

    function roleLabel(column) {
        let result = []

        if (column === dateColumn)
            result.push(qsTr("日期"))
        if (column === timeColumn)
            result.push(qsTr("时间"))
        if (column === assetColumn)
            result.push(qsTr("资产"))
        if (loadColumns.indexOf(column) >= 0)
            result.push(qsTr("负荷"))

        return result.join(" / ")
    }

    function pick(index) {
        if (!visual)
            return

        let column = v.columns[index]

        if (mode === "date") {
            dateColumn = column
        } else if (mode === "time") {
            timeColumn = column
        } else if (mode === "asset") {
            assetColumn = column
        } else if (mode === "load") {
            if (formatType === "long") {
                loadColumns = [column]
            } else {
                let next = loadColumns.slice()
                let p = next.indexOf(column)

                if (p >= 0)
                    next.splice(p, 1)
                else
                    next.push(column)

                loadColumns = next
            }
        } else if (mode === "range") {
            if (rangeStart < 0) {
                rangeStart = index
            } else {
                let a = Math.min(rangeStart, index)
                let b = Math.max(rangeStart, index)

                loadColumns = v.columns.slice(a, b + 1)
                rangeStart = -1
            }
        }
    }

    function applyMapping() {
        let orderedLoads = v.columns.filter(function(name) {
            return root.loadColumns.indexOf(name) >= 0
        })

        api.applyVisual({
            "date_col": dateColumn,
            "time_col": timeColumn,
            "asset_col": assetColumn,
            "load_col": formatType === "long"
                        ? orderedLoads.slice(0, 1)
                        : orderedLoads,
            "format_type": formatType,
            "transpose": formatType === "wide_transposed"
        })

        close()
    }

    contentItem: ColumnLayout {
        spacing: 10

        Label {
            Layout.fillWidth: true
            color: root.panel.muted
            textFormat: Text.PlainText

            text: (root.v.filename || "")
                  + "   /   " + (root.v.sheet || "")
                  + qsTr("   ·   前 200 行样本")
                  + "   ·   " + root.v.columns.length + qsTr(" 列")
        }

        RowLayout {
            visible: root.visual
            Layout.fillWidth: true

            Label {
                text: qsTr("标记为:")
                color: root.panel.ink
            }

            Button {
                Accessible.name: String(text || "").replace(/&/g, "")
                implicitHeight: theme.ctlMd
                text: qsTr("日期列")
                checkable: true
                checked: root.mode === "date"
                onClicked: root.mode = "date"
            }

            Button {
                Accessible.name: String(text || "").replace(/&/g, "")
                implicitHeight: theme.ctlMd
                text: qsTr("时间列")
                checkable: true
                checked: root.mode === "time"

                enabled: root.formatType === "long"
                         || root.formatType === "wide_transposed"

                onClicked: root.mode = "time"
            }

            Button {
                Accessible.name: String(text || "").replace(/&/g, "")
                implicitHeight: theme.ctlMd
                text: qsTr("资产列")
                checkable: true
                checked: root.mode === "asset"
                onClicked: root.mode = "asset"
            }

            Button {
                Accessible.name: String(text || "").replace(/&/g, "")
                implicitHeight: theme.ctlMd
                text: qsTr("负荷列")
                checkable: true
                checked: root.mode === "load"
                onClicked: root.mode = "load"
            }

            Button {
                Accessible.name: String(text || "").replace(/&/g, "")
                implicitHeight: theme.ctlMd
                visible: root.formatType !== "long"

                text: qsTr("划定负荷范围")
                checkable: true
                checked: root.mode === "range"

                onClicked: {
                    root.mode = "range"
                    root.rangeStart = -1
                }
            }

            Item { Layout.fillWidth: true }

            LgButton {
                implicitHeight: theme.ctlMd
                text: qsTr("清除负荷")
                onClicked: {
                    root.loadColumns = []
                    root.rangeStart = -1
                }
            }
        }

        RowLayout {
            visible: root.visual
            Layout.fillWidth: true

            Label {
                Layout.fillWidth: true

                color: root.panel.accent
                elide: Text.ElideRight
                textFormat: Text.PlainText

                text: qsTr("日期: ") + (root.dateColumn || qsTr("未选"))
                      + qsTr("    时间: ") + (root.timeColumn || qsTr("未选"))
                      + qsTr("    资产: ") + (root.assetColumn || qsTr("未选"))
                      + qsTr("    负荷: ") + root.loadColumns.length + qsTr(" 列")
            }

            LgButton {
                implicitHeight: theme.ctlMd
                text: qsTr("清空日期")
                onClicked: root.dateColumn = ""
            }

            LgButton {
                implicitHeight: theme.ctlMd
                text: qsTr("清空时间")
                onClicked: root.timeColumn = ""
            }

            LgButton {
                implicitHeight: theme.ctlMd
                text: qsTr("清空资产")
                onClicked: root.assetColumn = ""
            }
        }

        Label {
            visible: root.visual

            Layout.fillWidth: true
            color: root.panel.muted
            wrapMode: Text.Wrap

            text: root.mode === "range"
                  ? root.rangeStart < 0
                    ? qsTr("点击第一列，再点击最后一列，划定连续负荷范围。")
                    : qsTr("起点: ") + root.v.columns[root.rangeStart]
                      + qsTr("，请选择终点列。")
                  : qsTr("选择字段角色后，点击下方表头。")
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            color: root.panel.card
            radius: root.panel.radius
            border.color: root.panel.line
            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1
                spacing: 0

                ListView {
                    id: header

                    Layout.fillWidth: true
                    Layout.preferredHeight: root.visual ? 62 : 43

                    orientation: ListView.Horizontal
                    interactive: false
                    clip: true

                    model: root.v.columns
                    contentX: table.contentX

                    delegate: Rectangle {
                        id: heading

                        required property int index
                        required property string modelData

                        readonly property string role:
                            root.roleLabel(modelData)

                        width: root.cellWidth
                        height: header.height

                        color: root.visual && role.length > 0
                               ? root.panel.accentWash
                               : root.panel.raised

                        border.width: 1
                        border.color: root.panel.line

                        Column {
                            anchors.centerIn: parent
                            width: parent.width - 12
                            spacing: 4

                            Label {
                                width: parent.width

                                text: heading.modelData
                                color: root.panel.ink
                                font.bold: true

                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                textFormat: Text.PlainText
                            }

                            Label {
                                visible: root.visual

                                width: parent.width
                                text: heading.role

                                color: root.panel.accent
                                font.pixelSize: root.panel.smallSize

                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                            }
                        }

                        MouseArea {
                            id: headerMouse

                            anchors.fill: parent
                            hoverEnabled: true

                            cursorShape: root.visual
                                         ? Qt.PointingHandCursor
                                         : Qt.ArrowCursor

                            onClicked: root.pick(heading.index)
                        }

                        ToolTip.visible: headerMouse.containsMouse
                        ToolTip.text: modelData
                    }
                }

                TableView {
                    id: table

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    model: root.api.sampleModel
                    clip: true
                    reuseItems: true

                    boundsBehavior: Flickable.StopAtBounds

                    columnWidthProvider: function(column) {
                        return root.cellWidth
                    }

                    rowHeightProvider: function(row) {
                        return root.cellHeight
                    }

                    ScrollBar.horizontal: ScrollBar {}
                    ScrollBar.vertical: ScrollBar {}

                    delegate: Rectangle {
                        id: dataCell

                        required property int row
                        required property int column
                        required property var display

                        implicitWidth: root.cellWidth
                        implicitHeight: root.cellHeight

                        color: row % 2 === 0
                               ? root.panel.card : root.panel.raised

                        border.width: 1
                        border.color: root.panel.line

                        Label {
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8

                            verticalAlignment: Text.AlignVCenter

                            text: dataCell.display === null
                                  ? "" : String(dataCell.display)

                            color: root.panel.ink
                            elide: Text.ElideRight
                            textFormat: Text.PlainText
                        }

                        HoverHandler { id: cellHover }

                        ToolTip.visible: cellHover.hovered
                        ToolTip.delay: 500
                        ToolTip.text: String(dataCell.display ?? "")
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Item { Layout.fillWidth: true }

            LgButton {
                implicitHeight: theme.ctlMd
                visible: root.visual
                text: qsTr("应用选列结果")
                highlighted: true
                onClicked: root.applyMapping()
            }

            LgButton {
                implicitHeight: theme.ctlMd
                text: root.visual ? qsTr("取消") : qsTr("关闭")
                onClicked: root.close()
            }
        }
    }
}
