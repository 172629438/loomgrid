
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    required property var skin

    property var table: ({})
    property int rowHeight: 35
    property int headerHeight: 38

    readonly property var headers: table.headers || []
    readonly property var rows: table.rows || []
    readonly property var kinds: table.kinds || []

    readonly property real tableWidth: {
        let total = 0
        for (let i = 0; i < headers.length; ++i)
            total += columnWidth(i)
        return Math.max(total, width - 2)
    }

    function columnWidth(index) {
        let title = String(headers[index] || "")

        if (index === 0)
            return Math.max(174, title.length * 15 + 30)

        if (kinds[index] === "strong")
            return Math.max(136, title.length * 15 + 28)

        return Math.max(112, title.length * 15 + 28)
    }

    function cellColor(kind, alternate) {
        if (kind === "charge")
            return Qt.alpha(skin.accent, alternate ? 0.13 : 0.08)

        if (kind === "discharge")
            return Qt.alpha(skin.danger, alternate ? 0.11 : 0.06)

        return alternate ? skin.bg2 : skin.bg1
    }

    color: skin.bg1

    border.color: skin.line0
    border.width: 1
    radius: skin.radMd
    clip: true

    Rectangle {
        id: headerClip

        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 1

        height: root.headerHeight

        color: root.skin.bg2
        clip: true

        Row {
            x: -horizontal.contentX

            Repeater {
                model: root.headers

                delegate: Rectangle {
                    required property int index
                    required property var modelData

                    width: root.columnWidth(index)
                    height: root.headerHeight

                    color: root.skin.bg2

                    Text {
                        anchors.fill: parent
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10

                        text: String(modelData)

                        color: root.skin.text0
                        font.pixelSize: root.skin.fsSmall
                        font.bold: true

                        horizontalAlignment: index === 0
                                             ? Text.AlignLeft
                                             : Text.AlignRight

                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }

                    Rectangle {
                        anchors.right: parent.right
                        width: 1
                        height: parent.height
                        color: root.skin.line0
                    }
                }
            }
        }
    }

    Flickable {
        id: horizontal

        anchors.top: headerClip.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 1

        contentWidth: root.tableWidth
        contentHeight: height

        flickableDirection: Flickable.HorizontalFlick
        boundsBehavior: Flickable.StopAtBounds

        clip: true

        ScrollBar.horizontal: ScrollBar {
            id: horizontalBar
            policy: horizontal.contentWidth > horizontal.width
                    ? ScrollBar.AlwaysOn
                    : ScrollBar.AlwaysOff
        }

        ListView {
            id: rowView

            width: root.tableWidth
            height: Math.max(
                0,
                horizontal.height
                - (horizontalBar.visible ? horizontalBar.height : 0)
            )

            clip: true
            boundsBehavior: Flickable.StopAtBounds

            model: root.rows

            delegate: Row {
                id: rowDelegate

                required property int index
                required property var modelData

                readonly property var values: modelData
                readonly property bool alternate: index % 2 === 1

                height: root.rowHeight

                Repeater {
                    model: root.headers.length

                    delegate: Rectangle {
                        required property int index

                        readonly property string kind:
                            root.kinds[index] || "normal"

                        width: root.columnWidth(index)
                        height: root.rowHeight

                        color: root.cellColor(
                            kind,
                            rowDelegate.alternate
                        )

                        Text {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10

                            text: {
                                let value = rowDelegate.values[index]
                                return value === undefined
                                        ? ""
                                        : String(value)
                            }

                            color: parent.kind === "strong"
                                   ? root.skin.accent
                                   : root.skin.text0

                            font.pixelSize: root.skin.fsSmall
                            font.bold: parent.kind === "strong"

                            horizontalAlignment: parent.index === 0
                                                 ? Text.AlignLeft
                                                 : Text.AlignRight

                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideRight
                        }

                        Rectangle {
                            anchors.right: parent.right
                            width: 1
                            height: parent.height
                            color: root.skin.line0
                        }

                        Rectangle {
                            anchors.bottom: parent.bottom
                            height: 1
                            width: parent.width
                            color: Qt.alpha(root.skin.line0, 0.6)
                        }
                    }
                }
            }
        }
    }

    ScrollBar {
        id: verticalBar

        anchors.top: headerClip.bottom
        anchors.right: parent.right
        anchors.bottom: parent.bottom

        orientation: Qt.Vertical

        visible: rowView.contentHeight > rowView.height

        size: rowView.height > 0
              ? Math.min(
                    1,
                    rowView.height / Math.max(rowView.contentHeight, 1)
                )
              : 1

        position: rowView.contentHeight > 0
                  ? rowView.contentY / rowView.contentHeight
                  : 0

        onPositionChanged: {
            if (pressed)
                rowView.contentY = position * rowView.contentHeight
        }
    }

    Label {
        anchors.centerIn: parent

        visible: root.rows.length === 0

        text: qsTr("暂无可用数据")
        color: root.skin.text1
        font.pixelSize: root.skin.fsBody
    }
}
