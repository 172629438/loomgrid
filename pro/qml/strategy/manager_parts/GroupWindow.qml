import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts
import "../.."
import "../../../../qml_kit"
import ".."

StrategyWindow {
    property var host
    property var ref_provWin: null
    property var ref_timeWin: null
    id: grpWin

    transientParent: ref_provWin

    geometryKey: "GroupPeriodEditDialog"

    width: 850
    height: 620
    minimumWidth: 820
    minimumHeight: 620

    property bool editing: false

    property var pickedMonths: []
    property var selection: []

    property int selectionAnchor: -1
    property int cursorRow: -1

    readonly property var draft: host.bridge.draft || ({})
    readonly property var rows: draft.rows || []

    readonly property bool hasSelection: selection.length > 0

    readonly property bool allowHistory:
        visible && active
        && !messageVisible
        && !batchDialog.visible
        && !draft.pending

    title: editing ? qsTr("编辑策略组") : qsTr("新建策略组")

    blockEscape: batchDialog.visible

    function openEditor(isEditing) {
        editing = isEditing

        groupName.text = draft.name
        pickedMonths = Array.from(draft.months)

        clearSelection()

        present()
        groupName.forceActiveFocus()
    }

    function clearSelection() {
        selection = []
        selectionAnchor = -1
        cursorRow = -1
    }

    function setMonths(mode) {
        const result = []

        for (let m = 1; m <= 12; ++m) {
            if (mode === 1
                    || (mode === -1 && pickedMonths.indexOf(m) < 0)) {
                result.push(m)
            }
        }

        pickedMonths = result
    }

    function quarter(q) {
        const start = (q - 1) * 3 + 1

        pickedMonths = [start, start + 1, start + 2]
    }

    function setMonth(month, checked) {
        let values = pickedMonths.slice()

        values = values.filter(function(m) {
            return m !== month
        })

        if (checked)
            values.push(month)

        values.sort(function(a, b) {
            return a - b
        })

        pickedMonths = values
    }

    function selectRow(index, modifiers) {
        if (index < 0 || index >= rows.length)
            return

        const ctrl = (modifiers & Qt.ControlModifier) !== 0
        const shift = (modifiers & Qt.ShiftModifier) !== 0

        let values = selection.slice()

        if (shift && selectionAnchor >= 0) {
            if (!ctrl)
                values = []

            const first = Math.min(selectionAnchor, index)
            const last = Math.max(selectionAnchor, index)

            for (let i = first; i <= last; ++i) {
                if (values.indexOf(i) < 0)
                    values.push(i)
            }

        } else if (ctrl) {
            const current = values.indexOf(index)

            if (current >= 0)
                values.splice(current, 1)
            else
                values.push(index)

            selectionAnchor = index

        } else {
            values = [index]
            selectionAnchor = index
        }

        values.sort(function(a, b) {
            return a - b
        })

        selection = values
        cursorRow = index
    }

    function step(op, args, clearAfter) {
        const result = host.bridge.edit(op, args || {})

        if (!report(result))
            return false

        if (clearAfter)
            clearSelection()

        return true
    }

    function beginStep() {
        return step("begin", {}, false)
    }

    function cancelStep() {
        step("cancel", {}, false)
    }

    function openPeriod(index) {
        if (!beginStep())
            return

        ref_timeWin.openPeriod(index)
    }

    function editSelected() {
        if (selection.length)
            openPeriod(selection[0])
    }

    function deleteSelected() {
        if (!selection.length)
            return

        const values = selection.slice()

        if (!beginStep())
            return

        ask(
            qsTr("删除选中的 ") + values.length + qsTr(" 个时段？"),
            function() {
                grpWin.step("remove", { indices: values }, true)
            },
            function() {
                grpWin.cancelStep()
            }
        )
    }

    function clearPeriods() {
        if (!rows.length || !beginStep())
            return

        ask(
            qsTr("清空所有时段？"),
            function() {
                grpWin.step("clear", {}, true)
            },
            function() {
                grpWin.cancelStep()
            }
        )
    }

    function changeType() {
        if (!selection.length || !beginStep())
            return

        batchType.currentIndex = 0
        batchDialog.indices = selection.slice()

        batchDialog.open()
    }

    function saveEditor() {
        const result = host.bridge.saveGroup(
            groupName.text,
            pickedMonths
        )

        if (result.ok) {
            close()
            return
        }

        if (result.close) {
            close()

            Qt.callLater(function() {
                ref_provWin.report(result)
            })

        } else {
            report(result)
        }
    }

    onClosing: {
        host.bridge.discardGroup()
    }

    Shortcut {
        sequence: "Ctrl+Z"
        context: Qt.WindowShortcut

        enabled: grpWin.allowHistory && !!grpWin.draft.canUndo

        onActivated: grpWin.step("undo", {}, true)
    }

    Shortcut {
        sequence: "Ctrl+Y"
        context: Qt.WindowShortcut

        enabled: grpWin.allowHistory && !!grpWin.draft.canRedo

        onActivated: grpWin.step("redo", {}, true)
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            Layout.leftMargin: 16
            Layout.rightMargin: 16
            Layout.topMargin: 16
            Layout.bottomMargin: 12

            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                Cell {
                    host: grpWin.host
                    Layout.fillWidth: false
                    Layout.preferredWidth: implicitWidth

                    text: qsTr("策略组名称:")
                    textStyle: theme.fBodyStrong
                    strong: true
                }

                StrategyWindow.Field {
                    id: groupName

                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.inputHeight

                    Accessible.name: qsTr("策略组名称")
                }
            }

            // ------------------------------------------------
            // 月份选择
            // ------------------------------------------------

            Panel {
                host: grpWin.host
                Layout.fillWidth: true
                Layout.preferredHeight: 156

                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    anchors.topMargin: 10
                    anchors.bottomMargin: 10

                    spacing: 6

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Cell {
                            host: grpWin.host
                            Layout.fillWidth: false
                            Layout.preferredWidth: implicitWidth

                            text: qsTr("适用月份")
                            textStyle: theme.fBodyStrong
                            strong: true
                        }

                        Item {
                            Layout.preferredWidth: 8
                        }

                        Act {
                            host: grpWin.host
                            text: qsTr("全选")
                            compact: true

                            onClicked: grpWin.setMonths(1)
                        }

                        Act {
                            host: grpWin.host
                            text: qsTr("全不选")
                            compact: true

                            onClicked: grpWin.setMonths(0)
                        }

                        Act {
                            host: grpWin.host
                            text: qsTr("反选")
                            compact: true

                            onClicked: grpWin.setMonths(-1)
                        }

                        VDivider {
                            host: grpWin.host
                            Layout.leftMargin: 6
                            Layout.rightMargin: 6
                        }

                        Repeater {
                            model: 4

                            delegate: Act {
                                host: grpWin.host
                                required property int index

                                readonly property int q: index + 1

                                text: "Q" + q
                                compact: true

                                ToolTip.visible: hovered
                                ToolTip.delay: 400

                                ToolTip.text: qsTr("只选第 ") + q
                                              + qsTr(" 季度：")
                                              + ((q - 1) * 3 + 1)
                                              + "-" + (q * 3) + qsTr(" 月")

                                onClicked: grpWin.quarter(q)
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        Hint {
                            host: grpWin.host
                            Layout.fillWidth: false
                            Layout.preferredWidth: implicitWidth

                            text: qsTr("已选 ")
                                  + grpWin.pickedMonths.length
                                  + qsTr(" 个月")
                        }
                    }

                    Divider { host: grpWin.host }

                    GridLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        columns: 4
                        rowSpacing: 0
                        columnSpacing: 12

                        Repeater {
                            model: 12

                            delegate: LgCheck {
                                id: monthCheck

                                required property int index

                                readonly property int month: index + 1

                                Layout.fillWidth: true
                                Layout.preferredHeight: 28

                                text: month + qsTr("月")

                                hoverEnabled: true

                                font: grpWin.face(theme.fControl)

                                checked: grpWin.pickedMonths
                                         .indexOf(month) >= 0

                                onToggled: {
                                    grpWin.setMonth(month, checked)
                                }
                            }
                        }
                    }
                }
            }

            // ------------------------------------------------
            // 时段操作工具条
            // ------------------------------------------------

            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 32

                spacing: 5

                Cell {
                    host: grpWin.host
                    Layout.fillWidth: false
                    Layout.preferredWidth: implicitWidth

                    text: qsTr("编辑:")
                    textStyle: theme.fCaption
                    color: theme.textSecondary
                }

                Act {
                    host: grpWin.host
                    text: qsTr("添加")
                    compact: true

                    onClicked: grpWin.openPeriod(-1)
                }

                Act {
                    host: grpWin.host
                    text: qsTr("编辑")
                    compact: true
                    enabled: grpWin.hasSelection

                    onClicked: grpWin.editSelected()
                }

                Act {
                    host: grpWin.host
                    text: qsTr("删除")
                    compact: true
                    enabled: grpWin.hasSelection

                    onClicked: grpWin.deleteSelected()
                }

                Act {
                    host: grpWin.host
                    text: qsTr("清空")
                    compact: true
                    enabled: grpWin.rows.length > 0

                    onClicked: grpWin.clearPeriods()
                }

                VDivider {
                    host: grpWin.host
                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                }

                Cell {
                    host: grpWin.host
                    Layout.fillWidth: false
                    Layout.preferredWidth: implicitWidth

                    text: qsTr("批量:")
                    textStyle: theme.fCaption
                    color: theme.textSecondary
                }

                Act {
                    host: grpWin.host
                    text: qsTr("改类型")
                    compact: true
                    enabled: grpWin.hasSelection

                    onClicked: grpWin.changeType()
                }

                Act {
                    host: grpWin.host
                    text: qsTr("经典模板")
                    compact: true

                    ToolTip.visible: hovered
                    ToolTip.delay: 500

                    ToolTip.text:
                        qsTr("用「经典」模板整体替换当前分组的全部时段（可撤销）")

                    onClicked: grpWin.step("classic", {}, true)
                }

                Act {
                    host: grpWin.host
                    text: qsTr("夏季模板")
                    compact: true

                    ToolTip.visible: hovered
                    ToolTip.delay: 500

                    ToolTip.text:
                        qsTr("用「夏季」模板整体替换当前分组的全部时段（可撤销）")

                    onClicked: grpWin.step("summer", {}, true)
                }

                Item {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                }

                VDivider {
                    host: grpWin.host
                    Layout.leftMargin: 4
                    Layout.rightMargin: 4
                }

                Act {
                    host: grpWin.host
                    text: qsTr("撤销")
                    compact: true

                    enabled: !!grpWin.draft.canUndo
                             && !grpWin.draft.pending

                    ToolTip.visible: hovered
                    ToolTip.text: qsTr("撤销 (Ctrl+Z)")

                    onClicked: grpWin.step("undo", {}, true)
                }

                Act {
                    host: grpWin.host
                    text: qsTr("重做")
                    compact: true

                    enabled: !!grpWin.draft.canRedo
                             && !grpWin.draft.pending

                    ToolTip.visible: hovered
                    ToolTip.text: qsTr("重做 (Ctrl+Y)")

                    onClicked: grpWin.step("redo", {}, true)
                }
            }

            // ------------------------------------------------
            // 时段表格、扩展多选、拖动排序
            // ------------------------------------------------

            Panel {
                host: grpWin.host
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 120

                border.color: periodTable.activeFocus
                              ? theme.focus : theme.borderSubtle

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 1

                    spacing: 0

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: theme.rowHeight

                        color: theme.surfaceSubtle

                        PeriodColumns {
                            host: grpWin.host
                            anchors.fill: parent
                            anchors.leftMargin: 14
                            anchors.rightMargin: 22

                            header: true
                            editor: true
                        }
                    }

                    Divider { host: grpWin.host }

                    Item {
                        id: periodTable

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 0

                        property int rowHeight: theme.rowHeight

                        clip: true
                        activeFocusOnTab: true

                        function rowAt(y) {
                            return Math.floor(
                                (periodList.contentY
                                 - periodList.originY + y)
                                / rowHeight
                            )
                        }

                        function gapAt(y) {
                            return Math.max(
                                0,
                                Math.min(
                                    grpWin.rows.length,
                                    Math.round(
                                        (periodList.contentY
                                         - periodList.originY + y)
                                        / rowHeight
                                    )
                                )
                            )
                        }

                        function scrollBy(delta) {
                            const top = periodList.originY

                            const bottom = top + Math.max(
                                0,
                                periodList.contentHeight
                                - periodList.height
                            )

                            periodList.contentY = Math.max(
                                top,
                                Math.min(
                                    bottom,
                                    periodList.contentY + delta
                                )
                            )
                        }

                        Keys.onPressed: function(event) {
                            if (event.key === Qt.Key_A
                                    && (event.modifiers
                                        & Qt.ControlModifier)) {
                                const values = []

                                for (let i = 0;
                                     i < grpWin.rows.length;
                                     ++i) {
                                    values.push(i)
                                }

                                grpWin.selection = values

                                grpWin.selectionAnchor =
                                    values.length ? 0 : -1

                                event.accepted = true

                            } else if ((event.key === Qt.Key_Up
                                        || event.key === Qt.Key_Down)
                                       && grpWin.rows.length) {
                                const delta = event.key === Qt.Key_Up
                                              ? -1 : 1

                                const next = Math.max(
                                    0,
                                    Math.min(
                                        grpWin.rows.length - 1,
                                        grpWin.cursorRow + delta
                                    )
                                )

                                grpWin.selectRow(
                                    next, event.modifiers
                                )

                                periodList.positionViewAtIndex(
                                    next, ListView.Contain
                                )

                                event.accepted = true

                            } else if (event.key === Qt.Key_Return
                                       || event.key === Qt.Key_Enter) {
                                grpWin.editSelected()
                                event.accepted = true
                            }
                        }

                        ListView {
                            id: periodList

                            anchors.fill: parent

                            model: grpWin.rows

                            clip: true
                            interactive: false
                            keyNavigationEnabled: false

                            boundsBehavior: Flickable.StopAtBounds

                            ScrollBar.vertical: Basic.ScrollBar {
                                id: periodBar

                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: periodRow

                                required property int index
                                required property var modelData

                                readonly property bool selected:
                                    grpWin.selection.indexOf(index) >= 0

                                width: periodList.width
                                height: periodTable.rowHeight

                                color: selected
                                       ? theme.selection
                                       : dragArea.containsMouse
                                         && dragArea.hoveredRow === index
                                         ? theme.surfaceHover
                                         : theme.transparent

                                Rectangle {
                                    visible: periodRow.selected

                                    width: 3
                                    height: 16
                                    radius: 1.5

                                    anchors.left: parent.left
                                    anchors.leftMargin: 2
                                    anchors.verticalCenter:
                                        parent.verticalCenter

                                    color: theme.accent
                                }

                                PeriodColumns {
                                    host: grpWin.host
                                    anchors.fill: parent
                                    anchors.leftMargin: 14
                                    anchors.rightMargin: 22

                                    editor: true
                                    record: periodRow.modelData
                                }
                            }
                        }

                        EmptyState {
                            host: grpWin.host
                            anchors.fill: parent

                            visible: grpWin.rows.length === 0

                            message: qsTr("此策略组尚未配置时段")
                            explanation: qsTr("点击「添加」或使用模板")
                        }

                        MouseArea {
                            id: dragArea

                            anchors.fill: parent

                            anchors.rightMargin:
                                periodBar.visible ? periodBar.width : 0

                            preventStealing: true
                            hoverEnabled: true

                            acceptedButtons: Qt.LeftButton

                            property int pressedRow: -1
                            property int destination: -1

                            property real pressY: 0
                            property real pointerY: 0

                            property bool draggingRows: false
                            property bool collapseOnRelease: false

                            readonly property int hoveredRow:
                                containsMouse
                                ? periodTable.rowAt(mouseY) : -1

                            cursorShape: draggingRows
                                         ? Qt.ClosedHandCursor
                                         : Qt.ArrowCursor

                            function resetDrag() {
                                draggingRows = false
                                collapseOnRelease = false
                                pressedRow = -1
                                destination = -1
                            }

                            onPressed: function(mouse) {
                                periodTable.forceActiveFocus()

                                pressY = mouse.y
                                pointerY = mouse.y

                                draggingRows = false
                                collapseOnRelease = false

                                pressedRow = periodTable.rowAt(mouse.y)

                                if (pressedRow < 0
                                        || pressedRow
                                           >= grpWin.rows.length) {
                                    grpWin.clearSelection()
                                    pressedRow = -1
                                    return
                                }

                                const modified =
                                    (mouse.modifiers
                                     & (Qt.ControlModifier
                                        | Qt.ShiftModifier)) !== 0

                                if (!modified
                                        && grpWin.selection.indexOf(
                                            pressedRow
                                        ) >= 0
                                        && grpWin.selection.length > 1) {
                                    collapseOnRelease = true

                                } else {
                                    grpWin.selectRow(
                                        pressedRow, mouse.modifiers
                                    )
                                }
                            }

                            onPositionChanged: function(mouse) {
                                if (!pressed || pressedRow < 0)
                                    return

                                pointerY = mouse.y

                                if (!draggingRows
                                        && Math.abs(mouse.y - pressY)
                                           >= Qt.styleHints.startDragDistance
                                        && grpWin.selection.indexOf(
                                            pressedRow
                                        ) >= 0) {
                                    draggingRows = true
                                }

                                if (draggingRows) {
                                    destination =
                                        periodTable.gapAt(mouse.y)
                                }
                            }

                            onReleased: function(mouse) {
                                if (draggingRows && destination >= 0) {
                                    grpWin.step("move", {
                                        indices:
                                            grpWin.selection.slice(),
                                        destination: destination
                                    }, true)

                                } else if (collapseOnRelease
                                           && pressedRow >= 0) {
                                    grpWin.selectRow(pressedRow, 0)
                                }

                                resetDrag()
                            }

                            onCanceled: resetDrag()

                            onDoubleClicked: function(mouse) {
                                const row = periodTable.rowAt(mouse.y)

                                if (row >= 0
                                        && row < grpWin.rows.length) {
                                    grpWin.selectRow(row, 0)
                                    grpWin.editSelected()
                                }
                            }

                            onWheel: function(wheel) {
                                const delta = wheel.pixelDelta.y !== 0
                                              ? wheel.pixelDelta.y
                                              : wheel.angleDelta.y / 120
                                                * periodTable.rowHeight
                                                * 3

                                periodTable.scrollBy(-delta)

                                wheel.accepted = true
                            }
                        }

                        Timer {
                            interval: 35
                            repeat: true

                            running: dragArea.draggingRows

                            onTriggered: {
                                let delta = 0

                                if (dragArea.pointerY < 24)
                                    delta = -12
                                else if (dragArea.pointerY
                                         > periodTable.height - 24)
                                    delta = 12

                                if (!delta)
                                    return

                                periodTable.scrollBy(delta)

                                dragArea.destination =
                                    periodTable.gapAt(
                                        dragArea.pointerY
                                    )
                            }
                        }

                        Rectangle {
                            visible: dragArea.draggingRows
                                     && dragArea.destination >= 0

                            width: parent.width
                            height: 2

                            y: Math.max(
                                0,
                                Math.min(
                                    periodTable.height - height,
                                    dragArea.destination
                                    * periodTable.rowHeight
                                    - periodList.contentY
                                    + periodList.originY
                                )
                            )

                            color: theme.accent
                            z: 3
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.minimumHeight: 20

                spacing: 12

                Cell {
                    host: grpWin.host
                    text: grpWin.draft.conflict || ""

                    textStyle: theme.fBodyStrong
                    strong: true

                    color: theme.danger
                }

                Hint {
                    host: grpWin.host
                    Layout.fillWidth: false
                    Layout.preferredWidth: implicitWidth

                    text: grpWin.selection.length
                          ? qsTr("已选 ") + grpWin.selection.length
                            + " / " + grpWin.rows.length + qsTr(" 个时段")
                          : qsTr("共 ") + grpWin.rows.length + qsTr(" 个时段")
                }
            }
        }

        Divider { host: grpWin.host }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 56

            color: theme.surfaceSubtle

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 16

                spacing: 8

                Hint {
                    host: grpWin.host
                    text: qsTr("支持 Ctrl / Shift 多选，拖动可调整顺序")
                }

                Act {
                    host: grpWin.host
                    Layout.preferredWidth: 88
                    Layout.preferredHeight: theme.primaryHeight

                    text: qsTr("取消")

                    onClicked: grpWin.close()
                }

                Act {
                    host: grpWin.host
                    Layout.preferredWidth: 88
                    Layout.preferredHeight: theme.primaryHeight

                    text: qsTr("保存")
                    variant: "primary"

                    onClicked: grpWin.saveEditor()
                }
            }
        }
    }

    // --------------------------------------------------------
    // 批量修改类型
    // --------------------------------------------------------

    Basic.Dialog {
        id: batchDialog

        property var indices: []

        parent: grpWin.contentItem

        title: qsTr("修改类型")

        modal: true
        focus: true

        width: 360
        padding: 20

        x: Math.round((grpWin.width - width) / 2)
        y: Math.round((grpWin.height - height) / 2)

        closePolicy: Popup.CloseOnEscape

        header: null
        footer: null

        background: Rectangle {
            color: theme.surfaceRaised
            border.color: theme.border
            radius: theme.radiusPanel
        }

        contentItem: ColumnLayout {
            spacing: 14

            SectionTitle {
                host: grpWin.host
                text: batchDialog.title
                textStyle: theme.fDialogTitle
            }

            Cell {
                host: grpWin.host
                text: qsTr("将选中的时段改为:")
                textStyle: theme.fBody
            }

            LgCombo {
                Accessible.name: qsTr("批量类型")
                id: batchType

                Layout.fillWidth: true
                Layout.preferredHeight: theme.controlHeight

                model: host.bridge.typeLabels

                font: grpWin.face(theme.fControl)
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 6

                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                Act {
                    host: grpWin.host
                    Layout.preferredWidth: 80

                    text: qsTr("取消")
                    onClicked: batchDialog.reject()
                }

                Act {
                    host: grpWin.host
                    Layout.preferredWidth: 80

                    text: qsTr("确定")
                    variant: "primary"

                    onClicked: batchDialog.accept()
                }
            }
        }

        onAccepted: {
            grpWin.step("batch", {
                indices: indices,
                typeIndex: batchType.currentIndex
            }, true)
        }

        onRejected: grpWin.cancelStep()
    }
}
