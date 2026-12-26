
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "GroupPeriodEditDialog"

    minimumWidth: 820
    minimumHeight: 640

    initialWidth: 850
    initialHeight: 640

    title: stateData.editing
           ? "📋 编辑策略组"
           : "📋 新建策略组"

    property var stateData: ({
        province: "",
        name: "",
        editing: false,
        months: [],
        periods: [],
        labels: [],
        conflict: "",
        canUndo: false,
        canRedo: false
    })

    property bool sessionOpen: false

    property var selectedRows: []
    property int selectionAnchor: -1

    property int rowHeight: 40

    property bool dragging: false
    property int dropSlot: -1
    property real dragY: 0

    signal groupSaved(string province, string groupName)

    function openGroup(provinceName, groupName) {
        let result = run(
            "beginGroup",
            {
                province: provinceName,
                group: groupName || ""
            }
        )

        if (!result) {
            return
        }

        stateData = result.data

        nameField.text = stateData.name

        selectedRows = []
        selectionAnchor = -1

        sessionOpen = true

        present()

        nameField.forceActiveFocus()

        if (stateData.editing) {
            nameField.selectAll()
        }
    }

    function applyState(data, keepSelection) {
        stateData = data

        if (!keepSelection) {
            selectedRows = []
            selectionAnchor = -1
        }
    }

    function perform(operation, args, keepSelection) {
        let result = run(operation, args || {})

        if (!result) {
            return false
        }

        applyState(result.data, !!keepSelection)

        return true
    }

    function setMonth(month, checked) {
        perform(
            "setMonth",
            {
                month: month,
                checked: checked
            },
            true
        )
    }

    function selectRow(index, modifiers) {
        if (
            (modifiers & Qt.ShiftModifier)
            && selectionAnchor >= 0
        ) {
            let first = Math.min(selectionAnchor, index)
            let last = Math.max(selectionAnchor, index)

            let rows = []

            for (let i = first; i <= last; ++i) {
                rows.push(i)
            }

            selectedRows = rows
            return
        }

        if (modifiers & Qt.ControlModifier) {
            let rows = selectedRows.slice()
            let pos = rows.indexOf(index)

            if (pos < 0) {
                rows.push(index)
            } else {
                rows.splice(pos, 1)
            }

            rows.sort(function(a, b) {
                return a - b
            })

            selectedRows = rows
            selectionAnchor = index

            return
        }

        selectedRows = [index]
        selectionAnchor = index
    }

    function editSelected() {
        if (!selectedRows.length) {
            return
        }

        periodEditor.openPeriod(selectedRows[0])
    }

    function deleteSelected() {
        if (!selectedRows.length) {
            return
        }

        let rows = selectedRows.slice()

        confirm(
            "确认",
            "删除选中的 " + rows.length + " 个时段?",
            function() {
                root.perform(
                    "deletePeriods",
                    { indices: rows },
                    false
                )
            }
        )
    }

    function clearAll() {
        if (!stateData.periods.length) {
            return
        }

        confirm(
            "确认",
            "清空所有时段?",
            function() {
                root.perform(
                    "clearPeriods",
                    {},
                    false
                )
            }
        )
    }

    function changeSelectedType() {
        if (!selectedRows.length) {
            return
        }

        let rows = selectedRows.slice()

        choose(
            "修改类型",
            "将选中的时段改为:",
            stateData.labels,
            function(typeIndex) {
                root.perform(
                    "changeType",
                    {
                        indices: rows,
                        typeIndex: typeIndex
                    },
                    false
                )
            }
        )
    }

    function undo() {
        if (stateData.canUndo) {
            perform("undo", {}, false)
        }
    }

    function redo() {
        if (stateData.canRedo) {
            perform("redo", {}, false)
        }
    }

    function startDrag(index, pointerY) {
        if (selectedRows.indexOf(index) < 0) {
            selectedRows = [index]
            selectionAnchor = index
        }

        dragging = true
        dragY = pointerY

        updateDropSlot()
    }

    function updateDropSlot() {
        let contentPosition =
            periodsView.contentY
            - periodsView.originY
            + dragY

        dropSlot = Math.max(
            0,
            Math.min(
                stateData.periods.length,
                Math.floor(
                    (contentPosition + rowHeight / 2)
                    / rowHeight
                )
            )
        )
    }

    function finishDrag() {
        if (!dragging) {
            return
        }

        dragging = false

        let destination = dropSlot

        dropSlot = -1

        if (destination < 0 || !selectedRows.length) {
            return
        }

        let result = run(
            "movePeriods",
            {
                indices: selectedRows.slice(),
                destination: destination
            }
        )

        if (!result) {
            return
        }

        stateData = result.data

        selectedRows =
            result.data.selectedIndices || []

        selectionAnchor =
            selectedRows.length > 0
            ? selectedRows[0]
            : -1
    }

    function cancelDrag() {
        dragging = false
        dropSlot = -1
    }

    function saveGroup() {
        let result = run(
            "saveGroup",
            { name: nameField.text }
        )

        if (!result) {
            // 保存前重新读取冲突状态，覆盖外部配置变化。
            let snapshot = api.call("draft", {})

            if (snapshot.ok) {
                applyState(snapshot.data, true)
            }

            return
        }

        sessionOpen = false

        groupSaved(
            result.data.province,
            result.data.name
        )

        close()
    }

    onClosing: function(closeEvent) {
        cancelDrag()

        if (sessionOpen) {
            api.call("cancelGroup", {})
            sessionOpen = false
        }
    }

    Shortcut {
        sequence: "Ctrl+Z"

        enabled: root.visible
                 && root.active
                 && !root.messageVisible
                 && !periodEditor.visible
                 && root.stateData.canUndo

        onActivated: root.undo()
    }

    Shortcut {
        sequence: "Ctrl+Y"

        enabled: root.visible
                 && root.active
                 && !root.messageVisible
                 && !periodEditor.visible
                 && root.stateData.canRedo

        onActivated: root.redo()
    }

    Timer {
        interval: 32
        repeat: true

        running: root.dragging

        onTriggered: {
            let delta = 0

            if (root.dragY < 28) {
                delta = -12
            } else if (
                root.dragY > periodsView.height - 28
            ) {
                delta = 12
            }

            if (delta === 0) {
                return
            }

            let firstY = periodsView.originY

            let lastY = firstY + Math.max(
                0,
                periodsView.contentHeight
                - periodsView.height
            )

            periodsView.contentY = Math.max(
                firstY,
                Math.min(
                    lastY,
                    periodsView.contentY + delta
                )
            )

            root.updateDropSlot()
        }
    }

    PeriodEditDialog {
        id: periodEditor

        api: root.api
        skin: root.skin

        transientParent: root

        onPeriodSaved: function(data) {
            root.applyState(data, false)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20

        spacing: 10

        RowLayout {
            Layout.fillWidth: true

            spacing: 12

            Label {
                text: "🏷 策略组名称:"

                color: root.textColor

                font.pixelSize: root.fontNormal
                font.bold: true
            }

            TextField {
                id: nameField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                placeholderText: "如:夏季高峰"

                selectByMouse: true
            }

            Label {
                text: root.stateData.province

                color: root.mutedColor
                font.pixelSize: root.fontSmall
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 158

            color: root.panelColor
            radius: root.radiusNormal

            border.width: 1
            border.color: root.lineColor

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 12

                spacing: 3

                RowLayout {
                    Layout.fillWidth: true

                    Label {
                        text: "📅 适用月份"

                        color: root.textColor
                        font.bold: true
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    Label {
                        text: "已选 "
                              + root.stateData.months.length
                              + " / 12"

                        color: root.mutedColor
                        font.pixelSize: root.fontSmall
                    }

                    CheckBox {
                        implicitHeight: theme.ctlSm
                        id: allMonthsCheck

                        text: "全选所有月份"

                        tristate: true

                        checkState: {
                            let count =
                                root.stateData.months.length

                            if (count === 12) {
                                return Qt.Checked
                            }

                            if (count > 0) {
                                return Qt.PartiallyChecked
                            }

                            return Qt.Unchecked
                        }

                        nextCheckState: function() {
                            return checkState === Qt.Checked
                                    ? Qt.Unchecked
                                    : Qt.Checked
                        }

                        onClicked: {
                            root.perform(
                                "setAllMonths",
                                {
                                    checked:
                                        checkState === Qt.Checked
                                },
                                true
                            )
                        }
                    }
                }

                GridLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    columns: 4
                    columnSpacing: 18
                    rowSpacing: 0

                    Repeater {
                        model: 12

                        delegate: CheckBox {
                            required property int index

                            readonly property int month:
                                index + 1

                            Layout.fillWidth: true
                            Layout.preferredHeight: 29

                            text: month + "月"

                            checked:
                                root.stateData.months
                                    .indexOf(month) >= 0

                            onClicked: {
                                root.setMonth(month, checked)
                            }
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 128

            color: root.panelColor
            radius: root.radiusNormal

            border.width: 1
            border.color: root.lineColor

            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 36

                    color: root.raisedColor

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 10
                        anchors.rightMargin: 12

                        spacing: 8

                        Label {
                            Layout.preferredWidth: 30

                            text: "排序"

                            color: root.mutedColor
                            font.pixelSize: root.fontSmall
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 160

                            text: "开始"

                            color: root.textColor
                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 160

                            text: "结束"

                            color: root.textColor
                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 220

                            text: "类型"

                            color: root.textColor
                            font.bold: true
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true

                    ListView {
                        id: periodsView

                        anchors.fill: parent

                        model: root.stateData.periods

                        clip: true

                        interactive: !root.dragging

                        boundsBehavior: Flickable.StopAtBounds

                        // 时段列表通常很短；拖动自动滚动时
                        // 保持源 delegate 不被回收。
                        cacheBuffer: Math.max(
                            height,
                            count * root.rowHeight
                        )

                        ScrollBar.vertical: ScrollBar {}

                        delegate: Rectangle {
                            id: periodRow

                            required property int index
                            required property var modelData

                            readonly property bool selected:
                                root.selectedRows.indexOf(index)
                                >= 0

                            width: periodsView.width
                            height: root.rowHeight

                            color: selected
                                   ? root.tint(
                                         root.accentColor,
                                         0.17
                                     )
                                   : rowMouse.containsMouse
                                     ? root.tint(
                                           root.accentColor,
                                           0.06
                                       )
                                     : root.panelColor

                            Rectangle {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom

                                height: 1
                                color: root.lineColor
                            }

                            MouseArea {
                                id: rowMouse

                                anchors.fill: parent

                                hoverEnabled: true

                                onClicked: function(mouse) {
                                    root.selectRow(
                                        periodRow.index,
                                        mouse.modifiers
                                    )
                                }

                                onDoubleClicked: function(mouse) {
                                    root.selectedRows = [
                                        periodRow.index
                                    ]

                                    root.selectionAnchor =
                                        periodRow.index

                                    root.editSelected()
                                }
                            }

                            RowLayout {
                                anchors.fill: parent

                                anchors.leftMargin: 10
                                anchors.rightMargin: 12

                                spacing: 8

                                Item {
                                    Layout.preferredWidth: 30
                                    Layout.fillHeight: true

                                    Label {
                                        anchors.centerIn: parent

                                        text: "⠿"

                                        font.pixelSize:
                                            root.fontLarge

                                        color: root.mutedColor
                                    }

                                    MouseArea {
                                        id: dragHandle

                                        anchors.fill: parent

                                        preventStealing: true

                                        cursorShape:
                                            pressed
                                            ? Qt.ClosedHandCursor
                                            : Qt.OpenHandCursor

                                        onPressed: function(mouse) {
                                            let point = mapToItem(
                                                periodsView,
                                                mouse.x,
                                                mouse.y
                                            )

                                            root.startDrag(
                                                periodRow.index,
                                                point.y
                                            )
                                        }

                                        onPositionChanged:
                                            function(mouse) {
                                                if (!pressed) {
                                                    return
                                                }

                                                let point = mapToItem(
                                                    periodsView,
                                                    mouse.x,
                                                    mouse.y
                                                )

                                                root.dragY = point.y

                                                root.updateDropSlot()
                                            }

                                        onReleased: root.finishDrag()

                                        onCanceled: root.cancelDrag()
                                    }
                                }

                                Label {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 160

                                    text: periodRow.modelData.start

                                    color: root.textColor
                                }

                                Label {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 160

                                    text: periodRow.modelData.end

                                    color: root.textColor
                                }

                                Item {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 220
                                    Layout.fillHeight: true

                                    Rectangle {
                                        anchors.verticalCenter:
                                            parent.verticalCenter

                                        width: Math.min(
                                            parent.width,
                                            typeLabel.implicitWidth
                                            + 22
                                        )

                                        height: 26

                                        radius: root.radiusSmall

                                        color: root.tint(
                                            periodRow.modelData.charge
                                            ? root.successColor
                                            : root.dangerColor,
                                            0.13
                                        )

                                        Label {
                                            id: typeLabel

                                            anchors.centerIn: parent

                                            text:
                                                periodRow.modelData
                                                    .typeLabel

                                            color:
                                                periodRow.modelData.charge
                                                ? root.successColor
                                                : root.dangerColor

                                            font.bold: true

                                            font.pixelSize:
                                                root.fontSmall
                                        }
                                    }
                                }
                            }
                        }

                        Label {
                            anchors.centerIn: parent

                            visible: periodsView.count === 0

                            text: "暂无时段，请添加或应用快速模板"

                            color: root.mutedColor
                        }
                    }

                    Rectangle {
                        visible: root.dragging
                                 && root.dropSlot >= 0

                        z: 10

                        x: 0

                        width: parent.width
                        height: 2

                        color: root.accentColor

                        y: root.dropSlot * root.rowHeight
                           - periodsView.contentY
                           + periodsView.originY
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Label {
                Layout.fillWidth: true

                text: root.stateData.conflict

                color: root.dangerColor
                font.bold: true

                font.pixelSize: root.fontSmall

                wrapMode: Text.WordWrap
            }

            Label {
                text: root.selectedRows.length
                      ? "已选 " + root.selectedRows.length + " 项"
                      : "共 "
                        + root.stateData.periods.length
                        + " 个时段"

                color: root.mutedColor
                font.pixelSize: root.fontSmall
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 7

            StrategyButton {
                skin: root.skin

                text: "添加"
                kind: "primary"

                onClicked: periodEditor.openPeriod(-1)
            }

            StrategyButton {
                skin: root.skin

                text: "编辑"

                enabled: root.selectedRows.length > 0

                onClicked: root.editSelected()
            }

            StrategyButton {
                skin: root.skin

                text: "删除"
                kind: "danger"

                enabled: root.selectedRows.length > 0

                onClicked: root.deleteSelected()
            }

            StrategyButton {
                skin: root.skin

                text: "清空"

                enabled: root.stateData.periods.length > 0

                onClicked: root.clearAll()
            }

            StrategyButton {
                skin: root.skin

                text: "改类型"

                enabled: root.selectedRows.length > 0

                onClicked: root.changeSelectedType()
            }

            StrategyButton {
                skin: root.skin

                text: "经典模板"

                onClicked: root.perform(
                    "preset",
                    { kind: "classic" },
                    false
                )
            }

            StrategyButton {
                skin: root.skin

                text: "夏季模板"

                onClicked: root.perform(
                    "preset",
                    { kind: "summer" },
                    false
                )
            }

            Item {
                Layout.fillWidth: true
            }

            StrategyButton {
                skin: root.skin

                text: "撤销"

                enabled: root.stateData.canUndo

                ToolTip.visible: hovered
                ToolTip.text: "撤销 Ctrl+Z"

                onClicked: root.undo()
            }

            StrategyButton {
                skin: root.skin

                text: "重做"

                enabled: root.stateData.canRedo

                ToolTip.visible: hovered
                ToolTip.text: "重做 Ctrl+Y"

                onClicked: root.redo()
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            color: root.lineColor
        }

        RowLayout {
            Layout.fillWidth: true

            Label {
                Layout.fillWidth: true

                text: "支持 Ctrl / Shift 多选，拖动左侧手柄调整顺序"

                color: root.mutedColor
                font.pixelSize: root.fontSmall
            }

            StrategyButton {
                skin: root.skin
                text: "取消"

                onClicked: root.close()
            }

            StrategyButton {
                skin: root.skin

                text: "保存"
                kind: "primary"

                onClicked: root.saveGroup()
            }
        }
    }
}
