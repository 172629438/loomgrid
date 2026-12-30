pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes
import "../../qml_kit"

Item {
    id: root

    property var api: app.input

    readonly property var rows: api.rows || []
    readonly property var stats: api.stats || ({})

    readonly property bool editable:
        !app.busy && !api.scanning

    property bool compactMode: theme.compact

    property string errorMessage: ""
    property string queueStatus: "待处理"

    property var selectedPaths: []

    property int anchorIndex: -1
    property string anchorPath: ""
    property string currentPath: ""
    property string contextPath: ""

    property var detailRow: null

    readonly property int dataRowHeight: theme.rowHeight

    readonly property int headerRowHeight: theme.headerRowHeight

    // 表头与所有数据行共用同一套列宽。
    readonly property int iconWidth: 32

    readonly property int scrollGutter: 16

    readonly property int tableContentWidth:
        Math.max(
            0,
            Math.floor(listFrame.width - 2 - scrollGutter)
        )

    readonly property bool showLocation:
        tableContentWidth >= 940

    readonly property int minimumNameWidth: 200
    readonly property int minimumLocationWidth: 160

    property int requestedNameWidth: -1
    property int requestedSizeWidth: 100
    property int requestedStatusWidth: 124

    readonly property int sizeWidth:
        Math.max(80, Math.min(200, requestedSizeWidth))

    readonly property int statusWidth:
        Math.max(96, Math.min(224, requestedStatusWidth))

    readonly property int flexibleWidth:
        Math.max(
            0,
            tableContentWidth
            - iconWidth
            - sizeWidth
            - statusWidth
        )

    readonly property int nameWidth: {
        if (!showLocation)
            return flexibleWidth

        const preferred = requestedNameWidth < 0
                          ? Math.round(flexibleWidth * 0.5)
                          : requestedNameWidth

        return Math.max(
            minimumNameWidth,
            Math.min(
                flexibleWidth - minimumLocationWidth,
                preferred
            )
        )
    }

    readonly property int locationWidth:
        showLocation
        ? Math.max(0, flexibleWidth - nameWidth)
        : 0

    readonly property int nameEnd:
        iconWidth + nameWidth

    readonly property int locationEnd:
        nameEnd + locationWidth

    readonly property int sizeEnd:
        locationEnd + sizeWidth

    signal addRequested()
    signal addFolderRequested()

    signal dismissErrorRequested()
    signal errorDetailsRequested()

    implicitWidth: 960
    implicitHeight: 320

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary

    // ============================================================
    // 文件线性图标
    // 使用矢量路径，不依赖图标字体、平台字形或外部图片。
    // ============================================================

    component FileGlyph: Item {
        id: glyph

        property color ink: theme.textTertiary
        property bool detailed: false

        implicitWidth: 18
        implicitHeight: 18

        Shape {
            width: 24
            height: 24

            transformOrigin: Item.TopLeft

            scale: Math.min(glyph.width, glyph.height) / 24

            ShapePath {
                strokeColor: glyph.ink
                fillColor: theme.transparent

                strokeWidth: 1.45

                capStyle: ShapePath.RoundCap
                joinStyle: ShapePath.RoundJoin

                PathSvg {
                    path: "M 5 2.5 L 14 2.5 L 20 8.5 "
                          + "L 20 21.5 L 5 21.5 Z "
                          + "M 14 2.5 L 14 8.5 L 20 8.5"
                }
            }

            ShapePath {
                strokeColor: glyph.ink
                fillColor: theme.transparent

                strokeWidth: 1.25

                capStyle: ShapePath.RoundCap
                joinStyle: ShapePath.RoundJoin

                PathSvg {
                    path: "M 8 12 L 17 12 "
                          + "M 8 15.5 L 17 15.5 "
                          + "M 8 19 L 14 19"
                }
            }
        }
    }

    // ============================================================
    // 复用表格文字单元格
    // ============================================================

    component TableCell: Text {
        property bool headerCell: false

        height: parent.height

        leftPadding: theme.sp2
        rightPadding: theme.sp2

        font.pixelSize: headerCell
                        ? theme.fTableHeader
                        : theme.fTable

        font.weight: headerCell
                     ? Font.DemiBold
                     : Font.Normal

        color: headerCell
               ? theme.textSecondary
               : theme.textPrimary

        textFormat: Text.PlainText

        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideMiddle

        maximumLineCount: 1
        wrapMode: Text.NoWrap

        clip: true
    }

    // ============================================================
    // 表头列宽拖柄
    //
    // 鼠标坐标映射到固定表头，防止拖柄移动后局部坐标反复跳变。
    // ============================================================

    component ColumnGrip: MouseArea {
        id: grip

        required property int sourceWidth

        property bool reversed: false

        property real pressPosition: 0
        property int pressWidth: 0

        signal resizeTo(int value)
        signal resetRequested()

        width: 9
        height: parent.height

        hoverEnabled: true

        acceptedButtons: Qt.LeftButton

        cursorShape: Qt.SplitHCursor

        preventStealing: true

        z: 5

        onPressed: function(mouse) {
            pressPosition = mapToItem(
                tableHeader,
                mouse.x,
                mouse.y
            ).x

            pressWidth = sourceWidth
        }

        onPositionChanged: function(mouse) {
            if (!pressed)
                return

            const currentPosition = mapToItem(
                tableHeader,
                mouse.x,
                mouse.y
            ).x

            const delta = currentPosition - pressPosition

            resizeTo(
                Math.round(
                    pressWidth + (reversed ? -delta : delta)
                )
            )
        }

        onDoubleClicked: resetRequested()

        Rectangle {
            anchors.centerIn: parent

            width: grip.pressed || grip.containsMouse ? 2 : 1

            height: parent.height
                    - (grip.pressed || grip.containsMouse ? 6 : 14)

            color: grip.pressed || grip.containsMouse
                   ? theme.accent
                   : theme.border
        }
    }

    // ============================================================
    // 列宽及选择操作
    // ============================================================

    function resetColumns() {
        requestedNameWidth = -1
        requestedSizeWidth = 100
        requestedStatusWidth = 124
    }

    function isSelected(path) {
        return selectedPaths.indexOf(path) >= 0
    }

    function indexForPath(path) {
        if (!path)
            return -1

        for (let i = 0; i < rows.length; ++i) {
            if (rows[i].path === path)
                return i
        }

        return -1
    }

    function clearSelection() {
        selectedPaths = []

        anchorIndex = -1
        anchorPath = ""
        currentPath = ""

        filesView.currentIndex = -1
    }

    function selectAll() {
        const paths = []

        for (let i = 0; i < rows.length; ++i)
            paths.push(rows[i].path)

        selectedPaths = paths

        if (paths.length === 0) {
            clearSelection()
            return
        }

        anchorIndex = 0
        anchorPath = paths[0]
        currentPath = paths[0]

        filesView.currentIndex = 0
        filesView.forceActiveFocus()

        filesView.positionViewAtIndex(
            0,
            ListView.Contain
        )
    }

    function focusIndex(index) {
        if (index < 0 || index >= rows.length)
            return

        currentPath = rows[index].path

        filesView.currentIndex = index
        filesView.forceActiveFocus()

        filesView.positionViewAtIndex(
            index,
            ListView.Contain
        )
    }

    function selectIndex(index, modifiers) {
        if (index < 0 || index >= rows.length)
            return

        const path = rows[index].path

        const ctrl =
            (modifiers & Qt.ControlModifier) !== 0

        const shift =
            (modifiers & Qt.ShiftModifier) !== 0

        let next = ctrl ? selectedPaths.slice() : []

        if (shift && anchorIndex >= 0) {
            const first = Math.min(anchorIndex, index)
            const last = Math.max(anchorIndex, index)

            const existing = new Set(next)

            for (let i = first; i <= last; ++i) {
                const candidate = rows[i].path

                if (!existing.has(candidate)) {
                    existing.add(candidate)
                    next.push(candidate)
                }
            }
        } else if (ctrl) {
            const found = next.indexOf(path)

            if (found >= 0)
                next.splice(found, 1)
            else
                next.push(path)

            anchorIndex = index
            anchorPath = path
        } else {
            next = [path]

            anchorIndex = index
            anchorPath = path
        }

        selectedPaths = next

        focusIndex(index)
    }

    function moveSelection(index, modifiers) {
        if (index < 0 || index >= rows.length)
            return

        const ctrl =
            (modifiers & Qt.ControlModifier) !== 0

        const shift =
            (modifiers & Qt.ShiftModifier) !== 0

        if (ctrl && !shift)
            focusIndex(index)
        else
            selectIndex(index, modifiers)
    }

    function reconcileSelection() {
        const positions = new Map()

        for (let i = 0; i < rows.length; ++i)
            positions.set(rows[i].path, i)

        const next = []

        for (let j = 0; j < selectedPaths.length; ++j) {
            const path = selectedPaths[j]

            if (positions.has(path))
                next.push(path)
        }

        selectedPaths = next

        if (positions.has(anchorPath)) {
            anchorIndex = positions.get(anchorPath)
        } else {
            anchorIndex = -1
            anchorPath = ""
        }

        if (positions.has(currentPath)) {
            filesView.currentIndex = positions.get(currentPath)
        } else if (next.length > 0) {
            currentPath = next[0]
            filesView.currentIndex = positions.get(currentPath)
        } else {
            currentPath = ""
            filesView.currentIndex = -1
        }

        if (contextPath && !positions.has(contextPath)) {
            contextPath = ""
            itemMenu.close()
        }

        if (detailRow && !positions.has(detailRow.path))
            detailsDialog.close()

        if (rows.length === 0)
            confirmClear.close()
    }

    function removeSelection() {
        if (!editable || selectedPaths.length === 0)
            return

        const paths = selectedPaths.slice()

        clearSelection()

        api.removeFiles(paths)
    }

    function requestClear() {
        if (!editable || rows.length === 0)
            return

        confirmClear.open()
    }

    function openItemMenu(item, point, index) {
        if (index < 0 || index >= rows.length)
            return

        contextPath = rows[index].path

        if (!isSelected(contextPath))
            selectIndex(index, Qt.NoModifier)
        else
            focusIndex(index)

        const pos = item.mapToItem(
            root,
            point.x,
            point.y
        )

        itemMenu.popup(pos.x, pos.y)
    }

    function showDetails(path) {
        const index = indexForPath(path)

        if (index < 0)
            return

        detailRow = rows[index]

        detailsDialog.open()
    }

    function openLocation(path) {
        if (indexForPath(path) >= 0)
            api.openLocation(path)
    }

    onRowsChanged: {
        Qt.callLater(root.reconcileSelection)
    }

    Connections {
        target: root.api

        function onChanged() {
            Qt.callLater(root.reconcileSelection)
        }
    }

    // ============================================================
    // 工作区
    // ============================================================

    ColumnLayout {
        anchors.fill: parent

        spacing: theme.sp2

        // --------------------------------------------------------
        // 工作区标题
        // --------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true

            Layout.preferredHeight: root.compactMode ? 22 : 26

            spacing: theme.sp2

            Text {
                text: "输入文件"

                color: theme.textPrimary

                font.pixelSize: theme.fSectionTitle
                font.weight: Font.DemiBold
            }

            Text {
                text: String(root.rows.length)

                color: theme.textSecondary

                font.pixelSize: theme.fControl
            }

            Item {
                Layout.fillWidth: true
            }

            Text {
                visible: root.selectedPaths.length > 0

                text: "已选 " + root.selectedPaths.length + " 个"

                color: theme.textSecondary

                font.pixelSize: theme.fControl
            }
        }

        // --------------------------------------------------------
        // 后台错误提示条
        //
        // 仅展示真实错误通知，不根据文件大小或扩展名推断失败原因。
        // --------------------------------------------------------

        Rectangle {
            id: errorBanner

            Layout.fillWidth: true
            Layout.preferredHeight: 40

            visible: root.errorMessage.length > 0

            color: theme.dangerBg
            radius: theme.radiusCtl

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: theme.sp3
                anchors.rightMargin: theme.sp2

                spacing: theme.sp2

                Rectangle {
                    Layout.preferredWidth: 3
                    Layout.preferredHeight: 18

                    radius: 1
                    color: theme.danger
                }

                Text {
                    id: errorSummary

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: root.errorMessage.replace(
                        /[\r\n]+/g,
                        " "
                    )

                    textFormat: Text.PlainText

                    color: theme.danger
                    font.pixelSize: theme.fControl

                    elide: Text.ElideRight
                    maximumLineCount: 1
                }

                LgButton {
                    text: "查看详情"

                    variant: "ghost"
                    size: "sm"

                    onClicked: root.errorDetailsRequested()
                }

                LgButton {
                    text: "关闭"

                    variant: "ghost"
                    size: "sm"

                    onClicked: root.dismissErrorRequested()
                }
            }
        }

        // --------------------------------------------------------
        // 表格外框
        // --------------------------------------------------------

        Rectangle {
            id: listFrame

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 100

            color: theme.surface

            // 面板顶部极轻的受光渐变：让表面像材质，不像平涂色块。
            gradient: Gradient {
                GradientStop { position: 0.0; color: theme.surfaceTop }
                GradientStop { position: 0.16; color: theme.surface }
                GradientStop { position: 1.0; color: theme.surface }
            }

            radius: theme.radiusWork

            border.width: 1
            border.color: theme.border

            clip: true

            // ----------------------------------------------------
            // 固定表头
            // ----------------------------------------------------

            Rectangle {
                id: tableHeader

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                anchors.leftMargin: 1
                anchors.rightMargin: 1
                anchors.topMargin: 1

                height: root.headerRowHeight

                color: theme.surfaceSubtle

                z: 2

                Row {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom

                    spacing: 0

                    Item {
                        width: root.iconWidth
                        height: parent.height
                    }

                    TableCell {
                        width: root.nameWidth

                        headerCell: true

                        text: "文件名"
                    }

                    TableCell {
                        visible: root.showLocation

                        width: root.locationWidth

                        headerCell: true

                        text: "所在位置"
                    }

                    TableCell {
                        width: root.sizeWidth

                        headerCell: true

                        text: "大小"

                        horizontalAlignment: Text.AlignRight

                        rightPadding: theme.sp3
                    }

                    TableCell {
                        width: root.statusWidth

                        headerCell: true

                        text: "状态"

                        leftPadding: theme.sp3
                    }
                }

                ColumnGrip {
                    visible: root.showLocation

                    x: root.nameEnd - width / 2

                    sourceWidth: root.nameWidth

                    onResizeTo: function(value) {
                        root.requestedNameWidth = Math.max(
                            root.minimumNameWidth,
                            Math.min(
                                root.flexibleWidth
                                - root.minimumLocationWidth,
                                value
                            )
                        )
                    }

                    onResetRequested: {
                        root.requestedNameWidth = -1
                    }
                }

                ColumnGrip {
                    x: root.locationEnd - width / 2

                    sourceWidth: root.sizeWidth

                    reversed: true

                    onResizeTo: function(value) {
                        if (root.showLocation
                                && root.requestedNameWidth < 0) {
                            root.requestedNameWidth = root.nameWidth
                        }

                        root.requestedSizeWidth = Math.max(
                            80,
                            Math.min(200, value)
                        )
                    }

                    onResetRequested: {
                        root.requestedSizeWidth = 100
                    }
                }

                ColumnGrip {
                    x: root.sizeEnd - width / 2

                    sourceWidth: root.statusWidth

                    reversed: true

                    onResizeTo: function(value) {
                        root.requestedStatusWidth = Math.max(
                            96,
                            Math.min(224, value)
                        )
                    }

                    onResetRequested: {
                        root.requestedStatusWidth = 124
                    }
                }

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom

                    height: 1
                    color: theme.border
                }
            }

            // ----------------------------------------------------
            // 表格内容区
            // ----------------------------------------------------

            Item {
                id: bodyArea

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: tableHeader.bottom
                anchors.bottom: parent.bottom

                anchors.leftMargin: 1
                anchors.rightMargin: 1
                anchors.bottomMargin: 1

                clip: true

                // 位于列表下层，负责空白区取消选择和右键菜单。
                MouseArea {
                    anchors.fill: parent

                    acceptedButtons:
                        Qt.LeftButton | Qt.RightButton

                    enabled: !root.api.scanning

                    onClicked: function(mouse) {
                        if (mouse.button === Qt.LeftButton) {
                            root.clearSelection()
                            filesView.forceActiveFocus()
                        } else {
                            const pos = mapToItem(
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

                    clip: true

                    visible: !root.api.scanning

                    model: root.rows

                    currentIndex: -1

                    activeFocusOnTab: true

                    keyNavigationEnabled: false

                    boundsBehavior: Flickable.StopAtBounds

                    spacing: 0

                    reuseItems: true

                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    Keys.onPressed: function(event) {
                        if (event.key === Qt.Key_Backspace) {
                            root.removeSelection()

                            event.accepted = true
                            return
                        }

                        // Delete 和 Ctrl+A 由菜单 Action 统一注册。
                        // 这里保留执行逻辑，兼容列表独立使用场景。
                        if (event.key === Qt.Key_Delete) {
                            root.removeSelection()

                            event.accepted = true
                            return
                        }

                        if (event.key === Qt.Key_A
                                && (event.modifiers
                                    & Qt.ControlModifier)) {
                            root.selectAll()

                            event.accepted = true
                            return
                        }

                        if (event.key === Qt.Key_Escape
                                && !app.busy) {
                            root.clearSelection()

                            event.accepted = true
                            return
                        }

                        if (event.key === Qt.Key_Space
                                && currentIndex >= 0) {
                            root.selectIndex(
                                currentIndex,
                                Qt.ControlModifier
                            )

                            event.accepted = true
                            return
                        }

                        if ((event.key === Qt.Key_Return
                                || event.key === Qt.Key_Enter)
                                && !(event.modifiers
                                     & Qt.ControlModifier)
                                && currentIndex >= 0) {
                            root.showDetails(
                                root.rows[currentIndex].path
                            )

                            event.accepted = true
                            return
                        }

                        if (count === 0)
                            return

                        let next = currentIndex

                        const pageSize = Math.max(
                            1,
                            Math.floor(
                                height / root.dataRowHeight
                            ) - 1
                        )

                        if (event.key === Qt.Key_Down) {
                            next = Math.min(
                                count - 1,
                                currentIndex + 1
                            )
                        } else if (event.key === Qt.Key_Up) {
                            next = Math.max(
                                0,
                                currentIndex - 1
                            )
                        } else if (event.key === Qt.Key_Home) {
                            next = 0
                        } else if (event.key === Qt.Key_End) {
                            next = count - 1
                        } else if (event.key === Qt.Key_PageDown) {
                            next = Math.min(
                                count - 1,
                                Math.max(0, currentIndex) + pageSize
                            )
                        } else if (event.key === Qt.Key_PageUp) {
                            next = Math.max(
                                0,
                                currentIndex - pageSize
                            )
                        } else {
                            return
                        }

                        root.moveSelection(
                            next,
                            event.modifiers
                        )

                        event.accepted = true
                    }

                    delegate: Rectangle {
                        id: fileDelegate

                        required property var modelData
                        required property int index

                        readonly property bool selected:
                            root.isSelected(modelData.path)

                        readonly property bool current:
                            filesView.currentIndex === index

                        readonly property bool focused:
                            current && filesView.activeFocus

                        width: filesView.width
                        height: root.dataRowHeight

                        color: {
                            if (selected) {
                                if (!filesView.activeFocus)
                                    return theme.selectionInactive

                                return rowMouse.containsMouse
                                       ? theme.selectionHover
                                       : theme.selection
                            }

                            return rowMouse.containsMouse
                                   ? theme.surfaceHover
                                   : theme.transparent
                        }

                        // 行 hover / 选中底色渐变（dur1），避免整行颜色硬切。
                        Behavior on color {
                            ColorAnimation { duration: theme.motionOn ? theme.dur1 : 0 }
                        }

                        border.width: focused ? 1 : 0
                        border.color: theme.focus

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
                            opacity: fileDelegate.selected ? 1 : 0

                            Behavior on opacity {
                                NumberAnimation {
                                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                    easing.type: Easing.OutCubic
                                }
                            }
                        }

                        Row {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.bottom: parent.bottom

                            spacing: 0

                            Item {
                                width: root.iconWidth
                                height: parent.height

                                FileGlyph {
                                    anchors.centerIn: parent

                                    width: 17
                                    height: 17

                                    ink: fileDelegate.selected
                                         ? theme.accent
                                         : theme.textSecondary
                                }
                            }

                            TableCell {
                                width: root.nameWidth

                                text: fileDelegate.modelData.name || ""

                                color: theme.textPrimary

                                font.weight: fileDelegate.selected
                                             ? Font.DemiBold
                                             : Font.Normal
                            }

                            TableCell {
                                visible: root.showLocation

                                width: root.locationWidth

                                text: fileDelegate.modelData.directory
                                      || ""

                                color: theme.textSecondary
                            }

                            TableCell {
                                width: root.sizeWidth

                                text: fileDelegate.modelData.size_text
                                      || "—"

                                color: theme.textSecondary

                                horizontalAlignment: Text.AlignRight

                                rightPadding: theme.sp3
                            }

                            TableCell {
                                width: root.statusWidth

                                // 后台没有逐文件状态字段。
                                // 这里明确使用批次状态，不冒充逐文件处理结果。
                                text: root.queueStatus

                                color: app.busy
                                       ? theme.accent
                                       : theme.textSecondary

                                leftPadding: theme.sp3

                                elide: Text.ElideRight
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
                                    root.openLocation(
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

                // ------------------------------------------------
                // 空态：不接管鼠标，不创建第二个拖放区域。
                // ------------------------------------------------

                Column {
                    id: emptyState

                    anchors.centerIn: parent

                    visible: root.rows.length === 0
                             && !root.api.scanning

                    spacing: bodyArea.height < 210
                             ? theme.sp1
                             : theme.sp2

                    FileGlyph {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        width: bodyArea.height < 210 ? 32 : 44
                        height: width

                        ink: theme.textTertiary
                    }

                    Item {
                        width: 1

                        height: bodyArea.height < 210
                                ? 0
                                : theme.sp1
                    }

                    Text {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        text: "添加负荷数据文件"

                        color: theme.textPrimary

                        font.pixelSize: theme.fDialogTitle
                        font.weight: Font.DemiBold
                    }

                    Text {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        text: "将 Excel、CSV 文件或文件夹拖到这里，\n"
                              + "或点击工具栏中的「添加文件」。"

                        color: theme.textSecondary

                        font.pixelSize: theme.fBody

                        horizontalAlignment: Text.AlignHCenter

                        lineHeight: 1.3
                    }

                    Item {
                        width: 1

                        height: bodyArea.height < 210
                                ? 0
                                : theme.sp1
                    }

                    Text {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        text: "支持 XLSX、XLS、XLSM、XLSB、CSV"

                        color: theme.textTertiary

                        font.pixelSize: theme.fCaption
                    }
                }

                // ------------------------------------------------
                // 文件扫描态
                // ------------------------------------------------

                Column {
                    id: scanningState

                    anchors.centerIn: parent

                    visible: !!root.api.scanning

                    spacing: theme.sp3

                    BusyIndicator {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        width: 32
                        height: 32

                        running: scanningState.visible
                    }

                    Text {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        text: "正在读取文件信息…"

                        color: theme.textSecondary

                        font.pixelSize: theme.fBody
                    }
                }
            }
        }
    }

    // ============================================================
    // 文件行右键菜单
    // ============================================================

    LgMenu {
        id: itemMenu

        parent: root

        LgMenuItem {
            text: "打开文件所在位置"

            enabled: root.contextPath.length > 0

            onTriggered: root.openLocation(root.contextPath)
        }

        LgMenuItem {
            text: "文件详情..."

            enabled: root.contextPath.length > 0

            onTriggered: root.showDetails(root.contextPath)
        }

        MenuSeparator {}

        LgMenuItem {
            text: "全选"

            enabled: root.rows.length > 0

            onTriggered: root.selectAll()
        }

        LgMenuItem {
            text: root.selectedPaths.length > 1
                  ? "移除选中的 "
                    + root.selectedPaths.length
                    + " 个文件"
                  : "从列表中移除"

            enabled: root.editable
                     && root.selectedPaths.length > 0

            onTriggered: root.removeSelection()
        }
    }

    // ============================================================
    // 空白区域右键菜单
    // ============================================================

    LgMenu {
        id: emptyMenu

        parent: root

        LgMenuItem {
            text: "添加文件..."

            enabled: root.editable

            onTriggered: root.addRequested()
        }

        LgMenuItem {
            text: "添加文件夹..."

            enabled: root.editable

            onTriggered: root.addFolderRequested()
        }

        MenuSeparator {}

        LgMenuItem {
            text: "全选"

            enabled: root.rows.length > 0

            onTriggered: root.selectAll()
        }

        LgMenuItem {
            text: "清空列表"

            enabled: root.editable && root.rows.length > 0

            onTriggered: root.requestClear()
        }
    }

    // ============================================================
    // 文件详情
    // ============================================================

    Dialog {
        id: detailsDialog
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true

        title: "文件详情"

        closePolicy: Popup.CloseOnEscape

        width: Math.min(
            520,
            parent.width - 48
        )

        padding: theme.sp4

        background: Rectangle {
            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: theme.sp3

            Text {
                Layout.fillWidth: true

                text: root.detailRow
                      ? root.detailRow.name || ""
                      : ""

                textFormat: Text.PlainText

                color: theme.textPrimary

                font.pixelSize: theme.fSectionTitle
                font.weight: Font.DemiBold

                wrapMode: Text.WrapAnywhere
            }

            Text {
                text: "完整路径"

                color: theme.textSecondary
                font.pixelSize: theme.fControl
            }

            ScrollView {
                Layout.fillWidth: true

                Layout.preferredHeight: Math.min(
                    128,
                    Math.max(
                        48,
                        detailPath.contentHeight + 16
                    )
                )

                contentWidth: availableWidth

                clip: true

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                TextArea {
                    id: detailPath

                    text: root.detailRow
                          ? root.detailRow.path || ""
                          : ""

                    textFormat: TextEdit.PlainText

                    color: theme.textPrimary

                    font.pixelSize: theme.fControl

                    readOnly: true
                    selectByMouse: true

                    wrapMode: TextEdit.WrapAnywhere

                    padding: theme.sp2

                    background: Rectangle {
                        color: theme.surfaceInput

                        radius: theme.radiusCtl

                        border.width: 1
                        border.color: theme.border
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp3

                Text {
                    text: "大小"

                    color: theme.textSecondary
                    font.pixelSize: theme.fControl
                }

                Text {
                    text: root.detailRow
                          ? root.detailRow.size_text || "—"
                          : "—"

                    color: theme.textPrimary
                    font.pixelSize: theme.fControl
                }

                Item {
                    Layout.fillWidth: true
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp2

                LgButton {
                    text: "打开所在位置"

                    variant: "secondary"

                    enabled: !!root.detailRow

                    onClicked: {
                        if (root.detailRow)
                            root.openLocation(root.detailRow.path)
                    }
                }

                LgButton {
                    text: "复制路径"

                    variant: "secondary"

                    onClicked: {
                        detailPath.selectAll()
                        detailPath.copy()
                        detailPath.deselect()
                    }
                }

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: "关闭"

                    variant: "primary"

                    onClicked: detailsDialog.close()
                }
            }
        }

        onClosed: root.detailRow = null
    }

    // ============================================================
    // 清空队列确认
    // ============================================================

    Dialog {
        id: confirmClear
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true

        closePolicy: Popup.CloseOnEscape

        width: Math.min(
            400,
            parent.width - 40
        )

        padding: theme.sp4

        background: Rectangle {
            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: theme.sp4

            Text {
                Layout.fillWidth: true

                text: "确认清空列表"

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold
            }

            Text {
                Layout.fillWidth: true

                text: "确定从列表中移除全部 "
                      + root.rows.length
                      + " 个文件？\n此操作不会删除磁盘上的原始文件。"

                color: theme.textSecondary

                font.pixelSize: theme.fBody

                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp2

                Item {
                    Layout.fillWidth: true
                }

                LgButton {
                    text: "取消"

                    variant: "secondary"

                    onClicked: confirmClear.close()
                }

                LgButton {
                    text: "清空"

                    variant: "danger"

                    enabled: root.editable && root.rows.length > 0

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
