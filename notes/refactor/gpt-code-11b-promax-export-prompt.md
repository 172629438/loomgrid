# LoomGrid UI 重构 · 批 5b：Pro Max「生成确认清单」对话框（完整代码）

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
Pro Max 主窗（批 9）与 Pro Max 的映射窗（批 11）已按《LoomGrid Fluent Workspace 1.0》重构完。
现在由你**重写 `pro_max/qml/ExportConfirmDialog.qml`**（完整文件，不是 diff），落实设计规范 C14（Pro Max 生成确认清单）。

## 设计规范（C14 全文）


## C14. 图 17：Pro Max 生成确认清单

### ① 当前问题

1. 顶部总计、已勾选、将覆盖全部使用类似强调样式，普通状态与风险状态没有区分。
2. 所有倍率和容量都直接显示为输入框，使表格显得像大片表单。
3. 底部批量编辑、全选、输出目录、最终确认堆成多层命令区。

### ② 新布局

与图 9 完全共用 `ExportConfirmPage`。

Pro Max 只在摘要中增加已有的覆盖文件检查等信息。

```text
确认生成

24 张图表将生成
其中 3 张使用自定义参数，2 个同名文件将被覆盖。

输出目录  [ D:\客户项目\输出                        ] [浏览] [更多 ▾]

选择 ▾   设置倍率...  设置容量...  重置自定义    □ 仅显示自定义项

────────────────────────────────────────────────────────────────────
生成   表号      月份       倍率      容量线      输出文件名     高亮
────────────────────────────────────────────────────────────────────
 ☑    一号表    2026-07     1.0000       —        1号表.png       ☑
 ☑    二号表    2026-07     1.2000     240.00     2号表.png       ☑
────────────────────────────────────────────────────────────────────

已勾选 24 张 · 已选中 2 行

                               返回预览      取消    [确定生成 24 张]
```

### ③ 关键尺寸与颜色

- 表格行高 32。
- 编辑态输入框高 28。
- 未编辑时显示普通右对齐数字。
- 自定义参数显示小蓝点或「自定义」标识，不整行染色。
- 无覆盖风险时，摘要只显示中性文字。
- 有覆盖风险时才显示 `warnBg`。
- 滚动时表头、底部操作栏固定。

原来支持直接编辑的用户习惯保留：

- 点击当前单元格进入编辑。
- 双击或 F2 编辑。
- 数字键直接进入编辑态。
- Enter 提交。
- Esc 放弃当前编辑。
- Tab 跳转到下一可编辑单元格。

不是把可编辑能力删掉，而是让输入框只在需要时出现。

### ④ 状态设计

```text
无覆盖：
将生成 24 张图表。

有覆盖：
将生成 24 张图表，其中 2 个文件已存在。

无勾选：
尚未选择要生成的图表。

错误：
输出目录不可写，请选择其他目录。
```

快速模式进入此窗口后，「返回预览」改为「查看预览」，允许用户临时检查，而不是让界面暗示预览已经看过。

### ⑤ 功能保留

- 全选、全不选、反选。
- Ctrl/Shift 行多选。
- 单元格倍率与容量编辑。
- 批量调整倍率和容量。
- 重置自定义。
- 仅显示自定义项。
- 文件名预览。
- 高亮勾选。
- 输出路径。
- 浏览、新建文件夹、打开文件夹。
- 覆盖数量检查。
- 返回预览、取消、确定生成。

---


---

## 结构说明：Pro Max 的对话框继承 `RunPanelWindow`

`pro_max/qml/ExportConfirmDialog.qml` 的根是 `RunPanelWindow`（`api` 来自 `runDialogs.exportPanel`；颜色别名
`bg card raised line ink muted accent danger warning` 等）。**`RunPanelWindow.qml` 本轮不改**，源码如下（供对照可用属性）：

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: root

    required property var api
    required property var skin

    property int defaultWidth: 1000
    property int defaultHeight: 700
    property bool panelActive: false

    readonly property color bg: skin.bg0
    readonly property color card: skin.bg1
    readonly property color raised: skin.bg2
    readonly property color ink: skin.text0
    readonly property color muted: skin.text1
    readonly property color accent: skin.accent
    readonly property color line: skin.line0
    readonly property color danger: skin.danger

    readonly property int bodySize: skin.fsBody
    readonly property int smallSize: skin.fsSmall
    readonly property int radius: skin.radMd

    readonly property color accentWash:
        Qt.rgba(accent.r, accent.g, accent.b, 0.13)

    readonly property color dangerWash:
        Qt.rgba(danger.r, danger.g, danger.b, 0.12)

    // 若现有 theme 已提供 warning / accentWarm，改为对应 token。
    readonly property color warning:
        skin.accentWarm !== undefined ? skin.accentWarm : skin.danger

    readonly property color warningWash:
        Qt.rgba(warning.r, warning.g, warning.b, 0.16)

    signal starting()
    signal stopping()
    signal noticeAcknowledged()

    visible: false
    modality: Qt.ApplicationModal
    color: bg

    font.pixelSize: bodySize

    palette.window: bg
    palette.windowText: ink
    palette.base: card
    palette.alternateBase: raised
    palette.text: ink
    palette.button: raised
    palette.buttonText: ink
    palette.highlight: accent
    palette.highlightedText: bg
    palette.placeholderText: muted
    palette.mid: line

    function present() {
        let g = api.geometry()

        width = Math.max(minimumWidth, g.width || defaultWidth)
        height = Math.max(minimumHeight, g.height || defaultHeight)

        if (g.x !== undefined && g.y !== undefined) {
            x = g.x
            y = g.y
        } else if (transientParent) {
            x = transientParent.x + (transientParent.width - width) / 2
            y = transientParent.y + (transientParent.height - height) / 2
        }

        panelActive = true
        starting()
        show()
        raise()
        requestActivate()
    }

    function dismiss() {
        if (!panelActive)
            return

        api.saveGeometry(x, y, width, height)
        panelActive = false

        messageBox.close()
        stopping()
        hide()
    }

    function inform(caption, message) {
        messageBox.title = caption
        messageLabel.text = message
        messageBox.open()
    }

    onClosing: function(close) {
        // 只有可见窗口的关闭才算「用户取消」；隐形的（已被 Quit 广播 close()）必须放行。
        if (panelActive && visible) {
            close.accepted = false
            api.cancel()
        }
    }

    Connections {
        target: root.api

        function onShowRequested() {
            root.present()
        }

        function onHideRequested() {
            root.dismiss()
        }

        function onNotice(title, message) {
            root.inform(title, message)
        }
    }

    Dialog {
        id: messageBox

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true
        width: Math.min(560, root.width - 72)

        closePolicy: Popup.NoAutoClose
        standardButtons: Dialog.Ok

        contentItem: Label {
            id: messageLabel
            color: root.ink
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            padding: 8
        }

        onAccepted: root.noticeAcknowledged()
    }
}

```

## 现有源码：pro_max/qml/ExportConfirmDialog.qml（717 行，要被你重写）

```qml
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
    readonly property int rowHeight: 44

    readonly property int checkWidth: 60
    readonly property int assetWidth: 145
    readonly property int monthWidth: 104
    readonly property int multWidth: 120
    readonly property int billWidth: 120
    readonly property int highlightWidth: 62

    property string editMode: ""

    function requireMarked() {
        if (api.markedCount > 0)
            return true

        inform("提示", "请先选中要修改的行")
        return false
    }

    function beginBatch(mode) {
        if (!requireMarked())
            return

        editMode = mode
        batchInput.text = mode === "mult"
                        ? Number(api.globalMultiplier).toFixed(2)
                        : ""
        batchDialog.open()
    }

    onStarting: {
        editMode = ""
        list.positionViewAtBeginning()
        directory.text = api.outputDir
    }

    onStopping: {
        batchDialog.close()
        resetDialog.close()
        folderDialog.close()
        folderPicker.close()
    }

    Connections {
        target: root.api

        function onChanged() {
            if (!directory.activeFocus
                    && directory.text !== root.api.outputDir)
                directory.text = root.api.outputDir
        }
    }

    component HeaderCell: Label {
        color: root.muted
        font.bold: true
        font.pixelSize: root.smallSize
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
        Layout.fillHeight: true
        elide: Text.ElideRight
    }

    component ValueCell: Item {
        id: cell

        required property string value
        required property int groupIndex
        property string hint: value

        Layout.fillHeight: true

        Label {
            anchors.fill: parent
            anchors.leftMargin: 7
            anchors.rightMargin: 7
            text: cell.value
            color: root.ink
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
            textFormat: Text.PlainText
        }

        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true

            onClicked: function(event) {
                root.api.mark(cell.groupIndex, event.modifiers)
            }
        }

        ToolTip.visible: mouse.containsMouse && hint.length > 0
        ToolTip.text: hint
        ToolTip.delay: 500
    }

    component ParameterCell: TextField {
        id: editor

        required property int groupIndex
        required property string field
        required property string shown
        required property bool customValue
        required property bool overwrite

        property bool pending: false
        property string draft: ""

        Layout.fillHeight: true
        Layout.topMargin: 4
        Layout.bottomMargin: 4

        selectByMouse: true
        horizontalAlignment: Text.AlignRight
        color: root.ink

        Binding {
            target: editor
            property: "text"
            value: editor.shown
            when: !editor.pending
            restoreMode: Binding.RestoreNone
        }

        background: Rectangle {
            radius: root.radius
            color: editor.overwrite
                   ? root.warningWash
                   : editor.customValue
                     ? root.accentWash
                     : root.card
            border.width: editor.activeFocus ? 2 : 1
            border.color: editor.activeFocus ? root.accent : root.line
        }

        ToolTip.visible: hovered && (customValue || overwrite)
        ToolTip.text: overwrite
                      ? "将覆盖现有文件"
                      : field === "mult" ? "自定义倍率" : "自定义容量"

        onTextEdited: {
            draft = text
            pending = true
        }

        function commit() {
            if (!pending)
                return

            let value = draft
            pending = false
            root.api.edit(groupIndex, field, value)
        }

        onEditingFinished: commit()

        Keys.onEscapePressed: function(event) {
            pending = false
            focus = false
            event.accepted = true
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 22

            Label {
                text: "总计: " + root.stats.total + " 张图表"
                color: root.accent
                font.bold: true
                font.pixelSize: root.bodySize + 2
            }

            Label {
                text: "已勾选: " + root.stats.checked
                color: root.ink
            }

            Label {
                text: "将覆盖: " + root.stats.overwrite + " 个文件"
                color: root.warning
                font.bold: true
            }

            Label {
                visible: root.stats.customMult > 0
                         || root.stats.customBill > 0
                text: "有未保存的自定义更改"
                color: root.warning
                font.bold: true
            }

            Item { Layout.fillWidth: true }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true

            radius: root.radius
            color: root.card
            border.color: root.line
            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1
                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 42
                    color: root.raised

                    RowLayout {
                        anchors.fill: parent
                        anchors.rightMargin: 14
                        spacing: 5

                        HeaderCell {
                            text: "选择"
                            Layout.preferredWidth: root.checkWidth
                        }

                        HeaderCell {
                            text: "表号"
                            Layout.preferredWidth: root.assetWidth
                        }

                        HeaderCell {
                            text: "月份"
                            Layout.preferredWidth: root.monthWidth
                        }

                        HeaderCell {
                            text: "倍率"
                            Layout.preferredWidth: root.multWidth
                        }

                        HeaderCell {
                            text: "容量线"
                            Layout.preferredWidth: root.billWidth
                        }

                        HeaderCell {
                            text: "文件名预览"
                            Layout.fillWidth: true
                        }

                        HeaderCell {
                            text: "高亮"
                            Layout.preferredWidth: root.highlightWidth
                        }
                    }
                }

                ListView {
                    id: list

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true
                    model: root.api.rows
                    boundsBehavior: Flickable.StopAtBounds
                    reuseItems: false
                    cacheBuffer: 400

                    ScrollBar.vertical: ScrollBar {}

                    onMovementStarted: forceActiveFocus()

                    delegate: Rectangle {
                        id: row

                        required property int index
                        required property var entry

                        width: ListView.view.width
                        height: root.rowHeight

                        color: entry.overwrite
                               ? root.warningWash
                               : entry.selected
                                 ? root.accentWash
                                 : index % 2 === 0
                                   ? root.card : root.raised

                        Rectangle {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.bottom: parent.bottom
                            width: 3
                            visible: row.entry.selected
                            color: root.accent
                        }

                        Rectangle {
                            anchors.bottom: parent.bottom
                            width: parent.width
                            height: 1
                            color: root.line
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.rightMargin: 14
                            spacing: 5

                            Item {
                                Layout.preferredWidth: root.checkWidth
                                Layout.fillHeight: true

                                CheckBox {
                                    implicitHeight: theme.ctlSm
                                    anchors.centerIn: parent
                                    checked: row.entry.checked
                                    onClicked: root.api.setChecked(
                                        row.entry.groupIndex, checked
                                    )
                                }
                            }

                            ValueCell {
                                Layout.preferredWidth: root.assetWidth
                                value: row.entry.asset
                                groupIndex: row.entry.groupIndex
                            }

                            ValueCell {
                                Layout.preferredWidth: root.monthWidth
                                value: row.entry.month
                                groupIndex: row.entry.groupIndex
                            }

                            ParameterCell {
                                Layout.preferredWidth: root.multWidth
                                groupIndex: row.entry.groupIndex
                                field: "mult"
                                shown: row.entry.multText
                                customValue: row.entry.customMult
                                overwrite: row.entry.overwrite
                            }

                            ParameterCell {
                                Layout.preferredWidth: root.billWidth
                                groupIndex: row.entry.groupIndex
                                field: "bill"
                                shown: row.entry.billText
                                customValue: row.entry.customBill
                                overwrite: row.entry.overwrite
                            }

                            ValueCell {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 40
                                value: row.entry.preview
                                groupIndex: row.entry.groupIndex

                                hint: row.entry.overwrite
                                      ? "将覆盖现有文件\n" + value
                                      : value
                            }

                            Item {
                                Layout.preferredWidth: root.highlightWidth
                                Layout.fillHeight: true

                                CheckBox {
                                    implicitHeight: theme.ctlSm
                                    anchors.centerIn: parent
                                    checked: row.entry.highlight
                                    ToolTip.visible: hovered
                                    ToolTip.text: "装号高亮"

                                    onClicked: root.api.setHighlight(
                                        row.entry.groupIndex, checked
                                    )
                                }
                            }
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

        RowLayout {
            Layout.fillWidth: true
            spacing: 9

            Label {
                text: "修改选中: " + root.api.markedCount + " 行"
                color: root.ink
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "倍率…"
                onClicked: root.beginBatch("mult")
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "容量…"
                onClicked: root.beginBatch("bill")
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "重置自定义"
                onClicked: {
                    if (root.requireMarked())
                        resetDialog.open()
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "仅显示自定义项"
                checkable: true
                checked: root.api.customOnly
                onClicked: root.api.setCustomOnly(checked)
            }

            Item { Layout.fillWidth: true }

            Label {
                color: root.muted
                font.pixelSize: root.smallSize
                text: "Ctrl 多选 · Shift 连选"
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Button {
                implicitHeight: theme.ctlMd
                text: "全选"
                onClicked: root.api.selectAll()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "全不选"
                onClicked: root.api.selectNone()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "反选"
                onClicked: root.api.invert()
            }

            Item { Layout.fillWidth: true }
        }

        RowLayout {
            Layout.fillWidth: true

            Label {
                text: "更改输出目录:"
                color: root.ink
            }

            TextField {
                id: directory

                Layout.fillWidth: true
                selectByMouse: true

                onTextEdited: root.api.setOutputDir(text)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "浏览"
                onClicked: {
                    folderPicker.currentFolder = root.api.folderUrl()
                    folderPicker.open()
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "新建文件夹"
                onClicked: {
                    folderName.text = "子目录"
                    folderDialog.open()
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "打开文件夹"
                onClicked: root.api.openFolder()
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "确定生成"
                highlighted: true

                onClicked: {
                    forceActiveFocus()
                    root.api.confirm()
                }
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "返回预览窗口"
                visible: !root.api.quickMode
                onClicked: root.api.returnPreview()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "取消"
                onClicked: root.api.cancel()
            }
        }
    }

    NativeDialogs.FolderDialog {
        id: folderPicker

        title: "选择目录"

        onAccepted: {
            root.api.chooseFolder(selectedFolder)
            directory.text = root.api.outputDir
        }
    }

    Dialog {
        id: batchDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true
        width: 390

        title: root.editMode === "mult"
               ? "批量设置倍率" : "批量设置容量"

        onOpened: {
            batchInput.forceActiveFocus()
            batchInput.selectAll()
        }

        function submit() {
            let ok = root.editMode === "mult"
                     ? root.api.batchMultiplier(batchInput.text)
                     : root.api.batchBilling(batchInput.text)

            if (ok)
                close()
        }

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap

                text: root.editMode === "mult"
                      ? "输入新的倍率值（0.01 ～ 10000000）:"
                      : "输入容量值（留空表示删除容量）:"
            }

            TextField {
                id: batchInput

                Layout.fillWidth: true
                selectByMouse: true
                onAccepted: batchDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "确定"
                    highlighted: true
                    onClicked: batchDialog.submit()
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "取消"
                    onClicked: batchDialog.close()
                }
            }
        }
    }

    Dialog {
        id: resetDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "确认"
        modal: true
        width: 400

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: Label {
            text: "清除选中行的所有自定义倍率和容量？"
            padding: 10
        }

        onAccepted: root.api.resetCustom()
    }

    Dialog {
        id: folderDialog

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "新建文件夹"
        modal: true
        width: 390

        function submit() {
            if (root.api.makeFolder(folderName.text)) {
                directory.text = root.api.outputDir
                close()
            }
        }

        onOpened: {
            folderName.forceActiveFocus()
            folderName.selectAll()
        }

        contentItem: ColumnLayout {
            spacing: 12

            Label { text: "输入文件夹名称:" }

            TextField {
                id: folderName

                Layout.fillWidth: true
                selectByMouse: true
                onAccepted: folderDialog.submit()
            }

            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "确定"
                    highlighted: true
                    onClicked: folderDialog.submit()
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "取消"
                    onClicked: folderDialog.close()
                }
            }
        }
    }
}

```

---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. 根仍然是 `RunPanelWindow`（保留 `id: root`、`title: "生成确认清单"`、`minimumWidth/minimumHeight/defaultWidth/defaultHeight`）。
   不改 RunPanelWindow.qml。
2. `api`（`app.runDialogs.exportPanel`）的接口不能编造，现有调用就是：
   `batchBilling batchMultiplier cancel chooseFolder confirm customOnly edit folderUrl globalMultiplier invert makeFolder mark
    markedCount openFolder outputDir quickMode resetCustom returnPreview rows selectAll selectNone setChecked setCustomOnly
    setHighlight setOutputDir stats`
3. **按钮/文案保持**（e2e / sweep / 截图脚本按文字找）：「确定生成」「返回预览窗口」「取消」「确定」「倍率…」「容量…」
   「重置自定义」「仅显示自定义项」「全选」「全不选」「反选」「浏览」「新建文件夹」「打开文件夹」；列头
   （选择/表号/月份/倍率/容量线/文件名预览/高亮）与标题「生成确认清单」「总计:」「已勾选:」等保留。
4. 现有全部功能不能丢：勾选 / 全选 / 全不选 / 反选、多选（Ctrl 多选 · Shift 连选）、倍率与容量批量编辑、
   重置自定义（带确认）· 仅显示自定义项 · 高亮（setHighlight）· 输出目录编辑 + 浏览 + 新建文件夹 + 打开文件夹 ·
   双击编辑 · quickMode 隐藏「返回预览窗口」· `api.stats` 的统计显示。
5. **不许 emoji**；`theme.<ident>`（如用到）必须在 theme_map 里；颜色走 root 的别名。
6. C14 说的新布局照做。

## 输出格式

一行 `### 文件: pro_max/qml/ExportConfirmDialog.qml` + ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么 / 接口保持」。
