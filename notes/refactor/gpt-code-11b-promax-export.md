### 文件: pro_max/qml/ExportConfirmDialog.qml

```qml
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs

RunPanelWindow {
    id: root

    title: "生成确认清单"

    minimumWidth: 900
    minimumHeight: 560
    defaultWidth: 1100
    defaultHeight: 700

    readonly property var stats: api.stats

    // 表格几何。表头、数据行和浮动编辑器共用同一套列坐标。
    readonly property int rowHeight: 32
    readonly property int editorHeight: 28
    readonly property int headerHeight: 36
    readonly property int controlHeight: 32

    readonly property int checkWidth: 60
    readonly property int assetWidth: 145
    readonly property int monthWidth: 104
    readonly property int multWidth: 120
    readonly property int billWidth: 120
    readonly property int highlightWidth: 62

    readonly property int multX:
        checkWidth + assetWidth + monthWidth

    readonly property int billX:
        multX + multWidth

    readonly property int fixedColumnsWidth:
        billX + billWidth + highlightWidth

    readonly property int checkedCount:
        Number(stats.checked || 0)

    readonly property int overwriteCount:
        Number(stats.overwrite || 0)

    readonly property int customMultCount:
        Number(stats.customMult || 0)

    readonly property int customBillCount:
        Number(stats.customBill || 0)

    readonly property bool hasOverwrite:
        checkedCount > 0 && overwriteCount > 0

    readonly property bool hasCustom:
        customMultCount > 0 || customBillCount > 0

    readonly property string customSummary: {
        let parts = []

        if (customMultCount > 0)
            parts.push("自定义倍率 " + customMultCount + " 项")

        if (customBillCount > 0)
            parts.push("自定义容量 " + customBillCount + " 项")

        return parts.join(" · ")
    }

    property string editMode: ""
    property bool noticePending: false

    function requireMarked() {
        if (api.markedCount > 0)
            return true

        inform("提示", "请先选中要修改的行")
        return false
    }

    function beginBatch(mode) {
        exportPage.finishEdit(true, false)

        if (noticePending || !requireMarked())
            return

        editMode = mode

        batchInput.text = mode === "mult"
                        ? Number(api.globalMultiplier).toFixed(2)
                        : ""

        batchDialog.open()
    }

    function beginReset() {
        exportPage.finishEdit(true, false)

        if (noticePending || !requireMarked())
            return

        resetDialog.open()
    }

    function beginBrowse() {
        exportPage.finishEdit(true, false)

        if (noticePending)
            return

        folderPicker.currentFolder = api.folderUrl()
        folderPicker.open()
    }

    function beginNewFolder() {
        exportPage.finishEdit(true, false)

        if (noticePending)
            return

        folderName.text = "子目录"
        folderDialog.open()
    }

    function confirmExport() {
        exportPage.finishEdit(true, false)

        if (noticePending || checkedCount <= 0)
            return

        api.confirm()
    }

    function backToPreview() {
        exportPage.finishEdit(true, false)

        if (!noticePending)
            api.returnPreview()
    }

    onStarting: {
        editMode = ""
        noticePending = false
        exportPage.start()
    }

    onStopping: {
        exportPage.stop()

        batchDialog.close()
        resetDialog.close()
        folderDialog.close()
        folderPicker.close()

        noticePending = false
    }

    onNoticeAcknowledged: {
        noticePending = false
    }

    Connections {
        target: root.api

        function onChanged() {
            exportPage.syncDirectory(false)
        }

        // 提示框的显示仍由 RunPanelWindow 负责。
        // 编辑提交触发后端校验提示时，不继续执行后续生成或跳格。
        function onNotice(title, message) {
            root.noticePending = true
        }
    }

    // ------------------------------------------------------------------
    // 页面基础控件
    // ------------------------------------------------------------------

    component ActionButton: Button {
        implicitHeight: root.controlHeight

        leftPadding: 14
        rightPadding: 14
        topPadding: 4
        bottomPadding: 4

        focusPolicy: Qt.StrongFocus

        onPressed: forceActiveFocus()
    }

    component HeaderCell: Label {
        property bool numeric: false
        property bool centered: false

        height: root.headerHeight

        leftPadding: centered ? 0 : 10
        rightPadding: centered ? 0 : 10

        color: root.muted
        font.pixelSize: root.smallSize
        font.weight: Font.DemiBold

        horizontalAlignment: centered
                             ? Text.AlignHCenter
                             : numeric
                               ? Text.AlignRight
                               : Text.AlignLeft

        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideRight
        textFormat: Text.PlainText
    }

    component GridCheckBox: CheckBox {
        width: 28
        height: 28

        padding: 0
        spacing: 0

        anchors.centerIn: parent

        // 表格自身管理键盘导航，避免 Tab 被逐行复选框截获。
        focusPolicy: Qt.NoFocus
        hoverEnabled: true
    }

    component GridCell: Item {
        id: cell

        required property string value

        property string field: ""
        property string hint: value

        property bool customValue: false
        property bool currentCell: false
        property bool beingEdited: false

        readonly property bool numeric:
            field === "mult" || field === "bill"

        readonly property string displayValue:
            field === "bill" && value.trim().length === 0
            ? "—"
            : value

        signal picked(int modifiers)
        signal editRequested()

        height: root.rowHeight

        Rectangle {
            anchors.fill: parent
            anchors.margins: 2

            radius: Math.min(root.radius, 4)

            visible: cell.numeric
                     && !cell.beingEdited
                     && (cell.currentCell || cellMouse.containsMouse)

            color: cellMouse.containsMouse
                   ? root.accentWash
                   : "transparent"

            border.width: cell.currentCell ? 1 : 0
            border.color: root.accent
        }

        // 自定义状态只在对应数字左侧显示标记，不改变整行背景。
        Rectangle {
            visible: cell.numeric
                     && cell.customValue
                     && !cell.beingEdited

            width: 6
            height: 6
            radius: 3

            anchors.left: parent.left
            anchors.leftMargin: 9
            anchors.verticalCenter: parent.verticalCenter

            color: root.accent
        }

        Label {
            anchors.fill: parent

            leftPadding: cell.numeric && cell.customValue ? 21 : 10
            rightPadding: 10

            visible: !cell.beingEdited

            text: cell.displayValue
            textFormat: Text.PlainText

            color: cell.field === "bill"
                   && cell.displayValue === "—"
                   ? root.muted
                   : root.ink

            horizontalAlignment: cell.numeric
                                 ? Text.AlignRight
                                 : Text.AlignLeft

            verticalAlignment: Text.AlignVCenter

            elide: cell.numeric
                   ? Text.ElideLeft
                   : Text.ElideRight
        }

        MouseArea {
            id: cellMouse

            anchors.fill: parent

            enabled: !cell.beingEdited
            hoverEnabled: true

            cursorShape: cell.numeric
                         ? Qt.IBeamCursor
                         : Qt.ArrowCursor

            onClicked: function(mouse) {
                cell.picked(mouse.modifiers)
            }

            onDoubleClicked: function(mouse) {
                if (cell.numeric
                        && !(mouse.modifiers & Qt.ControlModifier)
                        && !(mouse.modifiers & Qt.ShiftModifier)) {
                    cell.editRequested()
                }
            }
        }

        ToolTip.visible: cellMouse.containsMouse
                         && !cell.beingEdited
                         && cell.hint.length > 0

        ToolTip.text: cell.hint
        ToolTip.delay: 500
    }

    // ------------------------------------------------------------------
    // ExportConfirmPage
    //
    // 当前文件内定义完整页面，保持 RunPanelWindow 的生命周期与 api 契约。
    // 表格只有一个浮动 TextField，普通单元格不实例化输入框。
    // ------------------------------------------------------------------

    component ExportConfirmPage: ColumnLayout {
        id: page

        spacing: 12

        property string currentField: "mult"

        readonly property int scrollGutter:
            Math.max(16, Math.ceil(tableScrollBar.implicitWidth))

        readonly property bool editing:
            cellEditor.editing

        // --------------------------------------------------------------
        // 页面生命周期
        // --------------------------------------------------------------

        function start() {
            finishEdit(false, false)

            currentField = "mult"

            syncDirectory(true)

            list.forceLayout()
            list.currentIndex = list.count > 0 ? 0 : -1
            list.positionViewAtBeginning()
        }

        function stop() {
            finishEdit(false, false)

            selectionMenu.close()
            folderMenu.close()
        }

        function syncDirectory(force) {
            if ((force || !directory.activeFocus)
                    && directory.text !== root.api.outputDir) {
                directory.text = root.api.outputDir
            }
        }

        // --------------------------------------------------------------
        // 行定位和单元格导航
        // --------------------------------------------------------------

        function focusCell(index, field) {
            if (index < 0 || index >= list.count)
                return false

            if (field === "mult" || field === "bill")
                currentField = field

            list.currentIndex = index
            list.positionViewAtIndex(index, ListView.Contain)
            list.forceLayout()
            list.forceActiveFocus()

            return list.currentItem !== null
                    && list.currentItem !== undefined
        }

        function pickCell(index, groupIndex, field, modifiers) {
            const modified = Boolean(
                modifiers & (Qt.ControlModifier | Qt.ShiftModifier)
            )

            const numeric = field === "mult" || field === "bill"

            finishEdit(true, false)

            if (root.noticePending || !root.panelActive)
                return

            // 普通文本列负责行选择。
            // 数字列上的 Ctrl / Shift 单击同样执行行多选。
            if (!numeric || modified) {
                root.api.mark(groupIndex, modifiers)
                list.forceLayout()
            }

            if (!focusCell(index, numeric ? field : currentField))
                return

            if (!numeric || modified)
                return

            // 提交上一格时，过滤模型可能已改变，不能把编辑落到其他行。
            if (list.currentItem.entry.groupIndex !== groupIndex)
                return

            beginEdit("")
        }

        function requestEdit(index, groupIndex, field) {
            if (cellEditor.editing
                    && cellEditor.groupIndex === groupIndex
                    && cellEditor.field === field) {
                cellEditor.forceActiveFocus()
                cellEditor.selectAll()
                return
            }

            finishEdit(true, false)

            if (root.noticePending || !root.panelActive)
                return

            if (!focusCell(index, field))
                return

            if (list.currentItem.entry.groupIndex !== groupIndex)
                return

            beginEdit("")
        }

        function toggleChecked(index, groupIndex, checked) {
            finishEdit(true, false)

            if (root.noticePending || !root.panelActive)
                return

            focusCell(index, currentField)
            root.api.setChecked(groupIndex, checked)
        }

        function toggleHighlight(index, groupIndex, checked) {
            finishEdit(true, false)

            if (root.noticePending || !root.panelActive)
                return

            focusCell(index, currentField)
            root.api.setHighlight(groupIndex, checked)
        }

        function moveRow(delta, modifiers) {
            if (list.count <= 0)
                return

            let index = list.currentIndex

            if (index < 0)
                index = 0
            else
                index = Math.max(0, Math.min(list.count - 1, index + delta))

            if (!focusCell(index, currentField))
                return

            const groupIndex = list.currentItem.entry.groupIndex

            // Ctrl + 上下只移动键盘焦点，不破坏已有多选。
            if (!(modifiers & Qt.ControlModifier)
                    || (modifiers & Qt.ShiftModifier)) {
                root.api.mark(groupIndex, modifiers)
            }
        }

        function handleTableKey(event) {
            if (cellEditor.editing
                    || root.noticePending
                    || list.count <= 0) {
                return false
            }

            const key = event.key

            if (key === Qt.Key_Up || key === Qt.Key_Down) {
                moveRow(key === Qt.Key_Up ? -1 : 1, event.modifiers)
                return true
            }

            if (key === Qt.Key_Left || key === Qt.Key_Right) {
                const index = Math.max(0, list.currentIndex)

                focusCell(
                    index,
                    key === Qt.Key_Left ? "mult" : "bill"
                )

                return true
            }

            if (key === Qt.Key_Home || key === Qt.Key_End) {
                focusCell(
                    key === Qt.Key_Home ? 0 : list.count - 1,
                    currentField
                )

                return true
            }

            if (list.currentIndex < 0)
                focusCell(0, currentField)

            if (!list.currentItem)
                return false

            if (key === Qt.Key_F2
                    || key === Qt.Key_Return
                    || key === Qt.Key_Enter) {
                beginEdit("")
                return true
            }

            if (key === Qt.Key_Space) {
                const entry = list.currentItem.entry

                root.api.setChecked(
                    entry.groupIndex,
                    !entry.checked
                )

                return true
            }

            if (event.modifiers
                    & (Qt.ControlModifier
                       | Qt.AltModifier
                       | Qt.MetaModifier)) {
                return false
            }

            // 主键盘和数字小键盘都可直接覆盖输入。
            if (/^[0-9]$/.test(event.text)) {
                beginEdit(event.text)
                return true
            }

            if (event.text === "." || event.text === "。") {
                beginEdit("0.")
                return true
            }

            if (event.text === "-" || event.text === "+") {
                beginEdit(event.text)
                return true
            }

            return false
        }

        // --------------------------------------------------------------
        // 单元格编辑
        //
        // 草稿、字段名和 groupIndex 都保存在页面级编辑器中。
        // 即使 ListView 释放 delegate，也不会丢失提交目标。
        // --------------------------------------------------------------

        function beginEdit(seed) {
            if (!root.panelActive
                    || root.noticePending
                    || list.count <= 0) {
                return
            }

            if (cellEditor.editing)
                finishEdit(true, false)

            if (root.noticePending)
                return

            const index = Math.max(0, list.currentIndex)

            if (!focusCell(index, currentField))
                return

            const entry = list.currentItem.entry

            let shown = currentField === "mult"
                        ? entry.multText
                        : entry.billText

            if (shown === undefined || shown === null)
                shown = ""

            shown = String(shown)

            // 容量为空时使用展示占位符，不能把占位符提交给后端。
            if (currentField === "bill" && shown.trim() === "—")
                shown = ""

            cellEditor.rowIndex = index
            cellEditor.groupIndex = entry.groupIndex
            cellEditor.field = currentField
            cellEditor.originalText = shown

            cellEditor.text = seed.length > 0 ? seed : shown
            cellEditor.dirty = seed.length > 0
            cellEditor.editing = true

            cellEditor.forceActiveFocus()

            if (seed.length > 0)
                cellEditor.cursorPosition = cellEditor.text.length
            else
                cellEditor.selectAll()
        }

        function finishEdit(save, restoreFocus) {
            if (!cellEditor.editing)
                return

            // api.edit() 可能同步刷新模型，因此必须先保存所有必要信息。
            const groupIndex = cellEditor.groupIndex
            const field = cellEditor.field
            const draft = cellEditor.text

            const shouldSave = save
                               && root.panelActive
                               && cellEditor.dirty
                               && draft !== cellEditor.originalText

            // 先结束编辑态，避免失焦回调造成重复提交。
            cellEditor.editing = false
            cellEditor.dirty = false
            cellEditor.focus = false

            if (restoreFocus && root.panelActive)
                list.forceActiveFocus()

            if (shouldSave)
                root.api.edit(groupIndex, field, draft)
        }

        function advanceEditor(backwards) {
            if (!cellEditor.editing)
                return

            const oldIndex = cellEditor.rowIndex
            const oldField = cellEditor.field
            const oldCount = list.count

            finishEdit(true, true)

            if (root.noticePending || !root.panelActive)
                return

            list.forceLayout()

            if (list.count <= 0)
                return

            let nextIndex = oldIndex
            let nextField = oldField

            // 仅显示自定义项时，提交可能导致当前行离开过滤结果。
            if (list.count < oldCount) {
                if (backwards) {
                    nextIndex = oldIndex - 1
                    nextField = "bill"
                } else {
                    nextIndex = oldIndex
                    nextField = "mult"
                }
            } else if (backwards) {
                if (oldField === "bill") {
                    nextField = "mult"
                } else {
                    nextIndex -= 1
                    nextField = "bill"
                }
            } else {
                if (oldField === "mult") {
                    nextField = "bill"
                } else {
                    nextIndex += 1
                    nextField = "mult"
                }
            }

            // 到达表格边界后正常离开表格，不形成键盘焦点陷阱。
            if (nextIndex < 0 || nextIndex >= list.count) {
                const target = list.nextItemInFocusChain(!backwards)

                if (target) {
                    target.forceActiveFocus(
                        backwards ? Qt.BacktabFocusReason
                                  : Qt.TabFocusReason
                    )
                }

                return
            }

            if (focusCell(nextIndex, nextField))
                beginEdit("")
        }

        // --------------------------------------------------------------
        // 1. 中性生成摘要，覆盖风险独立强调
        // --------------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 38

            spacing: 16

            Label {
                text: root.checkedCount > 0
                      ? "将生成 " + root.checkedCount + " 张图表。"
                      : "尚未选择要生成的图表。"

                color: root.ink

                font.pixelSize: root.bodySize + 5
                font.weight: Font.DemiBold

                verticalAlignment: Text.AlignVCenter
            }

            Label {
                text: "总计: " + root.stats.total + " 张图表"

                color: root.muted
                verticalAlignment: Text.AlignVCenter
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                visible: root.hasCustom

                text: root.customSummary
                color: root.muted

                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter

                ToolTip.visible: customSummaryHover.hovered
                ToolTip.text: root.customSummary
                ToolTip.delay: 500

                HoverHandler {
                    id: customSummaryHover
                }
            }

            Item {
                Layout.fillWidth: true
                visible: !root.hasCustom
            }

            Rectangle {
                Layout.preferredWidth: overwriteLabel.implicitWidth + 24
                Layout.preferredHeight: 30

                visible: root.hasOverwrite

                radius: Math.min(root.radius, 6)
                color: root.warningWash

                Label {
                    id: overwriteLabel

                    anchors.centerIn: parent

                    text: "将覆盖: "
                          + root.overwriteCount
                          + " 个同名文件"

                    color: root.warning
                    font.weight: Font.DemiBold
                }

                ToolTip.visible: overwriteHover.hovered

                ToolTip.text: "所选图表中有 "
                              + root.overwriteCount
                              + " 个输出文件已存在，生成时将被覆盖。"

                ToolTip.delay: 400

                HoverHandler {
                    id: overwriteHover
                }
            }
        }

        // --------------------------------------------------------------
        // 2. 输出目录
        // --------------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            Label {
                Layout.preferredWidth: 76

                text: "输出目录"
                color: root.ink

                verticalAlignment: Text.AlignVCenter
            }

            TextField {
                id: directory

                Layout.fillWidth: true
                Layout.minimumWidth: 120
                Layout.preferredHeight: root.controlHeight

                selectByMouse: true

                leftPadding: 10
                rightPadding: 10
                topPadding: 3
                bottomPadding: 3

                color: root.ink
                placeholderText: "请选择输出目录"

                background: Rectangle {
                    radius: Math.min(root.radius, 6)
                    color: root.card

                    border.width: directory.activeFocus ? 2 : 1

                    border.color: directory.activeFocus
                                  ? root.accent
                                  : root.line
                }

                onTextEdited: root.api.setOutputDir(text)

                onActiveFocusChanged: {
                    if (!activeFocus)
                        page.syncDirectory(false)
                }

                onAccepted: {
                    page.syncDirectory(true)
                    list.forceActiveFocus()
                }

                ToolTip.visible: hovered
                                 && !activeFocus
                                 && text.length > 0

                ToolTip.text: text
                ToolTip.delay: 600
            }

            ActionButton {
                text: "浏览"
                onClicked: root.beginBrowse()
            }

            ActionButton {
                id: folderMenuButton

                text: "更多 ▾"

                onClicked: folderMenu.open()

                Menu {
                    id: folderMenu

                    y: folderMenuButton.height + 4

                    MenuItem {
                        text: "新建文件夹"
                        onTriggered: root.beginNewFolder()
                    }

                    MenuItem {
                        text: "打开文件夹"

                        onTriggered: {
                            page.finishEdit(true, false)

                            if (!root.noticePending)
                                root.api.openFolder()
                        }
                    }
                }
            }
        }

        // --------------------------------------------------------------
        // 3. 单层表格命令栏
        // --------------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            ActionButton {
                id: selectionButton

                text: "选择 ▾"

                onClicked: selectionMenu.open()

                Menu {
                    id: selectionMenu

                    y: selectionButton.height + 4

                    MenuItem {
                        text: "全选"

                        onTriggered: {
                            page.finishEdit(true, false)

                            if (!root.noticePending)
                                root.api.selectAll()
                        }
                    }

                    MenuItem {
                        text: "全不选"

                        onTriggered: {
                            page.finishEdit(true, false)

                            if (!root.noticePending)
                                root.api.selectNone()
                        }
                    }

                    MenuItem {
                        text: "反选"

                        onTriggered: {
                            page.finishEdit(true, false)

                            if (!root.noticePending)
                                root.api.invert()
                        }
                    }
                }
            }

            Rectangle {
                Layout.preferredWidth: 1
                Layout.preferredHeight: 20
                Layout.leftMargin: 3
                Layout.rightMargin: 3

                color: root.line
            }

            ActionButton {
                text: "倍率…"

                onClicked: root.beginBatch("mult")

                ToolTip.visible: hovered
                ToolTip.text: "批量设置选中行的倍率"
                ToolTip.delay: 500
            }

            ActionButton {
                text: "容量…"

                onClicked: root.beginBatch("bill")

                ToolTip.visible: hovered
                ToolTip.text: "批量设置选中行的容量线"
                ToolTip.delay: 500
            }

            ActionButton {
                text: "重置自定义"

                onClicked: root.beginReset()

                ToolTip.visible: hovered
                ToolTip.text: "清除选中行的自定义倍率和容量"
                ToolTip.delay: 500
            }

            Rectangle {
                Layout.preferredWidth: 1
                Layout.preferredHeight: 20
                Layout.leftMargin: 3
                Layout.rightMargin: 3

                color: root.line
            }

            CheckBox {
                id: customFilter

                Layout.preferredHeight: root.controlHeight

                text: "仅显示自定义项"
                checked: root.api.customOnly

                topPadding: 0
                bottomPadding: 0

                onClicked: {
                    page.finishEdit(true, false)

                    if (root.noticePending)
                        return

                    root.api.setCustomOnly(checked)

                    list.forceLayout()
                    list.currentIndex = list.count > 0 ? 0 : -1
                    list.positionViewAtBeginning()
                }
            }

            Item {
                Layout.fillWidth: true
            }

            Label {
                text: "Ctrl 多选 · Shift 连选"

                color: root.muted
                font.pixelSize: root.smallSize

                verticalAlignment: Text.AlignVCenter
            }
        }

        // --------------------------------------------------------------
        // 4. 表格
        // --------------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 120

            radius: root.radius
            color: root.card
            border.color: root.line

            clip: true

            Column {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                // 固定表头，不随 ListView 滚动。
                Rectangle {
                    id: tableHeader

                    width: parent.width
                    height: root.headerHeight

                    color: root.raised

                    Row {
                        id: headerRow

                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.rightMargin: page.scrollGutter
                        anchors.top: parent.top

                        height: parent.height
                        spacing: 0

                        HeaderCell {
                            width: root.checkWidth

                            text: "选择"
                            centered: true
                        }

                        HeaderCell {
                            width: root.assetWidth
                            text: "表号"
                        }

                        HeaderCell {
                            width: root.monthWidth
                            text: "月份"
                        }

                        HeaderCell {
                            width: root.multWidth

                            text: "倍率"
                            numeric: true
                        }

                        HeaderCell {
                            width: root.billWidth

                            text: "容量线"
                            numeric: true
                        }

                        HeaderCell {
                            width: Math.max(
                                40,
                                headerRow.width - root.fixedColumnsWidth
                            )

                            text: "文件名预览"
                        }

                        HeaderCell {
                            width: root.highlightWidth

                            text: "高亮"
                            centered: true
                        }
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom

                        height: 1
                        color: root.line
                    }
                }

                Item {
                    id: tableViewport

                    width: parent.width

                    height: Math.max(
                        0,
                        parent.height - tableHeader.height
                    )

                    clip: true

                    ListView {
                        id: list

                        anchors.fill: parent

                        clip: true

                        model: root.api.rows

                        boundsBehavior: Flickable.StopAtBounds
                        reuseItems: false
                        cacheBuffer: 320

                        activeFocusOnTab: true
                        keyNavigationEnabled: false

                        ScrollBar.vertical: ScrollBar {
                            id: tableScrollBar

                            policy: ScrollBar.AsNeeded

                            onPressedChanged: {
                                if (pressed && page.editing)
                                    page.finishEdit(true, true)
                            }
                        }

                        onMovementStarted: {
                            if (page.editing)
                                page.finishEdit(true, true)
                            else
                                forceActiveFocus()
                        }

                        Keys.priority: Keys.BeforeItem

                        Keys.onPressed: function(event) {
                            event.accepted = page.handleTableKey(event)
                        }

                        delegate: Rectangle {
                            id: row

                            required property int index
                            required property var entry

                            readonly property bool keyboardCurrent:
                                ListView.isCurrentItem && list.activeFocus

                            readonly property bool editingRow:
                                cellEditor.editing
                                && cellEditor.groupIndex
                                   === entry.groupIndex

                            width: ListView.view.width
                            height: root.rowHeight

                            // 只有行选中状态使用整行强调色。
                            color: entry.selected
                                   ? root.accentWash
                                   : rowHover.hovered
                                     ? root.raised
                                     : root.card

                            HoverHandler {
                                id: rowHover
                            }

                            Rectangle {
                                anchors.left: parent.left
                                anchors.top: parent.top
                                anchors.bottom: parent.bottom

                                width: 3

                                visible: row.entry.selected
                                color: root.accent
                            }

                            Row {
                                id: dataRow

                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.rightMargin: page.scrollGutter
                                anchors.top: parent.top

                                height: parent.height
                                spacing: 0

                                Item {
                                    width: root.checkWidth
                                    height: root.rowHeight

                                    GridCheckBox {
                                        checked: row.entry.checked

                                        Accessible.name:
                                            "选择 " + row.entry.asset

                                        ToolTip.visible: hovered

                                        ToolTip.text: checked
                                                      ? "取消生成此图表"
                                                      : "生成此图表"

                                        ToolTip.delay: 500

                                        onClicked: {
                                            page.toggleChecked(
                                                row.index,
                                                row.entry.groupIndex,
                                                checked
                                            )
                                        }
                                    }
                                }

                                GridCell {
                                    width: root.assetWidth

                                    value: row.entry.asset

                                    onPicked: function(modifiers) {
                                        page.pickCell(
                                            row.index,
                                            row.entry.groupIndex,
                                            "",
                                            modifiers
                                        )
                                    }
                                }

                                GridCell {
                                    width: root.monthWidth

                                    value: row.entry.month

                                    onPicked: function(modifiers) {
                                        page.pickCell(
                                            row.index,
                                            row.entry.groupIndex,
                                            "",
                                            modifiers
                                        )
                                    }
                                }

                                GridCell {
                                    width: root.multWidth

                                    field: "mult"
                                    value: row.entry.multText

                                    customValue: row.entry.customMult

                                    currentCell: row.keyboardCurrent
                                                 && page.currentField
                                                    === "mult"

                                    beingEdited: row.editingRow
                                                 && cellEditor.field
                                                    === "mult"

                                    hint: customValue
                                          ? "自定义倍率 · 点击或按 F2 编辑"
                                          : "点击或按 F2 编辑倍率"

                                    onPicked: function(modifiers) {
                                        page.pickCell(
                                            row.index,
                                            row.entry.groupIndex,
                                            "mult",
                                            modifiers
                                        )
                                    }

                                    onEditRequested: {
                                        page.requestEdit(
                                            row.index,
                                            row.entry.groupIndex,
                                            "mult"
                                        )
                                    }
                                }

                                GridCell {
                                    width: root.billWidth

                                    field: "bill"
                                    value: row.entry.billText

                                    customValue: row.entry.customBill

                                    currentCell: row.keyboardCurrent
                                                 && page.currentField
                                                    === "bill"

                                    beingEdited: row.editingRow
                                                 && cellEditor.field
                                                    === "bill"

                                    hint: customValue
                                          ? "自定义容量 · 点击或按 F2 编辑"
                                          : "点击或按 F2 编辑容量，留空可删除"

                                    onPicked: function(modifiers) {
                                        page.pickCell(
                                            row.index,
                                            row.entry.groupIndex,
                                            "bill",
                                            modifiers
                                        )
                                    }

                                    onEditRequested: {
                                        page.requestEdit(
                                            row.index,
                                            row.entry.groupIndex,
                                            "bill"
                                        )
                                    }
                                }

                                GridCell {
                                    width: Math.max(
                                        40,
                                        dataRow.width
                                        - root.fixedColumnsWidth
                                    )

                                    value: row.entry.preview

                                    hint: row.entry.overwrite
                                          ? "将覆盖现有文件\n" + value
                                          : value

                                    onPicked: function(modifiers) {
                                        page.pickCell(
                                            row.index,
                                            row.entry.groupIndex,
                                            "",
                                            modifiers
                                        )
                                    }
                                }

                                Item {
                                    width: root.highlightWidth
                                    height: root.rowHeight

                                    GridCheckBox {
                                        checked: row.entry.highlight

                                        Accessible.name:
                                            "装号高亮 " + row.entry.asset

                                        ToolTip.visible: hovered
                                        ToolTip.text: "装号高亮"
                                        ToolTip.delay: 500

                                        onClicked: {
                                            page.toggleHighlight(
                                                row.index,
                                                row.entry.groupIndex,
                                                checked
                                            )
                                        }
                                    }
                                }
                            }

                            Rectangle {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom

                                height: 1
                                color: root.line
                            }
                        }
                    }

                    // 只在编辑时显示，不创建逐行常驻 TextField。
                    // 使用固定行高和 ListView.originY 计算可视区中的位置。
                    TextField {
                        id: cellEditor

                        property bool editing: false
                        property bool dirty: false

                        property int rowIndex: -1
                        property int groupIndex: -1

                        property string field: "mult"
                        property string originalText: ""

                        visible: editing
                        enabled: editing

                        z: 10

                        x: (field === "mult" ? root.multX : root.billX) + 3

                        y: Math.round(
                            list.originY
                            + rowIndex * root.rowHeight
                            - list.contentY
                            + (root.rowHeight - root.editorHeight) / 2
                        )

                        width: (field === "mult"
                                ? root.multWidth
                                : root.billWidth) - 6

                        height: root.editorHeight

                        leftPadding: 7
                        rightPadding: 7
                        topPadding: 1
                        bottomPadding: 1

                        color: root.ink
                        selectByMouse: true

                        horizontalAlignment: Text.AlignRight
                        verticalAlignment: Text.AlignVCenter

                        inputMethodHints: Qt.ImhFormattedNumbersOnly

                        Accessible.name: field === "mult"
                                         ? "编辑倍率"
                                         : "编辑容量线"

                        background: Rectangle {
                            radius: Math.min(root.radius, 5)

                            color: root.card

                            border.width: 2
                            border.color: root.accent
                        }

                        onTextEdited: dirty = true

                        onActiveFocusChanged: {
                            if (!activeFocus && editing) {
                                page.finishEdit(
                                    root.panelActive,
                                    false
                                )
                            }
                        }

                        Keys.priority: Keys.BeforeItem

                        Keys.onPressed: function(event) {
                            if (event.key === Qt.Key_Escape) {
                                page.finishEdit(false, true)
                                event.accepted = true
                                return
                            }

                            if (event.key === Qt.Key_Return
                                    || event.key === Qt.Key_Enter) {
                                page.finishEdit(true, true)
                                event.accepted = true
                                return
                            }

                            if (event.key === Qt.Key_Tab
                                    || event.key === Qt.Key_Backtab) {
                                const backwards =
                                    event.key === Qt.Key_Backtab
                                    || Boolean(
                                        event.modifiers & Qt.ShiftModifier
                                    )

                                page.advanceEditor(backwards)

                                event.accepted = true
                                return
                            }

                            event.accepted = false
                        }
                    }

                    Label {
                        anchors.centerIn: parent

                        visible: list.count === 0

                        color: root.muted

                        text: root.api.customOnly
                              ? "没有自定义项"
                              : "没有待生成的图表"
                    }
                }
            }
        }

        // --------------------------------------------------------------
        // 5. 固定底部状态和最终操作
        // --------------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 38

            spacing: 10

            Label {
                text: "已勾选: " + root.checkedCount + " 张"

                color: root.ink
                verticalAlignment: Text.AlignVCenter
            }

            Label {
                text: "·"
                color: root.muted
            }

            Label {
                text: "已选中 " + root.api.markedCount + " 行"

                color: root.muted
                verticalAlignment: Text.AlignVCenter
            }

            Item {
                Layout.fillWidth: true
            }

            ActionButton {
                text: "返回预览窗口"

                visible: !root.api.quickMode

                onClicked: root.backToPreview()
            }

            ActionButton {
                text: "查看预览"

                visible: root.api.quickMode

                onClicked: root.backToPreview()
            }

            ActionButton {
                text: "取消"

                onClicked: root.api.cancel()
            }

            ActionButton {
                Layout.preferredWidth: 120

                text: "确定生成"

                highlighted: true
                enabled: root.checkedCount > 0

                onClicked: root.confirmExport()

                ToolTip.visible: hovered

                ToolTip.text: root.checkedCount > 0
                              ? "确定生成 " + root.checkedCount + " 张图表"
                              : "请先勾选要生成的图表"

                ToolTip.delay: 500
            }
        }
    }

    // ------------------------------------------------------------------
    // 页面实例
    // ------------------------------------------------------------------

    ExportConfirmPage {
        id: exportPage

        anchors.fill: parent

        anchors.leftMargin: 20
        anchors.rightMargin: 20
        anchors.topMargin: 16
        anchors.bottomMargin: 16
    }

    // ------------------------------------------------------------------
    // 原生目录选择
    // ------------------------------------------------------------------

    NativeDialogs.FolderDialog {
        id: folderPicker

        title: "选择目录"

        onAccepted: {
            root.api.chooseFolder(selectedFolder)
            exportPage.syncDirectory(true)
        }
    }

    // ------------------------------------------------------------------
    // 批量设置倍率 / 容量
    // ------------------------------------------------------------------

    Dialog {
        id: batchDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        width: 390

        title: root.editMode === "mult"
               ? "批量设置倍率"
               : "批量设置容量"

        closePolicy: Popup.CloseOnEscape

        function submit() {
            const ok = root.editMode === "mult"
                       ? root.api.batchMultiplier(batchInput.text)
                       : root.api.batchBilling(batchInput.text)

            if (ok)
                close()
        }

        onOpened: {
            batchInput.forceActiveFocus()
            batchInput.selectAll()
        }

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                Layout.fillWidth: true

                text: "已选中 " + root.api.markedCount + " 行"

                color: root.muted
                font.pixelSize: root.smallSize
            }

            Label {
                Layout.fillWidth: true

                color: root.ink
                wrapMode: Text.Wrap

                text: root.editMode === "mult"
                      ? "输入新的倍率值（0.01 ～ 10000000）:"
                      : "输入容量值（留空表示删除容量）:"
            }

            TextField {
                id: batchInput

                Layout.fillWidth: true
                Layout.preferredHeight: root.controlHeight

                selectByMouse: true

                color: root.ink

                inputMethodHints: Qt.ImhFormattedNumbersOnly

                onAccepted: batchDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    text: "取消"

                    onClicked: batchDialog.close()
                }

                ActionButton {
                    text: "确定"

                    highlighted: true

                    onClicked: batchDialog.submit()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 重置自定义确认
    // ------------------------------------------------------------------

    Dialog {
        id: resetDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "确认"

        modal: true

        width: 400

        closePolicy: Popup.CloseOnEscape

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: Label {
            padding: 10

            color: root.ink
            wrapMode: Text.Wrap
            textFormat: Text.PlainText

            text: "清除选中行的所有自定义倍率和容量？"
        }

        onAccepted: root.api.resetCustom()
    }

    // ------------------------------------------------------------------
    // 新建文件夹
    // ------------------------------------------------------------------

    Dialog {
        id: folderDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "新建文件夹"

        modal: true

        width: 390

        closePolicy: Popup.CloseOnEscape

        function submit() {
            if (root.api.makeFolder(folderName.text)) {
                exportPage.syncDirectory(true)
                close()
            }
        }

        onOpened: {
            folderName.forceActiveFocus()
            folderName.selectAll()
        }

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                Layout.fillWidth: true

                text: "输入文件夹名称:"
                color: root.ink
            }

            TextField {
                id: folderName

                Layout.fillWidth: true
                Layout.preferredHeight: root.controlHeight

                selectByMouse: true

                color: root.ink

                onAccepted: folderDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    text: "取消"

                    onClicked: folderDialog.close()
                }

                ActionButton {
                    text: "确定"

                    highlighted: true

                    onClicked: folderDialog.submit()
                }
            }
        }
    }
}
```

### 改了什么 / 接口保持

- 按 C14 重排为「生成摘要 → 输出目录 → 单层命令栏 → 表格 → 固定底栏」。
- 行高 32、编辑框高 28；普通数字右对齐，自定义参数以蓝点标识，覆盖风险仅在摘要中强调。
- 使用单个浮动编辑器，支持单击、双击、F2、数字直接输入、Enter、Esc、Tab、Shift+Tab。
- 保留 Ctrl/Shift 多选、批量修改、重置确认、过滤、勾选、高亮和全部目录操作。
- 保留原有按钮文案、列头、窗口尺寸、`RunPanelWindow` 继承关系及既有 API，未增加后端接口。
- 快速模式隐藏「返回预览窗口」，按 C14 显示「查看预览」，复用 `returnPreview()`；需后端允许快速模式调用该接口。
- 自定义倍率与容量分别统计，避免将两项计数相加造成重复计算。
- 目录可写性校验及错误提示沿用后端与 `RunPanelWindow` 的通知机制。
- `ExportConfirmPage` 采用文件内联组件实现，不依赖未提供的外部组件；跨产品物理共享仍需后续抽取。
- 未使用 `theme.*`，未修改 `RunPanelWindow.qml`。当前未实际运行 PySide6 6.11 或 e2e 测试。