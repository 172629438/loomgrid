import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

StrategyWindow {
    id: mgr

    readonly property var bridge: app.strategy

    property string selectedProvince: ""
    property int selectedGroup: -1

    title: "充放时段策略管理"
    geometryKey: "ChargeDischargeManagerDialog"

    width: 550
    height: 400
    minimumWidth: 520
    minimumHeight: 400

    // ------------------------------------------------------------
    // 通用按钮、列标题
    // ------------------------------------------------------------

    component Act: Basic.Button {
        id: control

        property string variant: "secondary"
        property bool compact: false

        implicitHeight: compact ? 26 : 32
        leftPadding: compact ? 9 : 13
        rightPadding: compact ? 9 : 13

        font.pixelSize: theme.fs3
        font.weight: Font.DemiBold

        hoverEnabled: true

        background: Rectangle {
            radius: theme.rad2

            color: control.variant === "primary"
                   ? theme.accent
                   : control.variant === "danger"
                     ? theme.danger : theme.bgRaised

            border.width: 1

            border.color: control.variant === "primary"
                          ? theme.accent
                          : control.variant === "danger"
                            ? theme.danger
                            : control.hovered
                              ? theme.accent : theme.lineSubtle

            opacity: !control.enabled ? 0.4
                     : control.down ? 0.75 : 1
        }

        contentItem: Text {
            text: control.text
            font: control.font

            color: control.variant === "primary"
                   ? theme.accentInk
                   : control.variant === "danger"
                     ? "#FFFFFF" : theme.textPrimary

            opacity: control.enabled ? 1 : 0.5

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }

        HoverHandler {
            cursorShape: Qt.PointingHandCursor
        }
    }

    component Cell: Label {
        Layout.fillWidth: true
        Layout.preferredWidth: 100

        color: theme.textPrimary
        font.pixelSize: theme.fs3
        textFormat: Text.PlainText
        elide: Text.ElideRight

        verticalAlignment: Text.AlignVCenter
    }

    component Head: Label {
        Layout.fillWidth: true
        Layout.preferredWidth: 100

        color: theme.textSecondary
        font.pixelSize: theme.fs2
        font.weight: Font.DemiBold
    }

    // ------------------------------------------------------------
    // 一级：省份树
    // ------------------------------------------------------------

    function openManager() {
        selectedProvince = ""
        selectedGroup = -1

        const result = bridge.reload()

        present()

        if (!result.ok)
            report(result)
    }

    function resetSelection() {
        selectedProvince = ""
        selectedGroup = -1
    }

    function selectNode(province, groupIndex) {
        selectedProvince = province
        selectedGroup = groupIndex
    }

    function mutateProvince(op, oldName, value) {
        const result = bridge.province(op, oldName, value)

        if (report(result))
            resetSelection()
    }

    function newProvince() {
        prompt("新建省份", "输入省份名称:", "", function(value) {
            if (value.trim())
                mgr.mutateProvince("add", "", value)
        })
    }

    function renameProvince() {
        if (!selectedProvince) {
            alert("提示", "请先在左侧树中选中要重命名的省份")
            return
        }

        if (selectedGroup >= 0) {
            alert("提示", "请选中省份节点（而非策略组）进行重命名")
            return
        }

        const oldName = selectedProvince

        prompt("重命名省份", "输入新名称:", oldName, function(value) {
            if (value.trim() && value.trim() !== oldName)
                mgr.mutateProvince("rename", oldName, value)
        })
    }

    function editProvince() {
        if (selectedProvince)
            provWin.openProvince(selectedProvince)
    }

    function deleteProvince() {
        if (!selectedProvince)
            return

        const name = selectedProvince

        ask("删除省份“" + name + "”及其所有策略组？", function() {
            mgr.mutateProvince("delete", name, "")
        })
    }

    function acceptManager() {
        if (!selectedProvince || report(bridge.choose(selectedProvince)))
            close()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            color: theme.bgPanel
            radius: theme.rad2
            border.color: theme.lineSubtle

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 8
                spacing: 4

                RowLayout {
                    Layout.fillWidth: true
                    Layout.leftMargin: 8
                    Layout.rightMargin: 8

                    Head { text: "省份/策略组" }
                    Head { text: "月份/时段数" }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: theme.lineSubtle
                }

                ScrollView {
                    id: provinceScroll

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true
                    contentWidth: availableWidth
                    contentHeight: treeColumn.implicitHeight

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    Column {
                        id: treeColumn

                        width: provinceScroll.availableWidth

                        Repeater {
                            model: mgr.bridge.tree

                            delegate: Column {
                                id: provinceNode

                                required property var modelData

                                property bool expanded: true

                                width: treeColumn.width

                                Rectangle {
                                    width: parent.width
                                    height: 34
                                    radius: theme.rad2

                                    color: mgr.selectedProvince
                                           === provinceNode.modelData.name
                                           && mgr.selectedGroup < 0
                                           ? theme.accent : "transparent"

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 4
                                        anchors.rightMargin: 8
                                        spacing: 4

                                        ToolButton {
                                            Layout.preferredWidth: 28

                                            text: provinceNode.expanded
                                                  ? "▾" : "▸"

                                            onClicked: {
                                                provinceNode.expanded =
                                                    !provinceNode.expanded
                                            }
                                        }

                                        Cell {
                                            text: provinceNode.modelData.name
                                            font.bold: true

                                            color: mgr.selectedProvince === text
                                                   && mgr.selectedGroup < 0
                                                   ? theme.accentInk
                                                   : theme.textPrimary
                                        }

                                        Cell { text: "" }
                                    }

                                    MouseArea {
                                        anchors.fill: parent
                                        anchors.leftMargin: 34

                                        onClicked: {
                                            mgr.selectNode(
                                                provinceNode.modelData.name, -1
                                            )
                                        }

                                        onDoubleClicked: {
                                            mgr.selectNode(
                                                provinceNode.modelData.name, -1
                                            )
                                            mgr.editProvince()
                                        }
                                    }
                                }

                                Repeater {
                                    model: provinceNode.expanded
                                           ? provinceNode.modelData.groups
                                           : []

                                    delegate: Rectangle {
                                        id: groupNode

                                        required property int index
                                        required property var modelData

                                        readonly property bool chosen:
                                            mgr.selectedProvince
                                            === provinceNode.modelData.name
                                            && mgr.selectedGroup === index

                                        width: provinceNode.width
                                        height: 32
                                        radius: theme.rad2

                                        color: chosen
                                               ? theme.accent : "transparent"

                                        RowLayout {
                                            anchors.fill: parent
                                            anchors.leftMargin: 8
                                            anchors.rightMargin: 8

                                            Cell {
                                                text: "      └  "
                                                      + groupNode.modelData.name

                                                color: groupNode.chosen
                                                       ? theme.accentInk
                                                       : theme.textPrimary
                                            }

                                            Cell {
                                                text: groupNode.modelData.monthText

                                                color: groupNode.chosen
                                                       ? theme.accentInk
                                                       : theme.textSecondary
                                            }
                                        }

                                        MouseArea {
                                            anchors.fill: parent

                                            onClicked: {
                                                mgr.selectNode(
                                                    provinceNode.modelData.name,
                                                    groupNode.index
                                                )
                                            }

                                            onDoubleClicked: {
                                                mgr.selectNode(
                                                    provinceNode.modelData.name,
                                                    groupNode.index
                                                )

                                                mgr.editProvince()
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Act {
                text: "新建省份"
                onClicked: mgr.newProvince()
            }

            Act {
                text: "重命名"
                onClicked: mgr.renameProvince()
            }

            Act {
                text: "编辑省份"
                onClicked: mgr.editProvince()
            }

            Act {
                text: "删除省份"
                variant: "danger"
                onClicked: mgr.deleteProvince()
            }

            Item { Layout.fillWidth: true }
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            Act {
                text: "确定"
                variant: "primary"
                onClicked: mgr.acceptManager()
            }

            Act {
                text: "取消"
                onClicked: mgr.close()
            }
        }
    }

    // ------------------------------------------------------------
    // 二级：省份策略编辑
    // ------------------------------------------------------------

    StrategyWindow {
        id: provWin

        transientParent: mgr

        property string provinceName: ""

        readonly property var provinceData: {
            const tree = mgr.bridge.tree

            for (let i = 0; i < tree.length; ++i) {
                if (tree[i].name === provinceName)
                    return tree[i]
            }

            return { groups: [], covered: [] }
        }

        title: "编辑省份策略 — " + provinceName
        geometryKey: "ProvinceStrategyEditDialog"

        width: 800
        height: 550
        minimumWidth: 750
        minimumHeight: 500

        function openProvince(name) {
            provinceName = name
            groupList.currentIndex = -1
            present()
        }

        function openGroup(name) {
            const result = mgr.bridge.beginGroup(provinceName, name)

            if (report(result))
                grpWin.openEditor(name !== "")
        }

        function editGroup() {
            const index = groupList.currentIndex

            if (index < 0 || index >= provinceData.groups.length)
                return

            openGroup(provinceData.groups[index].name)
        }

        function deleteGroup() {
            const index = groupList.currentIndex

            if (index < 0 || index >= provinceData.groups.length)
                return

            const name = provinceData.groups[index].name

            ask("删除策略组“" + name + "”？", function() {
                const result = mgr.bridge.deleteGroup(
                    provWin.provinceName, name
                )

                if (provWin.report(result))
                    groupList.currentIndex = -1
            })
        }

        onClosing: {
            mgr.resetSelection()

            const result = mgr.bridge.reload()

            if (!result.ok) {
                Qt.callLater(function() {
                    mgr.report(result)
                })
            }
        }

        Connections {
            target: mgr.bridge

            function onStrategySaved(province) {
                if (province === provWin.provinceName) {
                    groupList.currentIndex = -1
                    mgr.resetSelection()
                }
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 10

            Label {
                text: "省份: " + provWin.provinceName
                textFormat: Text.PlainText
                color: theme.textPrimary
                font.pixelSize: theme.fs4
                font.bold: true
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true

                color: theme.bgPanel
                radius: theme.rad2
                border.color: theme.lineSubtle

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 4

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: 10
                        Layout.rightMargin: 10

                        Head { text: "策略组名称" }

                        Head {
                            text: "适用月份"
                            Layout.preferredWidth: 150
                        }

                        Head {
                            text: "时段数"
                            Layout.preferredWidth: 60
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 1
                        color: theme.lineSubtle
                    }

                    ListView {
                        id: groupList

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        model: provWin.provinceData.groups

                        currentIndex: -1
                        clip: true
                        focus: true

                        ScrollBar.vertical: ScrollBar {}

                        delegate: Rectangle {
                            id: groupRow

                            required property int index
                            required property var modelData

                            readonly property bool chosen:
                                groupList.currentIndex === index

                            width: groupList.width
                            height: 36
                            radius: theme.rad2

                            color: chosen ? theme.accent : "transparent"

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10

                                Cell {
                                    text: groupRow.modelData.name

                                    color: groupRow.chosen
                                           ? theme.accentInk
                                           : theme.textPrimary
                                }

                                Cell {
                                    Layout.preferredWidth: 150
                                    text: groupRow.modelData.monthText

                                    color: groupRow.chosen
                                           ? theme.accentInk
                                           : theme.textSecondary
                                }

                                Cell {
                                    Layout.preferredWidth: 60
                                    text: String(groupRow.modelData.count)

                                    color: groupRow.chosen
                                           ? theme.accentInk
                                           : theme.textPrimary
                                }
                            }

                            MouseArea {
                                anchors.fill: parent

                                onClicked: {
                                    groupList.currentIndex = groupRow.index
                                }

                                onDoubleClicked: {
                                    groupList.currentIndex = groupRow.index
                                    provWin.editGroup()
                                }
                            }
                        }
                    }
                }
            }

            Label {
                text: "月份覆盖:"
                color: theme.textSecondary
                font.pixelSize: theme.fs3
            }

            GridLayout {
                Layout.fillWidth: true

                columns: 4
                rowSpacing: 6
                columnSpacing: 12

                Repeater {
                    model: 12

                    delegate: Item {
                        id: coverage

                        required property int index

                        readonly property bool covered:
                            provWin.provinceData.covered.indexOf(index + 1)
                            >= 0

                        Layout.fillWidth: true
                        Layout.preferredHeight: 28

                        Rectangle {
                            anchors.centerIn: parent

                            width: 60
                            height: 28
                            radius: 4

                            color: coverage.covered
                                   ? "#90EE90" : "#FFB6C1"

                            border.color: theme.lineSubtle

                            Text {
                                anchors.centerIn: parent

                                text: (coverage.index + 1) + "月"

                                color: coverage.covered
                                       ? "#143014" : "#401820"

                                font.pixelSize: theme.fs3
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Act {
                    text: "添加策略组"
                    onClicked: provWin.openGroup("")
                }

                Act {
                    text: "编辑选中组"
                    onClicked: provWin.editGroup()
                }

                Act {
                    text: "删除选中组"
                    variant: "danger"
                    onClicked: provWin.deleteGroup()
                }

                Item { Layout.fillWidth: true }
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                Act {
                    text: "关闭"
                    variant: "primary"
                    onClicked: provWin.close()
                }
            }
        }
    }

    // ------------------------------------------------------------
    // 三级：策略组编辑
    // ------------------------------------------------------------

    StrategyWindow {
        id: grpWin

        transientParent: provWin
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

        readonly property var draft: mgr.bridge.draft
        readonly property var rows: draft.rows || []

        readonly property bool allowHistory:
            visible && active
            && !messageVisible
            && !batchDialog.visible
            && !draft.pending

        title: editing ? "编辑策略组" : "新建策略组"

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

            values.sort(function(a, b) { return a - b })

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

            values.sort(function(a, b) { return a - b })

            selection = values
            cursorRow = index
        }

        function step(op, args, clearAfter) {
            const result = mgr.bridge.edit(op, args || {})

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

            timeWin.openPeriod(index)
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
                "删除选中的 " + values.length + " 个时段？",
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
                "清空所有时段？",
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
            const result = mgr.bridge.saveGroup(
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
                    provWin.report(result)
                })

            } else {
                report(result)
            }
        }

        onClosing: {
            mgr.bridge.discardGroup()
        }

        Shortcut {
            sequence: "Ctrl+Z"
            context: Qt.WindowShortcut
            enabled: grpWin.allowHistory && grpWin.draft.canUndo

            onActivated: grpWin.step("undo", {}, true)
        }

        Shortcut {
            sequence: "Ctrl+Y"
            context: Qt.WindowShortcut
            enabled: grpWin.allowHistory && grpWin.draft.canRedo

            onActivated: grpWin.step("redo", {}, true)
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 9

            RowLayout {
                Layout.fillWidth: true

                Label {
                    text: "策略组名称:"
                    color: theme.textPrimary
                    font.pixelSize: theme.fs3
                }

                TextField {
                    id: groupName

                    Layout.fillWidth: true
                    selectByMouse: true
                }
            }

            Frame {
                Layout.fillWidth: true
                padding: 9

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 5

                    Label {
                        text: "适用月份"
                        color: theme.textPrimary
                        font.pixelSize: theme.fs3
                        font.bold: true
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Act {
                            text: "全选"
                            compact: true
                            Layout.preferredHeight: 24
                            onClicked: grpWin.setMonths(1)
                        }

                        Act {
                            text: "全不选"
                            compact: true
                            Layout.preferredHeight: 24
                            onClicked: grpWin.setMonths(0)
                        }

                        Act {
                            text: "反选"
                            compact: true
                            Layout.preferredHeight: 24
                            onClicked: grpWin.setMonths(-1)
                        }

                        Item {
                            Layout.preferredWidth: 12
                        }

                        Repeater {
                            model: 4

                            delegate: Act {
                                required property int index

                                readonly property int q: index + 1

                                text: "Q" + q
                                compact: true

                                Layout.preferredHeight: 24

                                ToolTip.visible: hovered

                                ToolTip.text: "只选第 " + q
                                              + " 季度："
                                              + ((q - 1) * 3 + 1)
                                              + "-" + (q * 3) + " 月"

                                onClicked: grpWin.quarter(q)
                            }
                        }

                        Item { Layout.fillWidth: true }
                    }

                    GridLayout {
                        Layout.fillWidth: true

                        columns: 4
                        rowSpacing: 0
                        columnSpacing: 12

                        Repeater {
                            model: 12

                            delegate: CheckBox {
                                required property int index

                                readonly property int month: index + 1

                                Layout.fillWidth: true
                                Layout.preferredHeight: 26

                                text: month + "月"

                                checked: grpWin.pickedMonths.indexOf(month)
                                         >= 0

                                onToggled: {
                                    grpWin.setMonth(month, checked)
                                }
                            }
                        }
                    }
                }
            }

            // ----------------------------------------------------
            // 时段表格和扩展多选、拖动排序
            // ----------------------------------------------------

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 120

                radius: theme.rad2
                color: theme.bgPanel
                border.color: theme.lineSubtle

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 4

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: 12
                        Layout.rightMargin: 12

                        Head { text: "开始" }
                        Head { text: "结束" }
                        Head { text: "类型" }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        height: 1
                        color: theme.lineSubtle
                    }

                    Item {
                        id: periodTable

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        property int rowHeight: 34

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

                        Keys.onPressed: function(event) {
                            if (event.key === Qt.Key_A
                                    && (event.modifiers
                                        & Qt.ControlModifier)) {
                                const values = []

                                for (let i = 0; i < grpWin.rows.length; ++i)
                                    values.push(i)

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

                                grpWin.selectRow(next, event.modifiers)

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
                            boundsBehavior: Flickable.StopAtBounds

                            ScrollBar.vertical: ScrollBar {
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
                                radius: theme.rad2

                                color: selected
                                       ? theme.accent : "transparent"

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 12
                                    anchors.rightMargin: 12

                                    Cell {
                                        text: periodRow.modelData.start

                                        color: periodRow.selected
                                               ? theme.accentInk
                                               : theme.textPrimary
                                    }

                                    Cell {
                                        text: periodRow.modelData.end

                                        color: periodRow.selected
                                               ? theme.accentInk
                                               : theme.textPrimary
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 100
                                        Layout.fillHeight: true

                                        Rectangle {
                                            anchors.verticalCenter:
                                                parent.verticalCenter

                                            width: typeLabel.implicitWidth + 20
                                            height: 24
                                            radius: theme.rad2

                                            color: periodRow.modelData.charge
                                                   ? "#D9F5E4" : "#FFE8D1"

                                            Text {
                                                id: typeLabel

                                                anchors.centerIn: parent

                                                text: periodRow.modelData.label

                                                color: periodRow.modelData.charge
                                                       ? "#175C35" : "#8A430C"

                                                font.pixelSize: theme.fs3
                                                font.weight: Font.DemiBold
                                            }
                                        }
                                    }
                                }
                            }
                        }

                        MouseArea {
                            id: dragArea

                            anchors.fill: parent

                            anchors.rightMargin:
                                periodBar.visible ? periodBar.width : 0

                            preventStealing: true
                            acceptedButtons: Qt.LeftButton

                            property int pressedRow: -1
                            property int destination: -1

                            property real pressY: 0
                            property real pointerY: 0

                            property bool draggingRows: false
                            property bool collapseOnRelease: false

                            onPressed: function(mouse) {
                                periodTable.forceActiveFocus()

                                pressY = mouse.y
                                pointerY = mouse.y

                                draggingRows = false
                                collapseOnRelease = false

                                pressedRow = periodTable.rowAt(mouse.y)

                                if (pressedRow < 0
                                        || pressedRow >= grpWin.rows.length) {
                                    grpWin.clearSelection()
                                    pressedRow = -1
                                    return
                                }

                                const modified =
                                    (mouse.modifiers
                                     & (Qt.ControlModifier | Qt.ShiftModifier))
                                    !== 0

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

                                if (draggingRows)
                                    destination = periodTable.gapAt(mouse.y)
                            }

                            onReleased: function(mouse) {
                                if (draggingRows && destination >= 0) {
                                    grpWin.step("move", {
                                        indices: grpWin.selection.slice(),
                                        destination: destination
                                    }, true)

                                } else if (collapseOnRelease
                                           && pressedRow >= 0) {
                                    grpWin.selectRow(pressedRow, 0)
                                }

                                draggingRows = false
                                collapseOnRelease = false
                                pressedRow = -1
                                destination = -1
                            }

                            onCanceled: {
                                draggingRows = false
                                collapseOnRelease = false
                                pressedRow = -1
                                destination = -1
                            }

                            onDoubleClicked: function(mouse) {
                                const row = periodTable.rowAt(mouse.y)

                                if (row >= 0 && row < grpWin.rows.length) {
                                    grpWin.selectRow(row, 0)
                                    grpWin.editSelected()
                                }
                            }

                            onWheel: function(wheel) {
                                const top = periodList.originY

                                const bottom = top + Math.max(
                                    0,
                                    periodList.contentHeight
                                    - periodList.height
                                )

                                const delta = wheel.pixelDelta.y !== 0
                                              ? wheel.pixelDelta.y
                                              : wheel.angleDelta.y / 120
                                                * periodTable.rowHeight * 3

                                periodList.contentY = Math.max(
                                    top,
                                    Math.min(
                                        bottom, periodList.contentY - delta
                                    )
                                )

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

                                const top = periodList.originY

                                const bottom = top + Math.max(
                                    0,
                                    periodList.contentHeight
                                    - periodList.height
                                )

                                periodList.contentY = Math.max(
                                    top,
                                    Math.min(
                                        bottom, periodList.contentY + delta
                                    )
                                )

                                dragArea.destination =
                                    periodTable.gapAt(dragArea.pointerY)
                            }
                        }

                        Rectangle {
                            visible: dragArea.draggingRows
                                     && dragArea.destination >= 0

                            width: parent.width
                            height: 2

                            y: dragArea.destination * periodTable.rowHeight
                               - periodList.contentY + periodList.originY

                            color: theme.accent
                            z: 3
                        }
                    }
                }
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumHeight: 20

                text: grpWin.draft.conflict || ""
                textFormat: Text.PlainText

                color: theme.danger
                font.pixelSize: theme.fs3
                font.bold: true

                elide: Text.ElideRight

                ToolTip.visible: conflictHover.hovered && text.length > 0
                ToolTip.text: text

                HoverHandler {
                    id: conflictHover
                }
            }

            // ----------------------------------------------------
            // 编辑 / 批量 / 历史工具栏
            // ----------------------------------------------------

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Frame {
                    padding: 4

                    RowLayout {
                        spacing: 4

                        Label {
                            text: "编辑:"
                            color: theme.textSecondary
                        }

                        Act {
                            text: "添加"
                            compact: true
                            onClicked: grpWin.openPeriod(-1)
                        }

                        Act {
                            text: "编辑"
                            compact: true
                            onClicked: grpWin.editSelected()
                        }

                        Act {
                            text: "删除"
                            compact: true
                            onClicked: grpWin.deleteSelected()
                        }

                        Act {
                            text: "清空"
                            compact: true
                            onClicked: grpWin.clearPeriods()
                        }
                    }
                }

                Frame {
                    padding: 4

                    RowLayout {
                        spacing: 4

                        Label {
                            text: "批量:"
                            color: theme.textSecondary
                        }

                        Act {
                            text: "改类型"
                            compact: true
                            onClicked: grpWin.changeType()
                        }

                        Act {
                            text: "经典模板"
                            compact: true

                            ToolTip.visible: hovered
                            ToolTip.delay: 500
                            ToolTip.text: "用「经典」模板整体替换当前分组的全部时段（可撤销）"

                            onClicked: grpWin.step(
                                "classic", {}, true
                            )
                        }

                        Act {
                            text: "夏季模板"
                            compact: true

                            ToolTip.visible: hovered
                            ToolTip.delay: 500
                            ToolTip.text: "用「夏季」模板整体替换当前分组的全部时段（可撤销）"

                            onClicked: grpWin.step(
                                "summer", {}, true
                            )
                        }
                    }
                }

                Frame {
                    padding: 4

                    RowLayout {
                        spacing: 4

                        Act {
                            text: "↩ 撤销"
                            compact: true

                            enabled: grpWin.draft.canUndo
                                     && !grpWin.draft.pending

                            onClicked: grpWin.step(
                                "undo", {}, true
                            )
                        }

                        Act {
                            text: "↪ 重做"
                            compact: true

                            enabled: grpWin.draft.canRedo
                                     && !grpWin.draft.pending

                            onClicked: grpWin.step(
                                "redo", {}, true
                            )
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                Act {
                    text: "保存"
                    variant: "primary"

                    onClicked: grpWin.saveEditor()
                }

                Act {
                    text: "取消"

                    onClicked: grpWin.close()
                }
            }
        }

        // 批量修改类型。

        Dialog {
            id: batchDialog

            property var indices: []

            parent: grpWin.contentItem

            title: "修改类型"
            modal: true
            focus: true

            width: 340

            x: (grpWin.width - width) / 2
            y: (grpWin.height - height) / 2

            closePolicy: Popup.CloseOnEscape

            contentItem: ColumnLayout {
                spacing: 12

                Label {
                    text: "将选中的时段改为:"
                    color: theme.textPrimary
                }

                ComboBox {
                    id: batchType

                    Layout.fillWidth: true

                    model: mgr.bridge.typeLabels
                }
            }

            footer: RowLayout {
                Item { Layout.fillWidth: true }

                Act {
                    text: "确定"
                    variant: "primary"
                    onClicked: batchDialog.accept()
                }

                Act {
                    text: "取消"
                    onClicked: batchDialog.reject()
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

    // ------------------------------------------------------------
    // 四级：单个时段编辑
    // ------------------------------------------------------------

    StrategyWindow {
        id: timeWin

        transientParent: grpWin

        title: "编辑时段"
        geometryKey: "PeriodEditDialog"

        width: 420
        height: 280
        minimumWidth: 400
        minimumHeight: 260

        property int editIndex: -1
        property bool completed: false

        blockEscape: typeInput.popup.visible

        function openPeriod(index) {
            editIndex = index
            completed = false

            const row = index >= 0 ? grpWin.rows[index] : null

            startInput.text = row ? row.start : "08:00"
            endInput.text = row ? row.end : "11:00"

            // 旧 PeriodEditDialog 没有为放电设置 index=1。
            // 保留实际旧行为，不在此自行纠正。
            typeInput.currentIndex = 0

            present()

            startInput.forceActiveFocus()
            startInput.selectAll()
        }

        function submit() {
            const result = mgr.bridge.edit("put", {
                index: editIndex,
                start: startInput.text,
                end: endInput.text,
                typeIndex: typeInput.currentIndex
            })

            if (!result.ok && !result.close) {
                report(result)
                return
            }

            completed = true

            if (result.ok)
                grpWin.clearSelection()

            close()

            if (!result.ok) {
                Qt.callLater(function() {
                    grpWin.report(result)
                })
            }
        }

        onClosing: {
            if (!completed && grpWin.draft.pending)
                grpWin.cancelStep()
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 14
            spacing: 5

            Label {
                text: "开始时间 (例: 08:30 / 8.5 / 8 30 / 830):"
                color: theme.textPrimary
                font.pixelSize: theme.fs3
                font.bold: true
            }

            TextField {
                id: startInput

                Layout.fillWidth: true
                Layout.preferredHeight: 30

                selectByMouse: true

                onAccepted: {
                    endInput.forceActiveFocus()
                    endInput.selectAll()
                }
            }

            Label {
                text: "结束时间:"
                color: theme.textPrimary
                font.pixelSize: theme.fs3
                font.bold: true
            }

            TextField {
                id: endInput

                Layout.fillWidth: true
                Layout.preferredHeight: 30

                selectByMouse: true

                onAccepted: timeWin.submit()
            }

            Label {
                text: "类型:"
                color: theme.textPrimary
                font.pixelSize: theme.fs3
                font.bold: true
            }

            ComboBox {
                id: typeInput

                Layout.fillWidth: true
                Layout.preferredHeight: 30

                model: mgr.bridge.typeLabels
            }

            Label {
                text: "支持格式: 08:30 / 8.5 / 8 30 / 830"
                color: theme.textTertiary
                font.pixelSize: theme.fs2
            }

            Item {
                Layout.fillHeight: true
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                Act {
                    text: "确定"
                    variant: "primary"

                    onClicked: timeWin.submit()
                }

                Act {
                    text: "取消"

                    onClicked: timeWin.close()
                }
            }
        }
    }
}
