pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import ".."
import "../../../qml_kit"

StrategyWindow {
    id: root

    geometryKey: "GroupPeriodEditDialog"

    minimumWidth: 820
    minimumHeight: 640

    initialWidth: 920
    initialHeight: 700

    title: stateData.editing
           ? "编辑策略组"
           : "新建策略组"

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

    property int rowHeight: skin.rowHeight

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

    // 仅用于绘制预览，不参与提交、校验及草稿计算。
    // 无法明确识别的显示格式不绘制，避免推断业务含义。
    function previewMinute(value) {
        let text = String(value).trim()

        if (text === "24:00") {
            return 1440
        }

        let parts = /^([01]?\d|2[0-3]):([0-5]\d)$/.exec(text)

        if (!parts) {
            return -1
        }

        return Number(parts[1]) * 60 + Number(parts[2])
    }

    readonly property var previewSegments: {
        let periods = root.stateData.periods
        let segments = []

        for (let i = 0; i < periods.length; ++i) {
            let period = periods[i]

            let start = root.previewMinute(period.start)
            let end = root.previewMinute(period.end)

            if (start < 0 || end < 0 || end <= start) {
                return []
            }

            // 不用显示层的覆盖顺序掩盖重叠区间。
            for (let j = 0; j < segments.length; ++j) {
                if (
                    start < segments[j].end
                    && end > segments[j].start
                ) {
                    return []
                }
            }

            segments.push({
                start: start,
                end: end,
                charge: period.charge,
                rowIndex: i
            })
        }

        return segments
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

    component UiText: Text {
        property var typeToken: root.skin.fBody
        property bool emphasized: false

        textFormat: Text.PlainText

        color: root.skin.textPrimary

        font: {
            if (typeof typeToken === "number") {
                return Qt.font({
                    pixelSize: typeToken,
                    weight: emphasized
                            ? Font.DemiBold
                            : Font.Normal
                })
            }

            return typeToken
        }

        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component Divider: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        color: root.skin.borderSubtle
    }

    component CommandDivider: Rectangle {
        Layout.preferredWidth: 1
        Layout.preferredHeight: 18

        color: root.skin.border
    }

    // Basic CheckBox 保留原生键盘、点击和三态逻辑。
    // 指示器使用几何图形，不依赖特殊字体。
    component MonthCheck: CheckBox {
        id: checkControl

        implicitHeight: root.skin.controlHeight

        padding: 0

        leftPadding: root.skin.sp2
        rightPadding: root.skin.sp2

        spacing: root.skin.sp2

        hoverEnabled: true

        readonly property bool hasMark:
            checkState !== Qt.Unchecked

        indicator: Rectangle {
            id: checkBoxShape

            implicitWidth: 16
            implicitHeight: 16

            x: checkControl.leftPadding

            y: Math.round(
                (checkControl.height - height) / 2
            )

            radius: Math.min(4, root.skin.radiusCtl)

            color: {
                if (!checkControl.enabled) {
                    return root.skin.disabledBg
                }

                if (checkControl.hasMark) {
                    if (checkControl.down) {
                        return root.skin.accentPressed
                    }

                    if (checkControl.hovered) {
                        return root.skin.accentHover
                    }

                    return root.skin.accent
                }

                if (checkControl.down) {
                    return root.skin.surfacePressed
                }

                return root.skin.surfaceInput
            }

            border.width: 1

            border.color: {
                if (!checkControl.enabled) {
                    return root.skin.border
                }

                if (checkControl.hasMark) {
                    return color
                }

                return checkControl.hovered
                        ? root.skin.accent
                        : root.skin.borderStrong
            }

            Item {
                anchors.centerIn: parent

                width: 12
                height: 12

                visible: checkControl.checkState === Qt.Checked

                Rectangle {
                    x: 0.8
                    y: 5.9

                    width: 5.5
                    height: 1.8

                    radius: 0.9

                    rotation: 45

                    color: root.skin.onAccent
                }

                Rectangle {
                    x: 3.4
                    y: 5.0

                    width: 8.5
                    height: 1.8

                    radius: 0.9

                    rotation: -48

                    color: root.skin.onAccent
                }
            }

            Rectangle {
                anchors.centerIn: parent

                width: 9
                height: 2

                radius: 1

                visible: checkControl.checkState
                         === Qt.PartiallyChecked

                color: root.skin.onAccent
            }
        }

        contentItem: UiText {
            leftPadding: checkControl.indicator.width
                         + checkControl.spacing

            text: checkControl.text

            typeToken: root.skin.fControl

            color: checkControl.enabled
                   ? root.skin.textPrimary
                   : root.skin.textDisabled
        }

        background: Rectangle {
            radius: root.skin.radiusCtl

            color: {
                if (!checkControl.enabled) {
                    return root.skin.transparent
                }

                if (checkControl.down) {
                    return root.skin.surfacePressed
                }

                if (checkControl.hovered) {
                    return root.skin.surfaceHover
                }

                return root.skin.transparent
            }

            border.width: checkControl.visualFocus ? 2 : 0
            border.color: root.skin.focus
        }
    }

    ColumnLayout {
        anchors.fill: parent

        spacing: 0

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.margins: root.skin.sp4

            spacing: root.skin.sp3

            // 策略组基本信息
            RowLayout {
                Layout.fillWidth: true

                spacing: root.skin.sp3

                UiText {
                    text: "策略组名称:"

                    typeToken: root.skin.fBodyStrong
                    emphasized: true
                }

                LgTextField {
                    id: nameField

                    Layout.fillWidth: true
                    Layout.minimumWidth: 120
                    Layout.preferredHeight: root.skin.inputHeight

                    placeholderText: "如:夏季高峰"

                    selectByMouse: true
                    hoverEnabled: true

                    leftPadding: root.skin.sp3
                    rightPadding: root.skin.sp3
                    topPadding: 0
                    bottomPadding: 0

                    verticalAlignment: TextInput.AlignVCenter

                    color: root.skin.textPrimary

                    placeholderTextColor:
                        root.skin.textTertiary

                    selectionColor: root.skin.accent
                    selectedTextColor: root.skin.onAccent

                    font: {
                        let token = root.skin.fControl

                        return typeof token === "number"
                                ? Qt.font({ pixelSize: token })
                                : token
                    }

                    background: Rectangle {
                        radius: root.skin.radiusCtl

                        color: nameField.enabled
                               ? root.skin.surfaceInput
                               : root.skin.disabledBg

                        border.width: 1

                        border.color: {
                            if (nameField.activeFocus) {
                                return root.skin.focus
                            }

                            if (nameField.hovered) {
                                return root.skin.borderStrong
                            }

                            return root.skin.border
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            anchors.leftMargin: 2
                            anchors.rightMargin: 2

                            height: nameField.activeFocus ? 2 : 1

                            radius: 1

                            color: nameField.activeFocus
                                   ? root.skin.accent
                                   : root.skin.borderStrong
                        }
                    }
                }

                Rectangle {
                    implicitWidth: Math.min(
                        180,
                        provinceLabel.implicitWidth
                        + root.skin.sp3 * 2
                    )

                    implicitHeight: 26

                    radius: root.skin.radiusCtl

                    color: root.skin.surfaceSubtle

                    border.width: 1
                    border.color: root.skin.borderSubtle

                    UiText {
                        id: provinceLabel

                        anchors.fill: parent

                        anchors.leftMargin: root.skin.sp3
                        anchors.rightMargin: root.skin.sp3

                        text: root.stateData.province

                        typeToken: root.skin.fCaption

                        color: root.skin.textSecondary

                        horizontalAlignment: Text.AlignHCenter
                    }
                }
            }

            // 月份选择工作面
            Rectangle {
                Layout.fillWidth: true

                implicitHeight: monthLayout.implicitHeight
                                + root.skin.sp2 * 2

                radius: root.skin.radiusPanel

                color: root.skin.surface

                border.width: 1
                border.color: root.skin.border

                ColumnLayout {
                    id: monthLayout

                    anchors.fill: parent

                    anchors.leftMargin: root.skin.sp3
                    anchors.rightMargin: root.skin.sp3
                    anchors.topMargin: root.skin.sp2
                    anchors.bottomMargin: root.skin.sp2

                    spacing: root.skin.sp1

                    RowLayout {
                        Layout.fillWidth: true

                        spacing: root.skin.sp3

                        UiText {
                            Layout.leftMargin: root.skin.sp2

                            text: "适用月份"

                            typeToken: root.skin.fSectionTitle

                            emphasized: true
                        }

                        Rectangle {
                            implicitWidth: monthCount.implicitWidth
                                           + root.skin.sp2 * 2

                            implicitHeight: 22

                            radius: root.skin.radiusCtl

                            color: root.skin.surfaceSubtle

                            UiText {
                                id: monthCount

                                anchors.centerIn: parent

                                text: "已选 "
                                      + root.stateData.months.length
                                      + " / 12"

                                typeToken: root.skin.fCaption

                                color: root.skin.textSecondary
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        MonthCheck {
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

                    Divider {}

                    GridLayout {
                        Layout.fillWidth: true

                        columns: 6

                        columnSpacing: root.skin.sp3
                        rowSpacing: 0

                        Repeater {
                            model: 12

                            delegate: MonthCheck {
                                id: monthCheck

                                required property int index

                                readonly property int month:
                                    index + 1

                                Layout.fillWidth: true
                                Layout.preferredWidth: 100

                                Layout.preferredHeight:
                                    root.skin.controlHeight - 2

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

            // 时段工作面
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 150

                radius: root.skin.radiusPanel

                color: root.skin.surface

                border.width: 1
                border.color: root.skin.border

                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 1

                    spacing: 0

                    // 时段命令栏
                    Item {
                        Layout.fillWidth: true

                        Layout.preferredHeight:
                            root.skin.toolbarHeight

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: root.skin.sp2
                            anchors.rightMargin: root.skin.sp2

                            spacing: root.skin.sp1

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

                                enabled:
                                    root.stateData.periods.length > 0

                                onClicked: root.clearAll()
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "改类型"

                                enabled: root.selectedRows.length > 0

                                onClicked: root.changeSelectedType()
                            }

                            CommandDivider {
                                Layout.leftMargin: root.skin.sp1
                                Layout.rightMargin: root.skin.sp1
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
                                Layout.minimumWidth: 0
                            }

                            CommandDivider {
                                Layout.leftMargin: root.skin.sp1
                                Layout.rightMargin: root.skin.sp1
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "撤销"

                                enabled: root.stateData.canUndo

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "撤销 Ctrl+Z"

                                onClicked: root.undo()
                            }

                            StrategyButton {
                                skin: root.skin

                                text: "重做"

                                enabled: root.stateData.canRedo

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "重做 Ctrl+Y"

                                onClicked: root.redo()
                            }
                        }
                    }

                    Divider {}

                    // 时段表头
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: root.skin.rowHeight

                        color: root.skin.surfaceSubtle

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: root.skin.sp3
                            anchors.rightMargin: root.skin.sp5

                            spacing: root.skin.sp3

                            UiText {
                                Layout.minimumWidth: 42
                                Layout.preferredWidth: 42
                                Layout.maximumWidth: 42

                                text: "排序"

                                typeToken: root.skin.fTableHeader
                                emphasized: true

                                color: root.skin.textSecondary

                                horizontalAlignment: Text.AlignHCenter
                            }

                            UiText {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: 160

                                text: "开始"

                                typeToken: root.skin.fTableHeader
                                emphasized: true

                                color: root.skin.textSecondary
                            }

                            UiText {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: 160

                                text: "结束"

                                typeToken: root.skin.fTableHeader
                                emphasized: true

                                color: root.skin.textSecondary
                            }

                            UiText {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: 220

                                text: "类型"

                                typeToken: root.skin.fTableHeader
                                emphasized: true

                                color: root.skin.textSecondary
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            color: root.skin.borderSubtle
                        }
                    }

                    // 时段列表和拖放插入线
                    Item {
                        id: periodsViewport

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: root.rowHeight * 2

                        clip: true

                        ListView {
                            id: periodsView

                            anchors.fill: parent

                            model: root.stateData.periods

                            clip: true

                            interactive: !root.dragging

                            boundsBehavior: Flickable.StopAtBounds

                            // 拖动自动滚动时保持源 delegate 不被回收。
                            cacheBuffer: Math.max(
                                height,
                                count * root.rowHeight
                            )

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: periodRow

                                required property int index
                                required property var modelData

                                readonly property bool selected:
                                    root.selectedRows.indexOf(index)
                                    >= 0

                                readonly property bool rowHovered:
                                    rowMouse.containsMouse
                                    || dragHandle.containsMouse

                                width: periodsView.width
                                height: root.rowHeight

                                color: {
                                    if (selected) {
                                        if (!root.active) {
                                            return root.skin.selectionInactive
                                        }

                                        return rowHovered
                                                ? root.skin.selectionHover
                                                : root.skin.selection
                                    }

                                    if (rowMouse.pressed) {
                                        return root.skin.surfacePressed
                                    }

                                    if (rowHovered) {
                                        return root.skin.surfaceHover
                                    }

                                    return root.skin.surface
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.verticalCenter:
                                        parent.verticalCenter

                                    anchors.leftMargin: 2

                                    width: 3
                                    height: Math.min(
                                        18,
                                        parent.height - 8
                                    )

                                    radius: 1.5

                                    visible: periodRow.selected

                                    color: root.skin.accent
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom

                                    height: 1

                                    visible: !periodRow.selected

                                    color: root.skin.borderSubtle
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

                                    anchors.leftMargin: root.skin.sp3
                                    anchors.rightMargin: root.skin.sp5

                                    spacing: root.skin.sp3

                                    // 六点拖动手柄，避免特殊字形依赖。
                                    Item {
                                        Layout.minimumWidth: 42
                                        Layout.preferredWidth: 42
                                        Layout.maximumWidth: 42
                                        Layout.fillHeight: true

                                        Rectangle {
                                            anchors.centerIn: parent

                                            width: 28
                                            height: 24

                                            radius: root.skin.radiusCtl

                                            color: {
                                                if (dragHandle.pressed) {
                                                    return root.skin.surfacePressed
                                                }

                                                if (dragHandle.containsMouse) {
                                                    return root.skin.surfaceRaised
                                                }

                                                return root.skin.transparent
                                            }
                                        }

                                        Grid {
                                            anchors.centerIn: parent

                                            columns: 2

                                            rowSpacing: 3
                                            columnSpacing: 3

                                            Repeater {
                                                model: 6

                                                delegate: Rectangle {
                                                    width: 3
                                                    height: 3

                                                    radius: 1.5

                                                    color: dragHandle.pressed
                                                           || dragHandle.containsMouse
                                                           ? root.skin.accent
                                                           : root.skin.textTertiary
                                                }
                                            }
                                        }

                                        MouseArea {
                                            id: dragHandle

                                            anchors.fill: parent

                                            hoverEnabled: true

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

                                    UiText {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredWidth: 160

                                        text: periodRow.modelData.start

                                        typeToken: root.skin.fTable

                                        color: root.skin.textPrimary
                                    }

                                    UiText {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredWidth: 160

                                        text: periodRow.modelData.end

                                        typeToken: root.skin.fTable

                                        color: root.skin.textPrimary
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredWidth: 220
                                        Layout.fillHeight: true

                                        Rectangle {
                                            id: typeBadge

                                            readonly property bool charge:
                                                periodRow.modelData.charge

                                            readonly property color stateColor:
                                                charge
                                                ? root.skin.ok
                                                : root.skin.danger

                                            anchors.verticalCenter:
                                                parent.verticalCenter

                                            width: Math.min(
                                                parent.width,
                                                typeLabel.implicitWidth
                                                + root.skin.sp3 * 2
                                                + 10
                                            )

                                            height: Math.min(
                                                23,
                                                parent.height - 4
                                            )

                                            radius: root.skin.radiusCtl

                                            color: charge
                                                   ? root.skin.okBg
                                                   : root.skin.dangerBg

                                            border.width: 1

                                            border.color: Qt.rgba(
                                                stateColor.r,
                                                stateColor.g,
                                                stateColor.b,
                                                0.18
                                            )

                                            Rectangle {
                                                anchors.left: parent.left

                                                anchors.leftMargin:
                                                    root.skin.sp2

                                                anchors.verticalCenter:
                                                    parent.verticalCenter

                                                width: 6
                                                height: 6

                                                radius: 3

                                                color: typeBadge.stateColor
                                            }

                                            UiText {
                                                id: typeLabel

                                                anchors.fill: parent

                                                anchors.leftMargin:
                                                    root.skin.sp2 + 12

                                                anchors.rightMargin:
                                                    root.skin.sp2

                                                text: periodRow.modelData
                                                      .typeLabel

                                                typeToken: root.skin.fCaption
                                                emphasized: true

                                                color: typeBadge.stateColor

                                                horizontalAlignment:
                                                    Text.AlignHCenter
                                            }
                                        }
                                    }
                                }
                            }

                            UiText {
                                anchors.centerIn: parent

                                width: Math.max(
                                    0,
                                    parent.width - root.skin.sp4 * 2
                                )

                                visible: periodsView.count === 0

                                text: "暂无时段，请添加或应用快速模板"

                                typeToken: root.skin.fBody

                                color: root.skin.textTertiary

                                horizontalAlignment: Text.AlignHCenter
                            }
                        }

                        Rectangle {
                            id: dropIndicator

                            visible: root.dragging
                                     && root.dropSlot >= 0

                            z: 10

                            x: 0

                            width: parent.width
                            height: 2

                            color: root.skin.accent

                            y: Math.max(
                                0,
                                Math.min(
                                    parent.height - height,
                                    root.dropSlot * root.rowHeight
                                    - periodsView.contentY
                                    + periodsView.originY
                                )
                            )

                            Rectangle {
                                anchors.left: parent.left
                                anchors.verticalCenter:
                                    parent.verticalCenter

                                width: 6
                                height: 6

                                radius: 3

                                color: root.skin.accent
                            }
                        }
                    }

                    // 只读 24 小时预览。
                    // 无有效显示数据时不额外占用列表高度。
                    Divider {
                        visible: root.previewSegments.length > 0
                    }

                    Item {
                        id: timeline

                        Layout.fillWidth: true
                        Layout.preferredHeight: 40

                        visible: root.previewSegments.length > 0

                        Item {
                            id: timelineContent

                            anchors.fill: parent

                            anchors.leftMargin: root.skin.sp4
                            anchors.rightMargin: root.skin.sp4

                            Rectangle {
                                id: timelineTrack

                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top

                                anchors.topMargin: 6

                                height: 10

                                radius: 3

                                color: root.skin.surfaceSubtle

                                border.width: 1
                                border.color: root.skin.borderSubtle

                                clip: true

                                Repeater {
                                    model: root.previewSegments

                                    delegate: Rectangle {
                                        id: timelineSegment

                                        required property var modelData

                                        readonly property bool selected:
                                            root.selectedRows.indexOf(
                                                modelData.rowIndex
                                            ) >= 0

                                        x: Math.round(
                                            timelineTrack.width
                                            * modelData.start / 1440
                                        )

                                        width: Math.max(
                                            0,
                                            Math.round(
                                                timelineTrack.width
                                                * modelData.end / 1440
                                            ) - x
                                        )

                                        height: timelineTrack.height

                                        color: modelData.charge
                                               ? root.skin.ok
                                               : root.skin.danger

                                        opacity: selected ? 1.0 : 0.68

                                        border.width: selected ? 1 : 0
                                        border.color: root.skin.focus

                                        Rectangle {
                                            anchors.right: parent.right
                                            anchors.top: parent.top
                                            anchors.bottom: parent.bottom

                                            width: 1

                                            visible: parent.width > 3

                                            color: root.skin.surface
                                        }
                                    }
                                }
                            }

                            Repeater {
                                model: 5

                                delegate: UiText {
                                    required property int index

                                    y: 18

                                    x: Math.max(
                                        0,
                                        Math.min(
                                            timelineContent.width - width,
                                            timelineContent.width
                                            * index / 4 - width / 2
                                        )
                                    )

                                    text: String(index * 6)
                                          .padStart(2, "0")
                                          + ":00"

                                    typeToken: root.skin.fCaption

                                    color: root.skin.textTertiary
                                }
                            }
                        }
                    }
                }
            }

            // 冲突信息保持后端原文；不在 QML 内重新判断保存权限。
            Rectangle {
                id: conflictPanel

                readonly property bool hasConflict:
                    !!root.stateData.conflict

                Layout.fillWidth: true

                implicitHeight: Math.max(
                    26,
                    conflictRow.implicitHeight
                    + (hasConflict ? root.skin.sp2 * 2 : 0)
                )

                radius: root.skin.radiusCtl

                color: hasConflict
                       ? root.skin.dangerBg
                       : root.skin.transparent

                border.width: hasConflict ? 1 : 0

                border.color: Qt.rgba(
                    root.skin.danger.r,
                    root.skin.danger.g,
                    root.skin.danger.b,
                    0.22
                )

                RowLayout {
                    id: conflictRow

                    anchors.fill: parent

                    anchors.leftMargin: conflictPanel.hasConflict
                                        ? root.skin.sp3
                                        : 0

                    anchors.rightMargin: conflictPanel.hasConflict
                                         ? root.skin.sp3
                                         : 0

                    anchors.topMargin: conflictPanel.hasConflict
                                       ? root.skin.sp2
                                       : 0

                    anchors.bottomMargin: conflictPanel.hasConflict
                                          ? root.skin.sp2
                                          : 0

                    spacing: root.skin.sp2

                    Rectangle {
                        Layout.preferredWidth: 3
                        Layout.preferredHeight: 16

                        visible: conflictPanel.hasConflict

                        radius: 1.5

                        color: root.skin.danger
                    }

                    UiText {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: root.stateData.conflict

                        typeToken: root.skin.fCaption

                        color: root.skin.danger

                        emphasized: true

                        wrapMode: Text.Wrap
                        elide: Text.ElideNone
                    }

                    UiText {
                        text: root.selectedRows.length
                              ? "已选 "
                                + root.selectedRows.length
                                + " 项"
                              : "共 "
                                + root.stateData.periods.length
                                + " 个时段"

                        typeToken: root.skin.fCaption

                        color: root.skin.textSecondary
                    }
                }
            }
        }

        // 底部操作栏
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 56
            Layout.minimumHeight: 56

            color: root.skin.surfaceSubtle

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1

                color: root.skin.border
            }

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: root.skin.sp4
                anchors.rightMargin: root.skin.sp4

                spacing: root.skin.sp2

                UiText {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: "支持 Ctrl / Shift 多选，拖动左侧手柄调整顺序"

                    typeToken: root.skin.fCaption

                    color: root.skin.textSecondary
                }

                StrategyButton {
                    skin: root.skin

                    Layout.minimumWidth: 88

                    text: "取消"

                    onClicked: root.close()
                }

                StrategyButton {
                    skin: root.skin

                    Layout.minimumWidth: 88

                    text: "保存"
                    kind: "primary"

                    onClicked: root.saveGroup()
                }
            }
        }
    }
}
