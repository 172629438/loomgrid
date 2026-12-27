# LoomGrid UI 重构 · 批 5：Pro Max「配置字段映射」对话框（完整代码）

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
Pro Max 主窗（批 9）已按《LoomGrid Fluent Workspace 1.0》重构完；Pro 的映射窗（批 10）也已重写为同样的新样式。
现在由你**重写 `pro_max/qml/MappingDialog.qml`**（完整文件，不是 diff），落实设计规范 C11（Pro Max 配置字段映射）。

## 设计规范（C11 全文）


## C11. 图 14：Pro Max 配置字段映射

### ① 当前问题

1. 97 个列名被拼成连续逗号文本，几乎无法人工检查。
2. 「高级设置」单独占一个完整面板，却只有标题行和刷新列名。
3. 表单向下延伸，部分关键设置被下方固定按钮区域挤出可见范围。

### ② 新布局

与图 6 使用同一个 `MappingPage`。

Pro Max 只增加专业设置，不分裂布局：

```text
左侧设置
 ├─ 数据格式
 ├─ 字段映射
 ├─ 负荷范围
 └─ 高级设置（可折叠）

右侧主区
 ├─ 字段映射表
 ├─ 原始数据预览
 └─ 校验结果
```

数据格式统一为业务上明确的选项：

```text
○ 长表（单列负荷）
● 宽表（多列时间点负荷）
○ 转置宽表
○ 正向有功示数表
```

如果 Pro Max 后端使用「宽表 + 转置标志」而非独立类型，UI 可以映射为转置宽表的快捷选择，但必须保持底层原有兼容组合，不得改变导入解释规则。

### ③ 关键尺寸

- 默认窗口：1200×800。
- 设置区域：320。
- 字段表最小宽：520。
- 「数据预览」页签：38。
- 「划定负荷范围」：32 高 Secondary。
- 高级设置：折叠头 36。

低高度窗口允许左侧设置独立滚动，右侧样例表保持可见，底部主操作固定。

### ④ 状态设计

```text
已识别 97 列
日期列：日期
负荷列：00:00–23:45，共 96 列
采样间隔：15 分钟
```

以上仅在确实识别出相应信息后显示。

- 示数表：提示将按已有算法进行差分，并允许核对样例。
- 转置格式：展示转置后的解释方向。
- 划定负荷范围：选定后在右侧字段表同步显示。
- 结构识别失败：保留手动配置路径。
- 映射冲突：明确冲突字段和范围。

### ⑤ 文案与功能归位

- 「工作表列名预览（97 列）」改为可操作字段表。
- 「划定负荷范围」保留左侧专业设置入口。
- 「数据预览」放入右侧页签。
- 「保存此配置以便下次自动推荐」改为「保存本次映射，用于以后自动推荐」。
- 「智能识别」「上次配置」「撤销上次映射」与 Pro 完全一致。

用户从 Pro 升级到 Pro Max 后，不需要重新学习如何导入数据。

---


---

## 结构说明：Pro Max 的对话框继承 `RunPanelWindow`

`pro_max/qml/MappingDialog.qml` 的根是 `RunPanelWindow`（不是 Dialog）。它负责窗口外框 / 显示隐藏 / `panelActive` 生命周期 /
`present()` / `dismiss()` / `inform()` / `onClosing`（`panelActive && visible` 才拦）。它提供颜色别名：
`bg card raised line ink muted accent danger warning`、`radius` 等（来自 `skin`）。

**`RunPanelWindow.qml` 本轮不改**（以下是它的源码，供你对照可用属性）：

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

## 现有源码：pro_max/qml/MappingDialog.qml（766 行，要被你重写）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

RunPanelWindow {
    id: root

    readonly property var v: api.state

    title: "配置字段映射 - "
           + (v.filename || "") + " [" + (v.sheet || "") + "]"

    minimumWidth: 950
    minimumHeight: 560
    defaultWidth: 950
    defaultHeight: 680

    readonly property var encodings: [
        "auto", "utf-8", "utf-8-sig",
        "gb18030", "gbk", "gb2312", "latin1"
    ]

    readonly property var delimiterValues: [",", ";", "\t", "|", " "]
    readonly property var delimiterNames: [",", ";", "制表符", "|", "空格"]

    function indexOfValue(values, value) {
        return values ? values.indexOf(value) : -1
    }

    function openSample(visual) {
        if (!v.hasSample) {
            inform("提示", "请先加载数据后再使用数据预览或可视化选列。")
            return
        }

        sampleDialog.begin(visual)
    }

    onStarting: {
        scroller.contentItem.contentY = 0
    }

    onStopping: {
        readError.close()
        sampleDialog.close()
    }

    onNoticeAcknowledged: api.acknowledge()

    Connections {
        target: root.api

        function onReadFailed(message) {
            readErrorLabel.text = message
            readError.open()
        }

        function onMappingWarning(message) {
            root.inform("列名不匹配", message)
        }
    }

    component Section: Rectangle {
        id: section

        required property string heading
        default property alias childrenArea: body.data

        Layout.fillWidth: true

        implicitHeight: box.implicitHeight + 24

        radius: root.radius
        color: root.card
        border.color: root.line

        ColumnLayout {
            id: box

            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.margins: 12

            spacing: 8

            Label {
                text: section.heading
                color: root.ink
                font.bold: true
                font.pixelSize: root.bodySize + 1
            }

            ColumnLayout {
                id: body
                Layout.fillWidth: true
                spacing: 7
            }
        }
    }

    component FieldRow: RowLayout {
        id: fieldRow

        required property string labelText
        required property string field
        required property string selectedValue
        required property string sampleText

        property bool optional: false
        property bool available: true
        property string helpText: ""

        readonly property var options:
            optional ? root.v.optionalColumns : root.v.columns

        readonly property bool invalid:
            !!root.v.errors[field]

        Layout.fillWidth: true

        Label {
            text: fieldRow.labelText
            Layout.preferredWidth: 125
            color: fieldRow.invalid ? root.danger : root.ink
        }

        ComboBox {
            id: combo

            Layout.preferredWidth: 310
            Layout.minimumWidth: 200

            enabled: fieldRow.available && !root.v.busy

            model: fieldRow.options

            currentIndex: root.indexOfValue(
                fieldRow.options, fieldRow.selectedValue
            )

            onActivated: function(index) {
                root.api.setField(
                    fieldRow.field, fieldRow.options[index]
                )
            }

            ToolTip.visible: hovered && fieldRow.helpText.length > 0
            ToolTip.text: fieldRow.helpText

            Rectangle {
                anchors.fill: parent
                color: "transparent"
                radius: root.radius
                border.width: fieldRow.invalid ? 2 : 0
                border.color: root.danger
                z: 10
            }
        }

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 200

            text: fieldRow.sampleText
            color: root.muted

            font.pixelSize: root.smallSize
            elide: Text.ElideRight
            textFormat: Text.PlainText

            HoverHandler { id: previewHover }

            ToolTip.visible: previewHover.hovered
                             && fieldRow.sampleText.length > 0
            ToolTip.text: fieldRow.sampleText
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 10

        RowLayout {
            Layout.fillWidth: true

            Label {
                Layout.fillWidth: true
                color: root.ink
                font.bold: true

                elide: Text.ElideMiddle
                textFormat: Text.PlainText

                text: "文件: " + (root.v.filename || "")
                      + "    工作表: " + (root.v.sheet || "")
                      + "    结构: "
                      + (root.v.multiSheet ? "多工作表" : "单工作表")
            }

            BusyIndicator {
                implicitWidth: 26
                implicitHeight: 26
                running: !!root.v.busy
                visible: running
            }
        }

        ScrollView {
            id: scroller

            Layout.fillWidth: true
            Layout.fillHeight: true

            clip: true
            contentWidth: availableWidth

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            ColumnLayout {
                width: scroller.availableWidth - 8
                spacing: 10

                Section {
                    heading: "数据格式"
                    enabled: !root.v.busy

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 16

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            text: "长表（单列负荷）"

                            checked: root.v.format === "long"

                            onClicked: root.api.setFormat("long")
                        }

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            text: "宽表（多列时间点负荷）"

                            checked: root.v.format === "wide"
                                     || root.v.format === "wide_transposed"

                            onClicked: {
                                if (root.v.format !== "wide_transposed")
                                    root.api.setFormat("wide")
                            }
                        }

                        RadioButton {
                            implicitHeight: theme.ctlSm
                            text: "正向有功示数表（自动差分计算功率）"

                            checked: root.v.format === "accumulated"

                            onClicked: root.api.setFormat("accumulated")
                        }

                        Item { Layout.fillWidth: true }
                    }

                    CheckBox {
                        implicitHeight: theme.ctlSm
                        visible: root.v.format === "wide"
                                 || root.v.format === "wide_transposed"

                        text: "转置（日期列为列头、时间列为行头）"
                        checked: !!root.v.transposed

                        onClicked: root.api.setTranspose(checked)

                        ToolTip.visible: hovered
                        ToolTip.text: "适用于电表导出文件：第一列为时间点，第一行为日期列"
                    }

                    Label {
                        visible: !!root.v.transposed
                                 && !!root.v.transposePreview

                        Layout.fillWidth: true
                        Layout.leftMargin: 20

                        color: root.muted
                        font.pixelSize: root.smallSize
                        wrapMode: Text.Wrap
                        text: root.v.transposePreview || ""
                    }

                    Label {
                        visible: root.v.format === "accumulated"

                        Layout.fillWidth: true
                        color: root.accent
                        wrapMode: Text.Wrap

                        text: "程序将对每个选中的列按日期分组、按时间顺序差分，"
                              + "自动计算平均功率。请勾选所有累积电度列。"
                    }
                }

                Section {
                    heading: "高级设置"

                    RowLayout {
                        Layout.fillWidth: true
                        enabled: !root.v.busy

                        Label {
                            text: "标题行:"
                            color: root.ink
                        }

                        SpinBox {
                            from: 1
                            to: 20
                            editable: true
                            value: (root.v.header || 0) + 1

                            onValueModified: {
                                root.api.setOption("header", value - 1)
                            }
                        }

                        Label {
                            visible: !!root.v.isCsv
                            text: "编码:"
                            color: root.ink
                        }

                        ComboBox {
                            visible: !!root.v.isCsv

                            Layout.preferredWidth: 145
                            model: root.encodings

                            currentIndex: root.encodings.indexOf(
                                root.v.encoding
                            )

                            onActivated: function(index) {
                                root.api.setOption(
                                    "encoding", root.encodings[index]
                                )
                            }
                        }

                        Label {
                            visible: !!root.v.isCsv
                            text: "分隔符:"
                            color: root.ink
                        }

                        ComboBox {
                            visible: !!root.v.isCsv

                            Layout.preferredWidth: 120
                            model: root.delimiterNames

                            currentIndex: root.delimiterValues.indexOf(
                                root.v.delimiter
                            )

                            onActivated: function(index) {
                                root.api.setOption(
                                    "delimiter", root.delimiterValues[index]
                                )
                            }
                        }

                        Button {
                            implicitHeight: theme.ctlMd
                            text: "刷新列名"
                            onClicked: root.api.refresh()
                        }

                        Label {
                            text: root.v.status || ""
                            color: root.accent
                        }

                        Item { Layout.fillWidth: true }
                    }
                }

                Section {
                    heading: "字段映射"

                    Label {
                        text: "工作表列名预览（"
                              + root.v.columns.length + " 列）"
                        color: root.muted
                        font.bold: true
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 68

                        color: root.raised
                        radius: root.radius
                        border.color: root.line

                        ScrollView {
                            id: columnsScroll

                            anchors.fill: parent
                            anchors.margins: 7
                            clip: true

                            contentWidth: availableWidth
                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                            Label {
                                width: columnsScroll.availableWidth - 8
                                text: root.v.columns.join(", ")
                                color: root.muted
                                wrapMode: Text.WrapAnywhere
                                textFormat: Text.PlainText
                                font.pixelSize: root.smallSize
                            }
                        }
                    }

                    FieldRow {
                        labelText: "日期列:"
                        field: "date"
                        selectedValue: root.v.date || ""
                        sampleText: root.v.datePreview || ""
                    }

                    FieldRow {
                        labelText: root.v.transposed
                                   ? "时间列（必填）:"
                                   : "时间列（可选）:"

                        field: "time"
                        optional: true
                        available: !!root.v.timeEnabled

                        selectedValue: root.v.time || ""
                        sampleText: root.v.timePreview || ""

                        helpText: root.v.transposed
                                  ? "转置宽表：请选择包含时间点的列"
                                  : "宽表/示数表时无需选择时间列，时间点将从列名自动识别"
                    }

                    FieldRow {
                        labelText: "资产列（可选）:"
                        field: "asset"
                        optional: true
                        selectedValue: root.v.asset || ""
                        sampleText: root.v.assetPreview || ""
                    }

                    FieldRow {
                        visible: !root.v.multi
                        labelText: "负荷列:"
                        field: "load"
                        selectedValue: root.v.load || ""
                        sampleText: root.v.loadPreview || ""
                    }

                    RowLayout {
                        visible: !!root.v.multi
                        Layout.fillWidth: true

                        Label {
                            Layout.preferredWidth: 125
                            color: root.v.errors.load
                                   ? root.danger : root.ink

                            text: root.v.format === "accumulated"
                                  ? "累积电度列:"
                                  : "负荷列:"
                        }

                        Rectangle {
                            Layout.preferredWidth: 310
                            Layout.preferredHeight: 120

                            color: root.raised
                            radius: root.radius

                            border.color: root.v.errors.load
                                          ? root.danger : root.line
                            border.width: root.v.errors.load ? 2 : 1

                            ListView {
                                id: loadList

                                anchors.fill: parent
                                anchors.margins: 4

                                clip: true
                                enabled: !root.v.busy

                                model: root.v.columns
                                boundsBehavior: Flickable.StopAtBounds

                                ScrollBar.vertical: ScrollBar {}

                                delegate: CheckDelegate {
                                    required property string modelData

                                    width: ListView.view.width - 12
                                    height: 34

                                    text: modelData

                                    checked: root.v.loads.indexOf(
                                        modelData
                                    ) >= 0

                                    onClicked: root.api.toggleLoad(
                                        modelData, checked
                                    )
                                }
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true

                            Label {
                                color: root.accent
                                font.bold: true

                                text: "已选择 "
                                      + root.v.loads.length + " 列"
                            }

                            Label {
                                Layout.fillWidth: true

                                color: root.muted
                                font.pixelSize: root.smallSize

                                wrapMode: Text.WrapAnywhere
                                maximumLineCount: 4
                                elide: Text.ElideRight

                                text: root.v.loads.join(" · ")
                                textFormat: Text.PlainText
                            }
                        }
                    }

                    Label {
                        visible: !!root.v.sampleError

                        Layout.fillWidth: true
                        color: root.warning

                        wrapMode: Text.Wrap

                        text: "样本读取失败，智能识别已降级。"
                    }
                }

                Label {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    font.bold: true
                    textFormat: Text.PlainText

                    color: root.v.warnings.length > 0
                           ? root.warning : root.accent

                    text: root.v.confidence || ""
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            enabled: !root.v.busy

            CheckBox {
                implicitHeight: theme.ctlSm
                text: "保存此配置以便下次自动推荐"
                checked: !!root.v.save

                onClicked: root.api.setOption("save", checked)
            }

            CheckBox {
                implicitHeight: theme.ctlSm
                visible: !!root.v.multiSheet
                text: "应用到所有工作表"
                checked: !!root.v.allSheets

                onClicked: root.api.setOption("allSheets", checked)
            }

            CheckBox {
                implicitHeight: theme.ctlSm
                visible: !!root.v.batchMultiFile
                text: "应用到本次所有文件"
                checked: !!root.v.allFiles

                ToolTip.visible: hovered
                ToolTip.text: "应用于之后所有相同结构的文件，跳过手动确认"

                onClicked: root.api.setOption("allFiles", checked)
            }

            Item { Layout.fillWidth: true }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Button {
                implicitHeight: theme.ctlMd
                text: "智能识别"
                enabled: !!root.v.ready
                highlighted: true
                onClicked: root.api.autoRecognize()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "上次配置"
                enabled: !!root.v.ready
                onClicked: root.api.lastMapping()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "撤销上次映射"
                enabled: !!root.v.ready && !!root.v.canUndo

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "恢复到上次自动识别、应用上次配置或可视化选列之前的状态。"

                onClicked: root.api.undoAuto()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: root.v.wideDetected
                      ? "划定负荷范围" : "可视化选列"

                enabled: !!root.v.ready
                onClicked: root.openSample(true)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "数据预览"
                enabled: !!root.v.ready
                onClicked: root.openSample(false)
            }

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "跳过此文件"

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "跳过此文件中的所有工作表，继续处理下一个文件。"

                onClicked: root.api.skip()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "取消全部"
                palette.buttonText: root.danger
                onClicked: root.api.cancel()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "确认"
                highlighted: true
                enabled: !!root.v.ready
                onClicked: root.api.confirm()
            }
        }
    }

    MappingSampleDialog {
        id: sampleDialog

        panel: root
        api: root.api
    }

    Dialog {
        id: readError

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "列名读取失败"
        width: Math.min(600, root.width - 80)
        modal: true
        closePolicy: Popup.NoAutoClose

        contentItem: ColumnLayout {
            spacing: 18

            Label {
                id: readErrorLabel

                Layout.fillWidth: true
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "重试"
                    highlighted: true

                    onClicked: {
                        readError.close()
                        root.api.retry()
                    }
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "跳过此文件"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "跳过此文件中的所有工作表，继续处理下一个文件。"

                    onClicked: {
                        readError.close()
                        root.api.skip()
                    }
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "取消全部"
                    palette.buttonText: root.danger

                    onClicked: {
                        readError.close()
                        root.api.cancel()
                    }
                }
            }
        }
    }
}

```

---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. 根仍然是 `RunPanelWindow`（保留 `id: root`、`title:` 格式、`minimumWidth/minimumHeight/defaultWidth/defaultHeight`）。
   不要改 RunPanelWindow.qml。
2. `api`（`app.runDialogs.mappingPanel`）的接口不能编造——现有调用就是：
   `acknowledge autoRecognize cancel confirm lastMapping refresh retry setField setFormat setOption setTranspose skip state toggleLoad undoAuto`
   以及 `api.state`（QVariantMap：`v.filename` `v.sheet` `v.columns` `v.errors` `v.warnings` …）。
3. 保留信号响应：`onStarting` / `onStopping` / `onNoticeAcknowledged`、`Connections { target: root.api }` 的
   `onReadFailed` / `onMappingWarning`。
4. **按钮/文案保持**（e2e / sweep / 截图脚本按文字找）：「确认」「取消全部」「跳过此文件」「智能识别」「上次配置」
   「撤销上次映射」「数据预览」「刷新列名」「重试」；数据格式四选的文字（长表（单列负荷）/宽表（多列时间点负荷）/
   正向有功示数表（自动差分计算功率）/转置（日期列为列头、时间列为行头））；「保存此配置以便下次自动推荐」「应用到所有工作表」
   「应用到本次所有文件」等。
5. 现有全部功能一个不能丢：工作表、标题行、编码/分隔符、数据格式四选+转置、列名预览、已选择列、
   「保存此配置…」三项 checkbox、智能识别/上次配置/撤销上次映射/数据预览、跳过此文件/取消全部/确认、
   读取失败弹窗（retry）/ notice（inform）、`openSample(visual)` 的 sampleDialog。
6. **不许 emoji**；所有 `theme.<ident>`（如果用到）必须在 theme_map 里；颜色继续走 root 的颜色别名（bg/card/ink/muted/line/raised/accent/danger/warning）。
7. C11 说的新布局照做（列名不再是逗号串；「高级设置」不再单独占大块面）。

## 输出格式

一行 `### 文件: pro_max/qml/MappingDialog.qml` + ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么 / 接口保持」。
