import QtQuick
import QtQuick.Controls

Item {
    id: root

    property var api: app.input

    property bool accepting:
        !app.busy && !api.scanning

    // 可将视觉反馈定位到文件工作区，同时保持拖放接收区域不变。
    property Item highlightTarget: root

    readonly property bool dragActive:
        dropTarget.containsDrag
        && accepting

    signal importStarted()

    z: 10000

    function copyUrls(urls) {
        const result = []

        for (let i = 0; i < urls.length; ++i)
            result.push(urls[i])

        return result
    }

    DropArea {
        id: dropTarget

        anchors.fill: parent

        enabled: root.accepting

        onEntered: function(drag) {
            if (!root.accepting || !drag.hasUrls) {
                drag.accepted = false
                return
            }

            const urls = root.copyUrls(drag.urls)

            if (urls.length === 0 || !root.api.canDrop(urls)) {
                drag.accepted = false
                return
            }

            drag.acceptProposedAction()
        }

        onDropped: function(drop) {
            if (!root.accepting || !drop.hasUrls) {
                drop.accepted = false
                return
            }

            const urls = root.copyUrls(drop.urls)

            if (urls.length === 0 || !root.api.canDrop(urls)) {
                drop.accepted = false
                return
            }

            drop.acceptProposedAction()

            root.importStarted()

            root.api.dropFiles(urls)
        }
    }

    // 纯视觉反馈层：
    // 不创建额外 Window、Popup、MouseArea 或第二个 DropArea。
    //
    // 通过显式 parent 绑定到文件工作区，使高亮范围与工作区一致。
    Item {
        id: highlightLayer

        parent: root.highlightTarget
                ? root.highlightTarget
                : root

        anchors.fill: parent

        visible: root.dragActive

        z: 10000

        Rectangle {
            anchors.fill: parent

            color: theme.selection

            opacity: 0.65

            radius: theme.radiusWork
        }

        Rectangle {
            anchors.fill: parent

            color: theme.transparent

            radius: theme.radiusWork

            border.width: 2
            border.color: theme.accent
        }

        Rectangle {
            id: dropHint

            anchors.centerIn: parent

            width: Math.min(
                280,
                Math.max(0, parent.width - 32)
            )

            height: 52

            visible: parent.height >= 100
                     && parent.width >= 240

            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.accent

            Row {
                anchors.centerIn: parent

                spacing: theme.sp2

                Item {
                    width: 18
                    height: 20

                    Rectangle {
                        anchors.centerIn: parent

                        width: 16
                        height: 2

                        radius: 1

                        color: theme.accent
                    }

                    Rectangle {
                        anchors.centerIn: parent

                        width: 2
                        height: 16

                        radius: 1

                        color: theme.accent
                    }
                }

                Text {
                    height: 20

                    text: qsTr("释放以添加文件")

                    color: theme.textPrimary

                    font.pixelSize: theme.fBodyStrong
                    font.weight: Font.DemiBold

                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }
}
