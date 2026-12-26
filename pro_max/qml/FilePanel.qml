import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    color: theme.bgPanel
    radius: theme.rad3
    border.color: theme.lineSubtle

    signal addRequested()
    signal browseRequested()
    signal startRequested()

    property var selectedPaths: []
    property int anchorIndex: -1
    property int dragSource: -1
    property int dragTarget: -1

    readonly property int selectionCount: selectedPaths.length

    function selected(path) {
        return selectedPaths.indexOf(path) !== -1
    }

    function selectRow(index, modifiers) {
        var paths = app.files

        if (index < 0 || index >= paths.length)
            return

        var result = selectedPaths.slice()
        var path = paths[index]

        if ((modifiers & Qt.ShiftModifier) && anchorIndex >= 0) {
            if (!(modifiers & Qt.ControlModifier))
                result = []

            var first = Math.min(index, anchorIndex)
            var last = Math.max(index, anchorIndex)

            for (var i = first; i <= last; ++i) {
                if (result.indexOf(paths[i]) === -1)
                    result.push(paths[i])
            }
        } else if (modifiers & Qt.ControlModifier) {
            var at = result.indexOf(path)
            if (at < 0)
                result.push(path)
            else
                result.splice(at, 1)

            anchorIndex = index
        } else {
            result = [path]
            anchorIndex = index
        }

        selectedPaths = result
        filesView.currentIndex = index
        filesView.forceActiveFocus()
    }

    function selectAll() {
        selectedPaths = app.files.slice()
        anchorIndex = app.files.length ? 0 : -1
    }

    function deleteSelection() {
        if (selectedPaths.length)
            app.deleteFiles(selectedPaths)
    }

    function navigate(delta, modifiers) {
        if (!app.files.length)
            return

        var index = Math.max(
                    0, Math.min(app.files.length - 1,
                                filesView.currentIndex + delta))

        selectRow(index, modifiers)
        filesView.positionViewAtIndex(index, ListView.Contain)
    }

    Connections {
        target: app

        function onFilesChanged() {
            var paths = app.files

            root.selectedPaths = root.selectedPaths.filter(function(path) {
                return paths.indexOf(path) !== -1
            })

            if (root.anchorIndex >= paths.length)
                root.anchorIndex = paths.length - 1

            if (!paths.length)
                root.anchorIndex = -1
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: "输入文件"
                font.pixelSize: theme.fs4
                font.bold: true
                color: theme.textPrimary
            }

            Text {
                text: app.files.length + " 个"
                font.pixelSize: theme.fs2
                color: theme.textTertiary
            }

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "添加文件"
                enabled: !app.locked
                onClicked: root.addRequested()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "移除选中"
                enabled: !app.locked && root.selectionCount > 0
                onClicked: root.deleteSelection()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "清空"
                enabled: !app.locked && app.files.length > 0
                onClicked: app.clearFiles()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: app.quickMode
            spacing: 6

            TextField {
                Layout.fillWidth: true
                readOnly: true
                selectByMouse: true
                text: app.outputDir
                placeholderText: "选择输出目录…"

                Accessible.name: "输出目录"
                Accessible.description: "当前图表输出目录路径"
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "浏览"
                enabled: !app.locked
                onClicked: root.browseRequested()
            }

            ToolButton {
                implicitHeight: theme.ctlMd
                id: recentButton
                text: "▾"
                enabled: !app.locked && app.recentDirs.length > 0

                onClicked: recentMenu.popup()

                Menu {
                    id: recentMenu

                    Instantiator {
                        model: app.recentDirs

                        delegate: MenuItem {
                            required property string modelData
                            text: modelData
                            onTriggered: app.setOutputDir(modelData)
                        }

                        onObjectAdded: function(index, object) {
                            recentMenu.insertItem(index, object)
                        }

                        onObjectRemoved: function(index, object) {
                            recentMenu.removeItem(object)
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 120

            color: theme.bgRaised
            radius: theme.rad2
            border.color: theme.lineSubtle

            Column {
                anchors.centerIn: parent
                width: parent.width - 32
                spacing: 14
                visible: app.files.length === 0

                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: "拖放 Excel / CSV 文件到此处"
                    color: theme.textPrimary
                    font.pixelSize: theme.fs4
                    font.bold: true
                    wrapMode: Text.Wrap
                }

                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: "① 导入文件  →  ② 识别列  →  ③ 开始处理"
                    color: theme.textTertiary
                    font.pixelSize: theme.fs2
                    wrapMode: Text.Wrap
                }

                Button {
                    implicitHeight: theme.ctlMd
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "添加文件"
                    enabled: !app.locked
                    onClicked: root.addRequested()
                }
            }

            ListView {
                id: filesView

                anchors.fill: parent
                anchors.margins: 5
                clip: true
                spacing: 3

                visible: app.files.length > 0
                enabled: !app.locked
                focus: true
                model: app.fileRows
                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {}

                Keys.onPressed: function(event) {
                    if (event.matches(StandardKey.SelectAll)) {
                        root.selectAll()
                        event.accepted = true
                    } else if (event.key === Qt.Key_Backspace) {
                        root.deleteSelection()
                        event.accepted = true
                    } else if (event.key === Qt.Key_Up) {
                        root.navigate(-1, event.modifiers)
                        event.accepted = true
                    } else if (event.key === Qt.Key_Down) {
                        root.navigate(1, event.modifiers)
                        event.accepted = true
                    } else if (event.key === Qt.Key_Space) {
                        root.selectRow(currentIndex, Qt.ControlModifier)
                        event.accepted = true
                    }
                }

                delegate: Rectangle {
                    id: rowItem

                    required property int index
                    required property var modelData

                    width: filesView.width - 4
                    height: 52
                    radius: theme.rad2

                    color: root.selected(modelData.path)
                           ? theme.bgPanel : "transparent"

                    border.width: root.dragTarget === index
                                  || root.selected(modelData.path) ? 1 : 0
                    border.color: theme.accent

                    Accessible.name: modelData.name
                    Accessible.description: modelData.path
                    Accessible.role: Accessible.ListItem

                    MouseArea {
                        id: selectArea
                        anchors.fill: parent
                        hoverEnabled: true

                        onClicked: function(mouse) {
                            root.selectRow(rowItem.index, mouse.modifiers)
                        }
                    }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 8
                        anchors.rightMargin: 10
                        spacing: 9

                        Text {
                            text: rowItem.modelData.status === "success" ? "✓"
                                : rowItem.modelData.status === "error" ? "✕"
                                : rowItem.modelData.status === "warning" ? "!"
                                : "●"

                            color: rowItem.modelData.status === "error"
                                   ? theme.danger : theme.accent

                            font.pixelSize: theme.fs3
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4

                            Text {
                                Layout.fillWidth: true
                                text: rowItem.modelData.name
                                textFormat: Text.PlainText
                                color: theme.textPrimary
                                font.pixelSize: theme.fs3
                                elide: Text.ElideMiddle
                            }

                            Text {
                                Layout.fillWidth: true
                                text: rowItem.modelData.sizeText
                                      + (rowItem.modelData.health
                                         ? "  ·  健康 " + rowItem.modelData.health
                                         : "")

                                color: theme.textTertiary
                                font.pixelSize: theme.fs1
                                elide: Text.ElideRight
                            }
                        }

                        Item {
                            Layout.preferredWidth: 26
                            Layout.fillHeight: true

                            Text {
                                anchors.centerIn: parent
                                text: "☰"
                                color: theme.textTertiary
                                font.pixelSize: theme.fs3
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.OpenHandCursor
                                preventStealing: true

                                onPressed: {
                                    root.dragSource = rowItem.index
                                    root.dragTarget = rowItem.index
                                }

                                onPositionChanged: function(mouse) {
                                    if (!pressed)
                                        return

                                    var point = mapToItem(
                                                filesView.contentItem,
                                                mouse.x, mouse.y)

                                    var target = filesView.indexAt(
                                                Math.max(1, filesView.width / 2),
                                                point.y)

                                    if (target >= 0)
                                        root.dragTarget = target
                                }

                                onReleased: {
                                    var source = root.dragSource
                                    var target = root.dragTarget

                                    root.dragSource = -1
                                    root.dragTarget = -1

                                    if (source >= 0 && target >= 0)
                                        app.moveFile(source, target)
                                }

                                onCanceled: {
                                    root.dragSource = -1
                                    root.dragTarget = -1
                                }
                            }
                        }
                    }

                    ToolTip.visible: selectArea.containsMouse
                    ToolTip.delay: 650
                    ToolTip.text: modelData.path
                                  + (modelData.healthDetail
                                     ? "\n" + modelData.healthDetail : "")
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: app.files.length > 0

            Text {
                text: root.selectionCount > 0
                      ? "已选择 " + root.selectionCount + " 个文件"
                      : "拖动右侧手柄调整顺序"

                color: theme.textTertiary
                font.pixelSize: theme.fs2
            }

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "↩ 撤销上一步"
                enabled: !app.locked
                onClicked: app.undoLastFile()
            }
        }

        RowLayout {
            Layout.fillWidth: true

            CheckBox {
                implicitHeight: theme.ctlSm
                text: "快速模式（跳过预览）"
                checked: app.quickMode
                enabled: !app.locked

                onToggled: app.setQuickMode(checked)

                ToolTip.visible: hovered
                ToolTip.text: "跳过预览，使用已保存的默认参数"
            }

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "安装依赖"
                visible: app.missingDependencies.length > 0
                enabled: !app.locked
                onClicked: app.installDependencies()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 9

            Button {
                implicitHeight: theme.ctlLg
                id: runButton
                Layout.fillWidth: true
                Layout.preferredHeight: theme.ctlLg

                text: "▶ 开始处理  Ctrl+Enter"
                enabled: !app.locked && app.files.length > 0

                onClicked: root.startRequested()

                scale: down ? 0.97 : 1

                Behavior on scale {
                    NumberAnimation {
                        duration: 100
                        easing.type: Easing.OutCubic
                    }
                }

                background: Rectangle {
                    color: theme.accent
                    radius: theme.rad2
                    opacity: runButton.enabled ? 1 : 0.4
                }

                contentItem: Text {
                    text: runButton.text
                    color: theme.accentInk
                    font.pixelSize: theme.fs3
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }

            Button {
                implicitHeight: theme.ctlLg
                id: cancelButton
                Layout.preferredWidth: 105
                Layout.preferredHeight: theme.ctlLg

                text: "取消  Esc"
                enabled: app.locked
                         && app.state !== "cancelling"
                         && app.state !== "reporting"

                onClicked: app.cancel()

                background: Rectangle {
                    color: theme.bgRaised
                    radius: theme.rad2
                    border.color: theme.danger
                    opacity: cancelButton.enabled ? 1 : 0.4
                }

                contentItem: Text {
                    text: cancelButton.text
                    color: theme.danger
                    font.pixelSize: theme.fs3
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }
}
