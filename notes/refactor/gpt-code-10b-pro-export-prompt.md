# LoomGrid UI 重构 · 批 4b：Pro「生成确认清单」对话框（完整代码）

你是 LoomGrid Pro（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
设计系统、Pro 主窗、Pro 的配置字段映射（MappingDialog）都已按《LoomGrid Fluent Workspace 1.0》重构完。
现在由你**重写 `pro/qml/ExportConfirmDialog.qml`**（完整文件，不是 diff），落实设计规范 C6（Pro 生成确认清单）。

## 设计规范（C6 全文）


## C6. 图 9：Pro 生成确认清单

### ① 当前问题

1. 输出目录同时在顶部与底部显示，信息重复。
2. 「已勾选」「已选中行」「修改选中」三个概念没有被清楚区分。
3. 表格下方连续三排按钮，操作层级杂乱。

### ② 新布局：确认摘要 + 批量编辑工具条 + 输出表格

推荐客户区：**1160×760**

```text
┌────────────────────────────────────────────────────────────────────────┐
│ 1 字段映射      2 曲线预览      3 生成确认      4 生成                  │
├────────────────────────────────────────────────────────────────────────┤
│ 确认生成                                                               │
│ 将生成 24 张图表 · 3 项自定义设置 · 2 个文件已存在                     │
├────────────────────────────────────────────────────────────────────────┤
│ 输出目录  [ D:\客户项目\A厂\输出                              ] [浏览] │
│                                                 新建文件夹   打开目录 │
├────────────────────────────────────────────────────────────────────────┤
│ 选择 ▾    设置倍率...    设置容量...    重置自定义    □ 仅显示自定义项│
├────────────────────────────────────────────────────────────────────────┤
│ 生成  表号       月份       倍率      容量线     输出文件名       状态  │
│ ☑    一期车间   2026-07    1.0000       —       一期_202607.png  就绪  │
│ ☑    二期车间   2026-07    1.2000    200.00     二期_202607.png  自定义│
│ ☑    三期车间   2026-07    1.0000       —       三期_202607.png  已存在│
│                                                                        │
├────────────────────────────────────────────────────────────────────────┤
│ 已勾选生成 24 张 · 已选中 2 行                                         │
├────────────────────────────────────────────────────────────────────────┤
│                                     返回预览    取消   [确定生成 24 张]│
└────────────────────────────────────────────────────────────────────────┘
```

### ③ 关键尺寸

| 列 | 宽度 |
|---|---:|
| 生成勾选 | 60 |
| 表号 | 120–180 |
| 月份 | 96 |
| 倍率 | 96 |
| 容量线 | 112 |
| 输出文件名 | 自适应，最小 220 |
| 高亮 | 64 |
| 状态 | 100 |

其他：

- 确认摘要区：64–72。
- 路径区域：48–72。
- 操作工具条：40。
- 表格行高：32。
- 底部操作栏：56。

「高亮」保留为独立列，在上方示意图空间有限时省略展示，不删除实际功能。

### 勾选与行选择的正式规则

| 行为 | 含义 |
|---|---|
| 点击生成复选框 | 是否生成该图表 |
| 点击行 | 选择要批量修改的对象 |
| Ctrl/Shift 点击 | 多选修改对象 |
| 双击倍率或容量 | 编辑单元格 |
| 按空格 | 切换当前行生成勾选 |
| 全部勾选/取消勾选/反选 | 改变生成范围 |
| Ctrl+A | 选中当前表格全部行，用于批量编辑 |

必须把两种状态分开，不再让「已选 0 行」与「已勾选 1/1 张」看起来像冲突。

### ④ 状态设计

- **无勾选项：** 禁用主按钮，提示「至少勾选一张图表」。
- **路径检查中：** 显示「正在检查输出目录…」。
- **正常：** 显示「将生成 24 张图表」。
- **文件已存在：** 明确显示将覆盖的文件数，允许查看冲突文件。
- **路径不可写：** 对输出目录标红并禁用确认。
- **倍率非法：** 标记具体单元格，程序不跳走。
- **文件名冲突：** 定位冲突行，按已有输出规则解决。

### ⑤ 文案

```text
确认生成
将生成 24 张图表，其中 3 张使用自定义参数。
```

存在覆盖时：

```text
⚠ 输出目录中已有 2 个同名文件，继续生成将覆盖这些文件。

查看文件
```

最终按钮：

```text
[确定生成 24 张]
```

比没有数量信息的「确定生成」更能帮助工程师核对批量任务。

---


---

## 已落地的 theme token

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；
  度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- 旧名仍在（`bgPanel bgRaised lineSubtle accent accentInk fs1..fs5 rad2 rad3` 等）——`t`（uiTheme）就是 theme map。
- `pro/qml/LgBtn.qml`：Fluent 按钮（primary/secondary/ghost/danger，sm/md/lg）。

## 现有源码：pro/qml/ExportConfirmDialog.qml（1743 行，要被你重写）

```qml

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native

ApplicationWindow {
    id: dlg

    required property var uiTheme
    required property var api
    required property var controller

    readonly property var t: uiTheme

    property int token: -1
    property bool initialized: false
    property bool geometryRestored: false
    property string originalDirectory: ""
    // 快速模式（跳过预览）下不存在可返回的预览窗口：隐藏「返回预览窗口」
    property bool quickMode: false

    property string messageTitle: ""
    property string messageText: ""

    // 由 Main.qml 在真正终止确认流程时清理缓存的 PreviewSession。
    signal completed(bool returnedToPreview)

    title: "生成确认清单"

    flags: Qt.Dialog
    modality: Qt.WindowModal

    visible: false

    width: 1100
    height: 700

    minimumWidth: 900
    minimumHeight: 560

    color: t.bgPanel

    palette.window: t.bgPanel
    palette.base: t.bgRaised
    palette.text: t.textPrimary
    palette.windowText: t.textPrimary
    palette.button: t.bgRaised
    palette.buttonText: t.textPrimary
    palette.highlight: t.accent
    palette.highlightedText: t.accentInk

    // 八列共享宽度定义，表头与内容始终对齐。
    readonly property int checkWidth: 54
    readonly property int assetWidth: 128
    readonly property int monthWidth: 84
    readonly property int multiplierWidth: 100
    readonly property int billingWidth: 94
    readonly property int highlightWidth: 58
    readonly property int statusWidth: 148

    readonly property int lineWidth: Math.max(1, table.width - 12)

    readonly property int pathWidth: Math.max(
        60,
        lineWidth
        - checkWidth
        - assetWidth
        - monthWidth
        - multiplierWidth
        - billingWidth
        - highlightWidth
        - statusWidth
    )

    // ------------------------------------------------------------
    // 会话生命周期
    // ------------------------------------------------------------

    function openFor(tok, payload) {
        if (token >= 0) {
            // 正常情况下 Runner 一次只会发出一个未答复对话框。
            controller.cancelDialog(tok)
            return
        }

        editor.discard()

        token = tok
        initialized = false

        originalDirectory = String(
            payload && payload.output_dir
            ? payload.output_dir
            : ""
        )
        quickMode = !!(payload && payload.quick_mode)

        if (!geometryRestored) {
            api.restoreWindow(dlg)
            geometryRestored = true
        }

        show()
        raise()
        requestActivate()

        if (!api.start(payload)) {
            // start 失败的具体错误由 warning 信号显示。
            // 取消当前 token，避免 Runner 一直等到超时。
            var failedToken = token
            token = -1

            controller.cancelDialog(failedToken)
            completed(false)
            return
        }

        dirEdit.text = api.outputDir

        initialized = true

        table.positionViewAtBeginning()
        table.forceActiveFocus()
    }

    function say(title, message) {
        messageTitle = title
        messageText = message

        if (!messageDialog.opened)
            messageDialog.open()
    }

    function flushEditor() {
        editor.commit()
    }

    function finishWith(answer, back) {
        if (token < 0)
            return

        var currentToken = token

        // 先消耗 token，再隐藏窗口和答复。
        // 避免同步关闭事件导致重复 reply。
        token = -1
        initialized = false

        api.stop()
        api.saveWindow(dlg)

        hide()

        completed(back)
        controller.answer(currentToken, answer)
    }

    function acceptGeneration() {
        if (token < 0 || !initialized)
            return

        flushEditor()

        // 显式同步，避免用户编辑目录后立即点确定，
        // 此时 300ms 定时器还未到期。
        api.setOutputDir(dirEdit.text)

        var answer = api.acceptResult()

        if (!answer || !answer.indices)
            return

        finishWith(answer, false)
    }

    function backToPreview() {
        if (token < 0 || !initialized)
            return

        // 旧版返回预览只发送高亮标记。
        editor.discard()

        var answer = api.returnResult()

        finishWith(answer, true)
    }

    function cancelGeneration() {
        editor.discard()

        var currentToken = token

        token = -1
        initialized = false

        api.stop()
        api.saveWindow(dlg)

        hide()

        if (currentToken >= 0) {
            completed(false)
            controller.cancelDialog(currentToken)
        }
    }

    function beginBatch(field) {
        flushEditor()

        if (api.markedCount === 0) {
            say("提示", "请先选中要修改的行")
            return
        }

        if (field === "multiplier") {
            multSpin.value = Math.max(
                multSpin.from,
                Math.min(
                    multSpin.to,
                    Math.round(api.globalMultiplier * 100)
                )
            )
            multDialog.open()
        } else {
            batchBillEdit.text = ""
            billDialog.open()
        }
    }

    function askReset() {
        flushEditor()

        if (api.markedCount === 0) {
            say("提示", "请先选中要重置的行")
            return
        }

        resetDialog.open()
    }

    onClosing: function(close) {
        // 隐藏状态下被程序化 close()（Qt 的 Quit 广播会 close() 每个还持平台句柄的
        // 顶层窗口）：放行。这里拒绝的话整个 QEvent::Quit 会被 ignore →
        // 主窗口关了进程也不退（2026-12-27 实证的驻留根因）。
        if (!visible) {
            close.accepted = true
            return
        }

        // ApplicationWindow 被复用，只隐藏，不销毁。
        close.accepted = false
        cancelGeneration()
    }

    Connections {
        target: dlg.api

        function onWarning(title, message) {
            dlg.say(title, message)
        }

        function onDirectoryChanged() {
            if (dirEdit.text !== dlg.api.outputDir) {
                dirEdit.text = dlg.api.outputDir
            }
        }
    }

    Shortcut {
        sequence: "Escape"
        context: Qt.WindowShortcut

        enabled: dlg.visible
                 && !messageDialog.visible
                 && !multDialog.visible
                 && !billDialog.visible
                 && !resetDialog.visible
                 && !folderNameDialog.visible
                 && !editor.editing

        onActivated: dlg.cancelGeneration()
    }

    // ------------------------------------------------------------
    // 公共单元格
    // ------------------------------------------------------------

    component HeaderCell: Text {
        height: 36

        color: dlg.t.textSecondary

        font.pixelSize: dlg.t.fs2
        font.bold: true

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component ValueCell: Text {
        height: 40

        color: dlg.t.textPrimary

        font.pixelSize: dlg.t.fs2

        leftPadding: 6
        rightPadding: 6

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        textFormat: Text.PlainText
        elide: Text.ElideRight
    }

    component NumericCell: Rectangle {
        id: numeric

        required property string valueText
        required property bool custom
        required property string tip

        height: 40

        color: "transparent"

        Rectangle {
            anchors.fill: parent
            anchors.margins: 2

            radius: dlg.t.rad2

            color: dlg.t.accent
            opacity: numeric.custom ? 0.16 : 0
        }

        ValueCell {
            anchors.fill: parent

            text: numeric.valueText

            color: numeric.custom
                   ? dlg.t.accent
                   : dlg.t.textPrimary

            font.bold: numeric.custom

            horizontalAlignment: Text.AlignRight
            rightPadding: 10
        }

        HoverHandler {
            id: numberHover
        }

        ToolTip.visible: numberHover.hovered && numeric.custom
        ToolTip.text: numeric.tip
        ToolTip.delay: 450
    }

    // ------------------------------------------------------------
    // 主布局
    // ------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18

        spacing: 12

        // 顶部标题
        RowLayout {
            Layout.fillWidth: true

            spacing: 12

            Text {
                text: "生成确认清单"

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fs5
                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            Rectangle {
                implicitWidth: checkedSummary.implicitWidth + 24
                implicitHeight: 30

                radius: dlg.t.rad2

                color: dlg.t.bgRaised

                Text {
                    id: checkedSummary

                    anchors.centerIn: parent

                    text: "已勾选 "
                          + dlg.api.checkedCount
                          + " / "
                          + dlg.api.totalCount
                          + " 张"

                    color: dlg.t.accent

                    font.pixelSize: dlg.t.fs2
                    font.bold: true
                }
            }
        }

        // 输出信息
        Rectangle {
            Layout.fillWidth: true

            implicitHeight: dlg.api.classify ? 74 : 54

            radius: dlg.t.rad2
            color: dlg.t.bgRaised

            border.width: 1
            border.color: dlg.t.lineSubtle

            ColumnLayout {
                anchors.fill: parent

                anchors.leftMargin: 14
                anchors.rightMargin: 14
                anchors.topMargin: 7
                anchors.bottomMargin: 7

                spacing: 3

                RowLayout {
                    Layout.fillWidth: true

                    spacing: 8

                    Text {
                        text: "输出目录："

                        color: dlg.t.textSecondary

                        font.pixelSize: dlg.t.fs2
                        font.bold: true
                    }

                    Text {
                        Layout.fillWidth: true

                        text: dlg.originalDirectory

                        color: dlg.t.textPrimary

                        font.pixelSize: dlg.t.fs2

                        textFormat: Text.PlainText
                        elide: Text.ElideMiddle

                        HoverHandler {
                            id: originalDirectoryHover
                        }

                        ToolTip.visible: originalDirectoryHover.hovered
                                         && truncated

                        ToolTip.text: dlg.originalDirectory
                        ToolTip.delay: 450
                    }
                }

                Text {
                    visible: dlg.api.classify

                    text: "将按表号创建子文件夹"

                    color: dlg.t.textTertiary

                    font.pixelSize: dlg.t.fs1
                    font.italic: true
                }

                RowLayout {
                    Layout.fillWidth: true

                    Text {
                        text: dlg.api.statsText

                        color: dlg.t.textSecondary
                        font.pixelSize: dlg.t.fs2
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    Text {
                        text: "已选中 "
                              + dlg.api.markedCount
                              + " 行"

                        color: dlg.t.textTertiary
                        font.pixelSize: dlg.t.fs2
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 八列表格
        // --------------------------------------------------------

        Rectangle {
            id: tableFrame

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 150

            color: dlg.t.bgRaised
            radius: dlg.t.rad2

            border.width: 1
            border.color: dlg.t.lineSubtle

            clip: true

            Rectangle {
                id: tableHeader

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                anchors.margins: 1

                height: 36

                color: dlg.t.bgPanel

                Row {
                    width: dlg.lineWidth
                    height: parent.height

                    HeaderCell {
                        width: dlg.checkWidth
                        text: "选择"
                    }

                    HeaderCell {
                        width: dlg.assetWidth
                        text: "表号"
                    }

                    HeaderCell {
                        width: dlg.monthWidth
                        text: "月份"
                    }

                    HeaderCell {
                        width: dlg.multiplierWidth
                        text: "倍率"
                    }

                    HeaderCell {
                        width: dlg.billingWidth
                        text: "容量线"
                    }

                    HeaderCell {
                        width: dlg.pathWidth
                        text: "文件名预览"

                        horizontalAlignment: Text.AlignLeft
                        leftPadding: 8
                    }

                    HeaderCell {
                        width: dlg.highlightWidth
                        text: "高亮"
                    }

                    HeaderCell {
                        width: dlg.statusWidth
                        text: "状态"
                    }
                }

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom

                    height: 1

                    color: dlg.t.lineSubtle
                }
            }

            ListView {
                id: table

                anchors.left: parent.left
                anchors.right: parent.right

                anchors.top: tableHeader.bottom
                anchors.bottom: parent.bottom

                anchors.leftMargin: 1
                anchors.rightMargin: 1
                anchors.bottomMargin: 1

                clip: true
                spacing: 0

                model: dlg.api

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                onMovementStarted: dlg.flushEditor()

                onContentYChanged: {
                    if (editor.editing)
                        editor.commit()
                }

                onWidthChanged: {
                    if (editor.editing)
                        editor.commit()
                }

                delegate: Rectangle {
                    id: rowItem

                    required property int index

                    required property int rid

                    required property string assetText
                    required property string monthText

                    required property string multText
                    required property string billText

                    required property bool customMult
                    required property bool customBill

                    required property string previewPath
                    required property string statusText

                    required property bool included
                    required property bool lit
                    required property bool marked

                    width: dlg.lineWidth
                    height: 40

                    color: "transparent"

                    // 可视行选择，独立于生成勾选。
                    Rectangle {
                        anchors.fill: parent

                        color: dlg.t.accent

                        opacity: rowItem.marked
                                 ? 0.14
                                 : (rowMouse.containsMouse ? 0.045 : 0)
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        width: 3

                        color: dlg.t.accent

                        visible: rowItem.marked
                    }

                    MouseArea {
                        id: rowMouse

                        anchors.fill: parent

                        hoverEnabled: true

                        acceptedButtons: Qt.LeftButton

                        onClicked: function(mouse) {
                            dlg.flushEditor()

                            dlg.api.pick(
                                rowItem.rid,
                                Boolean(mouse.modifiers & Qt.ControlModifier),
                                Boolean(mouse.modifiers & Qt.ShiftModifier)
                            )
                        }

                        onDoubleClicked: function(mouse) {
                            var multStart =
                                dlg.checkWidth
                                + dlg.assetWidth
                                + dlg.monthWidth

                            var billStart =
                                multStart + dlg.multiplierWidth

                            var billEnd =
                                billStart + dlg.billingWidth

                            if (mouse.x >= multStart
                                    && mouse.x < billStart) {
                                editor.begin(
                                    rowItem,
                                    multiplierCell,
                                    "multiplier",
                                    rowItem.multText
                                )
                            } else if (mouse.x >= billStart
                                       && mouse.x < billEnd) {
                                editor.begin(
                                    rowItem,
                                    billingCell,
                                    "billing",
                                    rowItem.billText
                                )
                            }
                        }
                    }

                    Row {
                        anchors.fill: parent

                        spacing: 0

                        // 0. 生成选择
                        Item {
                            width: dlg.checkWidth
                            height: 40

                            CheckBox {
                                anchors.centerIn: parent

                                checked: rowItem.included

                                onToggled: {
                                    dlg.flushEditor()

                                    dlg.api.setChecked(
                                        rowItem.rid,
                                        checked
                                    )
                                }
                            }
                        }

                        // 1. 表号
                        ValueCell {
                            width: dlg.assetWidth

                            text: rowItem.assetText

                            HoverHandler {
                                id: assetHover
                            }

                            ToolTip.visible: assetHover.hovered
                                             && truncated

                            ToolTip.text: rowItem.assetText
                            ToolTip.delay: 450
                        }

                        // 2. 月份
                        ValueCell {
                            width: dlg.monthWidth

                            text: rowItem.monthText
                        }

                        // 3. 倍率
                        NumericCell {
                            id: multiplierCell

                            width: dlg.multiplierWidth

                            valueText: rowItem.multText
                            custom: rowItem.customMult

                            tip: "自定义倍率"
                        }

                        // 4. 容量线
                        NumericCell {
                            id: billingCell

                            width: dlg.billingWidth

                            valueText: rowItem.billText
                            custom: rowItem.customBill

                            tip: "自定义容量"
                        }

                        // 5. 文件名预览
                        ValueCell {
                            width: dlg.pathWidth

                            text: rowItem.previewPath

                            horizontalAlignment: Text.AlignLeft

                            leftPadding: 8
                            rightPadding: 8

                            elide: Text.ElideMiddle

                            HoverHandler {
                                id: pathHover
                            }

                            ToolTip.visible: pathHover.hovered
                            ToolTip.text: rowItem.previewPath
                            ToolTip.delay: 450
                        }

                        // 6. 高亮
                        Item {
                            width: dlg.highlightWidth
                            height: 40

                            CheckBox {
                                anchors.centerIn: parent

                                checked: rowItem.lit

                                onToggled: {
                                    dlg.flushEditor()

                                    dlg.api.setHighlight(
                                        rowItem.rid,
                                        checked
                                    )
                                }
                            }
                        }

                        // 7. 状态
                        ValueCell {
                            width: dlg.statusWidth

                            text: rowItem.statusText

                            color: rowItem.statusText.length > 0
                                   ? dlg.t.danger
                                   : dlg.t.textTertiary

                            font.pixelSize: dlg.t.fs1

                            HoverHandler {
                                id: statusHover
                            }

                            ToolTip.visible: statusHover.hovered
                                             && rowItem.statusText.length > 0

                            ToolTip.text: rowItem.statusText
                            ToolTip.delay: 450
                        }
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom

                        height: 1

                        color: dlg.t.lineSubtle
                    }
                }
            }

            Text {
                anchors.centerIn: table

                visible: table.count === 0

                text: dlg.api.onlyCustom
                      ? "没有自定义倍率或容量的图表"
                      : "没有可生成的图表"

                color: dlg.t.textTertiary

                font.pixelSize: dlg.t.fs3
            }

            // ----------------------------------------------------
            // 单一原位编辑器。
            //
            // 不放在 delegate 内，避免 ListView 回收 delegate
            // 时丢失未提交的内容。
            // ----------------------------------------------------

            TextField {
                id: editor

                property bool editing: false
                property bool dirty: false

                property int editingIdx: -1
                property string editingField: ""

                visible: editing

                z: 20

                height: 36

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fs2

                horizontalAlignment: Text.AlignRight

                selectByMouse: true

                background: Rectangle {
                    color: dlg.t.bgPanel

                    radius: dlg.t.rad2

                    border.width: 1
                    border.color: dlg.t.accent
                }

                function begin(rowObject, cellObject, field, value) {
                    commit()

                    var pos = cellObject.mapToItem(
                        tableFrame,
                        0,
                        0
                    )

                    editingIdx = rowObject.rid
                    editingField = field

                    x = pos.x + 2
                    y = pos.y + 2

                    width = cellObject.width - 4

                    text = value
                    dirty = false

                    editing = true

                    forceActiveFocus()
                    selectAll()
                }

                function commit() {
                    if (!editing)
                        return

                    var targetIdx = editingIdx
                    var targetField = editingField
                    var targetText = text
                    var changed = dirty

                    editing = false
                    dirty = false

                    editingIdx = -1
                    editingField = ""

                    if (changed && dlg.token >= 0) {
                        dlg.api.edit(
                            targetIdx,
                            targetField,
                            targetText
                        )
                    }
                }

                function discard() {
                    editing = false
                    dirty = false

                    editingIdx = -1
                    editingField = ""
                }

                onTextEdited: dirty = true

                onAccepted: {
                    commit()
                    table.forceActiveFocus()
                }

                onActiveFocusChanged: {
                    if (!activeFocus && editing)
                        commit()
                }

                Keys.onEscapePressed: function(event) {
                    event.accepted = true
                    discard()
                    table.forceActiveFocus()
                }
            }
        }

        // 修改选中行
        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            Text {
                text: "修改选中："

                color: dlg.t.textSecondary
                font.pixelSize: dlg.t.fs2
            }

            LgBtn {
                text: "倍率…"

                onClicked: dlg.beginBatch("multiplier")
            }

            LgBtn {
                text: "容量…"

                onClicked: dlg.beginBatch("billing")
            }

            LgBtn {
                text: "重置自定义"

                onClicked: dlg.askReset()
            }

            LgBtn {
                text: dlg.api.onlyCustom
                      ? "显示全部"
                      : "仅显示自定义项"

                onClicked: {
                    dlg.flushEditor()

                    dlg.api.setOnlyCustom(!dlg.api.onlyCustom)
                }
            }

            Item {
                Layout.fillWidth: true
            }

            Text {
                visible: dlg.width >= 1010

                text: "双击编辑倍率或容量 · Ctrl / Shift 多选"

                color: dlg.t.textTertiary
                font.pixelSize: dlg.t.fs1
            }
        }

        // 生成勾选操作，作用于全部行，包括过滤隐藏行。
        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            LgBtn {
                text: "全选"

                onClicked: {
                    dlg.flushEditor()
                    dlg.api.selectAll()
                }
            }

            LgBtn {
                text: "全不选"

                onClicked: {
                    dlg.flushEditor()
                    dlg.api.deselectAll()
                }
            }

            LgBtn {
                text: "反选"

                onClicked: {
                    dlg.flushEditor()
                    dlg.api.invert()
                }
            }

            Item {
                Layout.fillWidth: true
            }

            Text {
                visible: dlg.api.onlyCustom

                text: "正在仅显示自定义项 · 共 "
                      + table.count
                      + " 行"

                color: dlg.t.accent
                font.pixelSize: dlg.t.fs2
            }
        }

        Rectangle {
            Layout.fillWidth: true

            implicitHeight: 1

            color: dlg.t.lineSubtle
        }

        // 输出目录编辑
        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            Text {
                text: "更改输出目录："

                color: dlg.t.textSecondary
                font.pixelSize: dlg.t.fs2
            }

            TextField {
                id: dirEdit

                Layout.fillWidth: true
                Layout.minimumWidth: 100

                selectByMouse: true

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fs2

                placeholderText: "请输入输出目录"

                background: Rectangle {
                    radius: dlg.t.rad2

                    color: dlg.t.bgRaised

                    border.width: 1

                    border.color: dirEdit.activeFocus
                                  ? dlg.t.accent
                                  : dlg.t.lineSubtle
                }

                onTextEdited: {
                    if (dlg.initialized)
                        dlg.api.setOutputDir(text)
                }
            }

            LgBtn {
                text: "浏览"

                onClicked: {
                    dlg.flushEditor()

                    folderPicker.currentFolder =
                        dlg.api.folderUrl(dirEdit.text)

                    folderPicker.open()
                }
            }

            LgBtn {
                text: "新建文件夹"

                onClicked: {
                    dlg.flushEditor()

                    dlg.api.setOutputDir(dirEdit.text)

                    folderNameEdit.text = "子目录"

                    folderNameDialog.open()
                }
            }

            LgBtn {
                text: "打开文件夹"

                onClicked: {
                    dlg.flushEditor()

                    dlg.api.setOutputDir(dirEdit.text)

                    dlg.api.openCurrentDir()
                }
            }
        }

        // 最终操作
        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 2

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            LgBtn {
                text: "确定生成"

                variant: "primary"

                enabled: dlg.initialized

                onClicked: dlg.acceptGeneration()
            }

            LgBtn {
                text: "返回预览窗口"

                visible: !dlg.quickMode
                enabled: dlg.initialized

                onClicked: dlg.backToPreview()
            }

            LgBtn {
                text: "取消"

                onClicked: dlg.cancelGeneration()
            }
        }
    }

    // ------------------------------------------------------------
    // 原生文件夹选择
    // ------------------------------------------------------------

    Native.FolderDialog {
        id: folderPicker

        title: "选择目录"

        onAccepted: {
            var path = dlg.api.localPath(selectedFolder)

            if (path.length > 0) {
                dirEdit.text = path

                dlg.api.setOutputDir(path)

                // 旧版浏览成功后立即刷新。
                dlg.api.refreshPaths()
            }
        }
    }

    // ------------------------------------------------------------
    // 通用信息提示
    // ------------------------------------------------------------

    Dialog {
        id: messageDialog

        anchors.centerIn: Overlay.overlay

        width: Math.min(440, dlg.width - 80)

        modal: true
        focus: true

        title: dlg.messageTitle

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 18

            Text {
                Layout.fillWidth: true

                text: dlg.messageText

                color: dlg.t.textPrimary
                font.pixelSize: dlg.t.fs3

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "确定"

                    variant: "primary"

                    onClicked: messageDialog.close()
                }
            }
        }

        onClosed: {
            // start() 失败时，告知用户后关闭空窗口。
            if (dlg.token < 0 && !dlg.initialized && dlg.visible)
                dlg.hide()
        }
    }

    // ------------------------------------------------------------
    // 批量设置倍率
    // ------------------------------------------------------------

    Dialog {
        id: multDialog

        anchors.centerIn: Overlay.overlay

        width: 390

        modal: true
        focus: true

        title: "批量设置倍率"

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                text: "输入新的倍率值："

                color: dlg.t.textPrimary
                font.pixelSize: dlg.t.fs3
            }

            // QML SpinBox 使用整数存储。
            // 乘以 100，等价于旧 QDoubleSpinBox 的两位小数。
            SpinBox {
                id: multSpin

                Layout.fillWidth: true

                from: 1
                to: 1000000000

                stepSize: 100

                editable: true

                value: 100

                validator: DoubleValidator {
                    bottom: 0.01
                    top: 10000000.0

                    decimals: 2

                    notation: DoubleValidator.StandardNotation
                    locale: multSpin.locale.name
                }

                textFromValue: function(value, locale) {
                    return Number(value / 100).toLocaleString(
                        locale,
                        "f",
                        2
                    )
                }

                valueFromText: function(text, locale) {
                    var value = Number.fromLocaleString(
                        locale,
                        text
                    )

                    if (!Number.isFinite(value))
                        return multSpin.value

                    return Math.round(value * 100)
                }
            }

            Text {
                text: "范围：0.01 ～ 10000000.00"

                color: dlg.t.textTertiary
                font.pixelSize: dlg.t.fs1
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    onClicked: multDialog.close()
                }

                LgBtn {
                    text: "确定"

                    variant: "primary"

                    onClicked: {
                        // 移出焦点，提交 SpinBox 的手工输入。
                        multSpin.focus = false

                        var value = multSpin.value / 100

                        if (dlg.api.batch(
                                "multiplier",
                                value.toFixed(2))) {
                            multDialog.close()
                        }
                    }
                }
            }
        }

        onOpened: multSpin.forceActiveFocus()
    }

    // ------------------------------------------------------------
    // 批量设置容量
    // ------------------------------------------------------------

    Dialog {
        id: billDialog

        anchors.centerIn: Overlay.overlay

        width: 410

        modal: true
        focus: true

        title: "批量设置容量"

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        function submit() {
            // 旧版非法批量容量不会写入数据。
            dlg.api.batch(
                "billing",
                batchBillEdit.text
            )

            close()
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                text: "输入容量值（留空表示删除容量）："

                color: dlg.t.textPrimary
                font.pixelSize: dlg.t.fs3
            }

            TextField {
                id: batchBillEdit

                Layout.fillWidth: true

                color: dlg.t.textPrimary

                selectByMouse: true

                placeholderText: "留空清除容量"

                onAccepted: billDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    onClicked: billDialog.close()
                }

                LgBtn {
                    text: "确定"

                    variant: "primary"

                    onClicked: billDialog.submit()
                }
            }
        }

        onOpened: {
            batchBillEdit.forceActiveFocus()
            batchBillEdit.selectAll()
        }
    }

    // ------------------------------------------------------------
    // 重置自定义确认
    // ------------------------------------------------------------

    Dialog {
        id: resetDialog

        anchors.centerIn: Overlay.overlay

        width: 430

        modal: true
        focus: true

        title: "确认"

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 18

            Text {
                Layout.fillWidth: true

                text: "清除选中行的所有自定义倍率和容量？"

                color: dlg.t.textPrimary

                font.pixelSize: dlg.t.fs3

                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "否"

                    onClicked: resetDialog.close()
                }

                LgBtn {
                    text: "是"

                    variant: "primary"

                    onClicked: {
                        resetDialog.close()
                        dlg.api.resetCustom()
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------
    // 新建文件夹
    // ------------------------------------------------------------

    Dialog {
        id: folderNameDialog

        anchors.centerIn: Overlay.overlay

        width: 410

        modal: true
        focus: true

        title: "新建文件夹"

        closePolicy: Popup.CloseOnEscape

        padding: 20

        background: Rectangle {
            color: dlg.t.bgPanel
            radius: dlg.t.rad3

            border.width: 1
            border.color: dlg.t.lineSubtle
        }

        function submit() {
            if (folderNameEdit.text.length === 0) {
                close()
                return
            }

            if (dlg.api.createFolder(folderNameEdit.text)) {
                dirEdit.text = dlg.api.outputDir
                close()
            }
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                text: "输入文件夹名称："

                color: dlg.t.textPrimary
                font.pixelSize: dlg.t.fs3
            }

            TextField {
                id: folderNameEdit

                Layout.fillWidth: true

                text: "子目录"

                color: dlg.t.textPrimary

                selectByMouse: true

                onAccepted: folderNameDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    onClicked: folderNameDialog.close()
                }

                LgBtn {
                    text: "确定"

                    variant: "primary"

                    onClicked: folderNameDialog.submit()
                }
            }
        }

        onOpened: {
            folderNameEdit.forceActiveFocus()
            folderNameEdit.selectAll()
        }
    }
}

```

---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. 文件是 **ApplicationWindow**（`flags: Qt.Dialog`, `modality: Qt.WindowModal`），
   `required property var uiTheme / api / controller` 三个必需属性保留；`signal completed(bool returnedToPreview)` 保留。
2. 对外函数保持：`openFor(tok, payload)`、`acceptGeneration()`、`backToPreview()`、`cancelGeneration()`、
   `finishWith(answer, back)`、`say(title, message)`、`flushEditor()`、`beginBatch(field)`、`askReset()`。
3. **`onClosing` 的隐藏放行守卫必须保留**（关窗驻留根因修复，2026-12-27）：
   ```qml
   onClosing: function(close) {
       if (!visible) { close.accepted = true; return }
       close.accepted = false
       cancelGeneration()
   }
   ```
4. `api`（app 的 exportConfirm 桥）接口不能编造，现有调用就是：
   `acceptResult batch checkedCount classify createFolder deselectAll edit folderUrl globalMultiplier invert localPath markedCount
    onlyCustom openCurrentDir outputDir pick refreshPaths resetCustom restoreWindow returnResult saveWindow selectAll setChecked
    setHighlight setOnlyCustom setOutputDir start statsText stop totalCount`
   `controller.answer(...)` / `controller.cancelDialog(...)`；
   `t`（uiTheme）就是 `theme` 那个 QVariantMap。
5. **按钮/文案保持不变**（e2e / button-sweep / 截图脚本按文字找）：
   「确定生成」「返回预览窗口」「取消」「倍率…」「容量…」「重置自定义」「全选」「全不选」「反选」「浏览」「新建文件夹」
   「打开文件夹」；列头（选择/表号/月份/倍率/容量线/文件名预览/高亮/状态）与 `生成确认清单` 标题、`已勾选`、`输出目录：` 等留。
6. 现有全部功能不能丢：勾选行/全选/全不选/反选、倍率与容量批量编辑对话框（multDialog/billDialog）、重置自定义（resetDialog）、
   仅显示自定义项、高亮开关（setHighlight）、输出目录编辑 + 浏览 + 新建文件夹 + 打开文件夹、双击编辑、
   Ctrl/Shift 多选、`api.refreshPaths` 的 300ms 定时刷新、保存窗口几何（restoreWindow/saveWindow）、
   quickMode 隐藏「返回预览窗口」、`completed(back)` 信号。
7. **不许 emoji**；所有 `theme.<ident>` / `t.<ident>` 必须在 theme_map 里有。
8. C6 说的「确认摘要 + 批量编辑工具条 + 输出表格」布局照做。

## 输出格式

一行 `### 文件: pro/qml/ExportConfirmDialog.qml` + ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么 / 接口保持」。
