### 文件: pro_max/qml/Main.qml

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
    width: 1280
    height: 800
    minimumWidth: 640
    minimumHeight: 560

    title: "LoomGrid Pro Max — "
           + (projectName.length ? projectName : "未命名项目")
           + (workspaceModified ? " *" : "")

    color: theme.bg
    font.pixelSize: theme.fBody

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.border
    palette.light: theme.surfaceRaised
    palette.dark: theme.borderStrong
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    property bool allowClose: false
    property bool initialized: false
    property bool nativeDialogOpen: false
    property string documentAction: ""
    property real initialSplit: 0.69
    property var normalGeometry: ({})

    // 水平布局与上下布局分别保留自己的分隔位置。
    property bool customHorizontalSplit: false
    property real verticalMonitorHeight: 0

    // -1：跟随设计系统；0：标准；1：紧凑。
    // 当前 bridge 没有密度持久化接口，因此这里只管理本窗口的显示密度。
    property int densityMode: -1

    readonly property bool dense:
        densityMode < 0 ? Boolean(theme.compact) : densityMode === 1

    readonly property bool stacked: width < 900
    readonly property bool narrow: width < 1040

    readonly property int horizontalHandle: 6
    readonly property int verticalHandle: 6

    readonly property int defaultMonitorWidth:
        narrow ? 288 : Math.round(Math.max(360, Math.min(400, width * 0.31)))

    readonly property bool modalOpen:
        nativeDialogOpen || dialogs.modalOpen || runDialogs.visible

    readonly property bool editable:
        !app.locked && !modalOpen

    readonly property bool canCancel:
        app.busy
        && !modalOpen
        && app.state !== "cancelling"
        && app.state !== "reporting"

    // 项目标题只使用本次窗口内可观察到的项目操作与工作区数据。
    // 不依赖不存在的 projectName、projectDirty 等 bridge 属性。
    property string projectName: ""
    property string workspaceBaseline: ""
    property bool workspaceBaselineReady: false

    readonly property string workspaceFingerprint:
        JSON.stringify([
            app.files.slice(),
            app.outputDir,
            app.engineMode,
            filePanel.quickMode
        ])

    readonly property bool workspaceModified:
        workspaceBaselineReady
        && workspaceFingerprint !== workspaceBaseline

    // ------------------------------------------------------------
    // Motion / Effects
    // ------------------------------------------------------------

    Fx.Motion {
        id: motion

        tokens: theme
    }

    Fx.Effects {
        id: fx

        parent: win.Overlay.overlay
        motion: motion
    }

    Binding {
        target: win.contentItem
        property: "opacity"
        value: fx.animator.surfaceOpacity
    }

    // ------------------------------------------------------------
    // 本窗口共用的 Fluent 控件
    // ------------------------------------------------------------

    component WorkButton: Button {
        id: control

        property bool destructive: false
        property bool primary: false

        hoverEnabled: true
        padding: 0

        leftPadding: primary ? 22 : flat ? 10 : 14
        rightPadding: leftPadding

        implicitHeight: primary ? theme.primaryHeight : theme.controlHeight
        implicitWidth: Math.ceil(contentItem.implicitWidth)
                       + leftPadding + rightPadding

        font.pixelSize: theme.fControl
        font.weight: primary ? Font.DemiBold : Font.Normal

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled)
                    return control.flat ? theme.transparent : theme.disabledBg

                if (control.primary) {
                    if (control.down)
                        return theme.accentPressed
                    if (control.hovered)
                        return theme.accentHover
                    return theme.accent
                }

                if (control.down)
                    return theme.surfacePressed

                if (control.hovered)
                    return control.destructive
                            ? theme.dangerBg : theme.surfaceHover

                return control.flat ? theme.transparent : theme.surfaceRaised
            }

            border.width: control.visualFocus
                          ? 2 : control.flat || control.primary ? 0 : 1

            border.color: control.visualFocus
                          ? theme.focus
                          : control.destructive && control.enabled
                            ? theme.danger : theme.border
        }

        contentItem: Text {
            text: control.text
            font: control.font
            textFormat: Text.PlainText

            color: !control.enabled
                   ? theme.textDisabled
                   : control.primary
                     ? theme.onAccent
                     : control.destructive
                       ? theme.danger : theme.textPrimary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.NoWrap
        }
    }

    component CommandDivider: Item {
        implicitWidth: 13
        implicitHeight: 24

        Rectangle {
            anchors.centerIn: parent
            width: 1
            height: 20
            color: theme.border
        }
    }

    component HorizontalRule: Rectangle {
        implicitHeight: 1
        color: theme.borderSubtle
    }

    // ------------------------------------------------------------
    // 窗口几何与布局
    // ------------------------------------------------------------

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
        var ratio = initialSplit

        // 不把窄屏强制宽度或上下布局的文件区宽度写回水平比例。
        if (!stacked && !narrow && splitter.width > 0)
            ratio = filePanel.width / splitter.width

        return {
            "x": g.x !== undefined ? g.x : x,
            "y": g.y !== undefined ? g.y : y,
            "width": g.width || width,
            "height": g.height || height,
            "maximized": visibility === Window.Maximized,
            "split": Math.max(0.1, Math.min(0.9, ratio))
        }
    }

    function applyWorkspaceLayout() {
        if (!initialized || splitter.width <= 0 || splitter.height <= 0)
            return

        if (splitter.resizing)
            return

        if (stacked) {
            var minimum = monitor.minimumStackedHeight
            var maximum = Math.max(
                        minimum,
                        splitter.height - verticalHandle - 108)

            var preferred = verticalMonitorHeight > 0
                    ? verticalMonitorHeight
                    : Math.round(splitter.height * 0.49)

            monitor.SplitView.preferredHeight = monitor.logExpanded
                    ? Math.max(minimum, Math.min(maximum, preferred))
                    : minimum

            return
        }

        var available = splitter.width - horizontalHandle
        var preferredWidth

        if (narrow) {
            preferredWidth = available - 288
        } else if (customHorizontalSplit) {
            preferredWidth = Math.round(splitter.width * initialSplit)
        } else {
            preferredWidth = available - defaultMonitorWidth
        }

        filePanel.SplitView.preferredWidth =
                Math.max(340, Math.min(available - 288, preferredWidth))
    }

    function resetWorkspaceLayout() {
        initialSplit = 0.69
        customHorizontalSplit = false
        verticalMonitorHeight = 0

        monitor.logExpanded = true

        Qt.callLater(applyWorkspaceLayout)
    }

    function recordWorkspaceBaseline() {
        workspaceBaseline = workspaceFingerprint
        workspaceBaselineReady = true
    }

    function recordProjectSelection(path) {
        var name = String(path).split(/[\\/]/).pop()

        projectName = name.replace(/\.(pcsproj|json)$/i, "")
        recordWorkspaceBaseline()
    }

    function openDocument(action) {
        if (!editable)
            return

        documentAction = action

        var save = action === "saveProject" || action === "exportConfig"
        var project = action === "saveProject" || action === "loadProject"

        documentDialog.fileMode = save
                ? Native.FileDialog.SaveFile
                : Native.FileDialog.OpenFile

        documentDialog.title = ({
            "saveProject": "保存项目",
            "loadProject": "打开项目",
            "exportConfig": "导出配置",
            "importConfig": "导入配置"
        })[action]

        documentDialog.nameFilters = project
                ? ["项目文件 (*.pcsproj *.json)"]
                : ["JSON 配置文件 (*.json)"]

        documentDialog.defaultSuffix = project ? "pcsproj" : "json"
        documentDialog.open()
    }

    function browseOutput() {
        if (!editable)
            return

        if (app.outputDir)
            outputDialog.currentFolder = app.fileUrl(app.outputDir)

        outputDialog.open()
    }

    function bringToast(text, kind) {
        fx.toast(text, kind)
    }

    // ------------------------------------------------------------
    // 启动与退出
    // ------------------------------------------------------------

    Component.onCompleted: {
        var g = app.windowGeometry()

        if (g.x !== undefined)
            x = g.x

        if (g.y !== undefined)
            y = g.y

        if (g.width > 0)
            width = Math.max(minimumWidth, g.width)

        if (g.height > 0)
            height = Math.max(minimumHeight, g.height)

        // 兼容旧版默认的五五分布局；其他有效比例按用户布局恢复。
        if (typeof g.split === "number"
                && g.split > 0.1
                && g.split < 0.9
                && Math.abs(g.split - 0.5) > 0.001) {
            initialSplit = g.split
            customHorizontalSplit = true
        }

        normalGeometry = {
            "x": x,
            "y": y,
            "width": width,
            "height": height
        }

        initialized = true
        app.enableUiDialogs()

        if (g.maximized)
            showMaximized()
        else
            show()

        fx.animator.enterWindow()

        Qt.callLater(function() {
            filePanel.SplitView.preferredWidth =
                    splitter.width * initialSplit

            win.applyWorkspaceLayout()

            app.startup()

            Qt.callLater(function() {
                win.recordWorkspaceBaseline()
                win.applyWorkspaceLayout()
            })
        })
    }

    onXChanged: rememberGeometry()
    onYChanged: rememberGeometry()

    onWidthChanged: {
        rememberGeometry()

        if (initialized)
            Qt.callLater(applyWorkspaceLayout)
    }

    onHeightChanged: {
        rememberGeometry()

        if (initialized)
            Qt.callLater(applyWorkspaceLayout)
    }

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

            // 直接结束事件循环，避免其他顶层窗口否决退出。
            Qt.exit(0)
        }
    }

    Connections {
        target: app

        function onCloseReady() {
            if (fx.animator.exiting)
                return

            fx.animator.leaveWindow()
        }

        function onToast(text, kind) {
            win.bringToast(text, kind)
        }

        function onDialogRequested(token, kind, payload) {
            // PreviewDialog 自行接收 preview 请求。
            if (kind === "preview")
                return

            runDialogs.openFor(token, kind, payload)
        }

        function onDismissRunDialogs() {
            runDialogs.dismiss()
        }
    }

    // ------------------------------------------------------------
    // Actions
    // ------------------------------------------------------------

    Action {
        id: addAction

        text: "添加文件"
        shortcut: "Ctrl+O"
        enabled: win.editable

        onTriggered: fileDialog.open()
    }

    Action {
        id: addFolderAction

        text: "添加文件夹"
        enabled: win.editable

        onTriggered: inputFolderDialog.open()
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
        id: undoAction

        text: "撤销上一步"
        shortcut: "Ctrl+Z"
        enabled: win.editable

        onTriggered: filePanel.undoLastOperation()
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

        text: "打开项目"
        enabled: win.editable

        onTriggered: win.openDocument("loadProject")
    }

    Action {
        id: browseOutputAction

        text: "设置输出目录"
        enabled: win.editable

        onTriggered: win.browseOutput()
    }

    Action {
        id: openOutputAction

        text: "打开输出目录"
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
        shortcut: "Ctrl+Enter"
        enabled: win.editable && app.files.length > 0

        onTriggered: app.start()
    }

    Action {
        id: cancelAction

        text: app.state === "cancelling" ? "正在取消" : "取消任务"
        enabled: win.canCancel

        onTriggered: app.cancel()
    }

    Action {
        id: manualAction

        text: "使用手册"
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
        id: batchAction

        text: "批量处理项目"
        enabled: win.editable

        onTriggered: dialogs.openBatch()
    }

    Action {
        id: dependenciesAction

        text: filePanel.dependenciesMissing
              ? "安装依赖" : "检查可选依赖"

        enabled: win.editable

        onTriggered: app.installDependencies()
    }

    Action {
        id: exitAction

        text: "退出"
        shortcut: "Ctrl+Q"
        enabled: !win.nativeDialogOpen

        onTriggered: win.close()
    }

    // ------------------------------------------------------------
    // 快捷键兼容
    // ------------------------------------------------------------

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
        sequence: "Ctrl+R"
        enabled: startAction.enabled

        onActivated: startAction.trigger()
    }

    Shortcut {
        sequence: "Escape"
        enabled: win.canCancel

        onActivated: cancelAction.trigger()
    }

    // ------------------------------------------------------------
    // Native dialogs
    // ------------------------------------------------------------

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

            if (files.length)
                app.addFiles(files)
        }
    }

    Native.FolderDialog {
        id: inputFolderDialog

        title: "选择输入文件夹"

        onVisibleChanged: win.nativeDialogOpen = visible

        onAccepted: {
            if (selectedFolder.toString().length)
                app.addFiles([selectedFolder.toString()])
        }
    }

    Native.FileDialog {
        id: documentDialog

        onVisibleChanged: win.nativeDialogOpen = visible

        onAccepted: {
            var path = app.localPath(selectedFile)
            var result

            switch (win.documentAction) {
            case "saveProject":
                result = app.saveProject(path)

                if (result !== false)
                    win.recordProjectSelection(path)

                break

            case "loadProject":
                result = app.loadProject(path)

                if (result !== false) {
                    win.recordProjectSelection(path)

                    Qt.callLater(function() {
                        win.recordWorkspaceBaseline()
                    })
                }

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

    // ------------------------------------------------------------
    // 菜单栏
    // ------------------------------------------------------------

    menuBar: MenuBar {
        id: mainMenuBar

        implicitHeight: theme.menuBarHeight
        height: theme.menuBarHeight

        leftPadding: 6
        rightPadding: 6
        topPadding: 0
        bottomPadding: 0
        spacing: 0

        font.pixelSize: theme.fControl

        background: Rectangle {
            color: theme.surface

            HorizontalRule {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
            }
        }

        delegate: MenuBarItem {
            id: menuEntry

            implicitHeight: theme.menuBarHeight
            leftPadding: 11
            rightPadding: 11
            topPadding: 0
            bottomPadding: 0
            hoverEnabled: true

            font.pixelSize: theme.fControl

            background: Rectangle {
                radius: theme.radiusCtl

                color: menuEntry.highlighted
                       ? theme.surfacePressed
                       : menuEntry.hovered
                         ? theme.surfaceHover : theme.transparent
            }
        }

        Menu {
            title: "文件(&F)"

            MenuItem {
                action: addAction
                text: "添加文件…"
            }

            MenuItem {
                action: addFolderAction
                text: "添加文件夹…"
            }

            MenuItem { action: deleteAction }
            MenuItem { action: clearAction }
            MenuItem { action: undoAction }

            MenuSeparator {}

            MenuItem {
                action: loadAction
                text: "打开项目…"
            }

            MenuItem { action: saveAction }

            Menu {
                id: recentFilesMenu

                title: "最近文件"

                Instantiator {
                    model: app.recentFiles

                    delegate: MenuItem {
                        required property string modelData

                        text: modelData.split(/[\\/]/).pop()
                        enabled: win.editable

                        onTriggered: app.addFiles([modelData])

                        ToolTip.visible: hovered
                        ToolTip.delay: 500
                        ToolTip.text: modelData
                    }

                    onObjectAdded: function(index, object) {
                        recentFilesMenu.insertItem(index, object)
                    }

                    onObjectRemoved: function(index, object) {
                        recentFilesMenu.removeItem(object)
                    }
                }

                MenuItem {
                    text: "（无最近文件）"
                    enabled: false
                    visible: app.recentFiles.length === 0
                    height: visible ? implicitHeight : 0
                }
            }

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

            MenuItem {
                action: browseOutputAction
                text: "设置输出目录…"
            }

            MenuItem { action: openOutputAction }

            MenuSeparator {}

            MenuItem { action: exitAction }
        }

        Menu {
            title: "视图(&V)"

            MenuItem {
                text: "处理日志"
                checkable: true
                checked: monitor.logExpanded

                onTriggered: monitor.logExpanded = checked
            }

            Menu {
                title: "主题"

                MenuItem {
                    text: "浅色模式"
                    checkable: true
                    checked: app.themeName !== "deep"
                    enabled: !win.modalOpen

                    onTriggered: {
                        if (app.themeName === "deep")
                            app.toggleTheme()
                        else
                            checked = true
                    }
                }

                MenuItem {
                    action: themeAction
                }
            }

            Menu {
                title: "界面密度"

                MenuItem {
                    text: "跟随设计系统"
                    checkable: true
                    checked: win.densityMode === -1

                    onTriggered: {
                        win.densityMode = -1
                        checked = true
                    }
                }

                MenuItem {
                    text: "标准"
                    checkable: true
                    checked: win.densityMode === 0

                    onTriggered: {
                        win.densityMode = 0
                        checked = true
                    }
                }

                MenuItem {
                    text: "紧凑"
                    checkable: true
                    checked: win.densityMode === 1

                    onTriggered: {
                        win.densityMode = 1
                        checked = true
                    }
                }
            }

            MenuSeparator {}

            MenuItem {
                text: "重置窗口布局"
                enabled: !win.modalOpen

                onTriggered: win.resetWorkspaceLayout()
            }
        }

        Menu {
            title: "工具(&T)"

            MenuItem {
                action: simulationAction
                text: "负荷模拟…"
            }

            MenuItem {
                action: healthAction
                text: "健康评分…"
            }

            MenuItem {
                action: batchAction
                text: "批量处理项目…"
            }

            MenuSeparator {}

            MenuItem { action: dependenciesAction }

            MenuSeparator {}

            MenuItem {
                action: settingsAction
                text: "设置…"
            }
        }

        Menu {
            title: "储能分析(&A)"

            Menu {
                title: "专业分析"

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
            }

            MenuSeparator {}

            Menu {
                title: "分析引擎"

                MenuItem {
                    text: "基础"
                    checkable: true
                    checked: app.engineMode !== "professional"
                    enabled: win.editable

                    onTriggered: {
                        if (app.engineMode === "professional")
                            app.setEngineMode("basic")
                        else
                            checked = true
                    }
                }

                MenuItem {
                    text: "专业"
                    checkable: true
                    checked: app.engineMode === "professional"
                    enabled: win.editable

                    onTriggered: {
                        if (app.engineMode !== "professional")
                            app.setEngineMode("professional")
                        else
                            checked = true
                    }
                }
            }
        }

        Menu {
            title: "帮助(&H)"

            MenuItem {
                text: "快速入门"
                enabled: !win.modalOpen

                onTriggered: dialogs.openTour()
            }

            MenuItem { action: manualAction }

            MenuItem {
                text: "快捷键说明"
                enabled: !win.modalOpen

                onTriggered: dialogs.openShortcuts()
            }

            MenuSeparator {}

            MenuItem {
                text: "查看日志"
                enabled: !win.modalOpen

                onTriggered: app.openLogDirectory()
            }

            MenuSeparator {}

            MenuItem {
                text: "关于 LoomGrid Pro Max"
                enabled: !win.modalOpen

                onTriggered: dialogs.openAbout()
            }
        }
    }

    // ------------------------------------------------------------
    // 主工具条：只保留高频工作命令
    // ------------------------------------------------------------

    header: ToolBar {
        id: commandBar

        implicitHeight: theme.toolbarHeight
        height: theme.toolbarHeight

        padding: 0

        background: Rectangle {
            color: theme.surface

            HorizontalRule {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
            }
        }

        RowLayout {
            id: commandRow

            anchors.fill: parent
            anchors.leftMargin: 10
            anchors.rightMargin: 10

            spacing: 3

            // 使用控件真实隐式宽度决定溢出，避免字体放大后裁切文字。
            readonly property real basicWidth:
                addButton.implicitWidth
                + moreButton.implicitWidth
                + 12

            readonly property real fileWidth:
                basicWidth
                + deleteButton.implicitWidth
                + clearButton.implicitWidth
                + 9

            readonly property real projectWidth:
                fileWidth
                + projectDivider.implicitWidth
                + loadButton.implicitWidth
                + saveButton.implicitWidth
                + 12

            readonly property real fullWidth:
                projectWidth
                + toolsDivider.implicitWidth
                + simulationButton.implicitWidth
                + healthButton.implicitWidth
                + 12

            readonly property bool showFileCommands:
                width >= fileWidth

            readonly property bool showProjectCommands:
                width >= projectWidth

            readonly property bool showAnalysisCommands:
                !win.narrow && width >= fullWidth

            WorkButton {
                id: addButton

                action: addAction
                flat: true
                text: "＋ 添加文件"

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "添加 Excel 或 CSV 文件（Ctrl+O）"
            }

            WorkButton {
                id: deleteButton

                action: deleteAction
                flat: true
                visible: commandRow.showFileCommands

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "移除选中的文件（Delete）"
            }

            WorkButton {
                id: clearButton

                action: clearAction
                flat: true
                visible: commandRow.showFileCommands
            }

            CommandDivider {
                id: projectDivider

                visible: commandRow.showProjectCommands
            }

            WorkButton {
                id: loadButton

                action: loadAction
                flat: true
                visible: commandRow.showProjectCommands
            }

            WorkButton {
                id: saveButton

                action: saveAction
                flat: true
                visible: commandRow.showProjectCommands

                ToolTip.visible: hovered
                ToolTip.delay: 500
                ToolTip.text: "保存项目（Ctrl+S）"
            }

            CommandDivider {
                id: toolsDivider

                visible: commandRow.showAnalysisCommands
            }

            WorkButton {
                id: simulationButton

                action: simulationAction
                flat: true
                visible: commandRow.showAnalysisCommands
            }

            WorkButton {
                id: healthButton

                action: healthAction
                flat: true
                visible: commandRow.showAnalysisCommands

                ToolTip.visible: hovered
                ToolTip.delay: 500

                ToolTip.text:
                    "数据质量评级（满分 100）\n"
                    + "A：≥90，数据完整\n"
                    + "B：75～89，数据可用\n"
                    + "C：60～74，结果仅供参考\n"
                    + "D：40～59，建议补充数据\n"
                    + "F：<40，建议重新采集\n\n"
                    + "完整度 40% + 分辨率 20% + 异常率 25% + 采样稳定性 15%"
            }

            CommandDivider {
                visible: commandRow.showAnalysisCommands
            }

            WorkButton {
                id: moreButton

                flat: true
                text: "更多…"

                Accessible.name: "更多命令"

                onClicked: moreMenu.popup(moreButton, 0, moreButton.height)

                Menu {
                    id: moreMenu

                    MenuItem {
                        action: addFolderAction
                        text: "添加文件夹…"
                    }

                    MenuItem {
                        action: deleteAction
                        visible: !commandRow.showFileCommands
                        height: visible ? implicitHeight : 0
                    }

                    MenuItem {
                        action: clearAction
                        visible: !commandRow.showFileCommands
                        height: visible ? implicitHeight : 0
                    }

                    MenuItem { action: undoAction }

                    MenuSeparator {}

                    MenuItem {
                        action: loadAction
                        text: "打开项目…"
                        visible: !commandRow.showProjectCommands
                        height: visible ? implicitHeight : 0
                    }

                    MenuItem {
                        action: saveAction
                        visible: !commandRow.showProjectCommands
                        height: visible ? implicitHeight : 0
                    }

                    MenuItem {
                        action: simulationAction
                        text: "负荷模拟…"
                        visible: !commandRow.showAnalysisCommands
                        height: visible ? implicitHeight : 0
                    }

                    MenuItem {
                        action: healthAction
                        text: "健康评分…"
                        visible: !commandRow.showAnalysisCommands
                        height: visible ? implicitHeight : 0
                    }

                    MenuItem {
                        action: batchAction
                        text: "批量处理项目…"
                    }

                    MenuSeparator {}

                    MenuItem { action: dependenciesAction }

                    MenuItem {
                        action: settingsAction
                        text: "设置…"
                    }
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
            }
        }
    }

    // ------------------------------------------------------------
    // 主工作区
    // ------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // 输出目录始终可见，与快速模式解耦。
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            Layout.minimumHeight: 44
            Layout.maximumHeight: 44

            color: theme.surfaceSubtle

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 16

                spacing: 8

                Text {
                    text: "输出目录"
                    color: theme.textSecondary
                    font.pixelSize: theme.fControl
                }

                TextField {
                    id: outputField

                    Layout.fillWidth: true
                    Layout.minimumWidth: 80
                    Layout.preferredHeight: theme.inputHeight

                    readOnly: true
                    selectByMouse: true
                    hoverEnabled: true

                    text: app.outputDir
                    placeholderText: "选择输出目录…"

                    leftPadding: 10
                    rightPadding: 10

                    font.pixelSize: theme.fControl

                    color: theme.textPrimary
                    placeholderTextColor: theme.textTertiary
                    selectionColor: theme.accent
                    selectedTextColor: theme.onAccent

                    verticalAlignment: TextInput.AlignVCenter

                    Accessible.name: "输出目录"
                    Accessible.description: "当前图表输出目录路径"

                    background: Rectangle {
                        radius: theme.radiusCtl
                        color: theme.surfaceInput

                        border.width: outputField.activeFocus ? 2 : 1
                        border.color: outputField.activeFocus
                                      ? theme.focus : theme.border
                    }

                    ToolTip.visible: hovered && text.length > 0
                    ToolTip.delay: 650
                    ToolTip.text: text
                }

                WorkButton {
                    id: recentOutputButton

                    text: "最近"
                    flat: true

                    visible: filePanel.recentDirs.length > 0
                    enabled: win.editable

                    Accessible.name: "最近使用的输出目录"

                    onClicked: recentOutputMenu.popup(
                                   recentOutputButton,
                                   0,
                                   recentOutputButton.height)

                    Menu {
                        id: recentOutputMenu

                        Instantiator {
                            model: filePanel.recentDirs

                            delegate: MenuItem {
                                required property string modelData

                                text: modelData
                                enabled: win.editable

                                onTriggered: app.setOutputDir(modelData)

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: modelData
                            }

                            onObjectAdded: function(index, object) {
                                recentOutputMenu.insertItem(index, object)
                            }

                            onObjectRemoved: function(index, object) {
                                recentOutputMenu.removeItem(object)
                            }
                        }
                    }
                }

                WorkButton {
                    action: browseOutputAction
                    text: "浏览"
                }

                WorkButton {
                    action: openOutputAction
                    text: "打开"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "打开输出目录（Ctrl+E）"
                }
            }

            HorizontalRule {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
            }
        }

        SplitView {
            id: splitter

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0
            Layout.minimumWidth: 0

            orientation: win.stacked ? Qt.Vertical : Qt.Horizontal

            onWidthChanged: {
                if (win.initialized)
                    Qt.callLater(win.applyWorkspaceLayout)
            }

            onHeightChanged: {
                if (win.initialized)
                    Qt.callLater(win.applyWorkspaceLayout)
            }

            onResizingChanged: {
                if (resizing || !win.initialized)
                    return

                if (win.stacked) {
                    if (monitor.logExpanded)
                        win.verticalMonitorHeight = monitor.height
                } else if (!win.narrow && width > 0) {
                    win.initialSplit = filePanel.width / width
                    win.customHorizontalSplit = true
                }
            }

            handle: Rectangle {
                id: splitHandle

                implicitWidth: win.horizontalHandle
                implicitHeight: win.verticalHandle

                color: theme.surface

                Rectangle {
                    anchors.centerIn: parent

                    width: win.stacked
                           ? parent.width
                           : splitHandle.SplitHandle.pressed ? 3 : 1

                    height: win.stacked
                            ? splitHandle.SplitHandle.pressed ? 3 : 1
                            : parent.height

                    color: splitHandle.SplitHandle.hovered
                           || splitHandle.SplitHandle.pressed
                           ? theme.accent : theme.border
                }
            }

            FilePanel {
                id: filePanel

                SplitView.minimumWidth: win.stacked ? 0 : 340
                SplitView.minimumHeight: win.stacked ? 108 : 0
                SplitView.preferredWidth: 870

                SplitView.fillWidth: false
                SplitView.fillHeight: win.stacked

                dense: win.dense
                narrow: win.narrow
                stacked: win.stacked
                interactionEnabled: win.editable

                onAddRequested: addAction.trigger()
                onBrowseRequested: browseOutputAction.trigger()
                onStartRequested: startAction.trigger()
            }

            MonitorPanel {
                id: monitor

                SplitView.minimumWidth: win.stacked ? 0 : 288

                SplitView.maximumWidth:
                    !win.stacked && win.narrow ? 288 : 16777215

                SplitView.minimumHeight:
                    win.stacked ? minimumStackedHeight : 0

                SplitView.maximumHeight:
                    win.stacked && !logExpanded
                    ? minimumStackedHeight : 16777215

                SplitView.fillWidth: !win.stacked
                SplitView.fillHeight: false

                dense: win.dense
                stacked: win.stacked

                fileCount: app.files.length
                fileStats: filePanel.fileStats

                engineMode: app.engineMode
                engineEnabled: win.editable

                outputEnabled: openOutputAction.enabled

                onEngineRequested: function(mode) {
                    if (win.editable)
                        app.setEngineMode(mode)
                }

                onOpenOutputRequested: openOutputAction.trigger()

                onOpenLogDirectoryRequested: {
                    if (!win.modalOpen)
                        app.openLogDirectory()
                }

                onSelectFailuresRequested: {
                    if (win.editable)
                        filePanel.selectFailures()
                }

                onLogExpandedChanged: {
                    if (win.initialized)
                        Qt.callLater(win.applyWorkspaceLayout)
                }

                onMinimumStackedHeightChanged: {
                    if (win.initialized && win.stacked)
                        Qt.callLater(win.applyWorkspaceLayout)
                }
            }
        }

        // 全局操作栏：主操作不再随文件区宽度变化。
        Rectangle {
            Layout.fillWidth: true
            Layout.minimumHeight: 56
            Layout.preferredHeight: 56
            Layout.maximumHeight: 56

            color: theme.surface

            HorizontalRule {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 16

                spacing: 10

                CheckBox {
                    id: quickModeBox

                    text: "快速模式"
                    checked: filePanel.quickMode
                    enabled: win.editable

                    hoverEnabled: true
                    font.pixelSize: theme.fControl

                    onToggled: filePanel.setQuickMode(checked)

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "跳过预览，使用已保存的默认参数；生成前仍需确认。"
                }

                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: "跳过预览，仍需确认生成"
                    color: theme.textSecondary
                    font.pixelSize: theme.fCaption

                    elide: Text.ElideRight
                    maximumLineCount: 1
                }

                WorkButton {
                    action: dependenciesAction

                    visible: filePanel.dependenciesMissing
                    flat: true

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "检测到缺失的可选依赖"
                }

                WorkButton {
                    id: cancelButton

                    action: cancelAction

                    visible: app.busy
                    destructive: true

                    Layout.preferredHeight: theme.primaryHeight
                    Layout.minimumWidth: 116

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "取消当前任务（Esc）"
                }

                WorkButton {
                    id: runButton

                    action: startAction

                    visible: !app.busy
                    primary: true

                    Layout.preferredHeight: theme.primaryHeight
                    Layout.minimumWidth: 136

                    Accessible.name: "开始处理"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "开始处理（Ctrl+Enter）"
                }
            }
        }
    }

    // ------------------------------------------------------------
    // 文件拖放
    // ------------------------------------------------------------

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

            if (paths.length) {
                app.addFiles(paths)
                drop.acceptProposedAction()
            }
        }

        Rectangle {
            visible: dropArea.containsDrag

            anchors.fill: parent
            anchors.margins: 12

            color: theme.surface
            opacity: 0.97

            radius: theme.radiusPanel
            border.color: theme.accent
            border.width: 2

            Column {
                anchors.centerIn: parent
                spacing: 8

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter

                    text: "松开以添加文件"
                    color: theme.accent

                    font.pixelSize: theme.fPageTitle
                    font.weight: Font.DemiBold
                }

                Text {
                    anchors.horizontalCenter: parent.horizontalCenter

                    text: "支持 Excel、CSV 及目录递归扫描"
                    color: theme.textSecondary
                    font.pixelSize: theme.fBody
                }
            }
        }
    }

    // ------------------------------------------------------------
    // 状态栏
    // ------------------------------------------------------------

    footer: Rectangle {
        id: statusBar

        implicitHeight: theme.statusBarHeight
        height: theme.statusBarHeight

        color: theme.surfaceSubtle

        HorizontalRule {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16

            spacing: 14

            Text {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: app.status || "就绪"

                color: app.state === "failed"
                       ? theme.danger : theme.textSecondary

                font.pixelSize: theme.fStatus
                textFormat: Text.PlainText
                elide: Text.ElideRight
                maximumLineCount: 1
            }

            Text {
                visible: filePanel.selectionCount > 0 && !win.stacked

                text: "已选 " + filePanel.selectionCount + " 个"

                color: theme.textSecondary
                font.pixelSize: theme.fStatus
            }

            Rectangle {
                visible: app.files.length > 0

                implicitWidth: 1
                implicitHeight: 12

                color: theme.border
            }

            Text {
                visible: app.files.length > 0

                text: "共 " + app.files.length + " 个文件"
                      + (filePanel.fileStats.sizeText.length
                         ? " · " + filePanel.fileStats.sizeText : "")

                color: theme.textSecondary
                font.pixelSize: theme.fStatus
            }

            Item {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredWidth: 0
            }

            Text {
                text: app.busy
                      ? app.state === "cancelling"
                        ? "正在取消" : "Esc 取消"
                      : "Ctrl+Enter 开始"

                color: theme.textTertiary
                font.pixelSize: theme.fStatus
            }
        }
    }

    // ------------------------------------------------------------
    // 既有对话框宿主：保持原有接线
    // ------------------------------------------------------------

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

### 文件: pro_max/qml/FilePanel.qml

```qml
// REPLACE: pro_max/qml/FilePanel.qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    color: theme.surface
    clip: true

    // 保留原有请求信号，主操作已由 Main.qml 统一承载。
    signal addRequested()
    signal browseRequested()
    signal startRequested()

    property bool dense: false
    property bool narrow: false
    property bool stacked: false
    property bool interactionEnabled: !app.locked

    property var selectedPaths: []
    property int anchorIndex: -1
    property int dragSource: -1
    property int dragTarget: -1

    readonly property int selectionCount: selectedPaths.length

    // Main.qml 通过这些只读属性使用原 FilePanel 的 bridge 能力。
    readonly property bool quickMode: app.quickMode
    readonly property var recentDirs: app.recentDirs

    readonly property bool dependenciesMissing:
        app.missingDependencies.length > 0

    readonly property int panelInset: dense ? 12 : 16
    readonly property int tableInset: dense ? 8 : 12
    readonly property int columnGap: dense ? 8 : 12

    readonly property int effectiveRowHeight:
        dense ? Math.max(26, theme.rowHeight - 4) : theme.rowHeight

    readonly property int headerHeight:
        dense ? 28 : 32

    readonly property int titleHeight:
        stacked ? 38 : dense ? 42 : 48

    readonly property int sizeColumnWidth:
        width >= 640 ? 104 : 84

    readonly property int statusColumnWidth:
        width >= 560 ? 92 : 76

    readonly property int healthColumnWidth: 78
    readonly property int handleColumnWidth: 24
    readonly property int scrollReserve: 12

    readonly property bool showSizeColumn:
        width >= 410

    readonly property bool showHealthColumn:
        !narrow && width >= 620 && fileStats.hasHealth

    readonly property var fileStats: buildFileStats(app.fileRows)

    // ------------------------------------------------------------
    // 文件统计
    // ------------------------------------------------------------

    // 原 bridge 提供的是已格式化的 sizeText。
    // 仅对可识别的数值与单位进行估算，不虚构精确字节数。
    function parseSizeText(value) {
        if (value === undefined || value === null)
            return -1

        var text = String(value).trim().replace(/,/g, "")

        var match = text.match(
                    /^(\d+(?:\.\d+)?)\s*(B|KB|MB|GB|TB|KiB|MiB|GiB|TiB|字节)$/i)

        if (!match)
            return -1

        var amount = Number(match[1])
        var unit = match[2].toUpperCase()

        if (!isFinite(amount))
            return -1

        var units = {
            "B": 1,
            "字节": 1,
            "KB": 1024,
            "KIB": 1024,
            "MB": 1024 * 1024,
            "MIB": 1024 * 1024,
            "GB": 1024 * 1024 * 1024,
            "GIB": 1024 * 1024 * 1024,
            "TB": 1024 * 1024 * 1024 * 1024,
            "TIB": 1024 * 1024 * 1024 * 1024
        }

        return units[unit] !== undefined
                ? amount * units[unit] : -1
    }

    function formatSize(bytes) {
        if (bytes < 0 || !isFinite(bytes))
            return ""

        if (bytes < 1024)
            return Math.round(bytes) + " B"

        var units = ["KB", "MB", "GB", "TB"]
        var index = 0
        var value = bytes / 1024

        while (value >= 1024 && index < units.length - 1) {
            value /= 1024
            ++index
        }

        return value.toFixed(1).replace(/\.0$/, "")
                + " " + units[index]
    }

    function hasHealthValue(row) {
        return row
                && row.health !== undefined
                && row.health !== null
                && String(row.health).length > 0
    }

    function buildFileStats(rows) {
        var result = {
            "success": 0,
            "warning": 0,
            "error": 0,
            "done": 0,
            "hasHealth": false,
            "sizeText": ""
        }

        if (!rows || !rows.length)
            return result

        var totalBytes = 0
        var knownSizes = 0

        for (var i = 0; i < rows.length; ++i) {
            var row = rows[i]

            if (!row)
                continue

            if (row.status === "success")
                ++result.success
            else if (row.status === "warning")
                ++result.warning
            else if (row.status === "error")
                ++result.error

            if (hasHealthValue(row))
                result.hasHealth = true

            var size = parseSizeText(row.sizeText)

            if (size >= 0) {
                totalBytes += size
                ++knownSizes
            }
        }

        result.done = result.success + result.warning + result.error

        if (knownSizes === rows.length)
            result.sizeText = "约 " + formatSize(totalBytes)

        return result
    }

    // ------------------------------------------------------------
    // 对外操作
    // ------------------------------------------------------------

    function setQuickMode(value) {
        if (interactionEnabled && !app.locked)
            app.setQuickMode(value)
    }

    function undoLastOperation() {
        if (interactionEnabled && !app.locked)
            app.undoLastFile()
    }

    function selected(path) {
        return selectedPaths.indexOf(path) !== -1
    }

    function clearSelection() {
        selectedPaths = []
        anchorIndex = -1
    }

    function selectRow(index, modifiers) {
        if (!interactionEnabled || app.locked)
            return

        var paths = app.files

        if (index < 0 || index >= paths.length)
            return

        var result = selectedPaths.slice()
        var path = paths[index]

        if ((modifiers & Qt.ShiftModifier)
                && anchorIndex >= 0
                && anchorIndex < paths.length) {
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
        if (!interactionEnabled || app.locked)
            return

        selectedPaths = app.files.slice()
        anchorIndex = app.files.length ? 0 : -1

        if (app.files.length && filesView.currentIndex < 0)
            filesView.currentIndex = 0

        filesView.forceActiveFocus()
    }

    function selectFailures() {
        if (!interactionEnabled || app.locked)
            return

        var rows = app.fileRows
        var paths = []
        var first = -1

        for (var i = 0; i < rows.length; ++i) {
            if (rows[i].status === "error") {
                paths.push(rows[i].path)

                if (first < 0)
                    first = i
            }
        }

        if (first < 0)
            return

        selectedPaths = paths
        anchorIndex = first

        filesView.currentIndex = first
        filesView.forceActiveFocus()
        filesView.positionViewAtIndex(first, ListView.Contain)
    }

    function deleteSelection() {
        if (!interactionEnabled || app.locked)
            return

        if (selectedPaths.length)
            app.deleteFiles(selectedPaths.slice())
    }

    function navigate(delta, modifiers) {
        if (!interactionEnabled || app.locked || !app.files.length)
            return

        var current = filesView.currentIndex

        if (current < 0)
            current = delta > 0 ? -1 : 0

        var index = Math.max(
                    0,
                    Math.min(app.files.length - 1, current + delta))

        selectRow(index, modifiers)
        filesView.positionViewAtIndex(index, ListView.Contain)
    }

    function navigateTo(index, modifiers) {
        if (!app.files.length)
            return

        var target = Math.max(0, Math.min(app.files.length - 1, index))

        selectRow(target, modifiers)
        filesView.positionViewAtIndex(target, ListView.Contain)
    }

    // ------------------------------------------------------------
    // 行状态
    // ------------------------------------------------------------

    function statusText(status) {
        if (status === "success")
            return "成功"

        if (status === "warning")
            return "警告"

        if (status === "error")
            return "失败"

        return "待处理"
    }

    function statusColor(status) {
        if (status === "success")
            return theme.ok

        if (status === "warning")
            return theme.warn

        if (status === "error")
            return theme.danger

        return theme.textSecondary
    }

    function rowToolTip(row) {
        var parts = [String(row.path || "")]

        if (!showSizeColumn && row.sizeText)
            parts.push("大小：" + row.sizeText)

        if (!showHealthColumn && hasHealthValue(row))
            parts.push("健康评分：" + row.health)

        if (row.healthDetail)
            parts.push(String(row.healthDetail))

        return parts.join("\n")
    }

    // ------------------------------------------------------------
    // 排序
    // ------------------------------------------------------------

    function startReorder(index) {
        if (!interactionEnabled || app.locked)
            return

        dragSource = index
        dragTarget = index
    }

    function updateReorder(area, x, y) {
        if (dragSource < 0)
            return

        var point = area.mapToItem(filesView.contentItem, x, y)

        var target = filesView.indexAt(
                    Math.max(1, filesView.width / 2),
                    point.y)

        if (target >= 0)
            dragTarget = target
    }

    function finishReorder() {
        var source = dragSource
        var target = dragTarget

        dragSource = -1
        dragTarget = -1

        if (!interactionEnabled || app.locked)
            return

        if (source < 0 || target < 0 || source === target)
            return

        if (source >= app.files.length || target >= app.files.length)
            return

        app.moveFile(source, target)

        Qt.callLater(function() {
            if (target >= 0 && target < app.files.length) {
                filesView.currentIndex = target
                filesView.positionViewAtIndex(target, ListView.Contain)
            }
        })
    }

    function cancelReorder() {
        dragSource = -1
        dragTarget = -1
    }

    onInteractionEnabledChanged: {
        if (!interactionEnabled)
            cancelReorder()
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

            if (!paths.length) {
                root.anchorIndex = -1
                root.cancelReorder()
            }

            if (root.dragSource >= paths.length
                    || root.dragTarget >= paths.length) {
                root.cancelReorder()
            }

            if (filesView.currentIndex >= paths.length)
                filesView.currentIndex = paths.length - 1
        }
    }

    // ------------------------------------------------------------
    // 文件队列
    // ------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: root.panelInset
        anchors.rightMargin: root.panelInset
        anchors.bottomMargin: root.stacked ? 8 : root.panelInset

        spacing: 0

        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: root.titleHeight
            Layout.minimumHeight: root.titleHeight
            Layout.maximumHeight: root.titleHeight

            spacing: 8

            Text {
                text: "输入文件"
                color: theme.textPrimary

                font.pixelSize: theme.fSectionTitle
                font.weight: Font.DemiBold
            }

            Text {
                text: String(app.files.length)
                color: theme.textSecondary
                font.pixelSize: theme.fBody
            }

            Item {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
            }

            Text {
                visible: root.selectionCount > 0

                text: "已选择 " + root.selectionCount + " 个"

                color: theme.textSecondary
                font.pixelSize: theme.fCaption
            }

            Text {
                visible: root.selectionCount === 0
                         && app.files.length > 0
                         && !root.narrow
                         && root.width >= 560

                text: "拖动行末手柄调整顺序"

                color: theme.textTertiary
                font.pixelSize: theme.fCaption
            }
        }

        Rectangle {
            id: tableFrame

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0
            Layout.minimumWidth: 0

            radius: theme.radiusWork
            color: theme.surface
            border.width: 1
            border.color: theme.border

            clip: true

            // 唯一的空队列导入说明。
            Item {
                anchors.fill: parent
                anchors.margins: 1

                visible: app.files.length === 0

                Column {
                    id: emptyContent

                    anchors.centerIn: parent

                    width: Math.max(0, parent.width - 32)
                    spacing: 10

                    Text {
                        width: parent.width

                        visible: tableFrame.height >= 90

                        text: "拖放 Excel 或 CSV 文件到此处"

                        color: theme.textPrimary
                        font.pixelSize: theme.fBodyStrong
                        font.weight: Font.DemiBold

                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }

                    Text {
                        width: parent.width

                        visible: tableFrame.height >= 160

                        text: "也可以添加文件夹，批量导入负荷数据。"

                        color: theme.textSecondary
                        font.pixelSize: theme.fCaption

                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }

                    Button {
                        id: emptyAddButton

                        anchors.horizontalCenter: parent.horizontalCenter

                        text: "添加文件"

                        implicitWidth: Math.ceil(contentItem.implicitWidth) + 32
                        implicitHeight: theme.controlHeight

                        enabled: root.interactionEnabled && !app.locked
                        hoverEnabled: true

                        font.pixelSize: theme.fControl

                        onClicked: root.addRequested()

                        background: Rectangle {
                            radius: theme.radiusCtl

                            color: !emptyAddButton.enabled
                                   ? theme.disabledBg
                                   : emptyAddButton.down
                                     ? theme.surfacePressed
                                     : emptyAddButton.hovered
                                       ? theme.surfaceHover : theme.surfaceRaised

                            border.width: emptyAddButton.visualFocus ? 2 : 1

                            border.color: emptyAddButton.visualFocus
                                          ? theme.focus : theme.border
                        }

                        contentItem: Text {
                            text: emptyAddButton.text
                            font: emptyAddButton.font

                            color: emptyAddButton.enabled
                                   ? theme.accent : theme.textDisabled

                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                visible: app.files.length > 0
                spacing: 0

                // 固定表头，列宽与数据行共用同一组度量。
                Rectangle {
                    Layout.fillWidth: true
                    Layout.minimumHeight: root.headerHeight
                    Layout.preferredHeight: root.headerHeight
                    Layout.maximumHeight: root.headerHeight

                    color: theme.surfaceSubtle

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: root.tableInset
                        anchors.rightMargin: root.tableInset + root.scrollReserve

                        spacing: root.columnGap

                        Text {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0

                            text: "文件名"
                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            elide: Text.ElideRight
                        }

                        Text {
                            Layout.preferredWidth: root.sizeColumnWidth
                            Layout.minimumWidth: root.sizeColumnWidth
                            Layout.maximumWidth: root.sizeColumnWidth

                            visible: root.showSizeColumn

                            text: "大小"
                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            horizontalAlignment: Text.AlignRight
                        }

                        Text {
                            Layout.preferredWidth: root.healthColumnWidth
                            Layout.minimumWidth: root.healthColumnWidth
                            Layout.maximumWidth: root.healthColumnWidth

                            visible: root.showHealthColumn

                            text: "健康评分"
                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            horizontalAlignment: Text.AlignHCenter
                        }

                        Text {
                            Layout.preferredWidth: root.statusColumnWidth
                            Layout.minimumWidth: root.statusColumnWidth
                            Layout.maximumWidth: root.statusColumnWidth

                            text: "状态"
                            color: theme.textSecondary

                            font.pixelSize: theme.fTableHeader
                            font.weight: Font.DemiBold

                            horizontalAlignment: Text.AlignHCenter
                        }

                        Item {
                            Layout.preferredWidth: root.handleColumnWidth
                            Layout.minimumWidth: root.handleColumnWidth
                            Layout.maximumWidth: root.handleColumnWidth
                        }
                    }

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom

                        height: 1
                        color: theme.borderSubtle
                    }
                }

                ListView {
                    id: filesView

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0
                    Layout.minimumWidth: 0

                    model: app.fileRows

                    clip: true
                    focus: true

                    spacing: 0

                    keyNavigationEnabled: false
                    boundsBehavior: Flickable.StopAtBounds

                    // 保留滚动能力，即使任务运行时也可核对文件队列。
                    interactive: root.dragSource < 0

                    Accessible.name: "输入文件列表"

                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    Keys.onPressed: function(event) {
                        if (!root.interactionEnabled || app.locked)
                            return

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
                        } else if (event.key === Qt.Key_Home) {
                            root.navigateTo(0, event.modifiers)
                            event.accepted = true
                        } else if (event.key === Qt.Key_End) {
                            root.navigateTo(app.files.length - 1, event.modifiers)
                            event.accepted = true
                        } else if (event.key === Qt.Key_PageUp) {
                            var up = Math.max(
                                        1,
                                        Math.floor(height / root.effectiveRowHeight))

                            root.navigate(-up, event.modifiers)
                            event.accepted = true
                        } else if (event.key === Qt.Key_PageDown) {
                            var down = Math.max(
                                        1,
                                        Math.floor(height / root.effectiveRowHeight))

                            root.navigate(down, event.modifiers)
                            event.accepted = true
                        } else if (event.key === Qt.Key_Space) {
                            if (currentIndex >= 0)
                                root.selectRow(currentIndex, Qt.ControlModifier)

                            event.accepted = true
                        } else if (event.key === Qt.Key_Escape) {
                            root.clearSelection()
                            event.accepted = true
                        }
                    }

                    delegate: Rectangle {
                        id: rowItem

                        required property int index
                        required property var modelData

                        readonly property bool isSelected:
                            root.selected(modelData.path)

                        readonly property bool isCurrent:
                            filesView.currentIndex === index
                            && filesView.activeFocus

                        readonly property bool isDragTarget:
                            root.dragTarget === index
                            && root.dragSource !== index

                        readonly property bool rowHovered:
                            selectArea.containsMouse || dragHandle.containsMouse

                        width: filesView.width
                        height: root.effectiveRowHeight

                        color: {
                            if (isDragTarget)
                                return theme.selectionHover

                            if (isSelected) {
                                if (!filesView.activeFocus)
                                    return theme.selectionInactive

                                return rowHovered
                                        ? theme.selectionHover : theme.selection
                            }

                            return rowHovered
                                    ? theme.surfaceHover : theme.transparent
                        }

                        Accessible.role: Accessible.ListItem
                        Accessible.name: String(modelData.name)

                        Accessible.description:
                            String(modelData.path)
                            + "，" + root.statusText(modelData.status)

                        MouseArea {
                            id: selectArea

                            anchors.fill: parent
                            anchors.rightMargin: root.scrollReserve

                            hoverEnabled: true

                            acceptedButtons: Qt.LeftButton | Qt.RightButton

                            onClicked: function(mouse) {
                                if (!root.interactionEnabled || app.locked)
                                    return

                                if (mouse.button === Qt.RightButton) {
                                    if (!rowItem.isSelected)
                                        root.selectRow(rowItem.index, Qt.NoModifier)

                                    rowMenu.popup(
                                                selectArea,
                                                mouse.x,
                                                mouse.y)
                                    return
                                }

                                root.selectRow(rowItem.index, mouse.modifiers)
                            }

                            Menu {
                                id: rowMenu

                                MenuItem {
                                    text: "移除选中"

                                    enabled: root.interactionEnabled
                                             && !app.locked
                                             && root.selectionCount > 0

                                    onTriggered: root.deleteSelection()
                                }

                                MenuItem {
                                    text: "全选"

                                    enabled: root.interactionEnabled
                                             && !app.locked
                                             && app.files.length > 0

                                    onTriggered: root.selectAll()
                                }

                                MenuSeparator {}

                                MenuItem {
                                    text: "撤销上一步"

                                    enabled: root.interactionEnabled
                                             && !app.locked

                                    onTriggered: root.undoLastOperation()
                                }
                            }
                        }

                        Rectangle {
                            visible: rowItem.isSelected

                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter

                            width: 3
                            height: Math.max(12, parent.height - 10)

                            radius: 1
                            color: theme.accent
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: root.tableInset
                            anchors.rightMargin: root.tableInset + root.scrollReserve

                            spacing: root.columnGap

                            Text {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                text: rowItem.modelData.name
                                textFormat: Text.PlainText

                                color: theme.textPrimary
                                font.pixelSize: theme.fTable

                                elide: Text.ElideMiddle
                                maximumLineCount: 1
                            }

                            Text {
                                Layout.preferredWidth: root.sizeColumnWidth
                                Layout.minimumWidth: root.sizeColumnWidth
                                Layout.maximumWidth: root.sizeColumnWidth

                                visible: root.showSizeColumn

                                text: rowItem.modelData.sizeText || "—"
                                textFormat: Text.PlainText

                                color: theme.textSecondary
                                font.pixelSize: theme.fTable

                                horizontalAlignment: Text.AlignRight
                                elide: Text.ElideRight
                                maximumLineCount: 1
                            }

                            Text {
                                Layout.preferredWidth: root.healthColumnWidth
                                Layout.minimumWidth: root.healthColumnWidth
                                Layout.maximumWidth: root.healthColumnWidth

                                visible: root.showHealthColumn

                                text: root.hasHealthValue(rowItem.modelData)
                                      ? String(rowItem.modelData.health) : "—"

                                textFormat: Text.PlainText

                                color: root.hasHealthValue(rowItem.modelData)
                                       ? theme.textPrimary : theme.textTertiary

                                font.pixelSize: theme.fTable

                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                maximumLineCount: 1
                            }

                            Text {
                                Layout.preferredWidth: root.statusColumnWidth
                                Layout.minimumWidth: root.statusColumnWidth
                                Layout.maximumWidth: root.statusColumnWidth

                                text: root.statusText(rowItem.modelData.status)
                                color: root.statusColor(rowItem.modelData.status)

                                font.pixelSize: theme.fTable

                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                maximumLineCount: 1
                            }

                            Item {
                                Layout.preferredWidth: root.handleColumnWidth
                                Layout.minimumWidth: root.handleColumnWidth
                                Layout.maximumWidth: root.handleColumnWidth

                                Layout.fillHeight: true

                                // 使用几何图形绘制手柄，不依赖特殊图标字体。
                                Grid {
                                    anchors.centerIn: parent

                                    columns: 2
                                    columnSpacing: 3
                                    rowSpacing: 3

                                    Repeater {
                                        model: 6

                                        Rectangle {
                                            width: 2
                                            height: 2
                                            radius: 1

                                            color: dragHandle.containsMouse
                                                   || dragHandle.pressed
                                                   ? theme.textSecondary
                                                   : theme.textTertiary
                                        }
                                    }
                                }

                                MouseArea {
                                    id: dragHandle

                                    anchors.fill: parent

                                    enabled: root.interactionEnabled
                                             && !app.locked

                                    hoverEnabled: true
                                    preventStealing: true

                                    cursorShape: pressed
                                                 ? Qt.ClosedHandCursor
                                                 : Qt.OpenHandCursor

                                    onPressed: root.startReorder(rowItem.index)

                                    onPositionChanged: function(mouse) {
                                        if (pressed)
                                            root.updateReorder(
                                                        dragHandle,
                                                        mouse.x,
                                                        mouse.y)
                                    }

                                    onReleased: root.finishReorder()
                                    onCanceled: root.cancelReorder()

                                    ToolTip.visible: containsMouse && !pressed
                                    ToolTip.delay: 650
                                    ToolTip.text: "拖动调整文件顺序"
                                }
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            visible: !rowItem.isSelected
                                     && !rowItem.isDragTarget

                            color: theme.borderSubtle
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right

                            y: root.dragSource < rowItem.index
                               ? parent.height - height : 0

                            height: 2
                            visible: rowItem.isDragTarget

                            color: theme.accent
                        }

                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: 1

                            visible: rowItem.isCurrent
                                     && !rowItem.isSelected
                                     && root.interactionEnabled

                            color: theme.transparent
                            border.color: theme.focus
                            border.width: 1
                            radius: theme.radiusCtl
                        }

                        ToolTip.visible: selectArea.containsMouse
                                         && !dragHandle.containsMouse
                                         && root.dragSource < 0

                        ToolTip.delay: 650
                        ToolTip.text: root.rowToolTip(modelData)
                    }
                }
            }
        }
    }
}
```

### 文件: pro_max/qml/MonitorPanel.qml

```qml
// REPLACE: pro_max/qml/MonitorPanel.qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    color: theme.surface
    clip: true

    // ------------------------------------------------------------
    // Main.qml 注入的工作区数据与操作
    // ------------------------------------------------------------

    property bool dense: false
    property bool stacked: false

    property int fileCount: 0

    property var fileStats: ({
        "success": 0,
        "warning": 0,
        "error": 0,
        "done": 0,
        "hasHealth": false,
        "sizeText": ""
    })

    property string engineMode: "basic"
    property bool engineEnabled: true
    property bool outputEnabled: true

    signal engineRequested(string mode)
    signal openOutputRequested()
    signal openLogDirectoryRequested()
    signal selectFailuresRequested()

    // ------------------------------------------------------------
    // 任务状态
    // ------------------------------------------------------------

    property bool logExpanded: true
    property string logLevel: "全部"
    property bool logsPaused: false
    property bool ready: false

    readonly property bool failed:
        app.state === "failed"

    readonly property bool running:
        app.busy && !failed

    readonly property bool cancelling:
        app.state === "cancelling"

    readonly property int successCount:
        fileStats && fileStats.success !== undefined
        ? fileStats.success : 0

    readonly property int warningCount:
        fileStats && fileStats.warning !== undefined
        ? fileStats.warning : 0

    readonly property int errorCount:
        fileStats && fileStats.error !== undefined
        ? fileStats.error : 0

    readonly property int completedCount:
        fileStats && fileStats.done !== undefined
        ? Math.min(fileCount, fileStats.done) : 0

    readonly property bool completed:
        !running
        && !failed
        && fileCount > 0
        && completedCount === fileCount

    readonly property bool hasResults:
        !running && (completed || failed || completedCount > 0)

    readonly property real fraction:
        app.progressMax > 0
        ? Math.min(1, Math.max(0, app.progress / app.progressMax))
        : 0

    readonly property bool definiteProgress:
        app.progressMax > 0

    readonly property string taskTitle: {
        if (failed)
            return "处理失败"

        if (cancelling)
            return "正在取消"

        if (running)
            return "正在处理"

        if (completed)
            return errorCount > 0 ? "处理结束" : "处理完成"

        if (completedCount > 0)
            return "已有处理结果"

        return "等待开始"
    }

    readonly property string taskDescription: {
        if (failed)
            return app.status || "请查看处理日志"

        if (hasResults)
            return "成功 " + successCount
                    + "  ·  警告 " + warningCount
                    + "  ·  失败 " + errorCount

        return fileCount > 0
                ? "已添加 " + fileCount + " 个文件"
                : "尚未添加文件"
    }

    readonly property string currentTaskText: {
        if (app.phase && String(app.phase).length)
            return String(app.phase)

        if (app.status && String(app.status).length)
            return String(app.status)

        return "正在准备任务"
    }

    readonly property string progressText: {
        // 文件完成数来自已有 fileRows 状态。
        // 只有进度上限与文件总数一致时才将 progress 作为文件数量使用。
        if (fileCount > 0 && app.progressMax === fileCount) {
            var count = Math.max(
                        completedCount,
                        Math.min(fileCount, Math.max(0, app.progress)))

            return "已完成 " + Math.floor(count) + " / " + fileCount
        }

        if (fileCount > 0 && completedCount > 0)
            return "已完成 " + completedCount + " / " + fileCount

        if (app.progressMax > 0)
            return "进度 " + app.progress + " / " + app.progressMax

        return "正在准备"
    }

    readonly property int panelInset:
        width < 320 || dense ? 12 : 16

    readonly property int summaryHeight:
        stacked
        ? running ? 124 : hasResults ? 118 : 112
        : running ? 160 : hasResults ? 154 : 144

    readonly property int logHeaderHeight:
        dense ? 38 : 44

    readonly property int minimumStackedHeight:
        summaryHeight + logHeaderHeight + 1
        + (logExpanded ? 48 : 0)

    readonly property int maximumLogRows: 2000

    readonly property var levelValues: [
        "全部",
        "info",
        "warning",
        "error",
        "title",
        "success"
    ]

    readonly property var levelLabels: [
        "全部",
        "信息",
        "警告",
        "错误",
        "标题",
        "成功"
    ]

    // ------------------------------------------------------------
    // Fluent 控件
    // ------------------------------------------------------------

    component PanelButton: Button {
        id: button

        property bool accentText: false
        property bool outlined: false

        hoverEnabled: true
        padding: 0

        leftPadding: outlined ? 12 : 8
        rightPadding: leftPadding

        implicitHeight: theme.controlHeight
        implicitWidth: Math.ceil(contentItem.implicitWidth)
                       + leftPadding + rightPadding

        font.pixelSize: theme.fControl

        background: Rectangle {
            radius: theme.radiusCtl

            color: !button.enabled
                   ? button.outlined ? theme.disabledBg : theme.transparent
                   : button.down
                     ? theme.surfacePressed
                     : button.hovered
                       ? theme.surfaceHover
                       : button.outlined
                         ? theme.surfaceRaised : theme.transparent

            border.width: button.visualFocus
                          ? 2 : button.outlined ? 1 : 0

            border.color: button.visualFocus
                          ? theme.focus : theme.border
        }

        contentItem: Text {
            text: button.text

            font: button.font
            textFormat: Text.PlainText

            color: !button.enabled
                   ? theme.textDisabled
                   : button.accentText
                     ? theme.accent : theme.textPrimary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.NoWrap
        }
    }

    component PanelCombo: ComboBox {
        id: combo

        implicitHeight: theme.controlHeight

        hoverEnabled: true
        leftPadding: 10
        rightPadding: 26

        font.pixelSize: theme.fControl

        background: Rectangle {
            radius: theme.radiusCtl

            color: !combo.enabled
                   ? theme.disabledBg
                   : combo.down
                     ? theme.surfacePressed
                     : combo.hovered
                       ? theme.surfaceHover : theme.surfaceInput

            border.width: combo.visualFocus ? 2 : 1

            border.color: combo.visualFocus
                          ? theme.focus : theme.border
        }

        contentItem: Text {
            text: combo.displayText
            font: combo.font

            color: combo.enabled
                   ? theme.textPrimary : theme.textDisabled

            verticalAlignment: Text.AlignVCenter
            horizontalAlignment: Text.AlignLeft
            elide: Text.ElideRight
            maximumLineCount: 1
        }

        // 几何折线代替图标字体。
        indicator: Item {
            implicitWidth: 12
            implicitHeight: 8

            x: combo.width - width - 9
            y: Math.round((combo.height - height) / 2)

            Rectangle {
                width: 7
                height: 1.5
                radius: 0.75

                x: 0
                y: 3
                rotation: 45

                color: combo.enabled
                       ? theme.textSecondary : theme.textDisabled
            }

            Rectangle {
                width: 7
                height: 1.5
                radius: 0.75

                x: 4
                y: 3
                rotation: -45

                color: combo.enabled
                       ? theme.textSecondary : theme.textDisabled
            }
        }
    }

    // ------------------------------------------------------------
    // 日志处理
    // ------------------------------------------------------------

    ListModel {
        id: logs
    }

    function lineColor(level) {
        if (level === "error")
            return theme.danger

        if (level === "warning")
            return theme.warn

        if (level === "success")
            return theme.ok

        if (level === "title")
            return theme.textPrimary

        return theme.textSecondary
    }

    function levelName(level) {
        var index = levelValues.indexOf(level)

        return index >= 0 ? levelLabels[index] : level
    }

    function appendLogs(rows) {
        if (!rows || !rows.length)
            return

        var follow = logView.atYEnd || logView.count === 0
        var appended = false
        var containsError = false

        for (var i = 0; i < rows.length; ++i) {
            var item = rows[i]

            if (!item)
                continue

            var severity = String(item.level || "info")

            if (severity === "error")
                containsError = true

            if (logLevel !== "全部" && logLevel !== severity)
                continue

            logs.append({
                "stamp": item.time !== undefined
                         ? String(item.time) : "",
                "severity": severity,
                "line": item.message !== undefined
                        ? String(item.message) : ""
            })

            appended = true
        }

        if (logs.count > maximumLogRows)
            logs.remove(0, logs.count - maximumLogRows)

        if (!appended)
            return

        if (failed && containsError && !logsPaused) {
            Qt.callLater(positionAtLastError)
        } else if (follow && !logsPaused) {
            Qt.callLater(positionAtEnd)
        }
    }

    function positionAtEnd() {
        if (logs.count > 0)
            logView.positionViewAtEnd()
    }

    function positionAtLastError() {
        if (!logs.count)
            return

        for (var i = logs.count - 1; i >= 0; --i) {
            if (logs.get(i).severity === "error") {
                logView.currentIndex = i
                logView.positionViewAtIndex(i, ListView.Contain)
                return
            }
        }

        positionAtEnd()
    }

    function rebuildLogs() {
        logs.clear()
        logView.currentIndex = -1

        appendLogs(app.logHistory(logLevel))
    }

    function setLogLevel(level) {
        if (levelValues.indexOf(level) < 0)
            return

        logLevel = level
        rebuildLogs()

        if (level === "error")
            Qt.callLater(positionAtLastError)
        else
            Qt.callLater(positionAtEnd)
    }

    function setLogsPaused(value) {
        if (logsPaused === value)
            return

        logsPaused = value
        app.pauseLogs(value)

        if (!value) {
            // 恢复时从实际日志历史同步，避免暂停期间的记录丢失。
            Qt.callLater(function() {
                root.rebuildLogs()

                if (root.failed)
                    root.positionAtLastError()
                else
                    root.positionAtEnd()
            })
        }
    }

    function showFailure() {
        logExpanded = true

        if (logsPaused)
            setLogsPaused(false)

        // 失败时恢复全部级别，以保留错误上下文。
        logLevel = "全部"

        Qt.callLater(function() {
            root.rebuildLogs()
            Qt.callLater(root.positionAtLastError)
        })
    }

    function revealLastError() {
        logExpanded = true

        if (logLevel !== "全部" && logLevel !== "error") {
            logLevel = "全部"
            rebuildLogs()
        }

        Qt.callLater(positionAtLastError)
    }

    function toggleLogs() {
        logExpanded = !logExpanded
    }

    onFailedChanged: {
        if (ready && failed)
            showFailure()
    }

    onLogExpandedChanged: {
        if (!ready || !logExpanded)
            return

        if (failed)
            Qt.callLater(positionAtLastError)
        else if (!logsPaused)
            Qt.callLater(positionAtEnd)
    }

    Component.onCompleted: {
        ready = true

        if (failed)
            showFailure()
        else
            rebuildLogs()
    }

    Connections {
        target: app

        function onLogBatch(rows) {
            if (!root.logsPaused)
                root.appendLogs(rows)
        }

        function onExpandLog() {
            root.logExpanded = true

            if (root.failed)
                Qt.callLater(root.positionAtLastError)
        }
    }

    // ------------------------------------------------------------
    // 右侧任务与日志
    // ------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // --------------------------------------------------------
        // 任务摘要
        // --------------------------------------------------------

        Item {
            id: summary

            Layout.fillWidth: true
            Layout.minimumHeight: root.summaryHeight
            Layout.preferredHeight: root.summaryHeight
            Layout.maximumHeight: root.summaryHeight

            ColumnLayout {
                anchors.fill: parent

                anchors.leftMargin: root.panelInset
                anchors.rightMargin: root.panelInset

                anchors.topMargin: root.stacked ? 7 : 10
                anchors.bottomMargin: root.stacked ? 7 : 10

                spacing: root.stacked ? 4 : 6

                // 任务标题与常驻分析引擎。
                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    spacing: 8

                    Text {
                        text: root.stacked ? root.taskTitle : "任务"

                        color: root.stacked && root.failed
                               ? theme.danger : theme.textPrimary

                        font.pixelSize: theme.fSectionTitle
                        font.weight: Font.DemiBold
                    }

                    Text {
                        visible: root.stacked
                                 && root.running
                                 && root.definiteProgress

                        text: Math.round(root.fraction * 100) + "%"

                        color: theme.accent
                        font.pixelSize: theme.fBodyStrong
                        font.weight: Font.DemiBold
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                    }

                    Text {
                        text: "分析引擎"
                        color: theme.textSecondary
                        font.pixelSize: theme.fControl
                    }

                    PanelCombo {
                        id: engineCombo

                        Layout.preferredWidth: root.width < 320 ? 88 : 100

                        Layout.preferredHeight:
                            root.dense
                            ? Math.max(28, theme.controlHeight - 4)
                            : theme.controlHeight

                        enabled: root.engineEnabled

                        model: ["基础", "专业"]

                        currentIndex: root.engineMode === "professional"
                                      ? 1 : 0

                        onActivated: function(index) {
                            root.engineRequested(
                                        index === 0 ? "basic" : "professional")
                        }

                        Accessible.name: "分析引擎"

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text:
                            "基础：日常负荷查看与快速空间估算\n"
                            + "专业：储能诊断、经济测算与优化分析"
                    }
                }

                // 水平布局保留独立状态标题。
                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: !root.stacked
                    spacing: 6

                    Text {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: root.taskTitle

                        color: root.failed
                               ? theme.danger : theme.textPrimary

                        font.pixelSize: theme.fBodyStrong
                        font.weight: Font.DemiBold

                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }

                    Text {
                        visible: root.running && root.definiteProgress

                        text: Math.round(root.fraction * 100) + "%"

                        color: theme.accent
                        font.pixelSize: theme.fBodyStrong
                        font.weight: Font.DemiBold
                    }
                }

                // 空闲与完成状态不显示进度条或百分比。
                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: !root.running

                    text: root.taskDescription
                    textFormat: Text.PlainText

                    color: root.failed
                           ? theme.danger : theme.textSecondary

                    font.pixelSize: theme.fBody
                    elide: Text.ElideRight
                    maximumLineCount: 1

                    HoverHandler {
                        id: descriptionHover
                    }

                    ToolTip.visible: descriptionHover.hovered && truncated
                    ToolTip.delay: 600
                    ToolTip.text: text
                }

                // 仅运行中显示线性进度。
                ProgressBar {
                    id: progress

                    Layout.fillWidth: true
                    Layout.minimumHeight: 5
                    Layout.preferredHeight: 5
                    Layout.maximumHeight: 5

                    visible: root.running

                    padding: 0

                    from: 0
                    to: 1
                    value: root.fraction

                    indeterminate: root.running && !root.definiteProgress

                    Accessible.name: "任务进度"

                    background: Rectangle {
                        implicitHeight: 5
                        radius: 2.5

                        color: theme.borderSubtle
                    }

                    contentItem: Item {
                        implicitHeight: 5
                        clip: true

                        Rectangle {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.bottom: parent.bottom

                            width: parent.width * progress.visualPosition
                            visible: !progress.indeterminate

                            radius: 2.5
                            color: theme.accent
                        }

                        Rectangle {
                            id: indeterminateBar

                            visible: progress.indeterminate

                            width: parent.width * 0.3
                            height: parent.height

                            radius: 2.5
                            color: theme.accent

                            // 无确定进度时使用移动短条，不伪造完成百分比。
                            SequentialAnimation on x {
                                running: progress.indeterminate
                                         && progress.visible
                                         && root.visible

                                loops: Animation.Infinite

                                NumberAnimation {
                                    from: 0
                                    to: Math.max(
                                            0,
                                            progress.availableWidth
                                            - indeterminateBar.width)

                                    duration: 850
                                    easing.type: Easing.InOutSine
                                }

                                NumberAnimation {
                                    to: 0
                                    duration: 850
                                    easing.type: Easing.InOutSine
                                }
                            }
                        }
                    }
                }

                // 运行中的进度数量与预计时间。
                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: root.running
                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: root.progressText

                        color: theme.textSecondary
                        font.pixelSize: theme.fCaption

                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }

                    Text {
                        Layout.maximumWidth: Math.max(80, summary.width * 0.44)

                        visible: Boolean(app.eta)

                        text: app.eta ? String(app.eta) : ""
                        textFormat: Text.PlainText

                        color: theme.textTertiary
                        font.pixelSize: theme.fCaption

                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }
                }

                // 原 bridge 通过 phase/status 提供当前工作内容。
                // 不猜测未暴露的 currentFile 属性。
                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: root.running

                    text: "当前：" + root.currentTaskText
                    textFormat: Text.PlainText

                    color: theme.textSecondary
                    font.pixelSize: theme.fCaption

                    elide: Text.ElideMiddle
                    maximumLineCount: 1

                    HoverHandler {
                        id: phaseHover
                    }

                    ToolTip.visible: phaseHover.hovered && truncated
                    ToolTip.delay: 500
                    ToolTip.text: root.currentTaskText
                }

                // 成功、警告、失败均由已有的文件状态计算。
                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: root.running
                    spacing: root.width < 320 ? 12 : 18

                    Text {
                        text: "成功 " + root.successCount

                        color: root.successCount > 0
                               ? theme.ok : theme.textSecondary

                        font.pixelSize: theme.fCaption
                    }

                    Text {
                        text: "警告 " + root.warningCount

                        color: root.warningCount > 0
                               ? theme.warn : theme.textSecondary

                        font.pixelSize: theme.fCaption
                    }

                    Text {
                        text: "失败 " + root.errorCount

                        color: root.errorCount > 0
                               ? theme.danger : theme.textSecondary

                        font.pixelSize: theme.fCaption
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                    }
                }

                // 完成与失败后的真实可执行操作。
                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: root.hasResults
                    spacing: 4

                    PanelButton {
                        text: "打开目录"

                        outlined: true
                        enabled: root.outputEnabled

                        onClicked: root.openOutputRequested()
                    }

                    PanelButton {
                        visible: root.errorCount > 0

                        text: "选中失败项"
                        accentText: true
                        enabled: root.engineEnabled

                        onClicked: root.selectFailuresRequested()
                    }

                    PanelButton {
                        visible: root.failed && root.errorCount === 0

                        text: "查看错误"
                        accentText: true

                        onClicked: root.revealLastError()
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                    }
                }

                Item {
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0

                    visible: !root.running
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.minimumHeight: 1
            Layout.preferredHeight: 1
            Layout.maximumHeight: 1

            color: theme.borderSubtle
        }

        // --------------------------------------------------------
        // 日志工具条
        // --------------------------------------------------------

        Item {
            id: logHeader

            Layout.fillWidth: true
            Layout.minimumHeight: root.logHeaderHeight
            Layout.preferredHeight: root.logHeaderHeight
            Layout.maximumHeight: root.logHeaderHeight

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: root.width < 320 ? 6 : 10
                anchors.rightMargin: root.width < 320 ? 6 : 10

                spacing: root.width < 320 ? 3 : 6

                ToolButton {
                    id: collapseButton

                    Layout.preferredHeight: theme.controlHeight

                    implicitWidth: titleContent.implicitWidth + 12

                    padding: 0
                    hoverEnabled: true

                    text: "处理日志"

                    Accessible.name: root.logExpanded
                                     ? "收起处理日志" : "展开处理日志"

                    onClicked: root.toggleLogs()

                    background: Rectangle {
                        radius: theme.radiusCtl

                        color: collapseButton.down
                               ? theme.surfacePressed
                               : collapseButton.hovered
                                 ? theme.surfaceHover : theme.transparent

                        border.width: collapseButton.visualFocus ? 2 : 0
                        border.color: theme.focus
                    }

                    contentItem: Row {
                        id: titleContent

                        spacing: 6
                        leftPadding: 6
                        rightPadding: 6

                        Item {
                            anchors.verticalCenter: parent.verticalCenter

                            width: 10
                            height: 12

                            rotation: root.logExpanded ? 90 : 0

                            Rectangle {
                                x: 2
                                y: 3

                                width: 6
                                height: 1.5
                                radius: 0.75

                                rotation: 45
                                color: theme.textSecondary
                            }

                            Rectangle {
                                x: 2
                                y: 7

                                width: 6
                                height: 1.5
                                radius: 0.75

                                rotation: -45
                                color: theme.textSecondary
                            }
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter

                            text: collapseButton.text

                            color: theme.textPrimary
                            font.pixelSize: theme.fBodyStrong
                            font.weight: Font.DemiBold
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                }

                Text {
                    visible: !root.logExpanded && root.logsPaused

                    text: "已暂停"
                    color: theme.textTertiary
                    font.pixelSize: theme.fCaption
                }

                PanelCombo {
                    id: levelCombo

                    visible: root.logExpanded

                    Layout.preferredWidth: root.width < 320 ? 72 : 82
                    Layout.minimumWidth: 68
                    Layout.preferredHeight: Math.min(30, theme.controlHeight)

                    model: root.levelLabels

                    currentIndex: Math.max(
                                      0,
                                      root.levelValues.indexOf(root.logLevel))

                    onActivated: function(index) {
                        root.setLogLevel(root.levelValues[index])
                    }

                    Accessible.name: "日志级别"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "筛选日志级别"
                }

                PanelButton {
                    id: pauseButton

                    visible: root.logExpanded

                    leftPadding: root.width < 320 ? 5 : 8
                    rightPadding: leftPadding

                    text: root.logsPaused ? "恢复" : "暂停"
                    accentText: root.logsPaused

                    onClicked: root.setLogsPaused(!root.logsPaused)

                    Accessible.name: root.logsPaused
                                     ? "恢复日志显示" : "暂停日志显示"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500

                    ToolTip.text: root.logsPaused
                                  ? "恢复日志显示"
                                  : "暂停日志显示，不取消处理任务"
                }

                PanelButton {
                    id: logMoreButton

                    implicitWidth: 30

                    leftPadding: 0
                    rightPadding: 0

                    text: "…"

                    Accessible.name: "更多日志命令"

                    onClicked: logMenu.popup(
                                   logMoreButton,
                                   0,
                                   logMoreButton.height)

                    Menu {
                        id: logMenu

                        MenuItem {
                            text: root.logExpanded
                                  ? "收起日志" : "展开日志"

                            onTriggered: root.toggleLogs()
                        }

                        MenuItem {
                            text: root.logsPaused
                                  ? "恢复日志显示" : "暂停日志显示"

                            onTriggered: root.setLogsPaused(!root.logsPaused)
                        }

                        MenuSeparator {}

                        MenuItem {
                            text: "定位最近错误"

                            enabled: logs.count > 0 || root.failed

                            onTriggered: root.revealLastError()
                        }

                        MenuItem {
                            text: "滚动到底部"
                            enabled: logs.count > 0

                            onTriggered: {
                                root.logExpanded = true
                                Qt.callLater(root.positionAtEnd)
                            }
                        }

                        MenuSeparator {}

                        MenuItem {
                            text: "打开日志目录"

                            onTriggered: root.openLogDirectoryRequested()
                        }
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 日志内容
        // --------------------------------------------------------

        Rectangle {
            id: logSurface

            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0
            Layout.minimumWidth: 0

            visible: root.logExpanded

            color: theme.surface
            clip: true

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1
                color: theme.borderSubtle
            }

            ListView {
                id: logView

                anchors.fill: parent

                anchors.leftMargin: root.panelInset
                anchors.rightMargin: 6
                anchors.topMargin: root.dense ? 6 : 9
                anchors.bottomMargin: 8

                clip: true

                model: logs
                currentIndex: -1

                spacing: root.dense ? 3 : 6

                boundsBehavior: Flickable.StopAtBounds

                Accessible.name: "处理日志内容"

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                delegate: Item {
                    id: logRow

                    required property int index
                    required property string stamp
                    required property string severity
                    required property string line

                    readonly property bool currentError:
                        logView.currentIndex === index
                        && severity === "error"

                    readonly property bool showStamp:
                        stamp.length > 0

                    width: Math.max(0, logView.width - 12)

                    height: Math.max(
                                stampText.implicitHeight,
                                messageText.implicitHeight)
                            + (currentError ? 8 : 2)

                    Rectangle {
                        anchors.fill: parent

                        visible: logRow.currentError

                        radius: theme.radiusCtl
                        color: theme.dangerBg
                    }

                    Text {
                        id: stampText

                        anchors.left: parent.left
                        anchors.top: parent.top

                        anchors.topMargin: logRow.currentError ? 4 : 1
                        anchors.leftMargin: logRow.currentError ? 4 : 0

                        width: logRow.showStamp
                               ? root.width < 320 ? 55 : 62
                               : 0

                        visible: logRow.showStamp

                        text: logRow.stamp
                        textFormat: Text.PlainText

                        color: theme.textTertiary

                        font.pixelSize: theme.fMono
                        font.family: "monospace"

                        elide: Text.ElideLeft
                        maximumLineCount: 1
                    }

                    Text {
                        id: messageText

                        anchors.left: stampText.right
                        anchors.right: parent.right
                        anchors.top: parent.top

                        anchors.leftMargin: logRow.showStamp
                                            ? root.width < 320 ? 6 : 9
                                            : 0

                        anchors.rightMargin: logRow.currentError ? 4 : 0
                        anchors.topMargin: logRow.currentError ? 4 : 1

                        text: logRow.line
                        textFormat: Text.PlainText

                        color: root.lineColor(logRow.severity)

                        font.pixelSize: theme.fCaption

                        font.weight: logRow.severity === "title"
                                     ? Font.DemiBold : Font.Normal

                        wrapMode: Text.WrapAnywhere
                    }

                    Accessible.role: Accessible.StaticText

                    Accessible.name:
                        logRow.stamp
                        + " "
                        + root.levelName(logRow.severity)
                        + " "
                        + logRow.line
                }
            }

            // 仅在存在筛选条件且没有匹配项时提示。
            // 空闲状态不再出现重复的“工作台已就绪”。
            Text {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right

                anchors.topMargin: 12
                anchors.leftMargin: root.panelInset
                anchors.rightMargin: root.panelInset

                visible: logs.count === 0 && root.logLevel !== "全部"

                text: "没有匹配当前级别的日志"

                color: theme.textTertiary
                font.pixelSize: theme.fCaption

                elide: Text.ElideRight
            }
        }

        // 水平模式收起日志后保留简洁工作区，不创建额外状态卡片。
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            visible: !root.logExpanded && !root.stacked
        }
    }
}
```

### 改了什么 / 接口保持

- 默认窗口调整为 1280×800，保留窗口几何恢复、分隔比例保存及重置布局。
- 移除品牌横幅、渐变装饰、呼吸徽章、空心进度环，采用 Fluent 双主题工作台。
- 实现 1040 / 900 两级响应式布局、工具条命令溢出、独立输出目录栏及底部操作栏。
- 文件区改为固定表头队列，保留多选、键盘导航、拖动排序、健康评分、撤销及最近目录。
- 任务区常驻分析引擎，运行时显示进度及统计；失败自动展开日志并定位错误。
- 主快捷键统一为 `Ctrl+Enter`，兼容 `Ctrl+Return`、`Ctrl+R`，保留原有其他快捷键。
- 保留 Motion、Effects、Toast、启动链、`Qt.exit(0)` 退出守卫及全部原有对话框接线。
- 未新增 `app.xxx` 接口；密度切换仅作用于当前窗口，文件总大小由 `sizeText` 估算。
- 项目标题及修改标识为本地工作区跟踪，非后端权威状态；异步项目操作结果仍需 bridge 提供确认信号才能精确同步。
- 当前任务内容使用现有 `phase/status`；未虚构独立当前文件、结果查看器或充放时段策略管理接口。
- 以上为完整静态重写版本，尚未在实际 PySide6 6.11 工程中执行 QML 加载及自动化测试。