
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    property var api: app.input

    readonly property var rows: api.rows || []
    readonly property var stats: api.stats || ({})

    readonly property bool editable:
        !app.busy && !api.scanning

    property var selectedPaths: []

    property int anchorIndex: -1

    property string contextPath: ""

    signal addRequested()

    implicitWidth: 440
    implicitHeight: 290

    radius: theme.rad3
    color: theme.bgPanel

    border.width: 1
    border.color: theme.lineSubtle

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary

    function isSelected(path) {
        return selectedPaths.indexOf(path) >= 0
    }

    function clearSelection() {
        selectedPaths = []
        anchorIndex = -1
        filesView.currentIndex = -1
    }

    function selectAll() {
        var paths = []

        for (var i = 0; i < rows.length; ++i)
            paths.push(rows[i].path)

        selectedPaths = paths

        if (paths.length > 0) {
            anchorIndex = 0
            filesView.currentIndex = 0
        }
    }

    function selectIndex(index, modifiers) {
        if (index < 0 || index >= rows.length)
            return

        var path = rows[index].path

        var ctrl =
            (modifiers & Qt.ControlModifier) !== 0

        var shift =
            (modifiers & Qt.ShiftModifier) !== 0

        var next = ctrl ? selectedPaths.slice() : []

        if (shift && anchorIndex >= 0) {
            var first = Math.min(anchorIndex, index)
            var last = Math.max(anchorIndex, index)

            for (var i = first; i <= last; ++i) {
                var p = rows[i].path

                if (next.indexOf(p) < 0)
                    next.push(p)
            }
        } else if (ctrl) {
            var found = next.indexOf(path)

            if (found >= 0)
                next.splice(found, 1)
            else
                next.push(path)

            anchorIndex = index
        } else {
            next = [path]
            anchorIndex = index
        }

        selectedPaths = next

        filesView.currentIndex = index

        filesView.forceActiveFocus()

        filesView.positionViewAtIndex(
            index,
            ListView.Contain
        )
    }

    function removeSelection() {
        if (!editable || selectedPaths.length === 0)
            return

        var paths = selectedPaths.slice()

        clearSelection()

        api.removeFiles(paths)
    }

    function requestClear() {
        if (!editable || rows.length === 0)
            return

        confirmClear.open()
    }

    function openItemMenu(item, point, index) {
        contextPath = rows[index].path

        if (!isSelected(contextPath))
            selectIndex(index, Qt.NoModifier)

        var pos = item.mapToItem(
            root,
            point.x,
            point.y
        )

        itemMenu.popup(pos.x, pos.y)
    }

    Connections {
        target: root.api

        function onChanged() {
            var valid = []

            for (var i = 0; i < root.rows.length; ++i)
                valid.push(root.rows[i].path)

            var next = []

            for (var j = 0; j < root.selectedPaths.length; ++j) {
                if (valid.indexOf(root.selectedPaths[j]) >= 0)
                    next.push(root.selectedPaths[j])
            }

            root.selectedPaths = next

            if (root.anchorIndex >= root.rows.length)
                root.anchorIndex = -1
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12

        spacing: 8

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: "输入文件"

                color: theme.textPrimary

                font.pixelSize: theme.fs3
                font.bold: true
            }

            Text {
                text: (root.stats.count || 0) + " 个"

                color: theme.textTertiary
                font.pixelSize: theme.fs2
            }

            Item {
                Layout.fillWidth: true
            }

            LgBtn {
                text: "添加文件"
                variant: "secondary"

                enabled: root.editable

                onClicked: root.addRequested()
            }

            LgBtn {
                text: "移除选中"
                variant: "ghost"

                enabled: root.editable
                         && root.selectedPaths.length > 0

                onClicked: root.removeSelection()
            }

            LgBtn {
                text: "清空"
                variant: "ghost"

                enabled: root.editable
                         && root.rows.length > 0

                onClicked: root.requestClear()
            }
        }

        Rectangle {
            id: listFrame

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 100

            radius: theme.rad2
            color: theme.bgRaised

            border.width: 1
            border.color: theme.lineSubtle

            // 空白区手势位于列表下方，不拦截列表行。
            MouseArea {
                anchors.fill: parent

                acceptedButtons: Qt.LeftButton | Qt.RightButton

                onClicked: function(mouse) {
                    if (mouse.button === Qt.LeftButton) {
                        root.clearSelection()
                    } else {
                        var pos = mapToItem(
                            root,
                            mouse.x,
                            mouse.y
                        )

                        emptyMenu.popup(pos.x, pos.y)
                    }
                }
            }

            ListView {
                id: filesView

                anchors.fill: parent
                anchors.margins: 6

                clip: true

                model: root.rows

                currentIndex: -1
                keyNavigationEnabled: false

                spacing: 3

                ScrollBar.vertical: ScrollBar {
                }

                Keys.onPressed: function(event) {
                    if (
                        event.key === Qt.Key_Delete
                        || event.key === Qt.Key_Backspace
                    ) {
                        root.removeSelection()
                        event.accepted = true
                        return
                    }

                    if (
                        event.key === Qt.Key_A
                        && (event.modifiers & Qt.ControlModifier)
                    ) {
                        root.selectAll()
                        event.accepted = true
                        return
                    }

                    if (event.key === Qt.Key_Escape) {
                        root.clearSelection()
                        event.accepted = true
                        return
                    }

                    if (
                        event.key === Qt.Key_Down
                        || event.key === Qt.Key_Up
                    ) {
                        var step =
                            event.key === Qt.Key_Down ? 1 : -1

                        var next = Math.max(
                            0,
                            Math.min(
                                count - 1,
                                currentIndex + step
                            )
                        )

                        root.selectIndex(
                            next,
                            event.modifiers
                        )

                        event.accepted = true
                    }
                }

                delegate: Rectangle {
                    id: fileDelegate

                    required property var modelData
                    required property int index

                    readonly property bool selected:
                        root.isSelected(modelData.path)

                    width: filesView.width
                    height: 48

                    radius: theme.rad2

                    color: selected
                           ? theme.bgPanel
                           : rowMouse.containsMouse
                             ? theme.bgPanel
                             : "transparent"

                    border.width: selected ? 1 : 0
                    border.color: theme.lineStrong

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 10
                        anchors.rightMargin: 14

                        spacing: 10

                        Text {
                            text: String(
                                fileDelegate.index + 1
                            )

                            Layout.preferredWidth: 30

                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 2

                            Text {
                                Layout.fillWidth: true

                                text: fileDelegate.modelData.name

                                color: theme.textPrimary

                                font.pixelSize: theme.fs3
                                font.bold: fileDelegate.selected

                                textFormat: Text.PlainText
                                elide: Text.ElideMiddle
                            }

                            Text {
                                Layout.fillWidth: true

                                text:
                                    fileDelegate.modelData.directory

                                color: theme.textTertiary
                                font.pixelSize: theme.fs2

                                textFormat: Text.PlainText
                                elide: Text.ElideMiddle
                            }
                        }

                        Text {
                            text: fileDelegate.modelData.size_text

                            color: theme.textSecondary
                            font.pixelSize: theme.fs2
                        }
                    }

                    MouseArea {
                        id: rowMouse

                        anchors.fill: parent

                        hoverEnabled: true

                        acceptedButtons:
                            Qt.LeftButton | Qt.RightButton

                        onClicked: function(mouse) {
                            if (mouse.button === Qt.RightButton) {
                                root.openItemMenu(
                                    fileDelegate,
                                    mouse,
                                    fileDelegate.index
                                )
                            } else {
                                root.selectIndex(
                                    fileDelegate.index,
                                    mouse.modifiers
                                )
                            }
                        }

                        onDoubleClicked: function(mouse) {
                            if (mouse.button === Qt.LeftButton) {
                                root.api.openLocation(
                                    fileDelegate.modelData.path
                                )
                            }
                        }
                    }

                    ToolTip.visible: rowMouse.containsMouse
                    ToolTip.delay: 700

                    ToolTip.text: fileDelegate.modelData.path
                }
            }

            // 空状态纯视觉，不定义 MouseArea 或 DropArea。
            Column {
                anchors.centerIn: parent

                visible: root.rows.length === 0
                         && !root.api.scanning

                spacing: 7

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter

                    text: "拖放 Excel / CSV 文件或文件夹到此处"

                    color: theme.textSecondary
                    font.pixelSize: theme.fs3
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter

                    text: "或点击「添加文件」按钮"

                    color: theme.textTertiary
                    font.pixelSize: theme.fs2
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter

                    text: "支持 XLSX、XLS、CSV、XLSM、XLSB"

                    color: theme.textTertiary
                    font.pixelSize: theme.fs2
                }
            }

            Column {
                anchors.centerIn: parent

                visible: !!root.api.scanning

                spacing: 6

                BusyIndicator {
                    anchors.horizontalCenter: parent.horizontalCenter

                    running: parent.visible
                }

                Text {
                    text: "正在扫描文件夹…"

                    color: theme.textSecondary
                    font.pixelSize: theme.fs2
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Text {
                text:
                    "共 " + (root.stats.count || 0) + " 个文件"
                    + "  ·  "
                    + (root.stats.size_text || "0.0 KB")
                    + (
                        root.stats.unknown
                        ? "  ·  "
                          + root.stats.unknown
                          + " 个大小未知"
                        : ""
                    )

                color: theme.textTertiary
                font.pixelSize: theme.fs2

                Layout.fillWidth: true

                elide: Text.ElideRight
            }

            Text {
                text: "已选 " + root.selectedPaths.length + " 个"

                color: theme.textSecondary
                font.pixelSize: theme.fs2
            }
        }
    }

    Menu {
        id: itemMenu

        parent: root

        MenuItem {
            text: "打开文件所在位置"

            onTriggered: root.api.openLocation(
                root.contextPath
            )
        }

        MenuItem {
            text: root.selectedPaths.length > 1
                  ? "移除选中的 "
                    + root.selectedPaths.length
                    + " 个文件"
                  : "从列表中移除"

            enabled: root.editable

            onTriggered: root.removeSelection()
        }
    }

    Menu {
        id: emptyMenu

        parent: root

        MenuItem {
            text: "清空列表"

            enabled: root.editable
                     && root.rows.length > 0

            onTriggered: root.requestClear()
        }
    }

    Dialog {
        id: confirmClear

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        closePolicy: Popup.CloseOnEscape

        width: Math.min(
            380,
            parent.width - 40
        )

        padding: 18

        background: Rectangle {
            radius: theme.rad3
            color: theme.bgPanel

            border.width: 1
            border.color: theme.lineStrong
        }

        contentItem: ColumnLayout {
            spacing: 16

            Text {
                text: "确认清空"

                color: theme.textPrimary

                font.pixelSize: theme.fs4
                font.bold: true
            }

            Text {
                text:
                    "清空全部 "
                    + root.rows.length
                    + " 个文件？"

                color: theme.textSecondary
                font.pixelSize: theme.fs3
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"
                    variant: "secondary"

                    onClicked: confirmClear.close()
                }

                LgBtn {
                    text: "清空"
                    variant: "danger"

                    enabled: root.editable

                    onClicked: {
                        root.clearSelection()
                        root.api.clearFiles()

                        confirmClear.close()
                    }
                }
            }
        }
    }
}
