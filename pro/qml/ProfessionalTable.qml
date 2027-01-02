import QtQuick
import QtQuick.Controls

Rectangle {
    id: root

    required property var table

    property int normalWidth: 138
    property int dateWidth: 132
    property int lastWidth: 180
    property int rowHeight: 34

    readonly property var headers: table.headers || []
    readonly property var rows: table.rows || []

    function columnWidth(index) {
        if (index === 0)
            return dateWidth
        if (index === headers.length - 1)
            return lastWidth
        return normalWidth
    }

    readonly property int totalWidth: {
        let w = 0
        for (let i = 0; i < headers.length; ++i)
            w += columnWidth(i)
        return Math.max(width - 2, w)
    }

    color: theme.bgPanel
    border.color: theme.lineSubtle
    radius: theme.radiusCtl
    clip: true

    Flickable {
        id: horizontal

        anchors.fill: parent
        anchors.margins: 1

        contentWidth: root.totalWidth
        contentHeight: height

        clip: true
        flickableDirection: Flickable.HorizontalFlick
        boundsBehavior: Flickable.StopAtBounds

        ScrollBar.horizontal: ScrollBar {
            policy: horizontal.contentWidth > horizontal.width
                    ? ScrollBar.AlwaysOn
                    : ScrollBar.AlwaysOff
        }

        Rectangle {
            id: header

            width: root.totalWidth
            height: 36

            color: theme.bgRaised

            Row {
                Repeater {
                    model: root.headers

                    delegate: Rectangle {
                        required property int index
                        required property var modelData

                        width: root.columnWidth(index)
                        height: header.height
                        color: "transparent"

                        Text {
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10

                            horizontalAlignment: parent.index === 0
                                ? Text.AlignLeft : Text.AlignRight
                            verticalAlignment: Text.AlignVCenter

                            elide: Text.ElideRight
                            text: String(parent.modelData)

                            font.pixelSize: theme.fs2
                            font.bold: true
                            color: theme.textSecondary
                        }
                    }
                }
            }
        }

        ListView {
            id: list

            y: header.height
            width: root.totalWidth
            height: Math.max(
                0,
                horizontal.height - header.height
                - (horizontal.contentWidth > horizontal.width ? 12 : 0)
            )

            clip: true
            model: root.rows
            boundsBehavior: Flickable.StopAtBounds

            ScrollBar.vertical: ScrollBar {}

            delegate: Rectangle {
                id: row

                required property int index
                required property var modelData

                width: list.width
                height: root.rowHeight

                color: row.index % 2 === 0
                    ? theme.bgPanel : theme.bgBase

                Row {
                    Repeater {
                        model: row.modelData

                        delegate: Item {
                            id: cell

                            required property int index
                            required property var modelData

                            width: root.columnWidth(index)
                            height: row.height

                            Text {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10

                                text: String(cell.modelData)
                                elide: Text.ElideRight

                                horizontalAlignment: cell.index === 0
                                    ? Text.AlignLeft : Text.AlignRight
                                verticalAlignment: Text.AlignVCenter

                                font.pixelSize: theme.fs2

                                color: cell.index === root.headers.length - 1
                                    ? theme.accent : theme.textPrimary
                            }
                        }
                    }
                }

                Rectangle {
                    anchors.bottom: parent.bottom
                    width: parent.width
                    height: 1
                    color: theme.lineSubtle
                }
            }
        }
    }

    Text {
        anchors.centerIn: parent
        visible: root.rows.length === 0

        text: qsTr("暂无可用数据")
        font.pixelSize: theme.fs3
        color: theme.textTertiary
    }
}
