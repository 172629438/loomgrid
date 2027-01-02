import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import "../../../qml_kit"

ColumnLayout {
    property var host
    property var hostAlias: host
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
            && directory.text !== host.api.outputDir) {
        directory.text = host.api.outputDir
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

    if (host.noticePending || !host.panelActive)
        return

    // 普通文本列负责行选择。
    // 数字列上的 Ctrl / Shift 单击同样执行行多选。
    if (!numeric || modified) {
        host.api.mark(groupIndex, modifiers)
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

    if (host.noticePending || !host.panelActive)
        return

    if (!focusCell(index, field))
        return

    if (list.currentItem.entry.groupIndex !== groupIndex)
        return

    beginEdit("")
}

function toggleChecked(index, groupIndex, checked) {
    finishEdit(true, false)

    if (host.noticePending || !host.panelActive)
        return

    focusCell(index, currentField)
    host.api.setChecked(groupIndex, checked)
}

function toggleHighlight(index, groupIndex, checked) {
    finishEdit(true, false)

    if (host.noticePending || !host.panelActive)
        return

    focusCell(index, currentField)
    host.api.setHighlight(groupIndex, checked)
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
        host.api.mark(groupIndex, modifiers)
    }
}

function handleTableKey(event) {
    if (cellEditor.editing
            || host.noticePending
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

        host.api.setChecked(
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
    if (!host.panelActive
            || host.noticePending
            || list.count <= 0) {
        return
    }

    if (cellEditor.editing)
        finishEdit(true, false)

    if (host.noticePending)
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
                       && host.panelActive
                       && cellEditor.dirty
                       && draft !== cellEditor.originalText

    // 先结束编辑态，避免失焦回调造成重复提交。
    cellEditor.editing = false
    cellEditor.dirty = false
    cellEditor.focus = false

    if (restoreFocus && host.panelActive)
        list.forceActiveFocus()

    if (shouldSave)
        host.api.edit(groupIndex, field, draft)
}

function advanceEditor(backwards) {
    if (!cellEditor.editing)
        return

    const oldIndex = cellEditor.rowIndex
    const oldField = cellEditor.field
    const oldCount = list.count

    finishEdit(true, true)

    if (host.noticePending || !host.panelActive)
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
        text: host.checkedCount > 0
              ? qsTr("将生成 ") + host.checkedCount + qsTr(" 张图表。")
              : qsTr("尚未选择要生成的图表。")

        color: host.ink

        font.pixelSize: host.bodySize + 5
        font.weight: Font.DemiBold

        verticalAlignment: Text.AlignVCenter
    }

    Label {
        text: qsTr("总计: ") + host.stats.total + qsTr(" 张图表")

        color: host.muted
        verticalAlignment: Text.AlignVCenter
    }

    Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        visible: host.hasCustom

        text: host.customSummary
        color: host.muted

        elide: Text.ElideRight
        verticalAlignment: Text.AlignVCenter

        ToolTip.visible: customSummaryHover.hovered
        ToolTip.text: host.customSummary
        ToolTip.delay: 500

        HoverHandler {
            id: customSummaryHover
        }
    }

    Item {
        Layout.fillWidth: true
        visible: !host.hasCustom
    }

    Rectangle {
        Layout.preferredWidth: overwriteLabel.implicitWidth + 24
        Layout.preferredHeight: 30

        visible: host.hasOverwrite

        radius: Math.min(host.radius, 6)
        color: host.warningWash

        Label {
            id: overwriteLabel

            anchors.centerIn: parent

            text: qsTr("将覆盖: ")
                  + host.overwriteCount
                  + qsTr(" 个同名文件")

            color: host.warning
            font.weight: Font.DemiBold
        }

        ToolTip.visible: overwriteHover.hovered

        ToolTip.text: qsTr("所选图表中有 ")
                      + host.overwriteCount
                      + qsTr(" 个输出文件已存在，生成时将被覆盖。")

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

        text: qsTr("输出目录")
        color: host.ink

        verticalAlignment: Text.AlignVCenter
    }

    LgTextField {
        Accessible.name: qsTr("输出目录")
        id: directory

        Layout.fillWidth: true
        Layout.minimumWidth: 120
        Layout.preferredHeight: host.controlHeight

        selectByMouse: true

        leftPadding: 10
        rightPadding: 10
        topPadding: 3
        bottomPadding: 3

        color: host.ink
        placeholderText: qsTr("请选择输出目录")

        background: Rectangle {
            radius: Math.min(host.radius, 6)
            color: host.card

            border.width: directory.activeFocus ? 2 : 1

            border.color: directory.activeFocus
                          ? host.accent
                          : host.line
        }

        onTextEdited: host.api.setOutputDir(text)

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
        host: hostAlias
        text: qsTr("浏览")
        onClicked: host.beginBrowse()
    }

    ActionButton {
        host: hostAlias
        id: folderMenuButton

        text: qsTr("更多")

        onClicked: folderMenu.open()

        LgMenu {
            id: folderMenu

            y: folderMenuButton.height + 4

            LgMenuItem {
                text: qsTr("新建文件夹")
                onTriggered: host.beginNewFolder()
            }

            LgMenuItem {
                text: qsTr("打开文件夹")

                onTriggered: {
                    page.finishEdit(true, false)

                    if (!host.noticePending)
                        host.api.openFolder()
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
        host: hostAlias
        id: selectionButton

        text: qsTr("选择")

        onClicked: selectionMenu.open()

        LgMenu {
            id: selectionMenu

            y: selectionButton.height + 4

            LgMenuItem {
                text: qsTr("全选")

                onTriggered: {
                    page.finishEdit(true, false)

                    if (!host.noticePending)
                        host.api.selectAll()
                }
            }

            LgMenuItem {
                text: qsTr("全不选")

                onTriggered: {
                    page.finishEdit(true, false)

                    if (!host.noticePending)
                        host.api.selectNone()
                }
            }

            LgMenuItem {
                text: qsTr("反选")

                onTriggered: {
                    page.finishEdit(true, false)

                    if (!host.noticePending)
                        host.api.invert()
                }
            }
        }
    }

    Rectangle {
        Layout.preferredWidth: 1
        Layout.preferredHeight: 20
        Layout.leftMargin: 3
        Layout.rightMargin: 3

        color: host.line
    }

    ActionButton {
        host: hostAlias
        text: qsTr("倍率…")

        onClicked: host.beginBatch("mult")

        ToolTip.visible: hovered
        ToolTip.text: qsTr("批量设置选中行的倍率")
        ToolTip.delay: 500
    }

    ActionButton {
        host: hostAlias
        text: qsTr("容量…")

        onClicked: host.beginBatch("bill")

        ToolTip.visible: hovered
        ToolTip.text: qsTr("批量设置选中行的容量线")
        ToolTip.delay: 500
    }

    ActionButton {
        host: hostAlias
        text: qsTr("重置自定义")

        onClicked: host.beginReset()

        ToolTip.visible: hovered
        ToolTip.text: qsTr("清除选中行的自定义倍率和容量")
        ToolTip.delay: 500
    }

    Rectangle {
        Layout.preferredWidth: 1
        Layout.preferredHeight: 20
        Layout.leftMargin: 3
        Layout.rightMargin: 3

        color: host.line
    }

    LgCheck {
        id: customFilter

        Layout.preferredHeight: host.controlHeight

        text: qsTr("仅显示自定义项")
        checked: host.api.customOnly

        topPadding: 0
        bottomPadding: 0

        onClicked: {
            page.finishEdit(true, false)

            if (host.noticePending)
                return

            host.api.setCustomOnly(checked)

            list.forceLayout()
            list.currentIndex = list.count > 0 ? 0 : -1
            list.positionViewAtBeginning()
        }
    }

    Item {
        Layout.fillWidth: true
    }

    Label {
        text: qsTr("Ctrl 多选 · Shift 连选")

        color: host.muted
        font.pixelSize: host.smallSize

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

    radius: host.radius
    color: host.card
    border.color: host.line

    clip: true

    Column {
        anchors.fill: parent
        anchors.margins: 1

        spacing: 0

        // 固定表头，不随 ListView 滚动。
        Rectangle {
            id: tableHeader

            width: parent.width
            height: host.headerHeight

            color: host.raised

            Row {
                id: headerRow

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.rightMargin: page.scrollGutter
                anchors.top: parent.top

                height: parent.height
                spacing: 0

                HeaderCell {
                    host: hostAlias
                    width: host.checkWidth

                    text: qsTr("选择")
                    centered: true
                }

                HeaderCell {
                    host: hostAlias
                    width: host.assetWidth
                    text: qsTr("表号")
                }

                HeaderCell {
                    host: hostAlias
                    width: host.monthWidth
                    text: qsTr("月份")
                }

                HeaderCell {
                    host: hostAlias
                    width: host.multWidth

                    text: qsTr("倍率")
                    numeric: true
                }

                HeaderCell {
                    host: hostAlias
                    width: host.billWidth

                    text: qsTr("容量线")
                    numeric: true
                }

                HeaderCell {
                    host: hostAlias
                    width: Math.max(
                        40,
                        headerRow.width - host.fixedColumnsWidth
                    )

                    text: qsTr("文件名预览")
                }

                HeaderCell {
                    host: hostAlias
                    width: host.highlightWidth

                    text: qsTr("高亮")
                    centered: true
                }
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                height: 1
                color: host.line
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

                model: host.api.rows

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
                    height: host.rowHeight

                    // 只有行选中状态使用整行强调色。
                    color: entry.selected
                           ? host.accentWash
                           : rowHover.hovered
                             ? host.raised
                             : host.card

                    HoverHandler {
                        id: rowHover
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        width: 3

                        visible: row.entry.selected
                        color: host.accent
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
                            width: host.checkWidth
                            height: host.rowHeight

                            GridCheckBox {
                                host: hostAlias
                                checked: row.entry.checked

                                Accessible.name:
                                    qsTr("选择 ") + row.entry.asset

                                ToolTip.visible: hovered

                                ToolTip.text: checked
                                              ? qsTr("取消生成此图表")
                                              : qsTr("生成此图表")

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
                            host: hostAlias
                            width: host.assetWidth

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
                            host: hostAlias
                            width: host.monthWidth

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
                            host: hostAlias
                            width: host.multWidth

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
                                  ? qsTr("自定义倍率 · 点击或按 F2 编辑")
                                  : qsTr("点击或按 F2 编辑倍率")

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
                            host: hostAlias
                            width: host.billWidth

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
                                  ? qsTr("自定义容量 · 点击或按 F2 编辑")
                                  : qsTr("点击或按 F2 编辑容量，留空可删除")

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
                            host: hostAlias
                            width: Math.max(
                                40,
                                dataRow.width
                                - host.fixedColumnsWidth
                            )

                            value: row.entry.preview

                            hint: row.entry.overwrite
                                  ? qsTr("将覆盖现有文件\n") + value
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
                            width: host.highlightWidth
                            height: host.rowHeight

                            GridCheckBox {
                                host: hostAlias
                                checked: row.entry.highlight

                                Accessible.name:
                                    qsTr("装号高亮 ") + row.entry.asset

                                ToolTip.visible: hovered
                                ToolTip.text: qsTr("装号高亮")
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
                        color: host.line
                    }
                }
            }

            // 只在编辑时显示，不创建逐行常驻 TextField。
            // 使用固定行高和 ListView.originY 计算可视区中的位置。
            LgTextField {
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

                x: (field === "mult" ? host.multX : host.billX) + 3

                y: Math.round(
                    list.originY
                    + rowIndex * host.rowHeight
                    - list.contentY
                    + (host.rowHeight - host.editorHeight) / 2
                )

                width: (field === "mult"
                        ? host.multWidth
                        : host.billWidth) - 6

                height: host.editorHeight

                leftPadding: 7
                rightPadding: 7
                topPadding: 1
                bottomPadding: 1

                color: host.ink
                selectByMouse: true

                horizontalAlignment: Text.AlignRight
                verticalAlignment: Text.AlignVCenter

                inputMethodHints: Qt.ImhFormattedNumbersOnly

                Accessible.name: field === "mult"
                                 ? qsTr("编辑倍率")
                                 : qsTr("编辑容量线")

                background: Rectangle {
                    radius: Math.min(host.radius, 5)

                    color: host.card

                    border.width: 2
                    border.color: host.accent
                }

                onTextEdited: dirty = true

                onActiveFocusChanged: {
                    if (!activeFocus && editing) {
                        page.finishEdit(
                            host.panelActive,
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

                color: host.muted

                text: host.api.customOnly
                      ? qsTr("没有自定义项")
                      : qsTr("没有待生成的图表")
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
        text: qsTr("已勾选: ") + host.checkedCount + qsTr(" 张")

        color: host.ink
        verticalAlignment: Text.AlignVCenter
    }

    Label {
        text: "·"
        color: host.muted
    }

    Label {
        text: qsTr("已选中 ") + host.api.markedCount + qsTr(" 行")

        color: host.muted
        verticalAlignment: Text.AlignVCenter
    }

    Item {
        Layout.fillWidth: true
    }

    ActionButton {
        host: hostAlias
        text: qsTr("返回预览窗口")

        visible: !host.api.quickMode

        onClicked: host.backToPreview()
    }

    ActionButton {
        host: hostAlias
        text: qsTr("查看预览")

        visible: host.api.quickMode

        onClicked: host.backToPreview()
    }

    ActionButton {
        host: hostAlias
        text: qsTr("取消")

        onClicked: host.api.cancel()
    }

    ActionButton {
        host: hostAlias
        Layout.preferredWidth: 120

        text: qsTr("确定生成")

        highlighted: true
        enabled: host.checkedCount > 0

        onClicked: host.confirmExport()

        ToolTip.visible: hovered

        ToolTip.text: host.checkedCount > 0
                      ? qsTr("确定生成 ") + host.checkedCount + qsTr(" 张图表")
                      : qsTr("请先勾选要生成的图表")

        ToolTip.delay: 500
    }
}
    }
