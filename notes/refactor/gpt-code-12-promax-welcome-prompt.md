# LoomGrid UI 重构 · 批 6：Pro Max 欢迎层（C9 非阻塞首次引导）

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
Pro Max 的主窗 / 映射窗 / 确认窗已按《LoomGrid Fluent Workspace 1.0》重构完。现在处理设计规范 **C9（欢迎与引导浮层）**。

## 设计规范（C9 全文）


## C9. 图 12：Pro Max 欢迎与引导浮层

### ① 当前问题

1. 每次进入软件都可能先面对一个阻塞式说明弹窗。
2. 欢迎标题、产品介绍和背景品牌区域重复。
3. 「下次启动时显示欢迎页」默认勾选，不符合高频工程工具的使用习惯。

### ② 新布局：非阻塞式首次引导

推荐将欢迎界面嵌入首次空态，而不是强制弹出模态框。

```text
┌──────────────────────────────────────────────────────────┐
│                                                          │
│  开始使用 LoomGrid Pro Max                          ×    │
│                                                          │
│  导入负荷数据，完成曲线核对、储能分析与结果导出。        │
│                                                          │
│  1  添加 Excel 或 CSV 文件                              │
│  2  核对字段映射与负荷曲线                              │
│  3  生成图表或进入专业分析                              │
│                                                          │
│  首次使用建议关闭快速模式，以便检查数据。                │
│                                                          │
│  查看使用手册              打开项目...    [添加文件...]  │
│                                                          │
│  □ 下次启动时显示快速入门                                │
└──────────────────────────────────────────────────────────┘
```

用户仍可直接操作主窗口菜单和工具条。

### ③ 关键尺寸

- 最大内容宽度：560。
- 内边距：24。
- 标题：20 px，600。
- 描述：14 px。
- 步骤行：32–36。
- 底部按钮：32–36。
- 步骤标识：20×20，仅使用编号和中性线条。

### ④ 状态设计

| 状态 | 行为 |
|---|---|
| 首次启动 | 在空工作区出现 |
| 用户添加文件 | 自动收起 |
| 用户关闭 | 记录已完成引导 |
| 已有项目恢复 | 不显示 |
| 主动查看帮助 | 帮助 → 快速入门重新打开 |
| 手册无法打开 | 显示本地文件位置或明确错误 |

### ⑤ 文案与功能保留

原有功能全部保留：

- 查看手册。
- 进入工作台。
- 下次启动是否显示。
- 首次关闭快速模式的说明。

「进入工作台」在嵌入式引导中改为「关闭引导」或右上角关闭按钮。

默认不重复弹出；已有用户明确保存的偏好继续生效。

如果暂时无法实现嵌入引导，过渡方案使用 520×340 的轻量对话框，但仅首次显示。

---


---

## 现状：欢迎层在 `pro_max/qml/WorkbenchDialogs.qml` 里（`Modal { id: welcomeDlg ... }`，第 368-432 行之间）

`app.settings.show_welcome`（默认 True）→ AppBridge 启动时 `if self._cfg["show_welcome"]: self.welcomeRequested.emit()` → QML 里
`Connections { function onWelcomeRequested() { welcomeDlg.open() } }`；关闭时 `app.setWelcomeVisible(checked)`（写回 `show_welcome`）
然后 `app.afterWelcome()`（里面会弹「恢复上次会话」之类）。

**这次只改欢迎层，本文件里的其它对话框（手册、消息框、设置、确认框等）一律原样保留。**

## 现有源码：pro_max/qml/WorkbenchDialogs.qml（788 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native

Item {
    id: root

    property var notices: []
    property var currentNotice: ({})
    property var result: ({})
    property var batchDirs: []
    property int tourStep: 0

    readonly property bool closeQuestionActive:
        noticeDialog.visible && currentNotice.title === "确认退出"

    readonly property bool modalOpen:
        noticeDialog.visible || settingsDlg.visible
        || welcomeDlg.visible || helpDlg.visible
        || resultDlg.visible || retryDlg.visible
        || batchDlg.visible || tourDlg.visible
        || folderPicker.visible

    function enqueue(item) {
        notices = notices.concat([item])
        pump()
    }

    function pump() {
        if (noticeDialog.visible || !notices.length)
            return

        currentNotice = notices[0]
        notices = notices.slice(1)
        noticeDialog.open()
    }

    function respond(yes) {
        var notice = currentNotice
        noticeDialog.close()

        if (notice.token !== undefined)
            app.respond(notice.token, yes)
    }

    function openSettings() {
        var s = app.settings

        scanSpin.value = s.scan_workers
        plotSpin.value = s.plot_processes
        particlesBox.checked = s.enable_particles
        skipBox.checked = s.skip_animation
        debugBox.checked = s.debug
        welcomeBox.checked = s.show_welcome
        chartDarkBox.checked = s.chart_dark_theme
        autoOutputBox.checked = s.auto_open_dir
        logPath.text = app.logDirectory

        settingsDlg.open()
    }

    function openShortcuts() {
        helpDlg.title = "快捷键一览"
        helpText.text =
                "文件与项目\n\n"
                + "Ctrl+O / Ctrl+V    添加文件\n"
                + "Ctrl+S             保存项目\n"
                + "Ctrl+E             打开输出目录\n"
                + "Ctrl+A             全选文件列表\n"
                + "Ctrl / Shift       多选或连续选择\n"
                + "Del / Backspace    删除选中的文件\n\n"
                + "运行与界面\n\n"
                + "Ctrl+R             开始处理\n"
                + "Ctrl+Enter         开始处理\n"
                + "Esc                取消处理\n"
                + "Ctrl+T             切换界面主题\n"
                + "F1                 用户手册\n"
                + "Ctrl+Q             退出程序"

        helpDlg.open()
    }

    function openManual() {
        helpDlg.title = "用户手册 · 工作台"

        helpText.text =
                "一、导入数据\n\n"
                + "使用添加文件或拖放，将 CSV、XLS、XLSX 文件导入工作台。"
                + "目录会递归扫描。列表右侧的拖动手柄用于调整顺序。\n\n"
                + "二、配置映射\n\n"
                + "根据数据格式选择日期、时间、资产与负荷列。"
                + "长表、宽表和示数表在映射阶段配置。\n\n"
                + "三、预览与生成\n\n"
                + "开始处理后，按阶段完成数据扫描与预览。"
                + "勾选需要导出的分组，并在导出确认窗口核对清单。\n\n"
                + "四、快速模式\n\n"
                + "快速模式跳过预览，使用保存的默认图表参数。"
                + "建议首次使用时关闭快速模式。\n\n"
                + "五、主题\n\n"
                + "界面深色主题与图表暗色背景独立。"
                + "调整界面主题不会改变已选图表参数。\n\n"
                + "六、输出与报告\n\n"
                + "输出完成后可打开输出目录、HTML 生成报告及 Excel 明细。"
                + "测算参数保存在输出目录的 .测算参数.json 中。\n\n"
                + "七、数据质量\n\n"
                + "健康评分用于判断数据完整性、分辨率、异常情况和采样稳定性。"
                + "对低质量数据进行项目经济测算时，应先核对原始数据。"

        helpDlg.open()
    }

    function openAbout() {
        var dependencies = app.dependencyStatus()
        var text = "LoomGrid Pro Max"
                + (app.version ? " v" + app.version : "")
                + "\n\n负荷曲线批量生成与储能分析平台"
                + "\n\n可选依赖：\n"

        for (var i = 0; i < dependencies.length; ++i) {
            var d = dependencies[i]
            text += "\n" + d.name + "："
                    + (d.installed ? "已安装" : "未安装")
        }

        text += "\n\n按 F1 查看用户手册。"

        enqueue({
            "title": "关于 LoomGrid Pro Max",
            "text": text
        })
    }

    function openTour() {
        tourStep = 0
        tourDlg.open()
    }

    function openBatch() {
        batchDirs = []
        batchDlg.open()
    }

    Connections {
        target: app

        function onQuestion(token, title, text, defaultYes) {
            root.enqueue({
                "token": token,
                "title": title,
                "text": text,
                "defaultYes": defaultYes
            })
        }

        function onMessage(title, text) {
            root.enqueue({"title": title, "text": text})
        }

        function onWelcomeRequested() {
            welcomeAgain.checked = app.settings.show_welcome
            welcomeDlg.open()
        }

        function onCompleted(result) {
            root.result = result
            resultDlg.open()
        }
    }

    component Modal: Dialog {
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        focus: true
        padding: 18

        background: Rectangle {
            color: theme.bgPanel
            radius: theme.rad3
            border.color: theme.lineSubtle
        }
    }

    Modal {
        id: noticeDialog

        width: Math.min(560, root.width - 60)
        title: root.currentNotice.title || ""
        closePolicy: Popup.NoAutoClose

        onClosed: Qt.callLater(root.pump)

        contentItem: ColumnLayout {
            spacing: 16

            ScrollView {
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(
                                            310,
                                            Math.max(45, noticeText.contentHeight + 16))
                clip: true

                TextArea {
                    id: noticeText
                    readOnly: true
                    selectByMouse: true
                    textFormat: TextEdit.PlainText
                    text: root.currentNotice.text || ""
                    wrapMode: TextEdit.Wrap
                    color: theme.textPrimary
                    font.pixelSize: theme.fs3
                    background: null
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "否"
                    visible: root.currentNotice.token !== undefined
                    highlighted: !root.currentNotice.defaultYes
                    onClicked: root.respond(false)
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: root.currentNotice.token !== undefined
                          ? "是" : "确定"
                    highlighted: root.currentNotice.defaultYes === true
                    onClicked: root.respond(true)
                }
            }
        }
    }

    Modal {
        id: settingsDlg
        width: Math.min(570, root.width - 60)
        height: Math.min(570, root.height - 40)
        title: "系统设置"

        standardButtons: Dialog.Ok | Dialog.Cancel

        onAccepted: app.saveSettings({
            "scan_workers": scanSpin.value,
            "plot_processes": plotSpin.value,
            "enable_particles": particlesBox.checked,
            "skip_animation": skipBox.checked,
            "debug": debugBox.checked,
            "show_welcome": welcomeBox.checked,
            "chart_dark_theme": chartDarkBox.checked,
            "auto_open_dir": autoOutputBox.checked,
            "log_dir": logPath.text.trim()
        })

        contentItem: ScrollView {
            clip: true

            ColumnLayout {
                width: settingsDlg.availableWidth - 18
                spacing: 10

                RowLayout {
                    Layout.fillWidth: true

                    Label {
                        text: "并行处理线程数"
                        color: theme.textPrimary
                        Layout.fillWidth: true
                    }

                    SpinBox {
                        id: scanSpin
                        editable: true
                        from: 1
                        to: 32
                    }
                }

                RowLayout {
                    Layout.fillWidth: true

                    Label {
                        text: "绘图进程数"
                        color: theme.textPrimary
                        Layout.fillWidth: true
                    }

                    SpinBox {
                        id: plotSpin
                        editable: true
                        from: 1
                        to: 8
                    }
                }

                CheckBox {
                    implicitHeight: theme.ctlSm
                    id: particlesBox
                    text: "启用界面动画"
                }

                CheckBox {
                    implicitHeight: theme.ctlSm
                    id: skipBox
                    text: "跳过启动动画"
                }

                CheckBox {
                    implicitHeight: theme.ctlSm
                    id: debugBox
                    text: "调试模式（详细日志）"
                }

                CheckBox {
                    implicitHeight: theme.ctlSm
                    id: welcomeBox
                    text: "启动时显示欢迎对话框"
                }

                CheckBox {
                    implicitHeight: theme.ctlSm
                    id: chartDarkBox
                    text: "默认使用暗色图表（独立于界面主题）"
                }

                CheckBox {
                    implicitHeight: theme.ctlSm
                    id: autoOutputBox
                    text: "生成完成后自动打开输出目录"
                }

                Label {
                    text: "日志目录"
                    color: theme.textSecondary
                }

                RowLayout {
                    Layout.fillWidth: true

                    TextField {
                        id: logPath
                        Layout.fillWidth: true
                        selectByMouse: true
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        text: "浏览"

                        onClicked: {
                            folderPicker.targetKind = "log"
                            folderPicker.currentFolder =
                                    app.fileUrl(logPath.text)
                            folderPicker.open()
                        }
                    }
                }
            }
        }
    }

    Modal {
        id: welcomeDlg

        width: Math.min(560, root.width - 60)
        title: "欢迎使用 LoomGrid Pro Max"
        closePolicy: Popup.NoAutoClose

        contentItem: ColumnLayout {
            spacing: 18

            Text {
                Layout.fillWidth: true
                text: "从负荷数据到储能项目分析"
                color: theme.accent
                font.pixelSize: theme.fs5
                font.bold: true
                wrapMode: Text.Wrap
            }

            Label {
                Layout.fillWidth: true

                text: "导入 Excel 或 CSV 数据，配置列映射，"
                      + "预览曲线并生成报告。\n\n"
                      + "首次使用建议关闭快速模式，"
                      + "核对一次数据映射和图表设置。"

                color: theme.textSecondary
                wrapMode: Text.Wrap
                font.pixelSize: theme.fs3
            }

            CheckBox {
                implicitHeight: theme.ctlSm
                id: welcomeAgain
                text: "下次启动时显示欢迎页"
            }

            RowLayout {
                Layout.fillWidth: true

                Button {
                    implicitHeight: theme.ctlMd
                    text: "查看手册"
                    onClicked: root.openManual()
                }

                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "进入工作台"
                    highlighted: true

                    onClicked: {
                        app.setWelcomeVisible(welcomeAgain.checked)
                        welcomeDlg.close()
                        Qt.callLater(function() {
                            app.afterWelcome()
                        })
                    }
                }
            }
        }
    }

    Modal {
        id: helpDlg

        width: Math.min(850, root.width - 60)
        height: Math.min(630, root.height - 50)

        standardButtons: Dialog.Close

        contentItem: ScrollView {
            clip: true

            TextArea {
                id: helpText
                readOnly: true
                selectByMouse: true
                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap
                color: theme.textPrimary
                font.pixelSize: theme.fs3
                background: null
            }
        }
    }

    Modal {
        id: tourDlg

        title: "工作台导览"
        width: Math.min(490, root.width - 60)

        contentItem: ColumnLayout {
            spacing: 18

            Label {
                Layout.fillWidth: true
                text: "步骤 " + (root.tourStep + 1) + " / 4"
                color: theme.accent
                font.bold: true
                font.pixelSize: theme.fs4
            }

            Label {
                Layout.fillWidth: true
                wrapMode: Text.Wrap

                text: [
                    "在左侧添加文件，或直接拖放 Excel、CSV 文件和目录。",
                    "确认输出目录。首次使用建议关闭快速模式。",
                    "点击开始处理，依次配置列映射、预览和导出清单。",
                    "生成后打开报告。如需进一步测算，可从工具菜单进入分析模块。"
                ][root.tourStep]

                color: theme.textPrimary
            }

            RowLayout {
                Layout.fillWidth: true

                Button {
                    implicitHeight: theme.ctlMd
                    text: "上一步"
                    enabled: root.tourStep > 0
                    onClicked: root.tourStep--
                }

                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: root.tourStep === 3 ? "完成" : "下一步"
                    highlighted: true
                    onClicked: {
                        if (root.tourStep === 3)
                            tourDlg.close()
                        else
                            root.tourStep++
                    }
                }
            }
        }
    }

    Modal {
        id: resultDlg

        title: root.result.count > 0 ? "生成完成" : "未生成图表"
        width: Math.min(680, root.width - 60)
        height: Math.min(450, root.height - 50)

        standardButtons: Dialog.Ok

        contentItem: ColumnLayout {
            spacing: 14

            Label {
                Layout.fillWidth: true

                text: "成功生成 " + (root.result.count || 0)
                      + " 张图表，失败 "
                      + (root.result.failed || []).length + " 项"

                font.pixelSize: theme.fs4
                font.bold: true
                color: theme.textPrimary
            }

            TextField {
                Layout.fillWidth: true
                readOnly: true
                selectByMouse: true
                text: root.result.output_dir || ""
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true

                TextArea {
                    readOnly: true
                    selectByMouse: true
                    textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.Wrap
                    background: null

                    color: (root.result.failed || []).length
                           ? theme.danger : theme.textSecondary

                    text: {
                        var failed = root.result.failed || []

                        if (failed.length)
                            return "失败清单：\n" + failed.join("\n")

                        if (!root.result.count)
                            return "请检查源文件是否为空、列映射是否正确，"
                                    + "以及扫描阶段是否发现有效数据。"

                        return "图表生成完成。\n\n"
                                + "报告：" + (root.result.report || "未生成")
                                + "\n明细：" + (root.result.excel || "未生成")
                    }
                }
            }

            Flow {
                Layout.fillWidth: true
                Layout.preferredHeight: childrenRect.height
                spacing: 7

                Button {
                    implicitHeight: theme.ctlMd
                    text: "打开文件夹"
                    onClicked: app.openOutput()
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "复制路径"
                    onClicked: app.copyText(root.result.output_dir)
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "打开报告"
                    enabled: !!root.result.report
                    onClicked: app.openPath(root.result.report)
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "Excel 明细"
                    enabled: !!root.result.excel
                    onClicked: app.openPath(root.result.excel)
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "重试失败项"
                    visible: root.result.canRetry === true

                    onClicked: {
                        resultDlg.close()
                        retryEncoding.currentIndex = Math.max(
                                    0, retryEncoding.find(
                                        app.settings.last_csv_encoding))
                        retryHeader.value = 1
                        retryDlg.open()
                    }
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "返回预览"
                    visible: root.result.canPreview === true

                    onClicked: {
                        resultDlg.close()
                        app.invokeTool("reopen_preview", {})
                    }
                }
            }
        }
    }

    Modal {
        id: retryDlg
        title: "智能重试"
        width: Math.min(420, root.width - 60)

        standardButtons: Dialog.Ok | Dialog.Cancel

        onAccepted: app.invokeTool("retry", {
            "encoding": retryEncoding.currentText,
            "header_row": retryHeader.value - 1
        })

        contentItem: ColumnLayout {
            spacing: 12

            Label {
                text: "选择重试编码"
                color: theme.textPrimary
            }

            ComboBox {
                id: retryEncoding
                Layout.fillWidth: true

                model: [
                    "auto", "utf-8", "utf-8-sig",
                    "gb18030", "gbk", "gb2312", "latin1"
                ]
            }

            Label {
                text: "标题行（1 = 第一行）"
                color: theme.textPrimary
            }

            SpinBox {
                id: retryHeader
                from: 1
                to: 20
                editable: true
            }
        }
    }

    Modal {
        id: batchDlg

        title: "批量处理项目"
        width: Math.min(650, root.width - 60)
        height: Math.min(450, root.height - 40)

        contentItem: ColumnLayout {
            spacing: 10

            Label {
                text: "可以多次添加项目目录。"
                color: theme.textSecondary
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "添加项目目录…"
                onClicked: {
                    folderPicker.targetKind = "batch"
                    folderPicker.open()
                }
            }

            ListView {
                id: batchView

                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                model: root.batchDirs
                spacing: 5

                delegate: RowLayout {
                    required property string modelData
                    required property int index

                    width: batchView.width

                    Label {
                        Layout.fillWidth: true
                        text: parent.modelData
                        textFormat: Text.PlainText
                        color: theme.textPrimary
                        elide: Text.ElideMiddle
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        text: "移除"

                        onClicked: {
                            var rows = root.batchDirs.slice()
                            rows.splice(parent.index, 1)
                            root.batchDirs = rows
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "取消"
                    onClicked: batchDlg.close()
                }

                Button {
                    implicitHeight: theme.ctlMd
                    text: "开始批量处理"
                    enabled: root.batchDirs.length > 0
                    highlighted: true

                    onClicked: {
                        var dirs = root.batchDirs.slice()
                        batchDlg.close()
                        app.invokeTool("batch", {"dirs": dirs})
                    }
                }
            }
        }
    }

    Native.FolderDialog {
        id: folderPicker
        property string targetKind: ""

        title: targetKind === "log"
               ? "选择日志目录" : "选择项目目录"

        onAccepted: {
            var folder = app.localPath(selectedFolder)

            if (targetKind === "log") {
                logPath.text = folder
            } else if (root.batchDirs.indexOf(folder) < 0) {
                root.batchDirs = root.batchDirs.concat([folder])
            }
        }
    }
}

```

---

## 你要做的（C9 的「过渡方案」也接受）

设计倾向「把欢迎界面嵌入首次空态」；若做不到（本轮只改这个文件），按 C9 给的过渡方案：

> 如果暂时无法实现嵌入引导，过渡方案使用 **520×340 的轻量对话框，但仅首次显示**。

具体要求：
1. `welcomeDlg` 改为 **轻量（约 520×340，`width: Math.min(520, root.width-60)`，内容别溢）**；文案结构照 C9 的示意：
   - 标题：`开始使用 LoomGrid Pro Max`
   - 一句描述：`导入负荷数据，完成曲线核对、储能分析与结果导出。`
   - 三条步骤：`1  添加 Excel 或 CSV 文件` / `2  核对字段映射与负荷曲线` / `3  生成图表或进入专业分析`
   - `首次使用建议关闭快速模式，以便检查数据。`
   - 底部：`查看手册`（`root.openManual()`）、`关闭引导` 或 `进入工作台`（主按钮）
   - 复选：`下次启动时显示欢迎页`（初始 `app.settings.show_welcome`）
2. **仅首次显示**：默认不再每次开都弹——关闭时的 `app.setWelcomeVisible(...)` 按复选框值写回；复选框默认改 **false**
   （首次仍是 `show_welcome` 的初始值为 True 才弹；用户看过一次后写 false 就不再弹）。
3. **非阻塞**：改成不吃输入的浮层（例如用 `Popup` 而不是 `Modal`，`modal: false`；或 `Modal` 去掉遮罩阻塞的写法），
   同时保证键盘焦点不锁死、点外面不强制关闭（或允许关闭都行）。**保留现有 Modal 组件的其余用法不动**（其它 dialog 还在用它）。
   若你把 welcomeDlg 换成 Popup，注意仍要能 `open()` / `close()`；`Connections.onWelcomeRequested` 那一处仍要能打开。
4. 保留：`查看手册` → `root.openManual()`；关闭时仍要调 `app.setWelcomeVisible(...)` 与 `app.afterWelcome()`（在关闭后 `Qt.callLater`）。
5. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里（旧名也有）。按钮用 LgBtn 或样式化 Button，Fluent 风（圆角 2、字号 13、accent 主按钮）。
6. 不要动本文件里其它 dialog / 设置区块。

## 输出格式

一行 `### 文件: pro_max/qml/WorkbenchDialogs.qml` + ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么」。
