# LoomGrid UI 重构 · 批 12b：Pro Max 策略管理的二级窗

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
上一批（18a）已把 `StrategyManager.qml` / `StrategyWindow.qml` 换成新 Fluent。
现在把策略管理剩下的 4 个文件也换新：`StrategyButton.qml`、`ProvinceStrategyEditDialog.qml`、
`GroupPeriodEditDialog.qml`、`PeriodEditDialog.qml`（完整文件）。

## 设计规范（C15 全文）


## C15. 图 18：Pro Max 充放时段策略管理

### ① 当前问题

1. 顶部长期占用一整块黄色警告区域，政策说明与当前实际错误混在一起。
2. 上海、上海市等名称同时出现，来源与适用规则不透明，用户很难判断该选哪个。
3. 管理器尺寸过小，导入导出、编辑、删除、确认挤在两排按钮里。

### ② 新布局

与图 10 同一个策略管理器，开启 Pro Max 扩展命令。

推荐客户区：**1000×660**

```text
┌────────────────────────────────────────────────────────────────────────┐
│ 充放时段策略管理                                             ─  □  ×  │
├────────────────────────────────────────────────────────────────────────┤
│ ＋ 新建省份    编辑省份    更多 ▾    │    导入 ▾    导出策略...        │
├────────────────────────────────────────────────────────────────────────┤
│ ⓘ 内置策略仅作配置参考，请根据项目所在地及适用政策核对。     查看说明 │
├─────────────────────┬──────────────────────────────────────────────────┤
│ [搜索地区或策略...] │ 上海市                                           │
│                     │ 来源：内置策略                适用月份：12 个月    │
│ ▾ 上海              │                                                  │
│    上海夏冬         │ 策略组         适用月份                 时段数    │
│    上海春秋         │                                                  │
│                     │ 夏冬           7、8、12、1 月              4     │
│ ▾ 上海市            │ 春秋           2–6、9–11 月                4     │
│    内置策略 A       │                                                  │
│    内置策略 B       ├──────────────────────────────────────────────────┤
│                     │ 策略详情                                         │
│ ▸ 浙江省            │                                                  │
│ ▸ 河南省            │ 24 小时时段预览                                  │
│                     │ 明细表                                           │
├─────────────────────┴──────────────────────────────────────────────────┤
│ 已选：上海市 · 内置策略 A                              取消    [确定]│
└────────────────────────────────────────────────────────────────────────┘
```

### ③ 关键尺寸

- 左侧地区树：240。
- 右侧规则区：自适应。
- 顶部命令栏：44。
- 政策提示：40，展开详情后自然增高。
- 策略组行：32。
- 时间轴：40。
- 底部操作栏：56。

### 策略来源识别

建议增加来源字段：

```text
上海                自定义
上海市              内置
浙江省              已导入
```

以上标签必须由真实配置来源决定，不能根据名称猜测。

如果旧数据库没有来源元数据，可先显示实际已有的内置标记或文件信息，不确定的显示「来源未记录」。

**禁止在 UI 重构时直接合并「上海」与「上海市」。**

它们可能实际关联不同策略、项目引用或历史数据，必须先做业务迁移审查。

### ④ 状态设计

| 状态 | 设计 |
|---|---|
| 未选择 | 右侧提示选择地区 |
| 导入读取中 | 导入区域局部进度 |
| 导入成功 | 显示新增、更新数量 |
| 名称重复 | 导入前核对冲突，按现有规则处理 |
| 政策适用性不确定 | 显示有针对性的政策提示 |
| 策略规则错误 | 在具体组或时段上显示错误 |
| 删除受限 | 按原有权限规则禁用并解释原因 |

### ⑤ 文案及政策说明

默认简短提示：

```text
内置策略仅作配置参考，请根据项目所在地、适用政策和实际电价核对。
```

「查看说明」展开后，应完整保留当前程序中有关默认策略依据、政策年份、固定分时电价调整地区及结果适用限制的原始业务说明，并由业务负责人核实后维护。

避免将尚未核实的历史政策文字写死在 QML 中。

导入命令：

```text
导入 ▾
  导入内置策略
  其他原有策略导入功能...
```

导出命令：

```text
导出策略...
```

新建、编辑、删除、重命名按两个产品各自原有能力开放，复用组件不意味着擅自改变产品权限。

---


---

## 已落地的 theme token

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- `skin.*` 别名仍在。**不要用 ▾ ◂ ▸ ◀ ▶ ▴ 这类字形**。

## 现有源码（要被你重写的 4 个文件全文）



### pro_max/qml/strategy/StrategyButton.qml（114 行）

```qml

import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.Button {
    id: control

    required property var skin

    // secondary | primary | danger
    property string kind: "secondary"

    readonly property color accentColor:
        skin.accent

    readonly property color dangerColor:
        skin.danger

    readonly property color mainText:
        skin.text

    readonly property color lineColor:
        skin.line

    readonly property color surfaceColor:
        skin.bg2 ?? skin.bg

    readonly property color actionColor:
        kind === "danger"
        ? dangerColor
        : accentColor

    function tint(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    implicitHeight: 36
    implicitWidth: Math.max(68, label.implicitWidth + 24)

    leftPadding: 12
    rightPadding: 12
    topPadding: 7
    bottomPadding: 7

    hoverEnabled: true

    opacity: enabled ? 1 : 0.43

    contentItem: Text {
        id: label

        text: control.text

        color: control.kind === "primary"
               ? (control.skin.textOnAccent ?? control.skin.bg)
               : control.kind === "danger"
                 ? control.dangerColor
                 : control.mainText

        font.pixelSize: control.skin.fsMd ?? 14
        font.bold: control.kind === "primary"

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    background: Rectangle {
        radius: control.skin.radMd ?? 7

        color: {
            if (control.kind === "primary") {
                return control.down
                        ? Qt.darker(control.accentColor, 1.13)
                        : control.hovered
                          ? Qt.lighter(control.accentColor, 1.08)
                          : control.accentColor
            }

            if (control.down) {
                return control.tint(control.actionColor, 0.20)
            }

            if (control.hovered) {
                return control.tint(control.actionColor, 0.12)
            }

            if (control.kind === "danger") {
                return control.tint(control.dangerColor, 0.07)
            }

            return control.surfaceColor
        }

        border.width: control.activeFocus ? 2 : 1

        border.color: {
            if (control.activeFocus || control.hovered) {
                return control.actionColor
            }

            if (control.kind === "danger") {
                return control.tint(control.dangerColor, 0.45)
            }

            if (control.kind === "primary") {
                return control.accentColor
            }

            return control.lineColor
        }
    }
}

```


### pro_max/qml/strategy/ProvinceStrategyEditDialog.qml（601 行）

```qml

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "ProvinceStrategyEditDialog"

    minimumWidth: 750
    minimumHeight: 500

    initialWidth: 800
    initialHeight: 550

    title: "编辑省份策略 - " + provinceName

    property string provinceName: ""

    property var provinceData: ({
        groups: [],
        covered: []
    })

    property int priceRequestId: -1

    property string pendingPriceMessage: ""
    property bool pendingPriceSuccess: false

    readonly property bool priceBusy:
        priceRequestId >= 0

    readonly property string selectedGroup:
        groupList.currentIndex >= 0
        && groupList.currentIndex < provinceData.groups.length
        ? provinceData.groups[groupList.currentIndex].name
        : ""

    signal strategySaved(string province)

    function openProvince(name) {
        provinceName = name

        priceRequestId = -1
        pendingPriceMessage = ""

        if (!refresh()) {
            return
        }

        present()
    }

    function refresh() {
        let result = run(
            "province",
            { province: provinceName }
        )

        if (!result) {
            return false
        }

        provinceData = result.data

        groupList.currentIndex = -1

        return true
    }

    function addGroup() {
        groupEditor.openGroup(
            provinceName,
            ""
        )
    }

    function editGroup() {
        if (!selectedGroup) {
            return
        }

        groupEditor.openGroup(
            provinceName,
            selectedGroup
        )
    }

    function deleteGroup() {
        if (!selectedGroup) {
            return
        }

        let name = selectedGroup

        confirm(
            "确认",
            "删除策略组\"" + name + "\"?",
            function() {
                let result = root.run(
                    "deleteGroup",
                    {
                        province: root.provinceName,
                        group: name
                    }
                )

                if (!result) {
                    return
                }

                root.refresh()

                root.strategySaved(
                    root.provinceName
                )
            }
        )
    }

    function fetchPrice() {
        if (priceBusy) {
            return
        }

        priceRequestId = api.fetchPrice(provinceName)
    }

    function showPendingPrice() {
        if (
            !visible
            || groupEditor.visible
            || messageVisible
            || !pendingPriceMessage
        ) {
            return
        }

        let message = pendingPriceMessage
        let success = pendingPriceSuccess

        pendingPriceMessage = ""

        warn(
            success
            ? "电价数据已拉取"
            : "电价数据拉取失败",
            message
        )
    }

    onClosing: function(event) {
        priceRequestId = -1
        pendingPriceMessage = ""
    }

    onMessageVisibleChanged: {
        if (!messageVisible) {
            Qt.callLater(showPendingPrice)
        }
    }

    Connections {
        target: root.api

        function onPriceReady(requestId, success, message) {
            if (
                requestId !== root.priceRequestId
                || !root.visible
            ) {
                return
            }

            root.priceRequestId = -1

            root.pendingPriceSuccess = success
            root.pendingPriceMessage = message

            root.showPendingPrice()
        }
    }

    GroupPeriodEditDialog {
        id: groupEditor

        api: root.api
        skin: root.skin

        transientParent: root

        onGroupSaved: function(province, groupName) {
            root.refresh()

            root.strategySaved(province)
        }

        onVisibleChanged: {
            if (!visible) {
                Qt.callLater(root.showPendingPrice)
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22

        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            Label {
                text: "省份: " + root.provinceName

                color: root.textColor

                font.pixelSize: root.fontLarge
                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            Label {
                text: root.provinceData.groups.length
                      + " 个策略组"

                color: root.mutedColor
                font.pixelSize: root.fontSmall
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 130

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
                    Layout.preferredHeight: 38

                    color: root.raisedColor

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 18

                        spacing: 12

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 240

                            text: "策略组名称"

                            color: root.textColor
                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 260

                            text: "适用月份"

                            color: root.textColor
                            font.bold: true
                        }

                        Label {
                            Layout.preferredWidth: 90

                            text: "时段数"

                            color: root.textColor
                            font.bold: true

                            horizontalAlignment:
                                Text.AlignHCenter
                        }
                    }
                }

                ListView {
                    id: groupList

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    model: root.provinceData.groups

                    currentIndex: -1

                    clip: true

                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Rectangle {
                        id: groupRow

                        required property int index
                        required property var modelData

                        width: groupList.width
                        height: 42

                        color: ListView.isCurrentItem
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

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 14
                            anchors.rightMargin: 18

                            spacing: 12

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 240

                                text: groupRow.modelData.name

                                color: root.textColor

                                elide: Text.ElideRight
                            }

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 260

                                text: groupRow.modelData.months

                                color: root.mutedColor

                                elide: Text.ElideRight
                            }

                            Label {
                                Layout.preferredWidth: 90

                                text:
                                    groupRow.modelData.periodCount

                                color: root.accentColor

                                font.bold: true

                                horizontalAlignment:
                                    Text.AlignHCenter
                            }
                        }

                        MouseArea {
                            id: rowMouse

                            anchors.fill: parent

                            hoverEnabled: true

                            onClicked: {
                                groupList.currentIndex =
                                    groupRow.index
                            }

                            onDoubleClicked: {
                                groupList.currentIndex =
                                    groupRow.index

                                root.editGroup()
                            }
                        }
                    }

                    Label {
                        anchors.centerIn: parent

                        visible: groupList.count === 0

                        text: "暂未配置策略组"

                        color: root.mutedColor
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Label {
                text: "月份覆盖:"

                color: root.textColor

                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            Label {
                text: "已覆盖 "
                      + root.provinceData.covered.length
                      + " / 12"

                color: root.mutedColor

                font.pixelSize: root.fontSmall
            }

            Label {
                text: "● 已覆盖"

                color: root.successColor

                font.pixelSize: root.fontSmall
            }

            Label {
                text: "● 未覆盖"

                color: root.dangerColor

                font.pixelSize: root.fontSmall
            }
        }

        GridLayout {
            Layout.fillWidth: true

            columns: 4

            rowSpacing: 6
            columnSpacing: 10

            Repeater {
                model: 12

                delegate: Rectangle {
                    required property int index

                    readonly property int month: index + 1

                    readonly property bool covered:
                        root.provinceData.covered
                            .indexOf(month) >= 0

                    readonly property color stateColor:
                        covered
                        ? root.successColor
                        : root.dangerColor

                    Layout.fillWidth: true
                    Layout.preferredHeight: 29

                    radius: root.radiusSmall

                    color: root.tint(stateColor, 0.11)

                    border.width: 1
                    border.color: root.tint(stateColor, 0.36)

                    Label {
                        anchors.centerIn: parent

                        text: parent.month + "月"

                        color: parent.stateColor

                        font.bold: true
                        font.pixelSize: root.fontSmall
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 9

            StrategyButton {
                skin: root.skin

                text: "添加策略组"
                kind: "primary"

                onClicked: root.addGroup()
            }

            StrategyButton {
                skin: root.skin

                text: "编辑选中组"

                enabled: !!root.selectedGroup

                onClicked: root.editGroup()
            }

            StrategyButton {
                skin: root.skin

                text: "删除选中组"
                kind: "danger"

                enabled: !!root.selectedGroup

                onClicked: root.deleteGroup()
            }

            StrategyButton {
                skin: root.skin

                text: root.priceBusy
                      ? "正在拉取…"
                      : "拉取电价参考"

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "联网拉取各省电价参考表（按省名匹配，不区分月份和电压等级）；需手动填写时段配置，不会自动修改当前策略"

                enabled: !root.priceBusy

                onClicked: root.fetchPrice()
            }

            BusyIndicator {
                Layout.preferredWidth: 26
                Layout.preferredHeight: 26

                running: root.priceBusy
                visible: running
            }

            Item {
                Layout.fillWidth: true
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item {
                Layout.fillWidth: true
            }

            StrategyButton {
                skin: root.skin

                text: "关闭"

                onClicked: root.close()
            }
        }
    }
}

```


### pro_max/qml/strategy/GroupPeriodEditDialog.qml（1083 行）

```qml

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
                text: "策略组名称:"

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
                        text: "适用月份"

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

```


### pro_max/qml/strategy/PeriodEditDialog.qml（181 行）

```qml

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "PeriodEditDialog"

    title: "编辑时段"

    minimumWidth: 400
    minimumHeight: 260

    initialWidth: 400
    initialHeight: 260

    property int editingIndex: -1

    signal periodSaved(var draftState)

    function openPeriod(index) {
        let result = run(
            "periodForm",
            { index: index }
        )

        if (!result) {
            return
        }

        let data = result.data

        editingIndex = data.index

        startField.text = data.start
        endField.text = data.end

        typeCombo.model = data.labels
        typeCombo.currentIndex = data.typeIndex

        present()

        startField.forceActiveFocus()
        startField.selectAll()
    }

    function submit() {
        let result = run(
            "putPeriod",
            {
                index: editingIndex,
                start: startField.text,
                end: endField.text,
                typeIndex: typeCombo.currentIndex
            }
        )

        if (!result) {
            return
        }

        periodSaved(result.data)
        close()
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20

        spacing: 10

        GridLayout {
            Layout.fillWidth: true

            columns: 2

            columnSpacing: 14
            rowSpacing: 10

            Label {
                text: "⏱ 开始时间"

                color: root.textColor
                font.bold: true
            }

            TextField {
                id: startField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                placeholderText: "例: 08:30 / 8.5 / 8 30"

                selectByMouse: true

                onAccepted: {
                    endField.forceActiveFocus()
                    endField.selectAll()
                }
            }

            Label {
                text: "⏱ 结束时间"

                color: root.textColor
                font.bold: true
            }

            TextField {
                id: endField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                placeholderText: "例: 11:00 / 11.5"

                selectByMouse: true

                onAccepted: root.submit()
            }

            Label {
                text: "类型"

                color: root.textColor
                font.bold: true
            }

            ComboBox {
                id: typeCombo

                Layout.fillWidth: true
                Layout.preferredHeight: 38
            }
        }

        Label {
            Layout.fillWidth: true

            text: "支持格式: 08:30 / 8.5 / 8 30 / 830"

            color: root.mutedColor
            font.pixelSize: root.fontSmall

            wrapMode: Text.WordWrap
        }

        Item {
            Layout.fillHeight: true
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            StrategyButton {
                skin: root.skin
                text: "取消"

                onClicked: root.close()
            }

            StrategyButton {
                skin: root.skin
                text: "确定"
                kind: "primary"

                onClicked: root.submit()
            }
        }
    }
}

```



---

## 硬约束

1. 四个文件的现有接口/属性/函数/信号保持（`api` / `skin` / 各 `open*` 函数 / 各 signals）——以现有源码为准，不要改名。
2. **不许编造 api / bridge 接口**。
3. **按钮/文案保持**（sweep / 截图脚本按文字找）：现有文字都保留。
4. 功能全保留；只改视觉与布局（Fluent）。
5. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里；**不用 ▾ ◂ ▸ ◀ ▶ ▴**。

## 输出格式

每个文件：一行 `### 文件: <path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤12 行「改了什么 / 接口保持」。
