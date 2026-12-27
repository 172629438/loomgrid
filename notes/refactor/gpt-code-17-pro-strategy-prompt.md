# LoomGrid UI 重构 · 批 11：Pro「充放时段策略管理」（C7）

你是 LoomGrid Pro（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
设计系统、Pro 主窗/映射/确认/预览/专业分析都已按《LoomGrid Fluent Workspace 1.0》重构完。
现在由你**重写 Pro 的「充放时段策略管理」两个文件**：`pro/qml/strategy/StrategyManager.qml` 与 `StrategyWindow.qml`（完整文件），落实设计规范 C7。

## 设计规范（C7 全文）


## C7. 图 10：Pro 充放时段策略管理

### ① 当前问题

1. 窗口约 550×400，省份、月份和策略名称显示不完整。
2. 表格大量内容被截断，右侧月份列没有有效展示时段详情。
3. 删除省份使用高饱和红色常驻，视觉权重超过正常管理操作。

### ② 新布局：左侧地区导航，右侧策略详情

推荐客户区：**920×600**

```text
┌────────────────────────────────────────────────────────────────────┐
│ 充放时段策略管理                                         ─  □  ×  │
├────────────────────────────────────────────────────────────────────┤
│ ＋ 新建省份    重命名    编辑省份    │    更多 ▾                     │
├────────────────────┬───────────────────────────────────────────────┤
│ [搜索省份...]      │ 河南省                                        │
│                    │ 3 个策略组 · 覆盖 12 个月                      │
│ ▾ 河南省           │                                               │
│    夏季            │ 策略组       适用月份              时段数      │
│    冬季            │ 夏季         6、7、8 月               4       │
│    春秋季          │ 冬季         12、1、2 月              4       │
│                    │ 春秋季       3–5、9–11 月             4       │
│ ▸ 山东省           │                                               │
│ ▸ 浙江省           ├───────────────────────────────────────────────┤
│ ▸ 上海市           │ 夏季 · 充放时段                               │
│                    │                                               │
│                    │ 00       06       12       18       24        │
│                    │ ░░░░░░░░▓▓▓▓░░░░░░░░▓▓▓▓▓▓                   │
│                    │                                               │
│                    │ 类型       开始时间       结束时间             │
│                    │ 充电         00:00          06:00              │
│                    │ 放电         10:00          12:00              │
├────────────────────┴───────────────────────────────────────────────┤
│ 删除省份...                                         取消    [确定]│
└────────────────────────────────────────────────────────────────────┘
```

时间段示例仅用于表现布局，实际显示模型中已有的配置。

### ③ 关键尺寸

- 左侧省份树：216–248。
- 工具条：44。
- 搜索框：32。
- 树行高：32。
- 策略组表格：上半区域，最小 160。
- 时段预览：下半区域，最小 180。
- 时间轴：32–40。
- 底部操作栏：56。

策略管理器不是专业分析窗口，不需要大品牌标题。

如现有程序已有单独的省份编辑弹窗，点击「编辑省份」继续进入该编辑窗口；右侧新增的是只读核对视图，不强制重写业务编辑器。

### ④ 状态设计

| 状态 | 界面 |
|---|---|
| 未选择省份 | 「选择左侧省份，查看充放时段」 |
| 无策略 | 「此省份尚未配置策略组」 |
| 正常 | 月份覆盖、组数、时段明细 |
| 未覆盖月份 | 列出缺少配置的月份 |
| 配置冲突 | 显示具体月份或时段冲突 |
| 删除确认 | 独立确认对话框，说明影响范围 |

校验应遵守已有业务规则，允许的跨日时段、特殊月份组合不能被 UI 错误判为冲突。

### ⑤ 文案

```text
删除「河南省」及其 3 个策略组？

删除后，引用这些策略的项目可能需要重新配置。
```

```text
[取消]    [删除]
```

只有最终删除按钮使用 DangerFill。

---


---

## 已落地的 theme token

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- **不要用 ▾ ◂ ▸ ◀ ▶ ▴ 这类字形（当前字体会变方块）**。

## 现有源码（要被你重写的 2 个文件全文）



### pro/qml/strategy/StrategyManager.qml（1893 行）

```qml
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

```


### pro/qml/strategy/StrategyWindow.qml（229 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: shell

    property string geometryKey: ""
    property bool blockEscape: false
    property bool wasPresented: false

    readonly property bool messageVisible: messageBox.visible

    visible: false
    modality: Qt.WindowModal
    flags: Qt.Dialog | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint | Qt.WindowCloseButtonHint

    color: theme.bgBase

    palette.window: theme.bgPanel
    palette.windowText: theme.textPrimary
    palette.base: theme.bgRaised
    palette.text: theme.textPrimary
    palette.button: theme.bgRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentInk
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.lineSubtle

    function present() {
        const g = app.strategy.geometryFor(geometryKey)

        let restored = false

        if (g.width !== undefined && g.height !== undefined) {
            width = Math.max(minimumWidth, g.width)
            height = Math.max(minimumHeight, g.height)

            const screens = Qt.application.screens

            for (let i = 0; i < screens.length; ++i) {
                const s = screens[i]

                if (g.x + width > s.virtualX + 40
                        && g.x < s.virtualX + s.width - 40
                        && g.y >= s.virtualY
                        && g.y < s.virtualY + s.height - 40) {
                    x = g.x
                    y = g.y
                    restored = true
                    break
                }
            }
        }

        if (!restored && transientParent) {
            x = Math.round(
                transientParent.x + (transientParent.width - width) / 2
            )

            y = Math.round(
                transientParent.y + (transientParent.height - height) / 2
            )
        }

        wasPresented = true
        show()
        raise()
        requestActivate()
    }

    function alert(titleText, message) {
        messageBox.kind = "alert"
        messageBox.title = titleText
        messageBox.message = message
        messageBox.yesCallback = null
        messageBox.noCallback = null
        messageBox.open()
    }

    function report(result) {
        if (result.ok)
            return true

        alert(result.title || "错误", result.error || "操作失败")
        return false
    }

    function ask(message, yesCallback, noCallback) {
        messageBox.kind = "confirm"
        messageBox.title = "确认"
        messageBox.message = message
        messageBox.yesCallback = yesCallback
        messageBox.noCallback = noCallback || null
        messageBox.open()
    }

    function prompt(titleText, message, initial, callback) {
        messageBox.kind = "prompt"
        messageBox.title = titleText
        messageBox.message = message
        messageBox.yesCallback = callback
        messageBox.noCallback = null

        promptInput.text = initial
        messageBox.open()
    }

    onVisibleChanged: {
        if (!visible && wasPresented) {
            app.strategy.saveGeometry(
                geometryKey, x, y, width, height
            )
        }
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut
        enabled: shell.visible
                 && shell.active
                 && !messageBox.visible
                 && !shell.blockEscape

        onActivated: shell.close()
    }

    Dialog {
        id: messageBox

        property string kind: "alert"
        property string message: ""
        property var yesCallback: null
        property var noCallback: null

        parent: shell.contentItem

        modal: true
        focus: true

        width: Math.min(420, shell.width - 32)

        x: Math.round((shell.width - width) / 2)
        y: Math.round((shell.height - height) / 2)

        closePolicy: Popup.CloseOnEscape

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                Layout.fillWidth: true

                text: messageBox.message
                textFormat: Text.PlainText
                wrapMode: Text.Wrap
                color: theme.textPrimary
                font.pixelSize: theme.fs3
            }

            TextField {
                id: promptInput

                Layout.fillWidth: true
                visible: messageBox.kind === "prompt"
                selectByMouse: true

                onAccepted: messageBox.accept()
            }
        }

        footer: RowLayout {
            spacing: 8

            Item {
                Layout.fillWidth: true
            }

            Button {
                text: messageBox.kind === "confirm" ? "是" : "确定"
                onClicked: messageBox.accept()
            }

            Button {
                visible: messageBox.kind !== "alert"
                text: messageBox.kind === "confirm" ? "否" : "取消"
                onClicked: messageBox.reject()
            }
        }

        onOpened: {
            if (kind === "prompt") {
                promptInput.forceActiveFocus()
                promptInput.selectAll()
            }
        }

        onAccepted: {
            const fn = yesCallback
            const value = promptInput.text
            const isPrompt = kind === "prompt"

            yesCallback = null
            noCallback = null

            if (fn) {
                Qt.callLater(function() {
                    if (isPrompt)
                        fn(value)
                    else
                        fn()
                })
            }
        }

        onRejected: {
            const fn = noCallback

            yesCallback = null
            noCallback = null

            if (fn)
                Qt.callLater(fn)
        }
    }
}

```



---

## 硬约束

1. `StrategyManager.qml` 根是 `StrategyWindow`（`readonly property var bridge: app.strategy`），
   保留现有属性/函数：`selectedProvince`、`selectedGroup`、`acceptManager` `deleteProvince` `editProvince`
   `mutateProvince` `newProvince` `renameProvince` `report` `resetSelection` `selectNode` `close` 等。
   `StrategyWindow.qml` 的 `geometryKey` 等既有机制保留。
2. **`app.strategy` 接口不能编造**：`beginGroup choose deleteGroup discardGroup draft edit province reload saveGroup tree typeLabels`。
3. **按钮/文案保持**（e2e / sweep / 截图脚本按文字找）：现有文字都保留（如「新建省份」「重命名」「编辑省份」「删除省份」「新建策略组」…以原文为准）。
4. 功能全保留；只改视觉与布局。
5. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里；**不用 ▾ ◂ ▸ ◀ ▶ ▴**。
6. C7 的「左侧地区导航，右侧策略详情」布局照做。

## 输出格式

每个文件：一行 `### 文件: <path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤12 行「改了什么 / 接口保持」。
