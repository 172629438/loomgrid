# LoomGrid UI 重构 · 批 3：Pro Max 主窗口重构（完整代码）

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**，深/浅双主题）的资深工程师。
第一批设计系统已落地：`lgui/theme.py` 是 LoomGrid Fluent Workspace 1.0 的新 token（浅色为基准，系统蓝），`pro/qml/LgBtn.qml` 已 Fluent 重写（Pro 主窗已按同规范重构完，见 `pro/qml/Main.qml` 可参考其手法）。
现在由你**重写 Pro Max 主窗口的三个 QML 文件**（完整文件，不是 diff）：
`pro_max/qml/Main.qml`、`pro_max/qml/FilePanel.qml`、`pro_max/qml/MonitorPanel.qml`。

## 设计规范（必读）


## B5. Pro Max 第一屏

### 设计裁定：保留 Ultra 左文件、右任务的工程工作台结构，但重新分配比例

推荐客户区：**1280 × 800**

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ LoomGrid Pro Max — 未命名项目                                 ─  □  ×  │
├──────────────────────────────────────────────────────────────────────────┤
│ 文件(F)   视图(V)   工具(T)   储能分析(A)   帮助(H)                       │
├──────────────────────────────────────────────────────────────────────────┤
│ ＋ 添加文件  移除   清空 │ 打开项目  保存项目 │ 负荷模拟  健康评分     …   │
├──────────────────────────────────────────────────────────────────────────┤
│ 输出目录  D:\客户项目\负荷曲线\输出                       [浏览] [打开] │
├─────────────────────────────────────────────┬────────────────────────────┤
│                                             │                            │
│ 输入文件  12                                │ 任务                       │
│ ┌─────────────────────────────────────────┐ │                            │
│ │ 文件名                 大小       状态   │ │ 等待开始                   │
│ ├─────────────────────────────────────────┤ │ 已添加 12 个文件           │
│ │ A厂负荷.xlsx          2.4 MB    待处理   │ │                            │
│ │ B厂负荷.xlsx          1.8 MB    待处理   │ │ 分析引擎    [基础      ▾]  │
│ │ C厂负荷.csv           784 KB    待处理   │ │                            │
│ │                                         │ ├────────────────────────────┤
│ │                                         │ │ 处理日志       全部 ▾  …  │
│ │                                         │ │                            │
│ │                                         │ │ 09:30:20 已添加 12 个文件  │
│ │                                         │ │                            │
│ └─────────────────────────────────────────┘ │                            │
│                                             │                            │
├─────────────────────────────────────────────┴────────────────────────────┤
│ □ 快速模式  跳过预览，仍需确认生成                        [ 开始处理 ]   │
├──────────────────────────────────────────────────────────────────────────┤
│ 就绪       共 12 个文件 · 24.6 MB                            Ctrl+Enter  │
└──────────────────────────────────────────────────────────────────────────┘
```

右侧不再用巨大空心圆环表达 0%。

只有运行任务时才显示进度条、完成数量、当前文件。

Pro Max 的软件能力通过工具条、项目管理和分析引擎表现，而不是通过更浓的品牌装饰表现。

---


---

### Pro Max 菜单结构

```text
文件(F)
  添加文件...
  添加文件夹...
  移除选中
  清空列表
  ─────────────────
  打开项目...
  保存项目
  原有项目命令...
  ─────────────────
  设置输出目录...
  打开输出目录
  退出

视图(V)
  处理日志
  主题 >
  界面密度 >
  重置窗口布局

工具(T)
  负荷模拟...
  健康评分...
  充放时段策略管理...
  ─────────────────
  设置...

储能分析(A)
  专业分析...
  分析引擎 >
  其他原有储能功能...

帮助(H)
  快速入门
  使用手册
  快捷键说明
  关于 LoomGrid Pro Max
```

已有快捷键在统一前应建立兼容清单，尤其是当前 Pro Max 图 13 中工具按钮写着 `Ctrl+Enter`、状态栏却写着 `Ctrl+R` 的冲突。建议统一主快捷键为 `Ctrl+Enter`，旧快捷键若已被用户使用，则保留兼容别名。

---


---

## C10. 图 13：Pro Max 主窗口

### ① 当前问题

1. 菜单、工具条、品牌横幅、状态徽章占据约 180 px，实际工作区被严重压缩。
2. 一个空闲任务被重复描述为「就绪」「等待处理任务」「工作台已就绪」。
3. 空心进度环、独立进度条、日志卡片同时存在，却没有有效运行数据。

### ② 新布局

使用 B5 的左右工作台结构。

推荐客户区：**1280×800**。

左侧文件队列占 65%–70%，右侧任务与日志占 30%–35%。

右侧布局：

```text
任务

等待开始
已添加 12 个文件

分析引擎        [基础 ▾]

─────────────────────────

处理日志       全部 ▾   暂停   …

09:32:15   已添加 12 个文件
09:32:16   已加载项目配置
```

运行后自动变为：

```text
正在处理                              58%

━━━━━━━━━━━━━━━━━━━━━━━━━

已完成 7 / 12
当前文件：一期车间_202607.xlsx

成功 7     警告 1     失败 0
```

### ③ 关键尺寸

| 区域 | 规格 |
|---|---:|
| 菜单栏 | 30 |
| 工具条 | 44 |
| 输出目录栏 | 44 |
| 右侧区域 | 默认 360–400 |
| 右侧最小宽度 | 288 |
| 任务摘要 | 112–160 |
| 日志 | 剩余空间 |
| 底部操作栏 | 56 |
| 状态栏 | 26 |

#### 工具条顺序

```text
添加文件    移除选中    清空列表
│
打开项目    保存项目
│
负荷模拟    健康评分
│
更多
```

分析引擎在右侧任务区域常驻。

主题移入视图菜单。

设置保留在工具菜单，宽屏时允许工具条右侧保留单个设置图标。

输出路径单独一行，恢复 Ultra 在主工作台上快速核对输出目录的优点。

#### 900 px 宽时的处理

图 13 当前窗口只有约 900×650，不能假设用户永远使用大显示器。

当宽度不足 1040：

- 左侧文件队列优先。
- 右侧任务区域缩至 288。
- 次要列隐藏。
- 工具条低频命令进入「更多」。

不足 900：

- 左右布局切为文件区在上、任务与日志在下。
- 日志可折叠。
- 引擎移动到任务操作栏或任务折叠区。
- 不允许工具条文字被裁掉。

### ④ 状态设计

| 状态 | 设计 |
|---|---|
| 空态 | 只有一处文件导入说明 |
| 载入 | 显示文件数量和总大小 |
| 项目已加载 | Windows 标题显示项目名 |
| 项目已修改 | 标题显示未保存标识 |
| 运行中 | 进度、当前文件、成功失败数量 |
| 失败 | 自动展开日志并定位错误 |
| 完成 | 打开目录、查看结果、失败项处理 |

### ⑤ 全量功能归位

| Ultra / 当前功能 | 新位置 |
|---|---|
| 添加文件 | 主工具条 |
| 删除选中 | 主工具条 |
| 清空列表 | 主工具条 |
| 负荷模拟 | 主工具条 |
| 输出目录 | 独立路径栏 |
| 保存项目 | 主工具条 |
| 加载项目 | 主工具条「打开项目」 |
| 健康评分 | 主工具条 |
| 主题 | 视图菜单 |
| 储能 | 储能分析菜单 |
| 设置 | 工具菜单 |
| 引擎 | 右侧任务摘要 |
| 撤销上一步 | 文件操作菜单 / Ctrl+Z |
| 快速模式 | 底部操作栏 |
| 日志级别 | 日志工具条 |
| 暂停日志显示 | 日志工具条 |
| 展开/收起日志 | 日志标题 |
| 开始处理 | 底部主按钮 |
| 取消任务 | 运行时底部操作栏 |

---


---

## 已落地的 theme token（`theme.<名字>`）

颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle
borderStrong textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent
selection selectionHover selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg
ok okBg info infoBg transparent`
字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；
度量：`controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
旧名仍在（`bgBase` 等）。Pro Max 的对话窗用 `app.skin.xxx`（bg0/text0/accent…）——**本轮不动对话框源码**，照旧。

## 现有源码（要被你重写的 3 个文件全文）



### pro_max/qml/Main.qml（966 行）

```qml
// REPLACE: pro_max/qml/Main.qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Dialogs as Native
import "motion" as Fx

ApplicationWindow {
    id: win

    visible: false
    width: 950
    height: 700
    minimumWidth: 900
    minimumHeight: 560

    title: "LoomGrid Pro Max"
           + (app.version.length ? " v" + app.version : "")
           + " · 负荷曲线批量生成工具"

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

    property bool allowClose: false
    property bool initialized: false
    property bool nativeDialogOpen: false
    property string documentAction: ""
    property real initialSplit: 0.5
    property var normalGeometry: ({})

    // B8-08：Motion 根（tokens = theme）+ Effects 叠层（WindowAnimator / ToastManager /
    // MappingProgressTransition / BlueprintTransition / TourOverlay）
    Fx.Motion {
        id: motion

        tokens: theme
    }

    Fx.Effects {
        id: fx

        parent: win.Overlay.overlay
        motion: motion
    }

    // 窗口表面透明度：进场/退场时由 fx.animator.surfaceOpacity 驱动
    Binding {
        target: win.contentItem
        property: "opacity"
        value: fx.animator.surfaceOpacity
    }

    readonly property bool modalOpen:
        nativeDialogOpen || dialogs.modalOpen || runDialogs.visible

    readonly property bool editable:
        !app.locked && !modalOpen

    function rememberGeometry() {
        if (!initialized || visibility !== Window.Windowed)
            return

        normalGeometry = {
            "x": x,
            "y": y,
            "width": width,
            "height": height
        }
    }

    function geometrySnapshot() {
        var g = normalGeometry
        return {
            "x": g.x !== undefined ? g.x : x,
            "y": g.y !== undefined ? g.y : y,
            "width": g.width || width,
            "height": g.height || height,
            "maximized": visibility === Window.Maximized,
            "split": filePanel.width / Math.max(1, splitter.width)
        }
    }

    function openDocument(action) {
        documentAction = action

        var save = action === "saveProject" || action === "exportConfig"
        var project = action === "saveProject" || action === "loadProject"

        documentDialog.fileMode = save
                ? Native.FileDialog.SaveFile
                : Native.FileDialog.OpenFile

        documentDialog.title = ({
            "saveProject": "保存项目",
            "loadProject": "加载项目",
            "exportConfig": "导出配置",
            "importConfig": "导入配置"
        })[action]

        documentDialog.nameFilters = project
                ? ["项目文件 (*.pcsproj *.json)"]
                : ["JSON 配置文件 (*.json)"]

        documentDialog.defaultSuffix = project ? "pcsproj" : "json"
        documentDialog.open()
    }

    function bringToast(text, kind) {
        fx.toast(text, kind)
    }

    Component.onCompleted: {
        var g = app.windowGeometry()

        x = g.x
        y = g.y
        width = g.width
        height = g.height
        initialSplit = g.split

        normalGeometry = {
            "x": g.x, "y": g.y,
            "width": g.width, "height": g.height
        }

        initialized = true
        app.enableUiDialogs()

        if (g.maximized)
            showMaximized()
        else
            show()

        // B8-08：进场动画（surfaceOpacity 0 → 1，d3；ReduceMotion 时直接 1）
        fx.animator.enterWindow()

        Qt.callLater(function() {
            filePanel.SplitView.preferredWidth =
                    splitter.width * initialSplit
            app.startup()
        })
    }

    onXChanged: rememberGeometry()
    onYChanged: rememberGeometry()
    onWidthChanged: rememberGeometry()
    onHeightChanged: rememberGeometry()

    onClosing: function(close) {
        if (allowClose) {
            close.accepted = true
            return
        }

        close.accepted = false

        if (!dialogs.closeQuestionActive)
            app.requestClose(geometrySnapshot())
    }

    Connections {
        target: fx.animator

        function onExitReady() {
            win.allowClose = true
            win.close()
            // 不能用 Qt.quit()：它会发 QEvent::Quit → QGuiApplication::event() 逐个 close()
            // 其余还持平台句柄的顶层窗口，任一窗口 onClosing 拒绝（close.accepted=false）
            // 就把整个 Quit ignore 掉 → 进程驻留（Qt 6.11；2026-12-27 实证）。
            // exit(0) 直接落 exit 标志，不经过广播。
            Qt.exit(0)
        }
    }

    Connections {
        target: app

        function onCloseReady() {
            // B8-08：退场动画交给 WindowAnimator —— fadeOut 结束（或 ReduceMotion）后
            // exitReady 再真关（见下面的 Connections）
            if (fx.animator.exiting)
                return

            fx.animator.leaveWindow()
        }

        function onToast(text, kind) {
            win.bringToast(text, kind)
        }

        function onDialogRequested(token, kind, payload) {
            // B8-02：preview 由 PreviewDialog 自己接（host.dialogRequested）
            if (kind === "preview")
                return

            runDialogs.openFor(token, kind, payload)
        }

        function onDismissRunDialogs() {
            runDialogs.dismiss()
        }
    }

    Action {
        id: addAction
        text: "添加文件"
        shortcut: "Ctrl+O"
        enabled: win.editable
        onTriggered: fileDialog.open()
    }

    Action {
        id: deleteAction
        text: "移除选中"
        shortcut: "Delete"
        enabled: win.editable && filePanel.selectionCount > 0
        onTriggered: filePanel.deleteSelection()
    }

    Action {
        id: clearAction
        text: "清空列表"
        enabled: win.editable && app.files.length > 0
        onTriggered: app.clearFiles()
    }

    Action {
        id: saveAction
        text: "保存项目"
        shortcut: "Ctrl+S"
        enabled: win.editable
        onTriggered: win.openDocument("saveProject")
    }

    Action {
        id: loadAction
        text: "加载项目"
        enabled: win.editable
        onTriggered: win.openDocument("loadProject")
    }

    Action {
        id: openOutputAction
        text: "输出目录"
        shortcut: "Ctrl+E"
        enabled: !win.modalOpen
        onTriggered: app.openOutput()
    }

    Action {
        id: themeAction
        text: "深色模式"
        shortcut: "Ctrl+T"
        checkable: true
        checked: app.themeName === "deep"
        enabled: !win.modalOpen
        onTriggered: app.toggleTheme()
    }

    Action {
        id: startAction
        text: "开始处理"
        shortcut: "Ctrl+R"
        enabled: win.editable && app.files.length > 0
        onTriggered: app.start()
    }

    Action {
        id: manualAction
        text: "用户手册"
        shortcut: "F1"
        enabled: !win.modalOpen
        onTriggered: dialogs.openManual()
    }

    Action {
        id: settingsAction
        text: "设置"
        enabled: win.editable
        onTriggered: dialogs.openSettings()
    }

    Action {
        id: simulationAction
        text: "负荷模拟"
        enabled: win.editable
        onTriggered: app.invokeTool("simulation", {})
    }

    Action {
        id: healthAction
        text: "健康评分"
        enabled: win.editable && app.files.length > 0
        onTriggered: app.scanHealth()
    }

    Action {
        id: exitAction
        text: "退出"
        shortcut: "Ctrl+Q"
        enabled: !win.nativeDialogOpen
        onTriggered: win.close()
    }

    Shortcut {
        sequence: "Ctrl+V"
        enabled: win.editable
        onActivated: fileDialog.open()
    }

    Shortcut {
        sequence: "Ctrl+Return"
        enabled: startAction.enabled
        onActivated: startAction.trigger()
    }

    Shortcut {
        sequence: "Ctrl+Enter"
        enabled: startAction.enabled
        onActivated: startAction.trigger()
    }

    Shortcut {
        sequence: "Escape"
        enabled: app.busy && !win.modalOpen
                 && app.state !== "reporting"
        onActivated: app.cancel()
    }

    Native.FileDialog {
        id: fileDialog
        title: "选择负荷数据文件"
        fileMode: Native.FileDialog.OpenFiles

        nameFilters: [
            "Excel / CSV (*.xlsx *.xls *.csv)",
            "所有文件 (*)"
        ]

        onVisibleChanged: win.nativeDialogOpen = visible

        onAccepted: {
            var files = []
            for (var i = 0; i < selectedFiles.length; ++i)
                files.push(selectedFiles[i].toString())

            app.addFiles(files)
        }
    }

    Native.FileDialog {
        id: documentDialog

        onVisibleChanged: win.nativeDialogOpen = visible

        onAccepted: {
            var path = app.localPath(selectedFile)

            switch (win.documentAction) {
            case "saveProject":
                app.saveProject(path)
                break
            case "loadProject":
                app.loadProject(path)
                break
            case "exportConfig":
                app.exportConfig(path)
                break
            case "importConfig":
                app.importConfig(path)
                break
            }
        }
    }

    Native.FolderDialog {
        id: outputDialog
        title: "选择输出目录"

        onVisibleChanged: win.nativeDialogOpen = visible

        onAccepted: app.setOutputDir(app.localPath(selectedFolder))
    }

    menuBar: MenuBar {
        Menu {
            title: "文件(&F)"

            MenuItem { action: addAction }
            MenuItem { action: deleteAction }
            MenuItem { action: clearAction }

            MenuSeparator {}

            MenuItem { action: openOutputAction }

            MenuSeparator {}

            MenuItem { action: saveAction }
            MenuItem { action: loadAction }

            Menu {
                id: recentMenu
                title: "最近文件"

                MenuItem {
                    text: "（无最近文件）"
                    enabled: false
                    visible: app.recentFiles.length === 0
                    height: visible ? implicitHeight : 0
                }

                Instantiator {
                    model: app.recentFiles

                    delegate: MenuItem {
                        required property string modelData

                        text: modelData.split(/[\\/]/).pop()
                        enabled: win.editable
                        onTriggered: app.addFiles([modelData])

                        ToolTip.visible: hovered
                        ToolTip.text: modelData
                    }

                    onObjectAdded: function(index, object) {
                        recentMenu.insertItem(index, object)
                    }

                    onObjectRemoved: function(index, object) {
                        recentMenu.removeItem(object)
                    }
                }
            }

            MenuSeparator {}

            MenuItem {
                text: "导入配置…"
                enabled: win.editable
                onTriggered: win.openDocument("importConfig")
            }

            MenuItem {
                text: "导出配置…"
                enabled: win.editable
                onTriggered: win.openDocument("exportConfig")
            }

            MenuSeparator {}
            MenuItem { action: exitAction }
        }

        Menu {
            title: "视图(&V)"

            MenuItem { action: themeAction }

            MenuItem {
                text: "显示处理日志"
                checkable: true
                checked: monitor.logExpanded
                onTriggered: monitor.logExpanded = !monitor.logExpanded
            }

            MenuSeparator {}
            MenuItem { action: settingsAction }
        }

        Menu {
            title: "工具(&T)"

            MenuItem { action: simulationAction }
            MenuItem { action: healthAction }

            MenuItem {
                text: "批量处理项目…"
                enabled: win.editable
                onTriggered: dialogs.openBatch()
            }

            MenuSeparator {}

            MenuItem {
                text: "储能诊断…"
                enabled: win.editable
                onTriggered: app.invokeTool("diagnosis", {})
            }

            MenuItem {
                text: "经济测算…"
                enabled: win.editable
                onTriggered: app.invokeTool("economics", {})
            }

            MenuItem {
                text: "参数优化…"
                enabled: win.editable
                onTriggered: app.invokeTool("optimization", {})
            }

            MenuSeparator {}

            MenuItem {
                text: "检查可选依赖"
                enabled: win.editable
                onTriggered: app.installDependencies()
            }
        }

        Menu {
            title: "帮助(&H)"

            MenuItem {
                text: "快捷键一览"
                onTriggered: dialogs.openShortcuts()
            }

            MenuItem { action: manualAction }

            MenuItem {
                text: "重新启动导览"
                onTriggered: dialogs.openTour()
            }

            MenuSeparator {}

            MenuItem {
                text: "查看日志"
                onTriggered: app.openLogDirectory()
            }

            MenuSeparator {}

            MenuItem {
                text: "关于 LoomGrid Pro Max"
                onTriggered: dialogs.openAbout()
            }
        }
    }

    header: ToolBar {
        implicitHeight: 46

        background: Rectangle {
            color: theme.bgPanel

            Rectangle {
                anchors.bottom: parent.bottom
                width: parent.width
                height: 1
                color: theme.lineSubtle
            }
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 10
            anchors.rightMargin: 10
            spacing: 3

            ToolButton {
                implicitHeight: theme.ctlMd
                action: addAction
            }

            ToolButton {
                implicitHeight: theme.ctlMd
                action: deleteAction
                visible: win.width >= 1020
            }

            ToolButton {
                implicitHeight: theme.ctlMd
                action: clearAction
                visible: win.width >= 1100
            }

            ToolSeparator {}

            ToolButton {
                implicitHeight: theme.ctlMd
                action: simulationAction
            }
            ToolButton {
                implicitHeight: theme.ctlMd
                action: openOutputAction
            }

            ToolSeparator {}

            ToolButton {
                implicitHeight: theme.ctlMd
                action: saveAction
            }
            ToolButton {
                implicitHeight: theme.ctlMd
                action: loadAction
            }

            ToolSeparator {}

            ToolButton {
                implicitHeight: theme.ctlMd
                action: healthAction

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text:
                    "数据质量评级（满分 100）\n"
                    + "A：≥90，数据完整\n"
                    + "B：75~89，数据可用\n"
                    + "C：60~74，结果仅供参考\n"
                    + "D：40~59，建议补充数据\n"
                    + "F：<40，建议重新采集\n\n"
                    + "完整度40% + 分辨率20% + 异常率25% + 采样稳定性15%"
            }

            Item { Layout.fillWidth: true }

            ToolButton {
                implicitHeight: theme.ctlMd
                text: app.themeName === "deep" ? "浅色" : "深色"
                enabled: !win.modalOpen
                onClicked: app.toggleTheme()
            }

            ToolButton {
                implicitHeight: theme.ctlMd
                action: settingsAction
            }

            Label {
                text: "引擎"
                color: theme.textSecondary
                font.pixelSize: theme.fs2
            }

            ComboBox {
                id: engineCombo
                Layout.preferredWidth: 100
                enabled: win.editable
                model: ["基础", "专业"]

                currentIndex: app.engineMode === "professional" ? 1 : 0

                onActivated: function(index) {
                    app.setEngineMode(index === 0
                                      ? "basic" : "professional")
                }

                ToolTip.visible: hovered
                ToolTip.text:
                    "基础：日常负荷查看与快速空间估算\n"
                    + "专业：储能诊断、经济测算与优化分析"
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 9

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 65
            color: theme.bgPanel
            radius: theme.rad3
            border.color: theme.lineSubtle

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 18
                spacing: 12

                Rectangle {
                    width: 5
                    height: 32
                    radius: 3
                    color: theme.accent
                }

                Column {
                    spacing: 3

                    Row {
                        spacing: 7

                        Text {
                            text: "LoomGrid"
                            color: theme.textPrimary
                            font.pixelSize: theme.fs5
                            font.bold: true
                        }

                        Text {
                            text: "Pro Max"
                            color: theme.accent
                            font.pixelSize: theme.fs5
                            font.bold: true
                        }
                    }

                    Text {
                        text: "负荷曲线批量生成 · 双引擎储能分析平台"
                        color: theme.textSecondary
                        font.pixelSize: theme.fs2
                    }
                }

                Item { Layout.fillWidth: true }

                Rectangle {
                    implicitWidth: stateLabel.implicitWidth + 32
                    implicitHeight: 30
                    radius: 15
                    color: theme.bgRaised
                    border.color: theme.lineSubtle

                    Row {
                        anchors.centerIn: parent
                        spacing: 7

                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter
                            width: 7
                            height: 7
                            radius: 4
                            color: app.state === "failed"
                                   ? theme.danger : theme.accent

                            SequentialAnimation on opacity {
                                running: app.settings.enable_particles
                                         && !app.busy
                                loops: Animation.Infinite

                                NumberAnimation {
                                    to: 0.4
                                    duration: 1400
                                }

                                NumberAnimation {
                                    to: 1
                                    duration: 1400
                                }
                            }
                        }

                        Text {
                            id: stateLabel

                            text: app.state === "cancelling" ? "取消中"
                                : app.state === "failed" ? "处理失败"
                                : runDialogs.visible ? "配置中"
                                : app.busy ? "处理中"
                                : app.locked ? "工作中"
                                : "就绪"

                            color: app.state === "failed"
                                   ? theme.danger : theme.textPrimary

                            font.pixelSize: theme.fs2
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 2
            radius: 1

            gradient: Gradient {
                orientation: Gradient.Horizontal

                GradientStop {
                    position: 0
                    color: theme.lineSubtle
                }

                GradientStop {
                    position: 0.5
                    color: theme.accent
                }

                GradientStop {
                    position: 1
                    color: theme.lineSubtle
                }
            }
        }

        SplitView {
            id: splitter

            Layout.fillWidth: true
            Layout.fillHeight: true
            orientation: Qt.Horizontal

            handle: Rectangle {
                implicitWidth: 7
                color: "transparent"

                Rectangle {
                    anchors.centerIn: parent
                    width: 3
                    height: parent.height
                    radius: 2

                    color: parent.SplitHandle.hovered
                           || parent.SplitHandle.pressed
                           ? theme.accent : theme.lineSubtle
                }
            }

            FilePanel {
                id: filePanel
                SplitView.minimumWidth: 340
                SplitView.preferredWidth: 445
                SplitView.fillHeight: true

                onAddRequested: fileDialog.open()

                onBrowseRequested: {
                    outputDialog.currentFolder =
                            app.fileUrl(app.outputDir)
                    outputDialog.open()
                }

                onStartRequested: startAction.trigger()
            }

            MonitorPanel {
                id: monitor
                SplitView.minimumWidth: 365
                SplitView.fillWidth: true
                SplitView.fillHeight: true
            }
        }
    }

    DropArea {
        id: dropArea

        anchors.fill: parent
        enabled: win.editable

        onEntered: function(drag) {
            drag.accepted = drag.hasUrls
        }

        onDropped: function(drop) {
            if (!drop.hasUrls)
                return

            var paths = []
            for (var i = 0; i < drop.urls.length; ++i)
                paths.push(drop.urls[i].toString())

            app.addFiles(paths)
            drop.acceptProposedAction()
        }

        Rectangle {
            visible: dropArea.containsDrag
            anchors.fill: parent
            anchors.margins: 15

            color: theme.bgPanel
            opacity: 0.94
            radius: theme.rad3
            border.color: theme.accent
            border.width: 2

            Column {
                anchors.centerIn: parent
                spacing: 12

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "松开以添加文件"
                    color: theme.accent
                    font.pixelSize: theme.fs6
                    font.bold: true
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "支持 Excel、CSV 及目录递归扫描"
                    color: theme.textSecondary
                    font.pixelSize: theme.fs3
                }
            }
        }
    }

    footer: Rectangle {
        implicitHeight: 30
        color: theme.bgPanel

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 15
            anchors.rightMargin: 15

            Text {
                text: app.status
                Layout.fillWidth: true
                elide: Text.ElideRight
                textFormat: Text.PlainText
                color: theme.textSecondary
                font.pixelSize: theme.fs2
            }

            Text {
                text: "Ctrl+O 添加  ·  Del 删除  ·  Ctrl+A 全选  ·  Ctrl+R 开始"
                color: theme.textTertiary
                font.pixelSize: theme.fs1
            }
        }
    }

    WorkbenchDialogs {
        id: dialogs
        anchors.fill: parent
    }

    RunDialogs {
        id: runDialogs
    }

    PreviewDialog {
        id: previewDialog
        host: app
        transientParent: win
    }

    MappingDialog {
        id: mappingDialog
        api: app.runDialogs.mappingPanel
        skin: app.skin
    }

    ExportConfirmDialog {
        id: exportConfirmDialog
        api: app.runDialogs.exportPanel
        skin: app.skin
    }
}


```


### pro_max/qml/FilePanel.qml（544 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    color: theme.bgPanel
    radius: theme.rad3
    border.color: theme.lineSubtle

    signal addRequested()
    signal browseRequested()
    signal startRequested()

    property var selectedPaths: []
    property int anchorIndex: -1
    property int dragSource: -1
    property int dragTarget: -1

    readonly property int selectionCount: selectedPaths.length

    function selected(path) {
        return selectedPaths.indexOf(path) !== -1
    }

    function selectRow(index, modifiers) {
        var paths = app.files

        if (index < 0 || index >= paths.length)
            return

        var result = selectedPaths.slice()
        var path = paths[index]

        if ((modifiers & Qt.ShiftModifier) && anchorIndex >= 0) {
            if (!(modifiers & Qt.ControlModifier))
                result = []

            var first = Math.min(index, anchorIndex)
            var last = Math.max(index, anchorIndex)

            for (var i = first; i <= last; ++i) {
                if (result.indexOf(paths[i]) === -1)
                    result.push(paths[i])
            }
        } else if (modifiers & Qt.ControlModifier) {
            var at = result.indexOf(path)
            if (at < 0)
                result.push(path)
            else
                result.splice(at, 1)

            anchorIndex = index
        } else {
            result = [path]
            anchorIndex = index
        }

        selectedPaths = result
        filesView.currentIndex = index
        filesView.forceActiveFocus()
    }

    function selectAll() {
        selectedPaths = app.files.slice()
        anchorIndex = app.files.length ? 0 : -1
    }

    function deleteSelection() {
        if (selectedPaths.length)
            app.deleteFiles(selectedPaths)
    }

    function navigate(delta, modifiers) {
        if (!app.files.length)
            return

        var index = Math.max(
                    0, Math.min(app.files.length - 1,
                                filesView.currentIndex + delta))

        selectRow(index, modifiers)
        filesView.positionViewAtIndex(index, ListView.Contain)
    }

    Connections {
        target: app

        function onFilesChanged() {
            var paths = app.files

            root.selectedPaths = root.selectedPaths.filter(function(path) {
                return paths.indexOf(path) !== -1
            })

            if (root.anchorIndex >= paths.length)
                root.anchorIndex = paths.length - 1

            if (!paths.length)
                root.anchorIndex = -1
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: "输入文件"
                font.pixelSize: theme.fs4
                font.bold: true
                color: theme.textPrimary
            }

            Text {
                text: app.files.length + " 个"
                font.pixelSize: theme.fs2
                color: theme.textTertiary
            }

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "添加文件"
                enabled: !app.locked
                onClicked: root.addRequested()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "移除选中"
                enabled: !app.locked && root.selectionCount > 0
                onClicked: root.deleteSelection()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "清空"
                enabled: !app.locked && app.files.length > 0
                onClicked: app.clearFiles()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: app.quickMode
            spacing: 6

            TextField {
                Layout.fillWidth: true
                readOnly: true
                selectByMouse: true
                text: app.outputDir
                placeholderText: "选择输出目录…"

                Accessible.name: "输出目录"
                Accessible.description: "当前图表输出目录路径"
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "浏览"
                enabled: !app.locked
                onClicked: root.browseRequested()
            }

            ToolButton {
                implicitHeight: theme.ctlMd
                id: recentButton
                text: "▾"
                enabled: !app.locked && app.recentDirs.length > 0

                onClicked: recentMenu.popup()

                Menu {
                    id: recentMenu

                    Instantiator {
                        model: app.recentDirs

                        delegate: MenuItem {
                            required property string modelData
                            text: modelData
                            onTriggered: app.setOutputDir(modelData)
                        }

                        onObjectAdded: function(index, object) {
                            recentMenu.insertItem(index, object)
                        }

                        onObjectRemoved: function(index, object) {
                            recentMenu.removeItem(object)
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 120

            color: theme.bgRaised
            radius: theme.rad2
            border.color: theme.lineSubtle

            Column {
                anchors.centerIn: parent
                width: parent.width - 32
                spacing: 14
                visible: app.files.length === 0

                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: "拖放 Excel / CSV 文件到此处"
                    color: theme.textPrimary
                    font.pixelSize: theme.fs4
                    font.bold: true
                    wrapMode: Text.Wrap
                }

                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: "① 导入文件  →  ② 识别列  →  ③ 开始处理"
                    color: theme.textTertiary
                    font.pixelSize: theme.fs2
                    wrapMode: Text.Wrap
                }

                Button {
                    implicitHeight: theme.ctlMd
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "添加文件"
                    enabled: !app.locked
                    onClicked: root.addRequested()
                }
            }

            ListView {
                id: filesView

                anchors.fill: parent
                anchors.margins: 5
                clip: true
                spacing: 3

                visible: app.files.length > 0
                enabled: !app.locked
                focus: true
                model: app.fileRows
                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {}

                Keys.onPressed: function(event) {
                    if (event.matches(StandardKey.SelectAll)) {
                        root.selectAll()
                        event.accepted = true
                    } else if (event.key === Qt.Key_Backspace) {
                        root.deleteSelection()
                        event.accepted = true
                    } else if (event.key === Qt.Key_Up) {
                        root.navigate(-1, event.modifiers)
                        event.accepted = true
                    } else if (event.key === Qt.Key_Down) {
                        root.navigate(1, event.modifiers)
                        event.accepted = true
                    } else if (event.key === Qt.Key_Space) {
                        root.selectRow(currentIndex, Qt.ControlModifier)
                        event.accepted = true
                    }
                }

                delegate: Rectangle {
                    id: rowItem

                    required property int index
                    required property var modelData

                    width: filesView.width - 4
                    height: 52
                    radius: theme.rad2

                    color: root.selected(modelData.path)
                           ? theme.bgPanel : "transparent"

                    border.width: root.dragTarget === index
                                  || root.selected(modelData.path) ? 1 : 0
                    border.color: theme.accent

                    Accessible.name: modelData.name
                    Accessible.description: modelData.path
                    Accessible.role: Accessible.ListItem

                    MouseArea {
                        id: selectArea
                        anchors.fill: parent
                        hoverEnabled: true

                        onClicked: function(mouse) {
                            root.selectRow(rowItem.index, mouse.modifiers)
                        }
                    }

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 8
                        anchors.rightMargin: 10
                        spacing: 9

                        Text {
                            text: rowItem.modelData.status === "success" ? "✓"
                                : rowItem.modelData.status === "error" ? "✕"
                                : rowItem.modelData.status === "warning" ? "!"
                                : "●"

                            color: rowItem.modelData.status === "error"
                                   ? theme.danger : theme.accent

                            font.pixelSize: theme.fs3
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 4

                            Text {
                                Layout.fillWidth: true
                                text: rowItem.modelData.name
                                textFormat: Text.PlainText
                                color: theme.textPrimary
                                font.pixelSize: theme.fs3
                                elide: Text.ElideMiddle
                            }

                            Text {
                                Layout.fillWidth: true
                                text: rowItem.modelData.sizeText
                                      + (rowItem.modelData.health
                                         ? "  ·  健康 " + rowItem.modelData.health
                                         : "")

                                color: theme.textTertiary
                                font.pixelSize: theme.fs1
                                elide: Text.ElideRight
                            }
                        }

                        Item {
                            Layout.preferredWidth: 26
                            Layout.fillHeight: true

                            Text {
                                anchors.centerIn: parent
                                text: "☰"
                                color: theme.textTertiary
                                font.pixelSize: theme.fs3
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.OpenHandCursor
                                preventStealing: true

                                onPressed: {
                                    root.dragSource = rowItem.index
                                    root.dragTarget = rowItem.index
                                }

                                onPositionChanged: function(mouse) {
                                    if (!pressed)
                                        return

                                    var point = mapToItem(
                                                filesView.contentItem,
                                                mouse.x, mouse.y)

                                    var target = filesView.indexAt(
                                                Math.max(1, filesView.width / 2),
                                                point.y)

                                    if (target >= 0)
                                        root.dragTarget = target
                                }

                                onReleased: {
                                    var source = root.dragSource
                                    var target = root.dragTarget

                                    root.dragSource = -1
                                    root.dragTarget = -1

                                    if (source >= 0 && target >= 0)
                                        app.moveFile(source, target)
                                }

                                onCanceled: {
                                    root.dragSource = -1
                                    root.dragTarget = -1
                                }
                            }
                        }
                    }

                    ToolTip.visible: selectArea.containsMouse
                    ToolTip.delay: 650
                    ToolTip.text: modelData.path
                                  + (modelData.healthDetail
                                     ? "\n" + modelData.healthDetail : "")
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: app.files.length > 0

            Text {
                text: root.selectionCount > 0
                      ? "已选择 " + root.selectionCount + " 个文件"
                      : "拖动右侧手柄调整顺序"

                color: theme.textTertiary
                font.pixelSize: theme.fs2
            }

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "↩ 撤销上一步"
                enabled: !app.locked
                onClicked: app.undoLastFile()
            }
        }

        RowLayout {
            Layout.fillWidth: true

            CheckBox {
                implicitHeight: theme.ctlSm
                text: "快速模式（跳过预览）"
                checked: app.quickMode
                enabled: !app.locked

                onToggled: app.setQuickMode(checked)

                ToolTip.visible: hovered
                ToolTip.text: "跳过预览，使用已保存的默认参数"
            }

            Item { Layout.fillWidth: true }

            Button {
                implicitHeight: theme.ctlMd
                text: "安装依赖"
                visible: app.missingDependencies.length > 0
                enabled: !app.locked
                onClicked: app.installDependencies()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 9

            Button {
                implicitHeight: theme.ctlLg
                id: runButton
                Layout.fillWidth: true
                Layout.preferredHeight: theme.ctlLg

                text: "▶ 开始处理  Ctrl+Enter"
                enabled: !app.locked && app.files.length > 0

                onClicked: root.startRequested()

                scale: down ? 0.97 : 1

                Behavior on scale {
                    NumberAnimation {
                        duration: 100
                        easing.type: Easing.OutCubic
                    }
                }

                background: Rectangle {
                    color: theme.accent
                    radius: theme.rad2
                    opacity: runButton.enabled ? 1 : 0.4
                }

                contentItem: Text {
                    text: runButton.text
                    color: theme.accentInk
                    font.pixelSize: theme.fs3
                    font.bold: true
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }

            Button {
                implicitHeight: theme.ctlLg
                id: cancelButton
                Layout.preferredWidth: 105
                Layout.preferredHeight: theme.ctlLg

                text: "取消  Esc"
                enabled: app.locked
                         && app.state !== "cancelling"
                         && app.state !== "reporting"

                onClicked: app.cancel()

                background: Rectangle {
                    color: theme.bgRaised
                    radius: theme.rad2
                    border.color: theme.danger
                    opacity: cancelButton.enabled ? 1 : 0.4
                }

                contentItem: Text {
                    text: cancelButton.text
                    color: theme.danger
                    font.pixelSize: theme.fs3
                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }
}

```


### pro_max/qml/MonitorPanel.qml（373 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root

    property bool logExpanded: false
    property string logLevel: "全部"

    readonly property real fraction:
        app.progressMax > 0
        ? Math.min(1, Math.max(0, app.progress / app.progressMax))
        : 0

    function appendLogs(rows) {
        var follow = logView.atYEnd || logView.count === 0

        for (var i = 0; i < rows.length; ++i) {
            var item = rows[i]

            if (logLevel === "全部" || logLevel === item.level) {
                logs.append({
                    "stamp": item.time,
                    "severity": item.level,
                    "line": item.message
                })
            }
        }

        if (logs.count > 2000)
            logs.remove(0, logs.count - 2000)

        if (follow)
            Qt.callLater(function() {
                logView.positionViewAtEnd()
            })
    }

    function rebuildLogs() {
        logs.clear()
        appendLogs(app.logHistory(logLevel))
    }

    function lineColor(level) {
        if (level === "error")
            return theme.danger
        if (level === "warning"
                || level === "success"
                || level === "title")
            return theme.accent

        return theme.textSecondary
    }

    ListModel {
        id: logs
    }

    Connections {
        target: app

        function onLogBatch(rows) {
            root.appendLogs(rows)
        }

        function onExpandLog() {
            root.logExpanded = true
        }

        function onProgressChanged() {
            ring.requestPaint()
        }

        function onThemeChanged() {
            ring.requestPaint()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 120
            color: theme.bgPanel
            radius: theme.rad3
            border.color: theme.lineSubtle

            RowLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 16

                Item {
                    Layout.preferredWidth: 78
                    Layout.preferredHeight: 78

                    Canvas {
                        id: ring
                        anchors.fill: parent

                        onPaint: {
                            var ctx = getContext("2d")
                            ctx.reset()

                            var center = width / 2
                            var radius = Math.min(width, height) / 2 - 6
                            var start = -Math.PI / 2

                            ctx.lineWidth = 6
                            ctx.lineCap = "round"

                            ctx.strokeStyle = theme.lineSubtle
                            ctx.beginPath()
                            ctx.arc(center, center, radius,
                                    0, 2 * Math.PI)
                            ctx.stroke()

                            if (root.fraction > 0) {
                                ctx.strokeStyle = theme.accent
                                ctx.beginPath()
                                ctx.arc(center, center, radius,
                                        start,
                                        start + 2 * Math.PI * root.fraction)
                                ctx.stroke()
                            }
                        }
                    }

                    Text {
                        anchors.centerIn: parent

                        text: app.progressMax > 0
                              ? Math.round(root.fraction * 100) + "%"
                              : "—"

                        color: theme.textPrimary
                        font.pixelSize: theme.fs4
                        font.bold: true
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 7

                    Text {
                        Layout.fillWidth: true
                        text: app.status
                        textFormat: Text.PlainText
                        color: app.state === "failed"
                               ? theme.danger : theme.textPrimary
                        font.pixelSize: theme.fs4
                        font.bold: true
                        elide: Text.ElideRight
                    }

                    Text {
                        Layout.fillWidth: true
                        text: app.phase || "等待处理任务"
                        color: theme.accent
                        font.pixelSize: theme.fs2
                        elide: Text.ElideRight
                    }

                    Text {
                        Layout.fillWidth: true

                        text: (app.progressMax > 0
                               ? app.progress + " / " + app.progressMax
                               : "")
                              + (app.eta ? "  ·  " + app.eta : "")

                        color: theme.textTertiary
                        font.pixelSize: theme.fs2
                        elide: Text.ElideRight
                    }
                }
            }
        }

        ProgressBar {
            id: progress

            Layout.fillWidth: true
            Layout.preferredHeight: 13

            from: 0
            to: 1
            value: root.fraction
            indeterminate: app.busy && app.progressMax <= 0

            background: Rectangle {
                color: theme.bgRaised
                radius: 6
            }

            contentItem: Item {
                clip: true

                Rectangle {
                    height: parent.height
                    radius: 6
                    color: theme.accent

                    width: progress.indeterminate
                           ? parent.width * 0.28
                           : parent.width * progress.visualPosition

                    x: 0

                    SequentialAnimation on x {
                        running: progress.indeterminate
                        loops: Animation.Infinite

                        NumberAnimation {
                            from: 0
                            to: Math.max(0, progress.availableWidth * 0.72)
                            duration: 800
                        }

                        NumberAnimation {
                            to: 0
                            duration: 800
                        }

                        onStopped: {
                            if (!progress.indeterminate)
                                progress.contentItem.children[0].x = 0
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 150

            color: theme.bgPanel
            radius: theme.rad3
            border.color: theme.lineSubtle

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 13
                spacing: 9

                RowLayout {
                    Layout.fillWidth: true

                    ToolButton {
                        implicitHeight: theme.ctlMd
                        text: root.logExpanded ? "▾" : "▸"
                        onClicked: root.logExpanded = !root.logExpanded
                    }

                    Text {
                        text: "处理日志"
                        color: theme.textPrimary
                        font.pixelSize: theme.fs3
                        font.bold: true
                    }

                    Item { Layout.fillWidth: true }

                    ComboBox {
                        id: levelCombo
                        visible: root.logExpanded
                        Layout.preferredWidth: 104

                        model: [
                            "全部", "info", "warning",
                            "error", "title", "success"
                        ]

                        onActivated: {
                            root.logLevel = currentText
                            root.rebuildLogs()
                        }
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        id: pauseButton
                        visible: root.logExpanded
                        text: checked ? "恢复日志滚动" : "暂停日志滚动"
                        checkable: true

                        onToggled: app.pauseLogs(checked)
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    color: theme.bgRaised
                    radius: theme.rad2
                    border.color: theme.lineSubtle
                    visible: root.logExpanded

                    ListView {
                        id: logView
                        anchors.fill: parent
                        anchors.margins: 9
                        clip: true
                        spacing: 3
                        boundsBehavior: Flickable.StopAtBounds
                        model: logs

                        ScrollBar.vertical: ScrollBar {}

                        delegate: Text {
                            required property string stamp
                            required property string severity
                            required property string line

                            width: logView.width - 10

                            text: "[" + stamp + "] [" + severity + "] " + line
                            textFormat: Text.PlainText
                            color: root.lineColor(severity)
                            font.pixelSize: theme.fs2
                            font.family: "monospace"
                            font.bold: severity === "title"
                            wrapMode: Text.WrapAnywhere
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    visible: !root.logExpanded

                    Column {
                        anchors.centerIn: parent
                        width: parent.width - 24
                        spacing: 10

                        Text {
                            width: parent.width
                            text: "工作台已就绪"
                            horizontalAlignment: Text.AlignHCenter
                            color: theme.textPrimary
                            font.pixelSize: theme.fs4
                            font.bold: true
                        }

                        Text {
                            width: parent.width
                            text: "日志在后台持续记录\n出现警告或错误时自动展开"
                            horizontalAlignment: Text.AlignHCenter
                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }

                        Button {
                            implicitHeight: theme.ctlMd
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "展开处理日志"
                            onClicked: root.logExpanded = true
                        }
                    }
                }
            }
        }
    }
}

```



---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里。
2. `tests/test_promax_main_motion_wiring.py` 要求 Main.qml 里**必须**保留：
   - `import "motion" as Fx`
   - `Fx.Motion {` 与 `Fx.Effects {`
   - `parent: win.Overlay.overlay` 与 `motion: motion`
   - `fx.animator.surfaceOpacity` 与 `fx.animator.enterWindow()`
   - `fx.toast(`（toast 走 Effects）；不要有 `toastPopup`
3. `tests/test_quit_not_vetoed.py` 要求 Main.qml 的 `function onExitReady()` 代码（去注释）里：
   - 有 `Qt.exit(0)`，且**不能**出现 `Qt.quit()`（退出路径）。
   - 保留 `property bool allowClose: false` / `onClosing` 的 allowClose 守卫逻辑（`close.accepted = true / false` + `app.requestClose(geometrySnapshot())`）。
4. **app bridge 的接口一个字都不要编**（下面就是现在 QML 里真在用的）：
   Main.qml：`app.addFiles busy cancel clearFiles enableUiDialogs engineMode exportConfig fileUrl files importConfig
   installDependencies invokeTool loadProject localPath locked openLogDirectory openOutput outputDir recentFiles
   requestClose runDialogs saveProject scanHealth setEngineMode setOutputDir settings skin start startup state
   status themeName toggleTheme version windowGeometry`
   FilePanel.qml：`app.cancel clearFiles deleteFiles fileRows files installDependencies locked missingDependencies
   moveFile outputDir quickMode recentDirs setOutputDir setQuickMode state undoLastFile`
   MonitorPanel.qml：`app.busy eta logHistory pauseLogs phase progress progressMax state status`
   —— 以你手上这三份源码里实际出现过的为准；不要新增没出现过的 `app.xxx`。
5. Main.qml 里那些子组件实例（`WorkbenchDialogs` id `dialogs`、`RunDialogs` id `runDialogs`、`PreviewDialog`、`MappingDialog` `mappingDialog`、`ExportConfirmDialog` `exportConfirmDialog`、`FilePanel` `filePanel`、`MonitorPanel` `monitor`、`Motion`/`Effects`）**必须保留并保持它们当前拿到的属性/信号接口不变**（这些组件源码本轮不改：WorkbenchDialogs.qml / RunDialogs.qml / PreviewDialog.qml 等）。
   —— 你重写 FilePanel / MonitorPanel 时，Main.qml 与它们的接口可以按新设计调，但**两者要自洽**；它们对 `app` 的调用仅限于上面列表。
6. `app.skin`：`RunDialogs`/`MappingDialog` 等 still 要它；Main.qml 里原来的 `skin: app.skin` 等接线保留（按现源码里怎么传的）。
7. 原 main 里的 `engineCombo`（分析引擎下拉，`app.engineMode`/`app.setEngineMode`）→ 设计里说「分析引擎在右侧任务区域常驻」；保留这个能力。
8. 原有 actions（添加/删除/清空/打开输出/保存项目/加载项目/深色模式/开始/用户手册/设置/负荷模拟/健康评分/退出）一个不能丢，按设计表「全量功能归位」安置。
9. 窗口默认 1280×800（`width: 1280 height: 800`；geometry 仍走 `app.windowGeometry()`）。
10. 保留 `component.onCompleted` 的 `app.windowGeometry()` + `app.enableUiDialogs()` + `fx.animator.enterWindow()` + `app.startup()` 这条启动链；保留 `Qt.callLater(... preferredWidth ...)`。
11. `DropArea` / `dropArea`／拖放 行为保留（fileUrl/localPath 的使用按现源码）。
12. 保留 `onClosing` 的 `geometrySnapshot()` 函数。

## 输出格式

每个文件：一行 `### 文件: <relative path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么 / 接口保持」。
