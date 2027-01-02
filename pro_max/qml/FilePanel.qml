// REPLACE: pro_max/qml/FilePanel.qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

Rectangle {
    id: root

    color: theme.surface

    // 面板顶部极轻的受光渐变：让表面像材质，不像平涂色块。
    gradient: Gradient {
        GradientStop { position: 0.0; color: theme.surfaceTop }
        GradientStop { position: 0.16; color: theme.surface }
        GradientStop { position: 1.0; color: theme.surface }
    }

    clip: true

    // 保留原有请求信号，主操作已由 Main.qml 统一承载。
    signal addRequested()
    signal browseRequested()
    signal startRequested()

    property bool dense: false
    property bool narrow: false
    property bool stacked: false
    property bool interactionEnabled: !app.locked

    property var selectedPaths: []
    property int anchorIndex: -1
    property int dragSource: -1
    property int dragTarget: -1

    readonly property int selectionCount: selectedPaths.length

    // Main.qml 通过这些只读属性使用原 FilePanel 的 bridge 能力。
    readonly property bool quickMode: app.quickMode
    readonly property var recentDirs: app.recentDirs

    readonly property bool dependenciesMissing:
        app.missingDependencies.length > 0

    readonly property int panelInset: theme.workspacePadding   // A5.1 工作区边距 12/16
    readonly property int tableInset: dense ? 8 : 12
    readonly property int columnGap: dense ? 8 : 12

    readonly property int effectiveRowHeight: theme.rowHeight   // A5.1 表格行高 26/32

    readonly property int headerHeight: theme.headerRowHeight   // A5.1 表头高度 28/32

    readonly property int titleHeight:
        stacked ? 38 : dense ? 42 : 48

    readonly property int sizeColumnWidth:
        width >= 640 ? 104 : 84

    readonly property int statusColumnWidth:
        width >= 560 ? 92 : 76

    readonly property int healthColumnWidth: 78
    readonly property int handleColumnWidth: 24
    readonly property int scrollReserve: 12

    readonly property bool showSizeColumn:
        width >= 410

    readonly property bool showHealthColumn:
        !narrow && width >= 620 && fileStats.hasHealth

    readonly property var fileStats: buildFileStats(app.fileRows)

    // ------------------------------------------------------------
    // 文件统计
    // ------------------------------------------------------------

    // 原 bridge 提供的是已格式化的 sizeText。
    // 仅对可识别的数值与单位进行估算，不虚构精确字节数。
    function parseSizeText(value) {
        if (value === undefined || value === null)
            return -1

        var text = String(value).trim().replace(/,/g, "")

        var match = text.match(
                    /^(\d+(?:\.\d+)?)\s*(B|KB|MB|GB|TB|KiB|MiB|GiB|TiB|字节)$/i)

        if (!match)
            return -1

        var amount = Number(match[1])
        var unit = match[2].toUpperCase()

        if (!isFinite(amount))
            return -1

        var units = {
            "B": 1,
            "字节": 1,
            "KB": 1024,
            "KIB": 1024,
            "MB": 1024 * 1024,
            "MIB": 1024 * 1024,
            "GB": 1024 * 1024 * 1024,
            "GIB": 1024 * 1024 * 1024,
            "TB": 1024 * 1024 * 1024 * 1024,
            "TIB": 1024 * 1024 * 1024 * 1024
        }

        return units[unit] !== undefined
                ? amount * units[unit] : -1
    }

    function formatSize(bytes) {
        if (bytes < 0 || !isFinite(bytes))
            return ""

        if (bytes < 1024)
            return Math.round(bytes) + " B"

        var units = ["KB", "MB", "GB", "TB"]
        var index = 0
        var value = bytes / 1024

        while (value >= 1024 && index < units.length - 1) {
            value /= 1024
            ++index
        }

        return value.toFixed(1).replace(/\.0$/, "")
                + " " + units[index]
    }

    function hasHealthValue(row) {
        return row
                && row.health !== undefined
                && row.health !== null
                && String(row.health).length > 0
    }

    function buildFileStats(rows) {
        var result = {
            "success": 0,
            "warning": 0,
            "error": 0,
            "done": 0,
            "hasHealth": false,
            "sizeText": ""
        }

        if (!rows || !rows.length)
            return result

        var totalBytes = 0
        var knownSizes = 0

        for (var i = 0; i < rows.length; ++i) {
            var row = rows[i]

            if (!row)
                continue

            if (row.status === "success")
                ++result.success
            else if (row.status === "warning")
                ++result.warning
            else if (row.status === "error")
                ++result.error

            if (hasHealthValue(row))
                result.hasHealth = true

            var size = parseSizeText(row.sizeText)

            if (size >= 0) {
                totalBytes += size
                ++knownSizes
            }
        }

        result.done = result.success + result.warning + result.error

        if (knownSizes === rows.length)
            result.sizeText = qsTr("约 ") + formatSize(totalBytes)

        return result
    }

    // ------------------------------------------------------------
    // 对外操作
    // ------------------------------------------------------------

    function setQuickMode(value) {
        if (interactionEnabled && !app.locked)
            app.setQuickMode(value)
    }

    function undoLastOperation() {
        if (interactionEnabled && !app.locked)
            app.undoLastFile()
    }

    function selected(path) {
        return selectedPaths.indexOf(path) !== -1
    }

    function clearSelection() {
        selectedPaths = []
        anchorIndex = -1
    }

    function selectRow(index, modifiers) {
        if (!interactionEnabled || app.locked)
            return

        var paths = app.files

        if (index < 0 || index >= paths.length)
            return

        var result = selectedPaths.slice()
        var path = paths[index]

        if ((modifiers & Qt.ShiftModifier)
                && anchorIndex >= 0
                && anchorIndex < paths.length) {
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
        if (!interactionEnabled || app.locked)
            return

        selectedPaths = app.files.slice()
        anchorIndex = app.files.length ? 0 : -1

        if (app.files.length && filesView.currentIndex < 0)
            filesView.currentIndex = 0

        filesView.forceActiveFocus()
    }

    function selectFailures() {
        if (!interactionEnabled || app.locked)
            return

        var rows = app.fileRows
        var paths = []
        var first = -1

        for (var i = 0; i < rows.length; ++i) {
            if (rows[i].status === "error") {
                paths.push(rows[i].path)

                if (first < 0)
                    first = i
            }
        }

        if (first < 0)
            return

        selectedPaths = paths
        anchorIndex = first

        filesView.currentIndex = first
        filesView.forceActiveFocus()
        filesView.positionViewAtIndex(first, ListView.Contain)
    }

    function deleteSelection() {
        if (!interactionEnabled || app.locked)
            return

        if (selectedPaths.length)
            app.deleteFiles(selectedPaths.slice())
    }

    function navigate(delta, modifiers) {
        if (!interactionEnabled || app.locked || !app.files.length)
            return

        var current = filesView.currentIndex

        if (current < 0)
            current = delta > 0 ? -1 : 0

        var index = Math.max(
                    0,
                    Math.min(app.files.length - 1, current + delta))

        selectRow(index, modifiers)
        filesView.positionViewAtIndex(index, ListView.Contain)
    }

    function navigateTo(index, modifiers) {
        if (!app.files.length)
            return

        var target = Math.max(0, Math.min(app.files.length - 1, index))

        selectRow(target, modifiers)
        filesView.positionViewAtIndex(target, ListView.Contain)
    }

    // ------------------------------------------------------------
    // 行状态
    // ------------------------------------------------------------

    function statusText(status) {
        if (status === "success")
            return qsTr("成功")

        if (status === "warning")
            return qsTr("警告")

        if (status === "error")
            return qsTr("失败")

        return qsTr("待处理")
    }

    function statusColor(status) {
        if (status === "success")
            return theme.ok

        if (status === "warning")
            return theme.warn

        if (status === "error")
            return theme.danger

        return theme.textSecondary
    }

    function rowToolTip(row) {
        var parts = [String(row.path || "")]

        if (!showSizeColumn && row.sizeText)
            parts.push(qsTr("大小：") + row.sizeText)

        if (!showHealthColumn && hasHealthValue(row))
            parts.push(qsTr("健康评分：") + row.health)

        if (row.healthDetail)
            parts.push(String(row.healthDetail))

        return parts.join("\n")
    }

    // ------------------------------------------------------------
    // 排序
    // ------------------------------------------------------------

    function startReorder(index) {
        if (!interactionEnabled || app.locked)
            return

        dragSource = index
        dragTarget = index
    }

    function updateReorder(area, x, y) {
        if (dragSource < 0)
            return

        var point = area.mapToItem(filesView.contentItem, x, y)

        var target = filesView.indexAt(
                    Math.max(1, filesView.width / 2),
                    point.y)

        if (target >= 0)
            dragTarget = target
    }

    function finishReorder() {
        var source = dragSource
        var target = dragTarget

        dragSource = -1
        dragTarget = -1

        if (!interactionEnabled || app.locked)
            return

        if (source < 0 || target < 0 || source === target)
            return

        if (source >= app.files.length || target >= app.files.length)
            return

        app.moveFile(source, target)

        Qt.callLater(function() {
            if (target >= 0 && target < app.files.length) {
                filesView.currentIndex = target
                filesView.positionViewAtIndex(target, ListView.Contain)
            }
        })
    }

    function cancelReorder() {
        dragSource = -1
        dragTarget = -1
    }

    onInteractionEnabledChanged: {
        if (!interactionEnabled)
            cancelReorder()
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

            if (!paths.length) {
                root.anchorIndex = -1
                root.cancelReorder()
            }

            if (root.dragSource >= paths.length
                    || root.dragTarget >= paths.length) {
                root.cancelReorder()
            }

            if (filesView.currentIndex >= paths.length)
                filesView.currentIndex = paths.length - 1
        }
    }

    // ------------------------------------------------------------
    // 文件队列
    // ------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: root.panelInset
        anchors.rightMargin: root.panelInset
        anchors.bottomMargin: root.stacked ? 8 : root.panelInset

        spacing: 0

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: root.titleHeight
            Layout.minimumHeight: root.titleHeight
            Layout.maximumHeight: root.titleHeight

            spacing: 8

            Text {
                text: qsTr("输入文件")
                color: theme.textPrimary

                font.pixelSize: theme.fSectionTitle
                font.weight: Font.DemiBold
            }

            Text {
                text: String(app.files.length)
                color: theme.textSecondary
                font.pixelSize: theme.fBody
            }

            Item {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
            }

            Text {
                visible: root.selectionCount > 0

                text: qsTr("已选择 ") + root.selectionCount + qsTr(" 个")

                color: theme.textSecondary
                font.pixelSize: theme.fCaption
            }

            Text {
                visible: root.selectionCount === 0
                         && app.files.length > 0
                         && !root.narrow
                         && root.width >= 560

                text: qsTr("拖动行末手柄调整顺序")

                color: theme.textTertiary
                font.pixelSize: theme.fCaption
            }
        }

        Rectangle {
            id: tableFrame

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0
            Layout.minimumWidth: 0

            radius: theme.radiusWork
            color: theme.surface
            border.width: 1
            border.color: theme.border

            clip: true

            // 唯一的空队列导入说明。
            Item {
                anchors.fill: parent
                anchors.margins: 1

                visible: app.files.length === 0

                Column {
                    id: emptyContent

                    anchors.centerIn: parent

                    width: Math.max(0, parent.width - 32)
                    spacing: 10

                    Text {
                        width: parent.width

                        visible: tableFrame.height >= 90

                        text: qsTr("拖放 Excel 或 CSV 文件到此处")

                        color: theme.textPrimary
                        font.pixelSize: theme.fBodyStrong
                        font.weight: Font.DemiBold

                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }

                    Text {
                        width: parent.width

                        visible: tableFrame.height >= 160

                        text: qsTr("也可以添加文件夹，批量导入负荷数据。")

                        color: theme.textSecondary
                        font.pixelSize: theme.fCaption

                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }

                    Button {
                        Accessible.name: String(text || "").replace(/&/g, "")
                        id: emptyAddButton

                        anchors.horizontalCenter: parent.horizontalCenter

                        text: qsTr("添加文件")

                        implicitWidth: Math.ceil(contentItem.implicitWidth) + 32
                        implicitHeight: theme.controlHeight

                        enabled: root.interactionEnabled && !app.locked
                        hoverEnabled: true

                        font.pixelSize: theme.fControl

                        onClicked: root.addRequested()

                        background: Rectangle {
                            radius: theme.radiusCtl

                            color: !emptyAddButton.enabled
                                   ? theme.disabledBg
                                   : emptyAddButton.down
                                     ? theme.surfacePressed
                                     : emptyAddButton.hovered
                                       ? theme.surfaceHover : theme.surfaceRaised

                            border.width: emptyAddButton.visualFocus ? 2 : 1

                            border.color: emptyAddButton.visualFocus
                                          ? theme.focus : theme.border
                        }

                        contentItem: Text {
                            text: emptyAddButton.text
                            font: emptyAddButton.font

                            color: emptyAddButton.enabled
                                   ? theme.accent : theme.textDisabled

                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                visible: app.files.length > 0
                spacing: 0

                // 固定表头，列宽与数据行共用同一组度量。
                Rectangle {
                    Layout.fillWidth: true
                    Layout.minimumHeight: root.headerHeight
                    Layout.preferredHeight: root.headerHeight
                    Layout.maximumHeight: root.headerHeight

                    color: theme.surfaceSubtle

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: root.tableInset
                        anchors.rightMargin: root.tableInset + root.scrollReserve

                        spacing: root.columnGap

                        Text {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0

                            text: qsTr("文件名")
                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            elide: Text.ElideRight
                        }

                        Text {
                            Layout.preferredWidth: root.sizeColumnWidth
                            Layout.minimumWidth: root.sizeColumnWidth
                            Layout.maximumWidth: root.sizeColumnWidth

                            visible: root.showSizeColumn

                            text: qsTr("大小")
                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            horizontalAlignment: Text.AlignRight
                        }

                        Text {
                            Layout.preferredWidth: root.healthColumnWidth
                            Layout.minimumWidth: root.healthColumnWidth
                            Layout.maximumWidth: root.healthColumnWidth

                            visible: root.showHealthColumn

                            text: qsTr("健康评分")
                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            horizontalAlignment: Text.AlignHCenter
                        }

                        Text {
                            Layout.preferredWidth: root.statusColumnWidth
                            Layout.minimumWidth: root.statusColumnWidth
                            Layout.maximumWidth: root.statusColumnWidth

                            text: qsTr("状态")
                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            horizontalAlignment: Text.AlignHCenter
                        }

                        Item {
                            Layout.preferredWidth: root.handleColumnWidth
                            Layout.minimumWidth: root.handleColumnWidth
                            Layout.maximumWidth: root.handleColumnWidth
                        }
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom

                        height: 1
                        color: theme.borderSubtle
                    }
                }

                ListView {
                    id: filesView

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0
                    Layout.minimumWidth: 0

                    model: app.fileRows

                    clip: true
                    focus: true

                    spacing: 0

                    keyNavigationEnabled: false
                    boundsBehavior: Flickable.StopAtBounds

                    // 保留滚动能力，即使任务运行时也可核对文件队列。
                    interactive: root.dragSource < 0

                    Accessible.name: qsTr("输入文件列表")

                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    Keys.onPressed: function(event) {
                        if (!root.interactionEnabled || app.locked)
                            return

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
                        } else if (event.key === Qt.Key_Home) {
                            root.navigateTo(0, event.modifiers)
                            event.accepted = true
                        } else if (event.key === Qt.Key_End) {
                            root.navigateTo(app.files.length - 1, event.modifiers)
                            event.accepted = true
                        } else if (event.key === Qt.Key_PageUp) {
                            var up = Math.max(
                                        1,
                                        Math.floor(height / root.effectiveRowHeight))

                            root.navigate(-up, event.modifiers)
                            event.accepted = true
                        } else if (event.key === Qt.Key_PageDown) {
                            var down = Math.max(
                                        1,
                                        Math.floor(height / root.effectiveRowHeight))

                            root.navigate(down, event.modifiers)
                            event.accepted = true
                        } else if (event.key === Qt.Key_Space) {
                            if (currentIndex >= 0)
                                root.selectRow(currentIndex, Qt.ControlModifier)

                            event.accepted = true
                        } else if (event.key === Qt.Key_Escape) {
                            root.clearSelection()
                            event.accepted = true
                        }
                    }

                    delegate: Rectangle {
                        id: rowItem

                        required property int index
                        required property var modelData

                        readonly property bool isSelected:
                            root.selected(modelData.path)

                        readonly property bool isCurrent:
                            filesView.currentIndex === index
                            && filesView.activeFocus

                        readonly property bool isDragTarget:
                            root.dragTarget === index
                            && root.dragSource !== index

                        readonly property bool rowHovered:
                            selectArea.containsMouse || dragHandle.containsMouse

                        width: filesView.width
                        height: root.effectiveRowHeight

                        color: {
                            if (isDragTarget)
                                return theme.selectionHover

                            if (isSelected) {
                                if (!filesView.activeFocus)
                                    return theme.selectionInactive

                                return rowHovered
                                        ? theme.selectionHover : theme.selection
                            }

                            return rowHovered
                                    ? theme.surfaceHover : theme.transparent
                        }

                        // 行 hover / 选中底色渐变（dur1），拖拽目标也平滑切换。
                        Behavior on color {
                            ColorAnimation { duration: theme.motionOn ? theme.dur1 : 0 }
                        }

                        // 选中行左侧内嵌轨：颜色/宽度随配色，像镶嵌进面板的金属条。
                        Rectangle {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.bottom: parent.bottom
                            anchors.leftMargin: 1
                            anchors.topMargin: 5
                            anchors.bottomMargin: 5

                            width: theme.selectionRailWidth
                            radius: width / 2
                            color: theme.selectionRail
                            visible: opacity > 0.01
                            opacity: rowItem.isSelected ? 1 : 0

                            Behavior on opacity {
                                NumberAnimation {
                                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                    easing.type: Easing.OutCubic
                                }
                            }
                        }

                        Accessible.role: Accessible.ListItem
                        Accessible.name: String(modelData.name)

                        Accessible.description:
                            String(modelData.path)
                            + "，" + root.statusText(modelData.status)

                        MouseArea {
                            id: selectArea

                            anchors.fill: parent
                            anchors.rightMargin: root.scrollReserve

                            hoverEnabled: true

                            acceptedButtons: Qt.LeftButton | Qt.RightButton

                            onClicked: function(mouse) {
                                if (!root.interactionEnabled || app.locked)
                                    return

                                if (mouse.button === Qt.RightButton) {
                                    if (!rowItem.isSelected)
                                        root.selectRow(rowItem.index, Qt.NoModifier)

                                    rowMenu.popup(
                                                selectArea,
                                                mouse.x,
                                                mouse.y)
                                    return
                                }

                                root.selectRow(rowItem.index, mouse.modifiers)
                            }

                            LgMenu {
                                id: rowMenu

                                LgMenuItem {
                                    text: qsTr("移除选中")

                                    enabled: root.interactionEnabled
                                             && !app.locked
                                             && root.selectionCount > 0

                                    onTriggered: root.deleteSelection()
                                }

                                LgMenuItem {
                                    text: qsTr("全选")

                                    enabled: root.interactionEnabled
                                             && !app.locked
                                             && app.files.length > 0

                                    onTriggered: root.selectAll()
                                }

                                MenuSeparator {}

                                LgMenuItem {
                                    text: qsTr("撤销上一步")

                                    enabled: root.interactionEnabled
                                             && !app.locked

                                    onTriggered: root.undoLastOperation()
                                }
                            }
                        }

                        Rectangle {
                            visible: rowItem.isSelected

                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter

                            width: 3
                            height: Math.max(12, parent.height - 10)

                            radius: 1
                            color: theme.accent
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: root.tableInset
                            anchors.rightMargin: root.tableInset + root.scrollReserve

                            spacing: root.columnGap

                            Text {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                text: rowItem.modelData.name
                                textFormat: Text.PlainText

                                color: theme.textPrimary
                                font.pixelSize: theme.fTable

                                elide: Text.ElideMiddle
                                maximumLineCount: 1
                            }

                            Text {
                                Layout.preferredWidth: root.sizeColumnWidth
                                Layout.minimumWidth: root.sizeColumnWidth
                                Layout.maximumWidth: root.sizeColumnWidth

                                visible: root.showSizeColumn

                                text: rowItem.modelData.sizeText || "—"
                                textFormat: Text.PlainText

                                color: theme.textSecondary
                                font.pixelSize: theme.fTable

                                horizontalAlignment: Text.AlignRight
                                elide: Text.ElideRight
                                maximumLineCount: 1
                            }

                            Text {
                                Layout.preferredWidth: root.healthColumnWidth
                                Layout.minimumWidth: root.healthColumnWidth
                                Layout.maximumWidth: root.healthColumnWidth

                                visible: root.showHealthColumn

                                text: root.hasHealthValue(rowItem.modelData)
                                      ? String(rowItem.modelData.health) : "—"

                                textFormat: Text.PlainText

                                color: root.hasHealthValue(rowItem.modelData)
                                       ? theme.textPrimary : theme.textTertiary

                                font.pixelSize: theme.fTable

                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                maximumLineCount: 1
                            }

                            Text {
                                Layout.preferredWidth: root.statusColumnWidth
                                Layout.minimumWidth: root.statusColumnWidth
                                Layout.maximumWidth: root.statusColumnWidth

                                text: root.statusText(rowItem.modelData.status)
                                color: root.statusColor(rowItem.modelData.status)

                                font.pixelSize: theme.fTable

                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                maximumLineCount: 1
                            }

                            Item {
                                Layout.preferredWidth: root.handleColumnWidth
                                Layout.minimumWidth: root.handleColumnWidth
                                Layout.maximumWidth: root.handleColumnWidth

                                Layout.fillHeight: true

                                // 使用几何图形绘制手柄，不依赖特殊图标字体。
                                Grid {
                                    anchors.centerIn: parent

                                    columns: 2
                                    columnSpacing: 3
                                    rowSpacing: 3

                                    Repeater {
                                        model: 6

                                        Rectangle {
                                            width: 2
                                            height: 2
                                            radius: 1

                                            color: dragHandle.containsMouse
                                                   || dragHandle.pressed
                                                   ? theme.textSecondary
                                                   : theme.textTertiary
                                        }
                                    }
                                }

                                MouseArea {
                                    id: dragHandle

                                    anchors.fill: parent

                                    enabled: root.interactionEnabled
                                             && !app.locked

                                    hoverEnabled: true
                                    preventStealing: true

                                    cursorShape: pressed
                                                 ? Qt.ClosedHandCursor
                                                 : Qt.OpenHandCursor

                                    onPressed: root.startReorder(rowItem.index)

                                    onPositionChanged: function(mouse) {
                                        if (pressed)
                                            root.updateReorder(
                                                        dragHandle,
                                                        mouse.x,
                                                        mouse.y)
                                    }

                                    onReleased: root.finishReorder()
                                    onCanceled: root.cancelReorder()

                                    ToolTip.visible: containsMouse && !pressed
                                    ToolTip.delay: 650
                                    ToolTip.text: qsTr("拖动调整文件顺序")
                                }
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            visible: !rowItem.isSelected
                                     && !rowItem.isDragTarget

                            color: theme.borderSubtle
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right

                            y: root.dragSource < rowItem.index
                               ? parent.height - height : 0

                            height: 2
                            visible: rowItem.isDragTarget

                            color: theme.accent
                        }

                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: 1

                            visible: rowItem.isCurrent
                                     && !rowItem.isSelected
                                     && root.interactionEnabled

                            color: theme.transparent
                            border.color: theme.focus
                            border.width: 1
                            radius: theme.radiusCtl
                        }

                        ToolTip.visible: selectArea.containsMouse
                                         && !dragHandle.containsMouse
                                         && root.dragSource < 0

                        ToolTip.delay: 650
                        ToolTip.text: root.rowToolTip(modelData)
                    }
                }
            }
        }
    }
}
