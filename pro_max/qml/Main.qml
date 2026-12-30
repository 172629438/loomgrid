// REPLACE: pro_max/qml/Main.qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtQuick.Dialogs as Native
import "motion" as Fx
import "../../qml_kit"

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

    // 工作区环境光：极轻的纵向明暗过渡，给纸面/石墨底一点深度，不抢内容。
    background: Rectangle {
        gradient: Gradient {
            GradientStop { position: 0.0; color: theme.bgTop }
            GradientStop { position: 1.0; color: theme.bgBottom }
        }
    }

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
    // 真源是 bridge 的 density_mode（写盘，重启恢复；第 7 轮补）。
    readonly property int densityMode: app.densityMode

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

        // 跟随系统「减少动态效果」与设置里的界面动画开关。
        reduceMotion: !theme.motionOn
        enabled: app.settings.enable_particles !== false
        skipIntro: app.settings.skip_animation === true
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

    Binding {
        target: win.contentItem
        property: "scale"
        value: fx.animator.surfaceScale
    }

    // ------------------------------------------------------------
    // 本窗口共用的 Fluent 控件
    // ------------------------------------------------------------

    component WorkButton: Button {
        id: control

        property bool destructive: false
        property bool primary: false

        readonly property int motionDur: theme.motionOn
            ? (theme.motionHover || theme.dur1) : 0

        hoverEnabled: true
        focusPolicy: Qt.StrongFocus
        padding: 0

        leftPadding: primary ? 22 : flat ? 10 : 14
        rightPadding: leftPadding

        implicitHeight: primary ? theme.primaryHeight : theme.controlHeight
        implicitWidth: Math.ceil(contentItem.implicitWidth)
                       + leftPadding + rightPadding

        font.pixelSize: theme.fControl
        font.weight: primary ? Font.DemiBold : Font.Normal

        // 按压只改表面明度 + 文字下沉 1px；整按钮缩放会让 13px 文字发糊。

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled)
                    return control.flat ? theme.transparent : theme.disabledBg

                // 主按钮由下方渐变层绘制（上亮下暗）；这里只负责其余变体。
                if (control.primary)
                    return theme.transparent

                if (control.down)
                    return theme.surfacePressed

                if (control.hovered)
                    return control.destructive
                            ? theme.dangerBg : theme.surfaceHover

                return control.flat ? theme.transparent : theme.surfaceRaised
            }

            border.width: control.flat || control.primary ? 0 : 1

            border.color: control.destructive && control.enabled
                            ? theme.danger : control.hovered && control.enabled
                              ? theme.borderStrong : theme.border

            // 主按钮材质：竖向强调色渐变 + 悬停提亮/按下压暗覆层。
            Rectangle {
                anchors.fill: parent
                radius: theme.radiusCtl
                visible: control.enabled && control.primary
                gradient: Gradient {
                    GradientStop { position: 0.0; color: theme.accentTop }
                    GradientStop { position: 1.0; color: theme.accentBottom }
                }

                Rectangle {
                    anchors.fill: parent
                    radius: theme.radiusCtl
                    color: control.down ? theme.accentPressed : theme.accentHover
                    opacity: control.down ? theme.accentPressAlpha
                           : control.hovered ? theme.accentHoverAlpha : 0

                    Behavior on opacity {
                        NumberAnimation {
                            duration: control.motionDur
                            easing.type: Easing.OutCubic
                        }
                    }
                }
            }

            // 顶部 1px 高光：主按钮用强调色亮光，次按钮用极淡的刻线。
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: theme.radiusCtl
                anchors.rightMargin: theme.radiusCtl
                height: 1
                color: control.primary ? theme.accentEdge : theme.edgeLight
                visible: control.enabled && !control.flat && !control.destructive
                opacity: control.primary ? (control.down ? 0.35 : 0.9)
                        : (control.down ? 0.25 : 0.85)

                Behavior on opacity {
                    NumberAnimation { duration: control.motionDur }
                }
            }

            Rectangle {
                anchors.fill: parent
                anchors.margins: -4
                visible: opacity > 0.01
                opacity: control.enabled && control.visualFocus ? 1 : 0
                radius: theme.radiusCtl + 4
                color: theme.transparent
                border.width: theme.focusRingWidth
                border.color: theme.focus

                Behavior on opacity {
                    NumberAnimation {
                        duration: control.motionDur
                        easing.type: Easing.OutCubic
                    }
                }
            }

            Behavior on color {
                ColorAnimation { duration: control.motionDur }
            }

            Behavior on border.color {
                ColorAnimation { duration: control.motionDur }
            }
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

            // 按下时文字随按钮下沉 1px，松手回弹。
            transform: Translate {
                y: control.enabled && control.down ? theme.pressShift : 0

                Behavior on y {
                    NumberAnimation {
                        duration: control.motionDur
                        easing.type: Easing.OutCubic
                    }
                }
            }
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
        enabled: win.editable && app.capabilities.batch === true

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
            "Excel / CSV (*.xlsx *.xls *.xlsm *.xlsb *.csv)",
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

        LgMenu {
            title: "文件(&F)"

            LgMenuItem {
                action: addAction
                text: "添加文件…"
            }

            LgMenuItem {
                action: addFolderAction
                text: "添加文件夹…"
            }

            LgMenuItem { action: deleteAction }
            LgMenuItem { action: clearAction }
            LgMenuItem { action: undoAction }

            MenuSeparator {}

            LgMenuItem {
                action: loadAction
                text: "打开项目…"
            }

            LgMenuItem { action: saveAction }

            LgMenu {
                id: recentFilesMenu

                title: "最近文件"

                Instantiator {
                    model: app.recentFiles

                    delegate: LgMenuItem {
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

                LgMenuItem {
                    text: "（无最近文件）"
                    enabled: false
                    visible: app.recentFiles.length === 0
                    height: visible ? implicitHeight : 0
                }
            }

            LgMenuItem {
                text: "导入配置…"
                enabled: win.editable

                onTriggered: win.openDocument("importConfig")
            }

            LgMenuItem {
                text: "导出配置…"
                enabled: win.editable

                onTriggered: win.openDocument("exportConfig")
            }

            MenuSeparator {}

            LgMenuItem {
                action: browseOutputAction
                text: "设置输出目录…"
            }

            LgMenuItem { action: openOutputAction }

            MenuSeparator {}

            LgMenuItem { action: exitAction }
        }

        LgMenu {
            title: "视图(&V)"

            LgMenuItem {
                text: "处理日志"
                checkable: true
                checked: monitor.logExpanded

                onTriggered: monitor.logExpanded = checked
            }

            LgMenu {
                title: "主题"

                LgMenuItem {
                    text: "跟随系统"
                    enabled: !win.modalOpen

                    onTriggered: app.followSystemTheme()
                }

                MenuSeparator {}

                LgMenuItem {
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

                LgMenuItem {
                    action: themeAction
                }

                MenuSeparator {}

                LgMenu {
                    title: "配色"

                    LgMenuItem {
                        text: "曜石黄铜"
                        checkable: true
                        autoExclusive: true
                        checked: app.paletteName === "obsidian"
                        enabled: !win.modalOpen
                        onTriggered: app.setPalette("obsidian")
                    }

                    LgMenuItem {
                        text: "墨玉青"
                        checkable: true
                        autoExclusive: true
                        checked: app.paletteName === "jade"
                        enabled: !win.modalOpen
                        onTriggered: app.setPalette("jade")
                    }

                    LgMenuItem {
                        text: "赤铜岩"
                        checkable: true
                        autoExclusive: true
                        checked: app.paletteName === "copper"
                        enabled: !win.modalOpen
                        onTriggered: app.setPalette("copper")
                    }

                    LgMenuItem {
                        text: "冷钢蓝"
                        checkable: true
                        autoExclusive: true
                        checked: app.paletteName === "steel"
                        enabled: !win.modalOpen
                        onTriggered: app.setPalette("steel")
                    }
                }
            }

            LgMenu {
                title: "界面密度"

                LgMenuItem {
                    text: "跟随设计系统"
                    checkable: true
                    checked: win.densityMode === -1

                    onTriggered: app.setDensityMode(-1)
                }

                LgMenuItem {
                    text: "标准"
                    checkable: true
                    checked: win.densityMode === 0

                    onTriggered: app.setDensityMode(0)
                }

                LgMenuItem {
                    text: "紧凑"
                    checkable: true
                    checked: win.densityMode === 1

                    onTriggered: app.setDensityMode(1)
                }
            }

            MenuSeparator {}

            LgMenuItem {
                text: "重置窗口布局"
                enabled: !win.modalOpen

                onTriggered: win.resetWorkspaceLayout()
            }
        }

        LgMenu {
            title: "工具(&T)"

            LgMenuItem {
                action: simulationAction
                text: "负荷模拟…"
            }

            LgMenuItem {
                action: healthAction
                text: "健康评分…"
            }

            LgMenuItem {
                action: batchAction
                text: "批量处理项目…"
                visible: app.capabilities.batch === true
            }

            MenuSeparator {}

            LgMenuItem { action: dependenciesAction }

            MenuSeparator {}

            LgMenuItem {
                action: settingsAction
                text: "设置…"
            }
        }

        LgMenu {
            title: "储能分析(&A)"

            LgMenu {
                title: "专业分析"

                LgMenuItem {
                    text: "储能诊断…"
                    enabled: win.editable

                    onTriggered: app.invokeTool("diagnosis", {})
                }

                LgMenuItem {
                    text: "经济测算…"
                    enabled: win.editable

                    onTriggered: app.invokeTool("economics", {})
                }

                LgMenuItem {
                    text: "参数优化…"
                    enabled: win.editable

                    onTriggered: app.invokeTool("optimization", {})
                }
            }

            MenuSeparator {}

            LgMenu {
                title: "分析引擎"

                LgMenuItem {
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

                LgMenuItem {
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

        LgMenu {
            title: "帮助(&H)"

            LgMenuItem {
                text: "快速入门"
                enabled: !win.modalOpen

                onTriggered: dialogs.openTour()
            }

            LgMenuItem { action: manualAction }

            LgMenuItem {
                text: "快捷键说明"
                enabled: !win.modalOpen

                onTriggered: dialogs.openShortcuts()
            }

            MenuSeparator {}

            LgMenuItem {
                text: "查看日志"
                enabled: !win.modalOpen

                onTriggered: app.openLogDirectory()
            }

            MenuSeparator {}

            LgMenuItem {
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

                LgMenu {
                    id: moreMenu

                    LgMenuItem {
                        action: addFolderAction
                        text: "添加文件夹…"
                    }

                    LgMenuItem {
                        action: deleteAction
                        visible: !commandRow.showFileCommands
                        height: visible ? implicitHeight : 0
                    }

                    LgMenuItem {
                        action: clearAction
                        visible: !commandRow.showFileCommands
                        height: visible ? implicitHeight : 0
                    }

                    LgMenuItem { action: undoAction }

                    MenuSeparator {}

                    LgMenuItem {
                        action: loadAction
                        text: "打开项目…"
                        visible: !commandRow.showProjectCommands
                        height: visible ? implicitHeight : 0
                    }

                    LgMenuItem {
                        action: saveAction
                        visible: !commandRow.showProjectCommands
                        height: visible ? implicitHeight : 0
                    }

                    LgMenuItem {
                        action: simulationAction
                        text: "负荷模拟…"
                        visible: !commandRow.showAnalysisCommands
                        height: visible ? implicitHeight : 0
                    }

                    LgMenuItem {
                        action: healthAction
                        text: "健康评分…"
                        visible: !commandRow.showAnalysisCommands
                        height: visible ? implicitHeight : 0
                    }

                    LgMenuItem {
                        action: batchAction
                        text: "批量处理项目…"
                        visible: app.capabilities.batch === true
                    }

                    MenuSeparator {}

                    LgMenuItem { action: dependenciesAction }

                    LgMenuItem {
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
        id: workspaceRoot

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

                LgTextField {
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

                    LgMenu {
                        id: recentOutputMenu

                        Instantiator {
                            model: filePanel.recentDirs

                            delegate: LgMenuItem {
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

                LgCheck {
                    id: quickModeBox

                    text: "快速模式"
                    checked: filePanel.quickMode
                    enabled: win.editable

                    hoverEnabled: true
                    font.pixelSize: theme.fControl

                    // A5.1：复选框可见方框 16/18
                    indicator.width: theme.checkBoxSize
                    indicator.height: theme.checkBoxSize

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
        backdropSource: workspaceRoot
    }

    RunDialogs {
        id: runDialogs
        backdropSource: workspaceRoot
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
