# LoomGrid UI 重构 · 批 4：Pro「配置字段映射」对话框（完整代码）

你是 LoomGrid Pro（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
设计系统（批 7）与 Pro 主窗（批 8）已按《LoomGrid Fluent Workspace 1.0》重构完：
`lgui/theme.py` 已有新 Fluent token（浅色为基准，系统蓝）；`pro/qml/LgBtn.qml` 已是 Fluent 按钮；
`pro/qml/Main.qml` 是新主窗。现在由你**重写 `pro/qml/MappingDialog.qml`**（完整文件，不是 diff），
落实设计规范 C3（Pro 配置字段映射）。

## 设计规范（C3 全文）


## C3. 图 6：Pro 配置字段映射

这是整个产品第二重要的窗口，仅次于文件主窗。

### ① 当前问题

1. 上方格式选择、标题行设置占据过多空间，下方真正用于核对数据的样例表只剩极少高度。
2. 浅黄色作为推荐字段背景，在深色界面中非常刺眼，同时与勾选状态混淆。
3. 97 列的宽表被压缩成狭窄的负荷列列表，无法快速核对时间点与样例数据。

### ② 新布局：左侧映射设置，右侧字段核对表

推荐客户区：**1200×800**

```text
┌──────────────────────────────────────────────────────────────────────┐
│ 1 字段映射         2 曲线预览         3 生成确认         4 生成       │
├──────────────────────────────────────────────────────────────────────┤
│ wide_96.xlsx    工作表 [Sheet1 ▾]  标题行 [1] [刷新]      文件 1/8  │
├───────────────────────┬──────────────────────────────────────────────┤
│                       │                                              │
│ 数据格式              │ 工作表字段  97 列               已映射 97 列 │
│                       │                                              │
│ ● 宽表                │ [搜索列名...]   仅看未映射     查看原始数据 │
│ ○ 长表                │                                              │
│ ○ 转置宽表            │ 列名      用途       样例 1    样例 2   样例3│
│ ○ 正向有功示数表      │ ─────────────────────────────────────────────│
│                       │ 日期      日期       07-01     07-02    07-03│
│ 查看格式示例          │ 00:00     负荷       1020      1035     1102 │
│ ───────────────────   │ 00:15     负荷       1012      1020     1092 │
│                       │ 00:30     负荷       1008      1015     1088 │
│ 字段映射              │ 00:45     负荷       1002      1012     1085 │
│ 日期列 [日期       ▾] │ ...                                          │
│ 时间列 [不使用     ▾] │                                              │
│ 资产列 [不使用     ▾] │                                              │
│                       │                                              │
│ 负荷列                │                                              │
│ 已选择 96 列          │                                              │
│ [选择负荷列...]       │                                              │
│                       │                                              │
├───────────────────────┴──────────────────────────────────────────────┤
│ ✓ 已识别日期列和 96 个负荷时间点。                                   │
│ ☑ 保存本次映射，用于以后自动推荐                                     │
├──────────────────────────────────────────────────────────────────────┤
│ 智能识别  上次配置  撤销映射          跳过此文件   取消全部   [下一步]│
└──────────────────────────────────────────────────────────────────────┘
```

这个结构最关键的改变是：

**不要让宽表的 97 个字段只存在于一个小列表中，而要让用户直接看到每个字段的用途和数据样例。**

### ③ 关键尺寸

| 区域 | 规格 |
|---|---|
| 流程步骤栏 | 44 |
| 文件上下文栏 | 48 |
| 左侧设置 | 300–336，默认 320 |
| 分隔条 | 可拖动，交互宽 6 |
| 右侧字段表 | 自适应，建议不低于 560 |
| 表头 | 32 |
| 字段行 | 30–32 |
| 底部校验提示 | 36–44 |
| 底部操作栏 | 56 |
| 左侧标题 | 15 px |
| 表格正文 | 13 px |

映射用途建议：

```text
日期
时间
资产
负荷
正向有功示数
忽略
```

由实际数据格式决定可选项。

自动推荐不再使用整行黄色，改为：

```text
日期       日期     自动识别
00:00      负荷     自动识别
```

「自动识别」为小号 `textTertiary` 描述，必要时用 12 px 蓝色识别图标。

当前选中才使用 `selection`。

### ④ 状态设计

| 状态 | 设计 |
|---|---|
| 空态 | 未读取工作表前显示「请选择工作表」 |
| 加载 | 表格区域显示「正在读取列名与样例…」 |
| 正常 | 校验结果显示日期列、时间点数量等 |
| 部分识别 | 未映射字段集中显示，可筛选 |
| 错误 | 具体指出缺少哪个必填列，并提供「定位字段」 |
| 多文件 | 顶部显示文件序号，保留已完成配置 |

错误示例：

```text
未指定日期列。请选择一个包含日期的字段。
```

```text
已选择 95 个负荷时间点，请核对是否缺少 23:45。
```

第二类提示应根据已有数据校验逻辑决定，不应仅凭宽表列数武断阻止生成。

### ⑤ 功能与文案归位

| 当前功能 | 新位置 |
|---|---|
| 工作表选择 | 顶部上下文栏 |
| 标题行 | 顶部上下文栏 |
| 刷新列名 | 标题行右侧 |
| 四种格式 | 左侧格式组 |
| 每种格式查看示例 | 左侧统一「查看格式示例」，展示当前格式 |
| 日期、时间、资产列 | 左侧字段映射区 |
| 负荷列勾选 | 选择负荷列 + 右侧用途表 |
| 工作表列名和样例 | 右侧主表 |
| 智能识别 | 底部左侧 |
| 上次配置 | 底部左侧 |
| 撤销上次映射 | 底部左侧 |
| 保存映射推荐 | 底部复选框 |
| 跳过此文件 | 底部右侧 |
| 取消全部 | 底部右侧 |
| 确认 | 改为「下一步」或「下一个文件」 |

批量映射时：

```text
[下一个文件]
```

最后一个文件：

```text
[下一步：预览曲线]
```

快速模式：

```text
[下一步：生成确认]
```

---


---

## 已落地的 theme token 与控件

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；
  度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- `pro/qml/LgBtn.qml`：`variant` primary/secondary/ghost/danger，`size` sm/md/lg；已是 Fluent 高度/圆角/焦点环。

## 现有源码：pro/qml/MappingDialog.qml（1480 行，要被你重写）

```qml

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dlg

    property var api: app.mapping

    readonly property var ui: api.ui
    readonly property var form: api.form
    readonly property var page: api.page

    readonly property var cols: page.columns || []

    readonly property var optionalCols: [""].concat(cols)

    readonly property var marks: form.marks || ({})

    readonly property string fmt: form.format_type || "long"

    readonly property bool multi: fmt !== "long"

    readonly property bool editable: !!ui.ready

    readonly property var encodings: [
        "auto",
        "utf-8",
        "utf-8-sig",
        "gb18030",
        "gbk",
        "gb2312",
        "latin1"
    ]

    readonly property var delimiters: [
        ",", ";", "\t", "|", " "
    ]

    property int preferredWidth: 980
    property int preferredHeight: 790

    parent: Overlay.overlay

    anchors.centerIn: parent

    width: Math.min(
        preferredWidth,
        Math.max(320, parent.width - 36)
    )

    height: Math.min(
        preferredHeight,
        Math.max(300, parent.height - 36)
    )

    modal: true
    padding: 0

    closePolicy: Popup.NoAutoClose

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary
    palette.window: theme.bgPanel
    palette.base: theme.bgRaised
    palette.button: theme.bgRaised

    background: Rectangle {
        color: theme.bgPanel
        radius: theme.rad3

        border.width: 1
        border.color: theme.lineStrong
    }

    function openFor(token, payload) {
        var size = api.savedSize()

        preferredWidth = Math.max(820, size.width)
        preferredHeight = Math.max(600, size.height)

        saveConfig.checked = true
        applySheets.checked = false
        applyFiles.checked = false

        api.begin(token, payload)

        open()
    }

    function marked(key, name) {
        var values = marks[key] || []
        return values.indexOf(name) >= 0
    }

    function markedColumn(name) {
        return marked("date_col", name)
            || marked("time_col", name)
            || marked("asset_col", name)
            || marked("load_col", name)
            || marked("load_list", name)
    }

    function finish() {
        if (api.confirm(
                saveConfig.checked,
                applySheets.visible && applySheets.checked,
                applyFiles.visible && applyFiles.checked
            )) {
            close()
        }
    }

    function cancelAll() {
        api.cancel()
        close()
    }

    function skipFile() {
        api.skip()
        close()
    }

    onClosed: {
        api.saveSize(
            Math.round(width),
            Math.round(height)
        )
    }

    Connections {
        target: dlg.api

        function onNotice(title, message) {
            noticeDlg.noticeTitle = title
            noticeDlg.noticeText = message
            noticeDlg.open()
        }
    }

    Connections {
        target: app

        function onBusyChanged() {
            if (!app.busy && dlg.visible) {
                dlg.api.invalidate()
                dlg.close()
            }
        }
    }

    header: Rectangle {
        implicitHeight: 50
        color: theme.bgPanel

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 18
            anchors.rightMargin: 18

            spacing: 12

            Text {
                text: "配置字段映射 · 阶段 1/4"
                color: theme.textPrimary

                font.pixelSize: theme.fs4
                font.bold: true
            }

            Item {
                Layout.fillWidth: true
            }

            Text {
                text: dlg.ui.file_name || ""

                color: theme.textTertiary
                font.pixelSize: theme.fs2

                Layout.maximumWidth: dlg.width * 0.48

                elide: Text.ElideMiddle
            }
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1
            color: theme.lineSubtle
        }
    }

    contentItem: ColumnLayout {
        spacing: 0

        ScrollView {
            id: body

            Layout.fillWidth: true
            Layout.fillHeight: true

            clip: true

            contentWidth: availableWidth

            contentHeight: bodyColumn.implicitHeight + 32

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            ColumnLayout {
                id: bodyColumn

                x: 16
                y: 14

                width: Math.max(0, body.availableWidth - 32)

                spacing: 12

                // ---------- 工作表 ----------

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Text {
                        text: "工作表"
                        color: theme.textSecondary
                        font.pixelSize: theme.fs3
                    }

                    ComboBox {
                        id: sheetCombo

                        Layout.preferredWidth: 220

                        model: dlg.ui.sheets || []

                        currentIndex: dlg.ui.sheet_index || 0

                        enabled: !!dlg.ui.multi_sheet
                                 && !dlg.ui.busy

                        onActivated: function(index) {
                            dlg.api.selectSheet(index)
                        }
                    }

                    Text {
                        text: dlg.ui.multi_sheet
                              ? "多工作表"
                              : "单工作表"

                        color: theme.textTertiary
                        font.pixelSize: theme.fs2
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    Text {
                        text: dlg.cols.length
                              + " 列 · 已采样 "
                              + (dlg.page.sample_count || 0)
                              + " 行"

                        color: theme.textSecondary
                        font.pixelSize: theme.fs2
                    }
                }

                // ---------- 标题行及 CSV 参数 ----------

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: optionRow.implicitHeight + 22

                    color: theme.bgRaised
                    radius: theme.rad2

                    border.width: 1
                    border.color: theme.lineSubtle

                    RowLayout {
                        id: optionRow

                        anchors.fill: parent
                        anchors.margins: 11

                        spacing: 9

                        Text {
                            text: "标题行（从 1 开始）"

                            color: theme.textSecondary
                            font.pixelSize: theme.fs2
                        }

                        SpinBox {
                            id: headerSpin

                            from: 1
                            to: 20

                            editable: true

                            Layout.preferredWidth: 106

                            value: (
                                dlg.ui.options.header_row || 0
                            ) + 1

                            enabled: !dlg.ui.busy

                            onValueModified: {
                                dlg.api.setOption(
                                    "header_row",
                                    value - 1
                                )
                            }
                        }

                        HelpIcon {
                            helpKey: "header_row"
                        }

                        Text {
                            visible: !!dlg.ui.is_csv
                            text: "编码"

                            color: theme.textSecondary
                            font.pixelSize: theme.fs2
                        }

                        ComboBox {
                            visible: !!dlg.ui.is_csv

                            Layout.preferredWidth: 122

                            enabled: !dlg.ui.busy
                            model: dlg.encodings

                            currentIndex: Math.max(
                                0,
                                dlg.encodings.indexOf(
                                    dlg.ui.options.encoding
                                )
                            )

                            onActivated: function(index) {
                                dlg.api.setOption(
                                    "encoding",
                                    dlg.encodings[index]
                                )
                            }
                        }

                        Text {
                            visible: !!dlg.ui.is_csv

                            text: "分隔符"

                            color: theme.textSecondary
                            font.pixelSize: theme.fs2
                        }

                        ComboBox {
                            visible: !!dlg.ui.is_csv

                            Layout.preferredWidth: 116

                            enabled: !dlg.ui.busy

                            model: [
                                "逗号 ,",
                                "分号 ;",
                                "制表符 Tab",
                                "竖线 |",
                                "空格"
                            ]

                            currentIndex: Math.max(
                                0,
                                dlg.delimiters.indexOf(
                                    dlg.ui.options.delimiter
                                )
                            )

                            onActivated: function(index) {
                                dlg.api.setOption(
                                    "delimiter",
                                    dlg.delimiters[index]
                                )
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        BusyIndicator {
                            visible: !!dlg.ui.busy
                            running: visible

                            Layout.preferredWidth: 25
                            Layout.preferredHeight: 25
                        }

                        LgBtn {
                            text: dlg.ui.error
                                  ? "重试"
                                  : "刷新列名"

                            variant: "secondary"

                            enabled: !dlg.ui.busy

                            onClicked: dlg.api.refresh()
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true

                    visible: text.length > 0

                    text: dlg.ui.status || ""

                    color: theme.textSecondary
                    font.pixelSize: theme.fs2

                    wrapMode: Text.Wrap
                }

                // ---------- 列读取失败 ----------

                Rectangle {
                    Layout.fillWidth: true

                    visible: !!dlg.ui.error

                    implicitHeight: errorColumn.implicitHeight + 24

                    radius: theme.rad2
                    color: theme.bgRaised

                    border.width: 1
                    border.color: "#C75B61"

                    ColumnLayout {
                        id: errorColumn

                        anchors.fill: parent
                        anchors.margins: 12

                        spacing: 8

                        Text {
                            text: "列名读取失败"

                            color: "#D36363"

                            font.pixelSize: theme.fs3
                            font.bold: true
                        }

                        Text {
                            Layout.fillWidth: true

                            text: dlg.ui.error || ""

                            color: theme.textPrimary
                            font.pixelSize: theme.fs2

                            textFormat: Text.PlainText
                            wrapMode: Text.WrapAnywhere
                        }

                        RowLayout {
                            LgBtn {
                                text: "重试"
                                variant: "primary"

                                onClicked: dlg.api.refresh()
                            }

                            LgBtn {
                                text: "跳过此文件"
                                variant: "secondary"

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "跳过此文件中的所有工作表，继续处理下一个文件。"

                                onClicked: dlg.skipFile()
                            }

                            LgBtn {
                                text: "取消全部"
                                variant: "ghost"

                                onClicked: dlg.cancelAll()
                            }
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true

                    text: dlg.page.sample_warning || ""

                    visible: text.length > 0

                    color: theme.textSecondary

                    font.pixelSize: theme.fs2
                    wrapMode: Text.Wrap
                }

                // ---------- 格式和映射 ----------

                GridLayout {
                    Layout.fillWidth: true

                    columns: bodyColumn.width >= 760 ? 2 : 1

                    columnSpacing: 12
                    rowSpacing: 12

                    enabled: dlg.editable

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop

                        Layout.preferredWidth: 385

                        implicitHeight: formatColumn.implicitHeight + 24

                        color: theme.bgRaised
                        radius: theme.rad2

                        border.width: 1
                        border.color: theme.lineSubtle

                        ButtonGroup {
                            id: formatGroup
                        }

                        ColumnLayout {
                            id: formatColumn

                            anchors.fill: parent
                            anchors.margins: 12

                            spacing: 5

                            Text {
                                text: "数据格式"

                                color: theme.textPrimary

                                font.pixelSize: theme.fs3
                                font.bold: true
                            }

                            Text {
                                Layout.fillWidth: true

                                visible: !!dlg.ui.format_failed
                                         && !dlg.ui.busy

                                text: "自动检测失败，请手动确认数据格式"

                                color: "#D36363"

                                font.pixelSize: theme.fs2
                                wrapMode: Text.Wrap
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                RadioButton {
                                    text: "长表（单列负荷）"

                                    ButtonGroup.group: formatGroup

                                    checked: dlg.fmt === "long"

                                    onClicked: dlg.api.setField(
                                        "format_type",
                                        "long"
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                LgBtn {
                                    text: "查看示例"
                                    variant: "ghost"

                                    enabled: !dlg.ui.sample_busy

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "生成并打开一份「长表」示例："
                                        + "一行一个时刻，\n"
                                        + "两列分别是「采集时间」"
                                        + "（日期+时间合在一列）与负荷列"

                                    onClicked: dlg.api.openSample(
                                        "long"
                                    )
                                }
                            }

                            CheckBox {
                                Layout.leftMargin: 20
                                Layout.fillWidth: true

                                visible: dlg.fmt === "long"

                                text: "该负荷列是累计示数（自动差分为功率）"

                                checked: !!dlg.form.long_acc

                                onToggled: dlg.api.setField(
                                    "long_acc",
                                    checked
                                )

                                ToolTip.visible: hovered
                                ToolTip.delay: 500

                                ToolTip.text:
                                    "长表形态：一行一个时刻，"
                                    + "负荷列是累计电度（正向有功电度）。\n"
                                    + "日重置表会自动差分成功率；"
                                    + "跳天不回落（月度累计）的会报错"
                                    + "而不是静默出图。"
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                RadioButton {
                                    text: "宽表（多列时间点负荷）"

                                    ButtonGroup.group: formatGroup

                                    checked: dlg.fmt === "wide"

                                    onClicked: dlg.api.setField(
                                        "format_type",
                                        "wide"
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                LgBtn {
                                    text: "查看示例"
                                    variant: "ghost"

                                    enabled: !dlg.ui.sample_busy

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "生成并打开一份「宽表」示例："
                                        + "一行一天，\n"
                                        + "列名是 00:00 / 00:15 … "
                                        + "23:45 这样的时刻"

                                    onClicked: dlg.api.openSample(
                                        "wide"
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                RadioButton {
                                    text: "转置宽表（日期作为负荷数据列）"

                                    ButtonGroup.group: formatGroup

                                    checked: dlg.fmt === "wide_transposed"

                                    onClicked: dlg.api.setField(
                                        "format_type",
                                        "wide_transposed"
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                LgBtn {
                                    text: "查看示例"
                                    variant: "ghost"

                                    enabled: !dlg.ui.sample_busy

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "生成并打开一份「转置宽表」示例："
                                        + "列名是日期，\n"
                                        + "第一列是 00:00 / 00:15 … "
                                        + "23:45 这样的时刻"

                                    onClicked: dlg.api.openSample(
                                        "wide_transposed"
                                    )
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                RadioButton {
                                    text: "正向有功示数表"

                                    ButtonGroup.group: formatGroup

                                    checked: dlg.fmt === "accumulated"

                                    onClicked: dlg.api.setField(
                                        "format_type",
                                        "accumulated"
                                    )
                                }

                                Item {
                                    Layout.fillWidth: true
                                }

                                LgBtn {
                                    text: "查看示例"
                                    variant: "ghost"

                                    enabled: !dlg.ui.sample_busy

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "生成并打开一份「正向有功示数表」示例：\n"
                                        + "日期与时间分两列，"
                                        + "负荷列是累计电度而非功率"

                                    onClicked: dlg.api.openSample(
                                        "accumulated"
                                    )
                                }
                            }

                            Text {
                                Layout.fillWidth: true
                                Layout.leftMargin: 22

                                visible: dlg.fmt === "accumulated"

                                text:
                                    "程序将对每个选中的列按日期分组、"
                                    + "按时间顺序差分，自动计算平均功率。"
                                    + "请勾选所有累积电度列。"

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2

                                wrapMode: Text.Wrap
                            }
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.alignment: Qt.AlignTop

                        Layout.preferredWidth: 470

                        implicitHeight: fieldColumn.implicitHeight + 24

                        color: theme.bgRaised
                        radius: theme.rad2

                        border.width: 1
                        border.color: theme.lineSubtle

                        ColumnLayout {
                            id: fieldColumn

                            anchors.fill: parent
                            anchors.margins: 12

                            spacing: 8

                            Text {
                                text: "映射设置"

                                color: theme.textPrimary

                                font.pixelSize: theme.fs3
                                font.bold: true
                            }

                            GridLayout {
                                Layout.fillWidth: true

                                columns: 2
                                columnSpacing: 12
                                rowSpacing: 8

                                MappingField {
                                    caption: "日期列"
                                    fieldKey: "date_col"

                                    choices: dlg.cols

                                    selectedValue:
                                        dlg.form.date_col || ""

                                    highlighted: dlg.marked(
                                        fieldKey,
                                        selectedValue
                                    )

                                    onChosen: function(value) {
                                        dlg.api.setField(
                                            fieldKey,
                                            value
                                        )
                                    }
                                }

                                MappingField {
                                    caption: "时间列（可选）"
                                    fieldKey: "time_col"

                                    enabled: !dlg.multi
                                    choices: dlg.optionalCols

                                    selectedValue:
                                        dlg.form.time_col || ""

                                    highlighted: dlg.marked(
                                        fieldKey,
                                        selectedValue
                                    )

                                    tip:
                                        "宽表/示数表时无需选择时间列，"
                                        + "时间点将从列名自动识别"

                                    onChosen: function(value) {
                                        dlg.api.setField(
                                            fieldKey,
                                            value
                                        )
                                    }
                                }

                                MappingField {
                                    caption: "资产列（可选）"
                                    fieldKey: "asset_col"

                                    choices: dlg.optionalCols

                                    selectedValue:
                                        dlg.form.asset_col || ""

                                    highlighted: dlg.marked(
                                        fieldKey,
                                        selectedValue
                                    )

                                    onChosen: function(value) {
                                        dlg.api.setField(
                                            fieldKey,
                                            value
                                        )
                                    }
                                }

                                MappingField {
                                    visible: !dlg.multi

                                    caption: "负荷列"
                                    fieldKey: "load_col"

                                    choices: dlg.cols

                                    selectedValue:
                                        dlg.form.load_col || ""

                                    highlighted: dlg.marked(
                                        fieldKey,
                                        selectedValue
                                    )

                                    onChosen: function(value) {
                                        dlg.api.setField(
                                            fieldKey,
                                            value
                                        )
                                    }
                                }
                            }

                            Text {
                                visible: dlg.multi

                                text:
                                    "负荷列（已勾选 "
                                    + (dlg.form.load_list || []).length
                                    + " 列）"

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2
                            }

                            Rectangle {
                                visible: dlg.multi

                                Layout.fillWidth: true
                                Layout.preferredHeight: 132

                                color: theme.bgPanel
                                radius: theme.rad2

                                border.width: 1
                                border.color: theme.lineSubtle

                                ListView {
                                    id: loadList

                                    anchors.fill: parent
                                    anchors.margins: 5

                                    clip: true

                                    model: dlg.cols

                                    ScrollBar.vertical: ScrollBar {
                                    }

                                    delegate: CheckBox {
                                        id: loadCheck

                                        required property var modelData

                                        readonly property bool rec:
                                            dlg.marked(
                                                "load_list",
                                                String(modelData)
                                            )

                                        width: loadList.width

                                        text: String(modelData)

                                        checked: (
                                            dlg.form.load_list || []
                                        ).indexOf(text) >= 0

                                        palette.windowText:
                                            rec
                                            ? "#202020"
                                            : theme.textPrimary

                                        palette.text:
                                            rec
                                            ? "#202020"
                                            : theme.textPrimary

                                        background: Rectangle {
                                            radius: 3

                                            color: loadCheck.rec
                                                   ? "#FFF9C4"
                                                   : "transparent"
                                        }

                                        onToggled: {
                                            dlg.api.toggleLoad(
                                                text,
                                                checked
                                            )
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ---------- 列数据预览 ----------

                RowLayout {
                    Layout.fillWidth: true

                    Text {
                        text: "工作表列名与样例"

                        color: theme.textPrimary

                        font.pixelSize: theme.fs3
                        font.bold: true
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    Text {
                        text: "浅黄色表示推荐字段"

                        color: theme.textTertiary
                        font.pixelSize: theme.fs2
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 180

                    color: theme.bgRaised
                    radius: theme.rad2

                    border.width: 1
                    border.color: theme.lineSubtle

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 7

                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 26

                            spacing: 8

                            Text {
                                text: "序号"

                                Layout.preferredWidth: 46

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2
                            }

                            Text {
                                text: "列名"

                                Layout.preferredWidth: 190

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2
                            }

                            Text {
                                text: "推断类型"

                                Layout.preferredWidth: 88

                                color: theme.textSecondary
                                font.pixelSize: theme.fs2
                            }

                            Repeater {
                                model: 3

                                delegate: Text {
                                    required property int index

                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 115

                                    text:
                                        "样例 · 第 "
                                        + (
                                            (dlg.ui.options.header_row || 0)
                                            + index + 2
                                        )
                                        + " 行"

                                    color: theme.textSecondary
                                    font.pixelSize: theme.fs2

                                    elide: Text.ElideRight
                                }
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true

                            height: 1
                            color: theme.lineSubtle
                        }

                        ListView {
                            id: previewList

                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            clip: true

                            model: dlg.page.rows || []

                            ScrollBar.vertical: ScrollBar {
                            }

                            delegate: Rectangle {
                                id: previewRow

                                required property var modelData
                                required property int index

                                readonly property bool rec:
                                    dlg.markedColumn(
                                        modelData.name
                                    )

                                readonly property color ink:
                                    rec
                                    ? "#202020"
                                    : theme.textPrimary

                                width: previewList.width
                                height: 30

                                radius: 3

                                color: rec
                                       ? "#FFF9C4"
                                       : index % 2 === 0
                                         ? theme.bgPanel
                                         : "transparent"

                                RowLayout {
                                    anchors.fill: parent

                                    spacing: 8

                                    Text {
                                        Layout.preferredWidth: 46

                                        text: previewRow.modelData.number

                                        color: previewRow.ink
                                        font.pixelSize: theme.fs2
                                    }

                                    Text {
                                        Layout.preferredWidth: 190

                                        text: previewRow.modelData.name

                                        color: previewRow.ink
                                        font.pixelSize: theme.fs2

                                        elide: Text.ElideRight
                                        textFormat: Text.PlainText
                                    }

                                    Text {
                                        Layout.preferredWidth: 88

                                        text: previewRow.modelData.dtype

                                        color: previewRow.ink
                                        font.pixelSize: theme.fs2

                                        elide: Text.ElideRight
                                    }

                                    Repeater {
                                        model: [
                                            previewRow.modelData.sample1,
                                            previewRow.modelData.sample2,
                                            previewRow.modelData.sample3
                                        ]

                                        delegate: Text {
                                            required property var modelData

                                            Layout.fillWidth: true
                                            Layout.preferredWidth: 115

                                            text: String(
                                                modelData || ""
                                            )

                                            color: previewRow.ink

                                            font.pixelSize: theme.fs2

                                            textFormat: Text.PlainText
                                            elide: Text.ElideRight
                                        }
                                    }
                                }

                                HoverHandler {
                                    id: previewHover
                                }

                                ToolTip.visible: previewHover.hovered

                                ToolTip.delay: 650

                                ToolTip.text:
                                    previewRow.modelData.name
                                    + "\n"
                                    + previewRow.modelData.sample1
                                    + "\n"
                                    + previewRow.modelData.sample2
                                    + "\n"
                                    + previewRow.modelData.sample3
                            }
                        }
                    }
                }

                // ---------- 推荐说明 ----------

                Text {
                    Layout.fillWidth: true

                    text: dlg.ui.message || ""

                    visible: text.length > 0

                    color: theme.textPrimary

                    font.pixelSize: theme.fs3
                    font.bold: true

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true

            height: 1
            color: theme.lineSubtle
        }

        // ---------- 底部固定操作区 ----------

        ColumnLayout {
            Layout.fillWidth: true
            Layout.margins: 14

            spacing: 8

            Flow {
                Layout.fillWidth: true

                Layout.preferredHeight: childrenRect.height

                spacing: 8

                CheckBox {
                    id: saveConfig

                    text: "保存此配置以便下次自动推荐"
                    checked: true
                }

                CheckBox {
                    id: applySheets

                    text: "应用到所有工作表"

                    visible: !!dlg.ui.multi_sheet
                }

                CheckBox {
                    id: applyFiles

                    text: "应用到本次所有文件"

                    visible: !!dlg.ui.multi_file

                    ToolTip.visible: hovered
                    ToolTip.delay: 500

                    ToolTip.text:
                        "将此映射应用于之后所有相同结构的文件，"
                        + "跳过手动确认"
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: 8

                LgBtn {
                    text: "智能识别"
                    variant: "secondary"

                    enabled: dlg.editable

                    onClicked: dlg.api.recognize()
                }

                LgBtn {
                    text: "上次配置"
                    variant: "secondary"

                    enabled: dlg.editable

                    onClicked: dlg.api.useLast()
                }

                LgBtn {
                    text: "撤销上次映射"
                    variant: "ghost"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "恢复到上次自动识别、应用上次配置或可视化选列之前的状态。"

                    enabled: dlg.editable
                             && !!dlg.ui.can_undo

                    onClicked: dlg.api.undo()
                }

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "跳过此文件"
                    variant: "ghost"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "跳过此文件中的所有工作表，继续处理下一个文件。"

                    onClicked: dlg.skipFile()
                }

                LgBtn {
                    text: "取消全部"
                    variant: "secondary"

                    onClicked: dlg.cancelAll()
                }

                LgBtn {
                    text: "确认"
                    variant: "primary"

                    enabled: dlg.editable

                    onClicked: dlg.finish()
                }
            }
        }
    }

    Shortcut {
        sequence: "Escape"

        enabled: dlg.visible && !noticeDlg.visible

        onActivated: dlg.cancelAll()
    }

    Shortcut {
        sequence: "Ctrl+Return"

        enabled: dlg.visible
                 && dlg.editable
                 && !noticeDlg.visible

        onActivated: dlg.finish()
    }

    // ---------- 提示框 ----------

    Dialog {
        id: noticeDlg

        property string noticeTitle: ""
        property string noticeText: ""

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        width: Math.min(
            520,
            parent.width - 40
        )

        padding: 18

        closePolicy: Popup.CloseOnEscape

        background: Rectangle {
            color: theme.bgPanel
            radius: theme.rad3

            border.width: 1
            border.color: theme.lineStrong
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                Layout.fillWidth: true

                text: noticeDlg.noticeTitle

                color: theme.textPrimary

                font.pixelSize: theme.fs4
                font.bold: true
            }

            Text {
                Layout.fillWidth: true

                text: noticeDlg.noticeText

                color: theme.textSecondary
                font.pixelSize: theme.fs3

                textFormat: Text.PlainText
                wrapMode: Text.WrapAnywhere
            }

            LgBtn {
                Layout.alignment: Qt.AlignRight

                text: "知道了"
                variant: "primary"

                onClicked: noticeDlg.close()
            }
        }
    }
}

```

---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. **文件是 `Dialog`**（不是 Window）：`property var api: app.mapping`、`parent: Overlay.overlay`、`modal: true`、
   `closePolicy: Popup.NoAutoClose`、`anchors.centerIn: parent` —— 保留。
2. 对外函数保持：`openFor(token, payload)`（Main.qml 的 `app.dialogRequested` 调它）、`onClosed: api.saveSize(w,h)`、
   以及 `api.savedSize()` → `preferredWidth/Height` 的逻辑。
3. **`app.mapping`（api）的接口不能编造**——现有调用就是这些：
   `api.begin cancel confirm form invalidate openSample page recognize refresh saveSize savedSize selectSheet setField setOption skip toggleLoad ui undo useLast`
   `api.ui` / `api.form` / `api.page` 三个 QVariantMap 只读数据源（`ui.ready`、`page.columns`、`form.marks`、`form.format_type` …）。
   不清楚字段名就先在下面源码里查用法，照用。
4. **按钮文案保持不变**（e2e / button-sweep 按文字找控件）：「确认」「取消全部」「跳过此文件」「智能识别」「上次配置」
   「撤销上次映射」「查看示例」「重试」；数据类型四选一的文字保持（长表（单列负荷）/ 宽表（多列时间点负荷）/
   转置宽表（日期作为负荷数据列）/ 正向有功示数表）。可以改样式，不要改字。
5. 现有全部功能一个不能少：工作表下拉、标题行 spin、编码/分隔符（CSV 时）、数据类型 4 选 + 示例、
   日期/时间/资产/负荷列映射、负荷列勾选、工作薄列名与样例表（序号/列名/推断类型/样例列）、
   「保存此配置以便下次自动推荐」/「应用到所有工作表」/「应用到本次所有文件」、
   智能识别 / 上次配置 / 撤销上次映射、确认 / 跳过此文件 / 取消全部、列名读取失败/重试、notice。
6. **不许 emoji**；所有 `theme.<ident>` 必须在 theme_map 里（有测试扫）。
7. 设计 C3 说的「左侧映射设置，右侧字段核对表」布局照做；旧版的「小字说明 + 大块 radiobutton 列表」可以收成紧凑样式，
   但四选一的文字必须在。
8. 弹窗尺寸仍以 `preferredWidth/preferredHeight`（默认 980×790）出发，`Math.min(..., parent.width - 36)` 这类保护保留。

## 输出格式

一行 `### 文件: pro/qml/MappingDialog.qml` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么 / 接口保持」。
