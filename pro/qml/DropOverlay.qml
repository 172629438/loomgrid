
import QtQuick
import QtQuick.Controls

Item {
    id: root

    property var api: app.input

    property bool accepting: !app.busy
                             && !api.scanning

    readonly property bool dragActive:
        dropTarget.containsDrag
        && accepting

    z: 10000

    DropArea {
        id: dropTarget

        anchors.fill: parent

        enabled: root.accepting

        onEntered: function(drag) {
            if (!drag.hasUrls) {
                drag.accepted = false
                return
            }

            drag.accepted = root.api.canDrop(
                drag.urls
            )

            if (drag.accepted)
                drag.acceptProposedAction()
        }

        onDropped: function(drop) {
            if (!drop.hasUrls || !root.accepting) {
                drop.accepted = false
                return
            }

            var urls = []

            for (var i = 0; i < drop.urls.length; ++i)
                urls.push(drop.urls[i])

            drop.acceptProposedAction()

            root.api.dropFiles(urls)
        }
    }

    // 纯视觉子层。
    // 不使用 Window、Popup、MouseArea 或第二个 DropArea。
    Rectangle {
        anchors.fill: parent
        anchors.margins: 8

        visible: root.dragActive

        radius: theme.rad3

        color: Qt.rgba(0, 0, 0, 0.16)

        border.width: 2
        border.color: theme.lineStrong

        Rectangle {
            anchors.centerIn: parent

            width: Math.min(
                300,
                parent.width - 24
            )

            height: 80

            radius: 10

            color: Qt.rgba(0, 0, 0, 0.65)

            Text {
                anchors.centerIn: parent

                text: "释放以添加文件"

                color: "white"
                font.pixelSize: 24
                font.bold: true
            }
        }
    }
}
