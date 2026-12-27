### 文件: pro/qml/Main.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import QtCore as Core
import "strategy"

ApplicationWindow {
    id: win

    width: 1120
    height: 760
    minimumWidth: 960
    minimumHeight: 600
    visible: true

    title: "LoomGrid Pro — 负荷曲线批量生成"
    color: theme.bg

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.alternateBase: theme.surfaceSubtle
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.border
    palette.light: theme.borderSubtle
    palette.dark: theme.borderStrong
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary
    palette.accent: theme.accent

    font.pixelSize: theme.fControl

    // 显式桥接 context property，避免子组件同名属性遮蔽。
    readonly property var toolsBridge: tools

    readonly property bool running: app.busy
    readonly property bool scanning: app.input.scanning
    readonly property bool editable: !running && !scanning
    readonly property bool hasFiles: app.files.length > 0
    readonly property bool canStart: editable && hasFiles

    readonly property int fileCount: filePanel.rows.length
    readonly property int selectedCount: filePanel.selectedPaths.length

    readonly property bool progressKnown: app.progressMax > 0

    readonly property real progressRatio: {
        if (!progressKnown)
            return 0

        return Math.max(
            0,
            Math.min(1, app.progress / app.progressMax)
        )
    }

    readonly property string progressText:
        progressKnown
        ? Math.round(progressRatio * 100) + "%"
        : ""

    // -1 表示沿用设计系统提供的默认密度。
    property int densityOverride: -1

    readonly property bool compactMode:
        densityOverride < 0
        ? theme.compact
        : densityOverride === 1

    property bool logExpanded: false

    readonly property int logBodyHeight:
        Math.max(
            120,
            Math.min(180, Math.round(height * 0.23))
        )

    property string transientStatus: ""
    property string lastError: ""

    // 仅保存真实生成通知返回的数据，不从日志推断处理结果。
    property var generationResult: null

    property bool cancellationRequested: false
    property int taskSerial: 0

    readonly property string queueSignature: {
        const paths = []

        for (let i = 0; i < filePanel.rows.length; ++i)
            paths.push(filePanel.rows[i].path)

        return JSON.stringify(paths)
    }

    readonly property bool hasGenerationResult:
        generationResult !== null
        && generationResult.signature === queueSignature

    readonly property string statusText: {
        if (scanning)
            return "正在读取文件信息…"

        if (running && cancellationRequested)
            return "正在取消处理…"

        if (running)
            return app.status || "正在处理"

        if (transientStatus.length > 0)
            return transientStatus

        return app.status || "就绪"
    }

    readonly property string fileSummary: {
        let text = fileCount > 0
                   ? "共 " + fileCount + " 个文件"
                   : "0 个文件"

        if (fileCount > 0 && filePanel.stats.size_text)
            text += "  ·  " + filePanel.stats.size_text

        if (filePanel.stats.unknown)
            text += "  ·  " + filePanel.stats.unknown + " 个大小未知"

        return text + "  ·  已选 " + selectedCount + " 个"
    }

    Core.Settings {
        id: workspaceSettings

        category: "Pro/MainWorkspace"

        property bool logOpen: false
        property int density: -1
    }

    Timer {
        id: statusTimer

        interval: 5000
        repeat: false

        onTriggered: win.transientStatus = ""
    }

    onWidthChanged: {
        // 窄窗自动收起日志，仍允许用户手动重新展开。
        if (width < 1000)
            logExpanded = false
    }

    onRunningChanged: {
        cancellationRequested = false

        if (running) {
            ++taskSerial
            generationResult = null
            transientStatus = ""
            statusTimer.stop()
        }
    }

    function showStatus(message) {
        transientStatus = String(message || "")

        if (transientStatus.length > 0)
            statusTimer.restart()
        else
            statusTimer.stop()
    }

    function setLogExpanded(expanded) {
        logExpanded = expanded
        workspaceSettings.logOpen = expanded

        if (expanded)
            Qt.callLater(scrollLogToEnd)
    }

    function toggleLog() {
        setLogExpanded(!logExpanded)
    }

    function scrollLogToEnd() {
        if (logExpanded && logArea.count > 0)
            logArea.positionViewAtEnd()
    }

    function setCompactMode(compact) {
        densityOverride = compact ? 1 : 0
        workspaceSettings.density = densityOverride
    }

    function resetLayout() {
        if (visibility === Window.Maximized
                || visibility === Window.FullScreen) {
            showNormal()
        }

        width = 1120
        height = 760

        densityOverride = -1
        workspaceSettings.density = -1

        setLogExpanded(false)

        filePanel.resetColumns()

        showStatus("已重置窗口布局")
    }

    function requestAddFiles() {
        if (editable)
            fileDialog.open()
    }

    function requestAddFolder() {
        if (editable)
            folderDialog.open()
    }

    function startProcessing() {
        if (!canStart)
            return

        lastError = ""
        generationResult = null

        app.start()
    }

    function retryFailed() {
        if (!editable || !app.canRetryFailed)
            return

        lastError = ""
        generationResult = null

        app.retryFailed()
    }

    function requestCancel() {
        if (!running || cancellationRequested || notices.active)
            return

        const serial = taskSerial

        notices.question(
            "取消处理",
            "确定取消当前处理任务？\n已经完成的输出文件将保留。",
            function(accepted) {
                if (!accepted
                        || !win.running
                        || win.taskSerial !== serial
                        || win.cancellationRequested) {
                    return
                }

                win.cancellationRequested = true
                app.cancel()
            }
        )
    }

    function showManual() {
        notices.information(
            "使用手册",
            "添加文件\n"
            + "点击工具栏中的「添加文件」，或将 Excel、CSV 文件及文件夹拖入文件区。\n\n"
            + "检查文件\n"
            + "单击选择文件，按住 Ctrl 可多选，按住 Shift 可连续选择。"
            + "双击文件可打开所在位置，右键可查看完整路径和文件详情。\n\n"
            + "开始处理\n"
            + "点击「开始处理」，根据提示完成字段映射、预览及导出确认。\n\n"
            + "快速模式\n"
            + "启用后跳过预览设置，但仍需确认生成。\n\n"
            + "查看结果\n"
            + "生成完成后可打开输出目录。处理过程及错误信息可在「处理日志」中查看。"
        )
    }

    function showShortcuts() {
        notices.information(
            "快捷键说明",
            "Ctrl+O          添加文件\n"
            + "Ctrl+A          全选文件\n"
            + "Del               移除选中\n"
            + "Backspace    移除选中（文件列表内）\n"
            + "Ctrl+Enter    开始处理\n"
            + "F5                开始处理（兼容快捷键）\n"
            + "Ctrl+L          展开或收起处理日志\n"
            + "Ctrl+T          切换浅色与深色主题\n"
            + "Esc              取消运行任务 / 取消文件选择\n"
            + "F1                使用手册\n"
            + "Alt+F4          退出\n"
            + "Ctrl+Q          退出（兼容快捷键）"
        )
    }

    function showGenerationResult() {
        if (!hasGenerationResult)
            return

        notices.information(
            "处理结果",
            generationResult.message
            + (
                generationResult.directory
                ? "\n\n输出目录：\n" + generationResult.directory
                : ""
            )
        )
    }

    function openResultDirectory() {
        if (hasGenerationResult && generationResult.directory)
            toolsBridge.openDirectory(generationResult.directory)
        else
            toolsBridge.openOutput()
    }

    Component.onCompleted: {
        densityOverride = workspaceSettings.density
        logExpanded = width >= 1000 && workspaceSettings.logOpen

        app.enableUiDialogs()
    }

    // ============================================================
    // 菜单栏
    // ============================================================

    menuBar: MainMenuBar {
        id: mainMenu

        tools: win.toolsBridge

        editable: win.editable
        hasFiles: win.hasFiles
        hasSelection: win.selectedCount > 0
        canStart: win.canStart

        darkMode: app.themeName === "deep"
        compactMode: win.compactMode
        logExpanded: win.logExpanded

        onAddRequested: win.requestAddFiles()
        onAddFolderRequested: win.requestAddFolder()

        onRemoveRequested: filePanel.removeSelection()
        onClearRequested: filePanel.requestClear()
        onSelectAllRequested: filePanel.selectAll()

        onStartRequested: win.startProcessing()

        onToggleThemeRequested: app.toggleTheme()
        onToggleLogRequested: win.toggleLog()

        onDensityRequested: function(compact) {
            win.setCompactMode(compact)
        }

        onResetLayoutRequested: win.resetLayout()

        onStrategyRequested: strategyManager.openManager()

        onManualRequested: win.showManual()
        onShortcutsRequested: win.showShortcuts()

        onExitRequested: win.close()
    }

    Shortcut {
        sequence: "Esc"
        context: Qt.WindowShortcut

        enabled: win.running
                 && !win.cancellationRequested
                 && !notices.active
                 && win.active

        onActivated: win.requestCancel()
    }

    // ============================================================
    // 文件命令工具条
    // ============================================================

    header: Rectangle {
        id: commandBar

        implicitHeight: win.compactMode ? 40 : theme.toolbarHeight
        height: implicitHeight

        color: theme.surface

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1
            color: theme.borderSubtle
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: theme.sp3
            anchors.rightMargin: theme.sp4

            spacing: theme.sp1

            ToolButton {
                id: addCommand

                text: "添加文件..."
                enabled: win.editable

                implicitHeight: theme.controlHeight
                implicitWidth: addContent.implicitWidth + 20

                leftPadding: 10
                rightPadding: 10
                topPadding: 0
                bottomPadding: 0

                Accessible.name: "添加文件"

                contentItem: RowLayout {
                    id: addContent

                    spacing: theme.sp2

                    Item {
                        Layout.preferredWidth: 16
                        Layout.preferredHeight: 16

                        Rectangle {
                            anchors.centerIn: parent

                            width: 14
                            height: 2
                            radius: 1

                            color: addCommand.enabled
                                   ? theme.accent
                                   : theme.textDisabled
                        }

                        Rectangle {
                            anchors.centerIn: parent

                            width: 2
                            height: 14
                            radius: 1

                            color: addCommand.enabled
                                   ? theme.accent
                                   : theme.textDisabled
                        }
                    }

                    Text {
                        text: addCommand.text

                        color: addCommand.enabled
                               ? theme.textPrimary
                               : theme.textDisabled

                        font.pixelSize: theme.fControl

                        verticalAlignment: Text.AlignVCenter
                    }
                }

                background: Rectangle {
                    radius: theme.radiusCtl

                    color: !addCommand.enabled
                           ? theme.transparent
                           : addCommand.down
                             ? theme.surfacePressed
                             : addCommand.hovered
                               ? theme.surfaceHover
                               : theme.transparent

                    border.width: addCommand.visualFocus ? 2 : 0
                    border.color: theme.focus
                }

                ToolTip.visible: hovered
                ToolTip.delay: 700
                ToolTip.text: "添加文件 (Ctrl+O)"

                onClicked: win.requestAddFiles()
            }

            LgBtn {
                text: "移除选中"
                variant: "ghost"

                enabled: win.editable && win.selectedCount > 0

                onClicked: filePanel.removeSelection()
            }

            LgBtn {
                text: "清空列表"
                variant: "ghost"

                enabled: win.editable && win.hasFiles

                onClicked: filePanel.requestClear()
            }

            Rectangle {
                Layout.preferredWidth: 1
                Layout.preferredHeight: 20
                Layout.leftMargin: theme.sp2
                Layout.rightMargin: theme.sp2

                color: theme.border
            }

            LgBtn {
                text: "打开输出目录"
                variant: "ghost"

                onClicked: win.toolsBridge.openOutput()
            }

            Item {
                Layout.fillWidth: true
            }
        }
    }

    // ============================================================
    // 日志及通知模型
    // ============================================================

    MainLogModel {
        id: logModel

        maximumBlockCount: 2000

        onAppended: {
            if (win.logExpanded)
                Qt.callLater(win.scrollLogToEnd)
        }
    }

    MainNoticeQueue {
        id: notices

        tools: win.toolsBridge
    }

    Connections {
        target: notices

        function onLogRequested(message) {
            logModel.appendMessage(message)
        }

        function onStatusRequested(message) {
            win.showStatus(message)
        }

        function onErrorReported(title, message) {
            const text = title
                         ? title + "：" + message
                         : message

            win.lastError = text

            logModel.appendError(text)
        }

        function onDisplayRequested() {
            const item = notices.current

            if (item && item.kind === "generation") {
                win.generationResult = {
                    message: String(item.message || "生成完成"),
                    directory: item.directory || "",
                    report: item.report || "",
                    signature: win.queueSignature
                }

                win.showStatus(
                    app.canRetryFailed
                    ? "处理完成，部分文件失败"
                    : "生成完成"
                )
            }

            noticeDialog.open()
        }

        function onCurrentChanged() {
            if (notices.current === null)
                noticeDialog.close()
        }

        function onCloseRequested() {
            win.close()
        }
    }

    // ============================================================
    // 主工作区：文件队列 / 任务操作 / 可折叠日志
    // ============================================================

    ColumnLayout {
        id: workspace

        anchors.fill: parent
        spacing: 0

        FileListPanel {
            id: filePanel

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 180

            Layout.leftMargin: theme.sp4
            Layout.rightMargin: theme.sp4
            Layout.topMargin: theme.sp3

            compactMode: win.compactMode
            errorMessage: win.lastError

            queueStatus: win.running
                         ? "批次处理中"
                         : win.hasGenerationResult
                           ? "见处理结果"
                           : "待处理"

            onAddRequested: win.requestAddFiles()
            onAddFolderRequested: win.requestAddFolder()

            onDismissErrorRequested: win.lastError = ""

            onErrorDetailsRequested: {
                notices.information(
                    "错误详情",
                    win.lastError
                )
            }
        }

        // --------------------------------------------------------
        // 任务操作栏
        // --------------------------------------------------------

        Item {
            id: taskBar

            Layout.fillWidth: true
            Layout.preferredHeight: 56

            RowLayout {
                id: idleActions

                anchors.fill: parent
                anchors.leftMargin: theme.sp4
                anchors.rightMargin: theme.sp4

                spacing: theme.sp3

                visible: !win.running

                CheckBox {
                    id: quickModeCheck

                    text: "快速模式"

                    enabled: win.editable
                    checked: win.toolsBridge.quickMode

                    implicitHeight: theme.controlHeight

                    font.pixelSize: theme.fControl

                    leftPadding: 0
                    rightPadding: 0

                    onToggled: {
                        win.toolsBridge.setQuickMode(checked)
                    }

                    ToolTip.visible: hovered
                    ToolTip.delay: 700
                    ToolTip.text: "跳过预览设置，仍需确认生成"
                }

                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: !win.hasGenerationResult

                    text: "跳过预览，仍需确认生成"

                    color: theme.textSecondary
                    font.pixelSize: theme.fControl

                    elide: Text.ElideRight
                }

                Text {
                    id: resultSummary

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: win.hasGenerationResult

                    text: win.hasGenerationResult
                          ? win.generationResult.message
                            .replace(/[\r\n]+/g, " ")
                          : ""

                    textFormat: Text.PlainText

                    color: app.canRetryFailed
                           ? theme.warn
                           : theme.ok

                    font.pixelSize: theme.fControl

                    elide: Text.ElideRight
                    maximumLineCount: 1

                    HoverHandler {
                        id: resultHover
                    }

                    ToolTip.visible: resultHover.hovered
                                     && resultSummary.truncated

                    ToolTip.delay: 500
                    ToolTip.text: resultSummary.text
                }

                LgBtn {
                    visible: win.hasGenerationResult

                    text: "查看结果"
                    variant: "ghost"

                    onClicked: win.showGenerationResult()
                }

                LgBtn {
                    visible: win.hasGenerationResult
                             && app.canRetryFailed

                    text: "重试失败项"
                    variant: "secondary"

                    enabled: win.editable

                    onClicked: win.retryFailed()
                }

                LgBtn {
                    visible: win.hasGenerationResult
                             && !app.canRetryFailed

                    text: "打开输出目录"
                    variant: "secondary"

                    onClicked: win.openResultDirectory()
                }

                LgBtn {
                    id: startButton

                    Layout.preferredWidth: 116
                    Layout.preferredHeight: theme.primaryHeight

                    text: "开始处理"
                    variant: "primary"
                    size: "lg"

                    enabled: win.canStart

                    onClicked: win.startProcessing()
                }
            }

            ColumnLayout {
                id: runningActions

                anchors.fill: parent
                anchors.leftMargin: theme.sp4
                anchors.rightMargin: theme.sp4
                anchors.topMargin: theme.sp1
                anchors.bottomMargin: theme.sp2

                spacing: theme.sp1

                visible: win.running

                RowLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    spacing: theme.sp3

                    Text {
                        text: win.cancellationRequested
                              ? "正在取消处理…"
                              : "正在处理"

                        color: theme.textPrimary

                        font.pixelSize: theme.fBodyStrong
                        font.weight: Font.DemiBold
                    }

                    Text {
                        visible: win.progressKnown

                        text: app.progress + " / " + app.progressMax

                        color: theme.textSecondary
                        font.pixelSize: theme.fControl
                    }

                    Text {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: app.status || ""

                        textFormat: Text.PlainText

                        color: theme.textSecondary
                        font.pixelSize: theme.fControl

                        elide: Text.ElideMiddle
                    }

                    Text {
                        visible: win.progressKnown

                        text: win.progressText

                        color: theme.textPrimary

                        font.pixelSize: theme.fControl
                        font.weight: Font.DemiBold
                    }

                    LgBtn {
                        visible: !win.cancellationRequested

                        text: "取消处理"
                        variant: "secondary"

                        onClicked: win.requestCancel()
                    }
                }

                Rectangle {
                    id: progressTrack

                    Layout.fillWidth: true
                    Layout.preferredHeight: 4

                    color: theme.borderSubtle
                    radius: 2

                    clip: true

                    Rectangle {
                        visible: win.progressKnown

                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        width: parent.width * win.progressRatio

                        radius: 2
                        color: theme.accent
                    }

                    Rectangle {
                        id: indeterminateIndicator

                        visible: !win.progressKnown

                        width: Math.max(48, progressTrack.width * 0.22)
                        height: progressTrack.height

                        radius: 2
                        color: theme.accent

                        NumberAnimation on x {
                            running: win.running && !win.progressKnown

                            from: -indeterminateIndicator.width
                            to: progressTrack.width

                            duration: 1300
                            loops: Animation.Infinite

                            easing.type: Easing.InOutQuad
                        }
                    }
                }
            }
        }

        // --------------------------------------------------------
        // 日志折叠栏
        // --------------------------------------------------------

        Button {
            id: logToggle

            Layout.fillWidth: true
            Layout.preferredHeight: 36

            text: "处理日志"

            leftPadding: theme.sp4
            rightPadding: theme.sp4
            topPadding: 0
            bottomPadding: 0

            Accessible.name: win.logExpanded ? "收起日志" : "展开日志"

            background: Rectangle {
                color: logToggle.down
                       ? theme.surfacePressed
                       : logToggle.hovered
                         ? theme.surfaceHover
                         : theme.surface

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top

                    height: 1
                    color: theme.border
                }

                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 2

                    visible: logToggle.visualFocus

                    color: theme.transparent
                    border.width: 1
                    border.color: theme.focus
                }
            }

            contentItem: RowLayout {
                spacing: theme.sp2

                Text {
                    Layout.preferredWidth: 14

                    text: "›"

                    color: theme.textSecondary

                    font.pixelSize: 20

                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter

                    rotation: win.logExpanded ? 90 : 0
                }

                Text {
                    text: "处理日志"

                    color: theme.textPrimary

                    font.pixelSize: theme.fControl
                    font.weight: Font.DemiBold
                }

                Text {
                    visible: logModel.count > 0

                    text: logModel.count + " 条"

                    color: theme.textTertiary

                    font.pixelSize: theme.fCaption
                }

                Item {
                    Layout.fillWidth: true
                }

                Text {
                    text: logModel.errorCount + " 条错误"

                    color: logModel.errorCount > 0
                           ? theme.danger
                           : theme.textSecondary

                    font.pixelSize: theme.fCaption
                }
            }

            ToolTip.visible: hovered
            ToolTip.delay: 700

            ToolTip.text: (
                win.logExpanded ? "收起日志" : "展开日志"
            ) + " (Ctrl+L)"

            onClicked: win.toggleLog()
        }

        Rectangle {
            id: logPanel

            Layout.fillWidth: true
            Layout.preferredHeight: win.logBodyHeight

            visible: win.logExpanded

            color: theme.surfaceSubtle

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1
                color: theme.borderSubtle
            }

            ListView {
                id: logArea

                anchors.fill: parent
                anchors.leftMargin: theme.sp4
                anchors.rightMargin: theme.sp2
                anchors.topMargin: theme.sp2
                anchors.bottomMargin: theme.sp2

                clip: true

                model: logModel

                boundsBehavior: Flickable.StopAtBounds
                spacing: 2

                ScrollBar.vertical: ScrollBar {}

                delegate: Text {
                    required property string line
                    required property bool errorLine

                    width: Math.max(0, logArea.width - 16)

                    text: line
                    textFormat: Text.PlainText

                    color: errorLine
                           ? theme.danger
                           : theme.textSecondary

                    font.pixelSize: theme.fMono

                    wrapMode: Text.WrapAnywhere
                }
            }

            Text {
                anchors.centerIn: parent

                visible: logModel.count === 0

                text: "暂无处理日志"

                color: theme.textTertiary
                font.pixelSize: theme.fControl
            }
        }
    }

    // ============================================================
    // 状态栏
    // ============================================================

    footer: Rectangle {
        id: statusBar

        implicitHeight: theme.statusBarHeight
        height: implicitHeight

        color: theme.surfaceSubtle

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top

            height: 1
            color: theme.border
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: theme.sp4
            anchors.rightMargin: theme.sp4

            spacing: theme.sp4

            Text {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: win.statusText
                textFormat: Text.PlainText

                color: win.running || win.scanning
                       ? theme.accent
                       : theme.textSecondary

                font.pixelSize: theme.fStatus

                elide: Text.ElideRight
            }

            Text {
                text: win.fileSummary
                textFormat: Text.PlainText

                color: theme.textSecondary
                font.pixelSize: theme.fStatus
            }
        }
    }

    // ============================================================
    // 文件与文件夹选择
    // ============================================================

    NativeDialogs.FileDialog {
        id: fileDialog

        title: "选择负荷数据文件"

        fileMode: NativeDialogs.FileDialog.OpenFiles

        nameFilters: [
            "Excel / CSV (*.xlsx *.xls *.xlsm *.xlsb *.csv)",
            "Excel 文件 (*.xlsx *.xls *.xlsm *.xlsb)",
            "CSV 文件 (*.csv)",
            "所有文件 (*)"
        ]

        onAccepted: {
            if (!win.editable || selectedFiles.length === 0)
                return

            win.lastError = ""

            app.addFiles(selectedFiles)
        }
    }

    NativeDialogs.FolderDialog {
        id: folderDialog

        title: "选择负荷数据文件夹"

        onAccepted: {
            if (!win.editable)
                return

            const urls = [selectedFolder]

            // 复用现有文件夹拖放链路，不新增后台方法。
            if (!app.input.canDrop(urls)) {
                notices.warning(
                    "无法添加文件夹",
                    "所选文件夹无法读取，或不包含支持的数据文件。"
                )

                return
            }

            win.lastError = ""

            app.input.dropFiles(urls)
        }
    }

    // ============================================================
    // 通知与确认对话框
    // ============================================================

    Dialog {
        id: noticeDialog

        property var item: notices.current

        readonly property bool generation:
            !!item && item.kind === "generation"

        readonly property bool question:
            !!item && item.kind === "question"

        readonly property bool errorNotice:
            !!item && item.kind === "error"

        parent: Overlay.overlay

        modal: true

        anchors.centerIn: parent

        width: Math.min(560, win.width - 48)

        closePolicy: Popup.NoAutoClose

        title: item ? (item.title || "提示") : "提示"

        padding: theme.sp4

        background: Rectangle {
            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: theme.sp4

            ScrollView {
                id: noticeScroll

                Layout.fillWidth: true

                Layout.preferredHeight: Math.max(
                    48,
                    Math.min(
                        320,
                        noticeMessage.contentHeight + 12
                    )
                )

                clip: true

                contentWidth: availableWidth

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                TextArea {
                    id: noticeMessage

                    text: noticeDialog.item
                          ? (noticeDialog.item.message || "")
                          : ""

                    textFormat: TextEdit.PlainText

                    color: noticeDialog.errorNotice
                           ? theme.danger
                           : theme.textPrimary

                    font.pixelSize: theme.fBody

                    readOnly: true
                    selectByMouse: true

                    wrapMode: TextEdit.Wrap

                    padding: 0
                    background: null
                }
            }

            Flow {
                Layout.fillWidth: true
                Layout.preferredHeight: childrenRect.height

                spacing: theme.sp2

                LgBtn {
                    visible: noticeDialog.generation
                             && !!noticeDialog.item.directory

                    text: "打开输出目录"
                    variant: "primary"

                    onClicked: notices.resolve("openDirectory")
                }

                LgBtn {
                    visible: noticeDialog.generation
                             && !!noticeDialog.item.directory

                    text: "复制路径"
                    variant: "secondary"

                    onClicked: notices.resolve("copyDirectory")
                }

                LgBtn {
                    visible: noticeDialog.generation
                             && !!noticeDialog.item.report

                    text: "打开报告"
                    variant: "secondary"

                    onClicked: notices.resolve("openReport")
                }

                LgBtn {
                    visible: noticeDialog.generation
                             && app.canRetryFailed

                    text: "重试失败项"
                    variant: "secondary"

                    enabled: win.editable

                    onClicked: {
                        notices.resolve("close")
                        win.retryFailed()
                    }
                }

                LgBtn {
                    visible: noticeDialog.generation
                             && !!noticeDialog.item.canReturn

                    text: "返回预览"
                    variant: "secondary"

                    onClicked: notices.resolve("returnPreview")
                }

                LgBtn {
                    visible: noticeDialog.errorNotice
                             || (
                                 noticeDialog.generation
                                 && app.canRetryFailed
                             )

                    text: "复制错误信息"
                    variant: "secondary"

                    onClicked: {
                        noticeMessage.selectAll()
                        noticeMessage.copy()
                        noticeMessage.deselect()

                        win.showStatus("已复制错误信息")
                    }
                }

                LgBtn {
                    visible: noticeDialog.question

                    text: "确认"
                    variant: "primary"

                    onClicked: notices.resolve("yes")
                }

                LgBtn {
                    visible: noticeDialog.question

                    text: "取消"
                    variant: "secondary"

                    onClicked: notices.resolve("no")
                }

                LgBtn {
                    visible: !!noticeDialog.item
                             && !noticeDialog.question

                    text: "关闭"

                    variant: noticeDialog.generation
                             ? "secondary"
                             : "primary"

                    onClicked: notices.resolve("close")
                }
            }
        }
    }

    // ============================================================
    // 时段策略管理：入口仅在工具菜单
    // ============================================================

    StrategyManager {
        id: strategyManager

        transientParent: win
    }

    Connections {
        target: app.strategy

        function onStrategySelected(province) {
            logModel.appendMessage(
                "已选择时段策略：" + province
            )
        }

        function onStrategySaved(province) {
            logModel.appendMessage(
                "已保存时段策略：" + province
            )
        }
    }

    // ============================================================
    // 现有业务流程接线
    // ============================================================

    Connections {
        target: app

        function onLogLine(line) {
            logModel.appendMessage(line)
        }

        function onDialogRequested(token, kind, payload) {
            if (kind === "preview") {
                if (payload && payload.resume_preview === true) {
                    // 返回预览时复用保留的预览会话，并重新绑定 token。
                    if (app.preview.resumeFor(
                            token,
                            payload.highlight_flags || {}
                        )) {
                        previewDlg.closingInternally = false

                        previewDlg.show()
                        previewDlg.raise()
                        previewDlg.requestActivate()
                    } else {
                        app.cancelDialog(token)
                    }
                } else {
                    previewDlg.openFor(token, payload)
                }
            } else if (kind === "export_confirm") {
                exportDlg.openFor(token, payload)
            } else if (kind === "mapping") {
                mappingDlg.openFor(token, payload)
            }
        }
    }

    PreviewDialog {
        id: previewDlg

        transientParent: win
    }

    ExportConfirmDialog {
        id: exportDlg

        objectName: "exportConfirmDlg"

        transientParent: win

        uiTheme: theme
        api: exportConfirm
        controller: app

        onCompleted: function(returnedToPreview) {
            if (!returnedToPreview)
                app.preview.releaseRetained()
        }
    }

    MappingDialog {
        id: mappingDlg
    }

    // 整个客户内容区只保留一个 DropArea。
    // 拖入反馈绘制在文件工作区，而不是全窗黑色遮罩。
    DropOverlay {
        id: windowDropOverlay

        anchors.fill: parent

        accepting: win.editable && !notices.active

        highlightTarget: filePanel

        onImportStarted: win.lastError = ""
    }
}
```

### 文件: pro/qml/MainMenuBar.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs as NativeDialogs

MenuBar {
    id: root

    required property var tools

    required property bool editable
    required property bool hasFiles
    required property bool hasSelection
    required property bool canStart

    required property bool darkMode
    required property bool compactMode
    required property bool logExpanded

    signal addRequested()
    signal addFolderRequested()
    signal removeRequested()
    signal clearRequested()
    signal selectAllRequested()

    signal startRequested()

    signal toggleThemeRequested()
    signal toggleLogRequested()
    signal densityRequested(bool compact)
    signal resetLayoutRequested()

    signal strategyRequested()

    signal manualRequested()
    signal shortcutsRequested()

    signal exitRequested()

    implicitHeight: theme.menuBarHeight
    height: implicitHeight

    leftPadding: theme.sp2
    rightPadding: theme.sp2
    topPadding: 0
    bottomPadding: 0

    spacing: theme.sp1

    font.pixelSize: theme.fControl

    background: Rectangle {
        color: theme.surface

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1
            color: theme.borderSubtle
        }
    }

    delegate: MenuBarItem {
        id: menuEntry

        implicitHeight: root.height

        leftPadding: theme.sp3
        rightPadding: theme.sp3
        topPadding: 0
        bottomPadding: 0

        font.pixelSize: theme.fControl

        background: Rectangle {
            radius: theme.radiusCtl

            color: menuEntry.highlighted
                   ? theme.surfacePressed
                   : menuEntry.hovered
                     ? theme.surfaceHover
                     : theme.transparent
        }
    }

    // ============================================================
    // 文件
    // ============================================================

    Menu {
        title: "文件(&F)"

        Action {
            text: "添加文件..."
            shortcut: "Ctrl+O"

            enabled: root.editable

            onTriggered: root.addRequested()
        }

        Action {
            text: "添加文件夹..."

            enabled: root.editable

            onTriggered: root.addFolderRequested()
        }

        MenuSeparator {}

        Action {
            text: "全选"
            shortcut: "Ctrl+A"

            enabled: root.hasFiles

            onTriggered: root.selectAllRequested()
        }

        Action {
            text: "移除选中"
            shortcut: "Del"

            enabled: root.editable && root.hasSelection

            onTriggered: root.removeRequested()
        }

        Action {
            text: "清空列表"

            enabled: root.editable && root.hasFiles

            onTriggered: root.clearRequested()
        }

        MenuSeparator {}

        Action {
            text: "开始处理"
            shortcut: "Ctrl+Enter"

            enabled: root.canStart

            onTriggered: root.startRequested()
        }

        Action {
            text: "打开输出目录"

            onTriggered: root.tools.openOutput()
        }

        MenuSeparator {}

        Action {
            text: "退出"
            shortcut: "Alt+F4"

            onTriggered: root.exitRequested()
        }
    }

    // ============================================================
    // 视图
    // ============================================================

    Menu {
        title: "视图(&V)"

        Action {
            text: "处理日志"
            shortcut: "Ctrl+L"

            checkable: true
            checked: root.logExpanded

            onTriggered: root.toggleLogRequested()
        }

        MenuSeparator {}

        Menu {
            title: "主题"

            // 当前桥接层仅提供双主题切换，不伪造系统跟随能力。
            Action {
                text: "跟随系统（暂不可用）"

                enabled: false
            }

            MenuSeparator {}

            MenuItem {
                text: "浅色"

                checkable: true
                autoExclusive: true

                checked: !root.darkMode

                onTriggered: {
                    if (root.darkMode)
                        root.toggleThemeRequested()
                }
            }

            MenuItem {
                text: "深色"

                checkable: true
                autoExclusive: true

                checked: root.darkMode

                onTriggered: {
                    if (!root.darkMode)
                        root.toggleThemeRequested()
                }
            }
        }

        Menu {
            title: "界面密度"

            MenuItem {
                text: "标准"

                checkable: true
                autoExclusive: true

                checked: !root.compactMode

                onTriggered: root.densityRequested(false)
            }

            MenuItem {
                text: "紧凑"

                checkable: true
                autoExclusive: true

                checked: root.compactMode

                onTriggered: root.densityRequested(true)
            }
        }

        MenuSeparator {}

        Action {
            text: "重置窗口布局"

            onTriggered: root.resetLayoutRequested()
        }
    }

    // ============================================================
    // 工具
    // ============================================================

    Menu {
        title: "工具(&T)"

        Action {
            text: "充放时段策略管理..."

            enabled: root.editable

            onTriggered: root.strategyRequested()
        }

        MenuSeparator {}

        Action {
            text: "导入配置..."

            enabled: root.editable

            onTriggered: importDialog.open()
        }

        Action {
            text: "导出配置..."

            onTriggered: exportDialog.open()
        }
    }

    // ============================================================
    // 帮助
    // ============================================================

    Menu {
        title: "帮助(&H)"

        Action {
            text: "使用手册"
            shortcut: "F1"

            onTriggered: root.manualRequested()
        }

        Action {
            text: "快捷键说明"

            onTriggered: root.shortcutsRequested()
        }

        MenuSeparator {}

        Action {
            text: "关于 LoomGrid Pro"

            onTriggered: root.tools.showAbout()
        }
    }

    // ============================================================
    // 兼容快捷键
    //
    // Enter 与 Return 在 Qt 中可能对应不同的键值。
    // 菜单承担 Ctrl+Enter，额外兼容主键盘 Ctrl+Return。
    // ============================================================

    Shortcut {
        sequences: ["Ctrl+Return", "F5"]

        context: Qt.WindowShortcut

        enabled: root.canStart

        onActivated: root.startRequested()
    }

    Shortcut {
        sequence: "Ctrl+T"

        context: Qt.WindowShortcut

        onActivated: root.toggleThemeRequested()
    }

    Shortcut {
        sequence: "Ctrl+Q"

        context: Qt.WindowShortcut

        onActivated: root.exitRequested()
    }

    // ============================================================
    // 原有配置导入 / 导出
    // ============================================================

    NativeDialogs.FileDialog {
        id: importDialog

        title: "导入配置"

        fileMode: NativeDialogs.FileDialog.OpenFile

        nameFilters: [
            "JSON 配置文件 (*.json)"
        ]

        onAccepted: {
            if (root.editable)
                root.tools.requestImportConfig(selectedFile)
        }
    }

    NativeDialogs.FileDialog {
        id: exportDialog

        title: "导出配置"

        fileMode: NativeDialogs.FileDialog.SaveFile

        defaultSuffix: "json"

        nameFilters: [
            "JSON 配置文件 (*.json)"
        ]

        onAccepted: {
            root.tools.exportConfig(selectedFile)
        }
    }
}
```

### 文件: pro/qml/FileListPanel.qml

```qml
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Shapes

Item {
    id: root

    property var api: app.input

    readonly property var rows: api.rows || []
    readonly property var stats: api.stats || ({})

    readonly property bool editable:
        !app.busy && !api.scanning

    property bool compactMode: theme.compact

    property string errorMessage: ""
    property string queueStatus: "待处理"

    property var selectedPaths: []

    property int anchorIndex: -1
    property string anchorPath: ""
    property string currentPath: ""
    property string contextPath: ""

    property var detailRow: null

    readonly property int dataRowHeight:
        compactMode ? 28 : theme.rowHeight

    readonly property int headerRowHeight:
        compactMode ? 28 : 32

    // 表头与所有数据行共用同一套列宽。
    readonly property int iconWidth: 32

    readonly property int scrollGutter: 16

    readonly property int tableContentWidth:
        Math.max(
            0,
            Math.floor(listFrame.width - 2 - scrollGutter)
        )

    readonly property bool showLocation:
        tableContentWidth >= 940

    readonly property int minimumNameWidth: 200
    readonly property int minimumLocationWidth: 160

    property int requestedNameWidth: -1
    property int requestedSizeWidth: 100
    property int requestedStatusWidth: 124

    readonly property int sizeWidth:
        Math.max(80, Math.min(200, requestedSizeWidth))

    readonly property int statusWidth:
        Math.max(96, Math.min(224, requestedStatusWidth))

    readonly property int flexibleWidth:
        Math.max(
            0,
            tableContentWidth
            - iconWidth
            - sizeWidth
            - statusWidth
        )

    readonly property int nameWidth: {
        if (!showLocation)
            return flexibleWidth

        const preferred = requestedNameWidth < 0
                          ? Math.round(flexibleWidth * 0.5)
                          : requestedNameWidth

        return Math.max(
            minimumNameWidth,
            Math.min(
                flexibleWidth - minimumLocationWidth,
                preferred
            )
        )
    }

    readonly property int locationWidth:
        showLocation
        ? Math.max(0, flexibleWidth - nameWidth)
        : 0

    readonly property int nameEnd:
        iconWidth + nameWidth

    readonly property int locationEnd:
        nameEnd + locationWidth

    readonly property int sizeEnd:
        locationEnd + sizeWidth

    signal addRequested()
    signal addFolderRequested()

    signal dismissErrorRequested()
    signal errorDetailsRequested()

    implicitWidth: 960
    implicitHeight: 320

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary

    // ============================================================
    // 文件线性图标
    // 使用矢量路径，不依赖图标字体、平台字形或外部图片。
    // ============================================================

    component FileGlyph: Item {
        id: glyph

        property color ink: theme.textTertiary
        property bool detailed: false

        implicitWidth: 18
        implicitHeight: 18

        Shape {
            width: 24
            height: 24

            transformOrigin: Item.TopLeft

            scale: Math.min(glyph.width, glyph.height) / 24

            ShapePath {
                strokeColor: glyph.ink
                fillColor: theme.transparent

                strokeWidth: 1.45

                capStyle: ShapePath.RoundCap
                joinStyle: ShapePath.RoundJoin

                PathSvg {
                    path: "M 5 2.5 L 14 2.5 L 20 8.5 "
                          + "L 20 21.5 L 5 21.5 Z "
                          + "M 14 2.5 L 14 8.5 L 20 8.5"
                }
            }

            ShapePath {
                strokeColor: glyph.ink
                fillColor: theme.transparent

                strokeWidth: 1.25

                capStyle: ShapePath.RoundCap
                joinStyle: ShapePath.RoundJoin

                PathSvg {
                    path: "M 8 12 L 17 12 "
                          + "M 8 15.5 L 17 15.5 "
                          + "M 8 19 L 14 19"
                }
            }
        }
    }

    // ============================================================
    // 复用表格文字单元格
    // ============================================================

    component TableCell: Text {
        property bool headerCell: false

        height: parent.height

        leftPadding: theme.sp2
        rightPadding: theme.sp2

        font.pixelSize: headerCell
                        ? theme.fTableHeader
                        : theme.fTable

        font.weight: headerCell
                     ? Font.DemiBold
                     : Font.Normal

        color: headerCell
               ? theme.textSecondary
               : theme.textPrimary

        textFormat: Text.PlainText

        verticalAlignment: Text.AlignVCenter

        elide: Text.ElideMiddle

        maximumLineCount: 1
        wrapMode: Text.NoWrap

        clip: true
    }

    // ============================================================
    // 表头列宽拖柄
    //
    // 鼠标坐标映射到固定表头，防止拖柄移动后局部坐标反复跳变。
    // ============================================================

    component ColumnGrip: MouseArea {
        id: grip

        required property int sourceWidth

        property bool reversed: false

        property real pressPosition: 0
        property int pressWidth: 0

        signal resizeTo(int value)
        signal resetRequested()

        width: 9
        height: parent.height

        hoverEnabled: true

        acceptedButtons: Qt.LeftButton

        cursorShape: Qt.SplitHCursor

        preventStealing: true

        z: 5

        onPressed: function(mouse) {
            pressPosition = mapToItem(
                tableHeader,
                mouse.x,
                mouse.y
            ).x

            pressWidth = sourceWidth
        }

        onPositionChanged: function(mouse) {
            if (!pressed)
                return

            const currentPosition = mapToItem(
                tableHeader,
                mouse.x,
                mouse.y
            ).x

            const delta = currentPosition - pressPosition

            resizeTo(
                Math.round(
                    pressWidth + (reversed ? -delta : delta)
                )
            )
        }

        onDoubleClicked: resetRequested()

        Rectangle {
            anchors.centerIn: parent

            width: grip.pressed || grip.containsMouse ? 2 : 1

            height: parent.height
                    - (grip.pressed || grip.containsMouse ? 6 : 14)

            color: grip.pressed || grip.containsMouse
                   ? theme.accent
                   : theme.border
        }
    }

    // ============================================================
    // 列宽及选择操作
    // ============================================================

    function resetColumns() {
        requestedNameWidth = -1
        requestedSizeWidth = 100
        requestedStatusWidth = 124
    }

    function isSelected(path) {
        return selectedPaths.indexOf(path) >= 0
    }

    function indexForPath(path) {
        if (!path)
            return -1

        for (let i = 0; i < rows.length; ++i) {
            if (rows[i].path === path)
                return i
        }

        return -1
    }

    function clearSelection() {
        selectedPaths = []

        anchorIndex = -1
        anchorPath = ""
        currentPath = ""

        filesView.currentIndex = -1
    }

    function selectAll() {
        const paths = []

        for (let i = 0; i < rows.length; ++i)
            paths.push(rows[i].path)

        selectedPaths = paths

        if (paths.length === 0) {
            clearSelection()
            return
        }

        anchorIndex = 0
        anchorPath = paths[0]
        currentPath = paths[0]

        filesView.currentIndex = 0
        filesView.forceActiveFocus()

        filesView.positionViewAtIndex(
            0,
            ListView.Contain
        )
    }

    function focusIndex(index) {
        if (index < 0 || index >= rows.length)
            return

        currentPath = rows[index].path

        filesView.currentIndex = index
        filesView.forceActiveFocus()

        filesView.positionViewAtIndex(
            index,
            ListView.Contain
        )
    }

    function selectIndex(index, modifiers) {
        if (index < 0 || index >= rows.length)
            return

        const path = rows[index].path

        const ctrl =
            (modifiers & Qt.ControlModifier) !== 0

        const shift =
            (modifiers & Qt.ShiftModifier) !== 0

        let next = ctrl ? selectedPaths.slice() : []

        if (shift && anchorIndex >= 0) {
            const first = Math.min(anchorIndex, index)
            const last = Math.max(anchorIndex, index)

            const existing = new Set(next)

            for (let i = first; i <= last; ++i) {
                const candidate = rows[i].path

                if (!existing.has(candidate)) {
                    existing.add(candidate)
                    next.push(candidate)
                }
            }
        } else if (ctrl) {
            const found = next.indexOf(path)

            if (found >= 0)
                next.splice(found, 1)
            else
                next.push(path)

            anchorIndex = index
            anchorPath = path
        } else {
            next = [path]

            anchorIndex = index
            anchorPath = path
        }

        selectedPaths = next

        focusIndex(index)
    }

    function moveSelection(index, modifiers) {
        if (index < 0 || index >= rows.length)
            return

        const ctrl =
            (modifiers & Qt.ControlModifier) !== 0

        const shift =
            (modifiers & Qt.ShiftModifier) !== 0

        if (ctrl && !shift)
            focusIndex(index)
        else
            selectIndex(index, modifiers)
    }

    function reconcileSelection() {
        const positions = new Map()

        for (let i = 0; i < rows.length; ++i)
            positions.set(rows[i].path, i)

        const next = []

        for (let j = 0; j < selectedPaths.length; ++j) {
            const path = selectedPaths[j]

            if (positions.has(path))
                next.push(path)
        }

        selectedPaths = next

        if (positions.has(anchorPath)) {
            anchorIndex = positions.get(anchorPath)
        } else {
            anchorIndex = -1
            anchorPath = ""
        }

        if (positions.has(currentPath)) {
            filesView.currentIndex = positions.get(currentPath)
        } else if (next.length > 0) {
            currentPath = next[0]
            filesView.currentIndex = positions.get(currentPath)
        } else {
            currentPath = ""
            filesView.currentIndex = -1
        }

        if (contextPath && !positions.has(contextPath)) {
            contextPath = ""
            itemMenu.close()
        }

        if (detailRow && !positions.has(detailRow.path))
            detailsDialog.close()

        if (rows.length === 0)
            confirmClear.close()
    }

    function removeSelection() {
        if (!editable || selectedPaths.length === 0)
            return

        const paths = selectedPaths.slice()

        clearSelection()

        api.removeFiles(paths)
    }

    function requestClear() {
        if (!editable || rows.length === 0)
            return

        confirmClear.open()
    }

    function openItemMenu(item, point, index) {
        if (index < 0 || index >= rows.length)
            return

        contextPath = rows[index].path

        if (!isSelected(contextPath))
            selectIndex(index, Qt.NoModifier)
        else
            focusIndex(index)

        const pos = item.mapToItem(
            root,
            point.x,
            point.y
        )

        itemMenu.popup(pos.x, pos.y)
    }

    function showDetails(path) {
        const index = indexForPath(path)

        if (index < 0)
            return

        detailRow = rows[index]

        detailsDialog.open()
    }

    function openLocation(path) {
        if (indexForPath(path) >= 0)
            api.openLocation(path)
    }

    onRowsChanged: {
        Qt.callLater(root.reconcileSelection)
    }

    Connections {
        target: root.api

        function onChanged() {
            Qt.callLater(root.reconcileSelection)
        }
    }

    // ============================================================
    // 工作区
    // ============================================================

    ColumnLayout {
        anchors.fill: parent

        spacing: theme.sp2

        // --------------------------------------------------------
        // 工作区标题
        // --------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true

            Layout.preferredHeight: root.compactMode ? 22 : 26

            spacing: theme.sp2

            Text {
                text: "输入文件"

                color: theme.textPrimary

                font.pixelSize: theme.fSectionTitle
                font.weight: Font.DemiBold
            }

            Text {
                text: String(root.rows.length)

                color: theme.textSecondary

                font.pixelSize: theme.fControl
            }

            Item {
                Layout.fillWidth: true
            }

            Text {
                visible: root.selectedPaths.length > 0

                text: "已选 " + root.selectedPaths.length + " 个"

                color: theme.textSecondary

                font.pixelSize: theme.fControl
            }
        }

        // --------------------------------------------------------
        // 后台错误提示条
        //
        // 仅展示真实错误通知，不根据文件大小或扩展名推断失败原因。
        // --------------------------------------------------------

        Rectangle {
            id: errorBanner

            Layout.fillWidth: true
            Layout.preferredHeight: 40

            visible: root.errorMessage.length > 0

            color: theme.dangerBg
            radius: theme.radiusCtl

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: theme.sp3
                anchors.rightMargin: theme.sp2

                spacing: theme.sp2

                Rectangle {
                    Layout.preferredWidth: 3
                    Layout.preferredHeight: 18

                    radius: 1
                    color: theme.danger
                }

                Text {
                    id: errorSummary

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: root.errorMessage.replace(
                        /[\r\n]+/g,
                        " "
                    )

                    textFormat: Text.PlainText

                    color: theme.danger
                    font.pixelSize: theme.fControl

                    elide: Text.ElideRight
                    maximumLineCount: 1
                }

                LgBtn {
                    text: "查看详情"

                    variant: "ghost"
                    size: "sm"

                    onClicked: root.errorDetailsRequested()
                }

                LgBtn {
                    text: "关闭"

                    variant: "ghost"
                    size: "sm"

                    onClicked: root.dismissErrorRequested()
                }
            }
        }

        // --------------------------------------------------------
        // 表格外框
        // --------------------------------------------------------

        Rectangle {
            id: listFrame

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 100

            color: theme.surface

            radius: theme.radiusWork

            border.width: 1
            border.color: theme.border

            clip: true

            // ----------------------------------------------------
            // 固定表头
            // ----------------------------------------------------

            Rectangle {
                id: tableHeader

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                anchors.leftMargin: 1
                anchors.rightMargin: 1
                anchors.topMargin: 1

                height: root.headerRowHeight

                color: theme.surfaceSubtle

                z: 2

                Row {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom

                    spacing: 0

                    Item {
                        width: root.iconWidth
                        height: parent.height
                    }

                    TableCell {
                        width: root.nameWidth

                        headerCell: true

                        text: "文件名"
                    }

                    TableCell {
                        visible: root.showLocation

                        width: root.locationWidth

                        headerCell: true

                        text: "所在位置"
                    }

                    TableCell {
                        width: root.sizeWidth

                        headerCell: true

                        text: "大小"

                        horizontalAlignment: Text.AlignRight

                        rightPadding: theme.sp3
                    }

                    TableCell {
                        width: root.statusWidth

                        headerCell: true

                        text: "状态"

                        leftPadding: theme.sp3
                    }
                }

                ColumnGrip {
                    visible: root.showLocation

                    x: root.nameEnd - width / 2

                    sourceWidth: root.nameWidth

                    onResizeTo: function(value) {
                        root.requestedNameWidth = Math.max(
                            root.minimumNameWidth,
                            Math.min(
                                root.flexibleWidth
                                - root.minimumLocationWidth,
                                value
                            )
                        )
                    }

                    onResetRequested: {
                        root.requestedNameWidth = -1
                    }
                }

                ColumnGrip {
                    x: root.locationEnd - width / 2

                    sourceWidth: root.sizeWidth

                    reversed: true

                    onResizeTo: function(value) {
                        if (root.showLocation
                                && root.requestedNameWidth < 0) {
                            root.requestedNameWidth = root.nameWidth
                        }

                        root.requestedSizeWidth = Math.max(
                            80,
                            Math.min(200, value)
                        )
                    }

                    onResetRequested: {
                        root.requestedSizeWidth = 100
                    }
                }

                ColumnGrip {
                    x: root.sizeEnd - width / 2

                    sourceWidth: root.statusWidth

                    reversed: true

                    onResizeTo: function(value) {
                        root.requestedStatusWidth = Math.max(
                            96,
                            Math.min(224, value)
                        )
                    }

                    onResetRequested: {
                        root.requestedStatusWidth = 124
                    }
                }

                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom

                    height: 1
                    color: theme.border
                }
            }

            // ----------------------------------------------------
            // 表格内容区
            // ----------------------------------------------------

            Item {
                id: bodyArea

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: tableHeader.bottom
                anchors.bottom: parent.bottom

                anchors.leftMargin: 1
                anchors.rightMargin: 1
                anchors.bottomMargin: 1

                clip: true

                // 位于列表下层，负责空白区取消选择和右键菜单。
                MouseArea {
                    anchors.fill: parent

                    acceptedButtons:
                        Qt.LeftButton | Qt.RightButton

                    enabled: !root.api.scanning

                    onClicked: function(mouse) {
                        if (mouse.button === Qt.LeftButton) {
                            root.clearSelection()
                            filesView.forceActiveFocus()
                        } else {
                            const pos = mapToItem(
                                root,
                                mouse.x,
                                mouse.y
                            )

                            emptyMenu.popup(pos.x, pos.y)
                        }
                    }
                }

                ListView {
                    id: filesView

                    anchors.fill: parent

                    clip: true

                    visible: !root.api.scanning

                    model: root.rows

                    currentIndex: -1

                    activeFocusOnTab: true

                    keyNavigationEnabled: false

                    boundsBehavior: Flickable.StopAtBounds

                    spacing: 0

                    reuseItems: true

                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                    }

                    Keys.onPressed: function(event) {
                        if (event.key === Qt.Key_Backspace) {
                            root.removeSelection()

                            event.accepted = true
                            return
                        }

                        // Delete 和 Ctrl+A 由菜单 Action 统一注册。
                        // 这里保留执行逻辑，兼容列表独立使用场景。
                        if (event.key === Qt.Key_Delete) {
                            root.removeSelection()

                            event.accepted = true
                            return
                        }

                        if (event.key === Qt.Key_A
                                && (event.modifiers
                                    & Qt.ControlModifier)) {
                            root.selectAll()

                            event.accepted = true
                            return
                        }

                        if (event.key === Qt.Key_Escape
                                && !app.busy) {
                            root.clearSelection()

                            event.accepted = true
                            return
                        }

                        if (event.key === Qt.Key_Space
                                && currentIndex >= 0) {
                            root.selectIndex(
                                currentIndex,
                                Qt.ControlModifier
                            )

                            event.accepted = true
                            return
                        }

                        if ((event.key === Qt.Key_Return
                                || event.key === Qt.Key_Enter)
                                && !(event.modifiers
                                     & Qt.ControlModifier)
                                && currentIndex >= 0) {
                            root.showDetails(
                                root.rows[currentIndex].path
                            )

                            event.accepted = true
                            return
                        }

                        if (count === 0)
                            return

                        let next = currentIndex

                        const pageSize = Math.max(
                            1,
                            Math.floor(
                                height / root.dataRowHeight
                            ) - 1
                        )

                        if (event.key === Qt.Key_Down) {
                            next = Math.min(
                                count - 1,
                                currentIndex + 1
                            )
                        } else if (event.key === Qt.Key_Up) {
                            next = Math.max(
                                0,
                                currentIndex - 1
                            )
                        } else if (event.key === Qt.Key_Home) {
                            next = 0
                        } else if (event.key === Qt.Key_End) {
                            next = count - 1
                        } else if (event.key === Qt.Key_PageDown) {
                            next = Math.min(
                                count - 1,
                                Math.max(0, currentIndex) + pageSize
                            )
                        } else if (event.key === Qt.Key_PageUp) {
                            next = Math.max(
                                0,
                                currentIndex - pageSize
                            )
                        } else {
                            return
                        }

                        root.moveSelection(
                            next,
                            event.modifiers
                        )

                        event.accepted = true
                    }

                    delegate: Rectangle {
                        id: fileDelegate

                        required property var modelData
                        required property int index

                        readonly property bool selected:
                            root.isSelected(modelData.path)

                        readonly property bool current:
                            filesView.currentIndex === index

                        readonly property bool focused:
                            current && filesView.activeFocus

                        width: filesView.width
                        height: root.dataRowHeight

                        color: {
                            if (selected) {
                                if (!filesView.activeFocus)
                                    return theme.selectionInactive

                                return rowMouse.containsMouse
                                       ? theme.selectionHover
                                       : theme.selection
                            }

                            return rowMouse.containsMouse
                                   ? theme.surfaceHover
                                   : theme.transparent
                        }

                        border.width: focused ? 1 : 0
                        border.color: theme.focus

                        Row {
                            anchors.left: parent.left
                            anchors.top: parent.top
                            anchors.bottom: parent.bottom

                            spacing: 0

                            Item {
                                width: root.iconWidth
                                height: parent.height

                                FileGlyph {
                                    anchors.centerIn: parent

                                    width: 17
                                    height: 17

                                    ink: fileDelegate.selected
                                         ? theme.accent
                                         : theme.textSecondary
                                }
                            }

                            TableCell {
                                width: root.nameWidth

                                text: fileDelegate.modelData.name || ""

                                color: theme.textPrimary

                                font.weight: fileDelegate.selected
                                             ? Font.DemiBold
                                             : Font.Normal
                            }

                            TableCell {
                                visible: root.showLocation

                                width: root.locationWidth

                                text: fileDelegate.modelData.directory
                                      || ""

                                color: theme.textSecondary
                            }

                            TableCell {
                                width: root.sizeWidth

                                text: fileDelegate.modelData.size_text
                                      || "—"

                                color: theme.textSecondary

                                horizontalAlignment: Text.AlignRight

                                rightPadding: theme.sp3
                            }

                            TableCell {
                                width: root.statusWidth

                                // 后台没有逐文件状态字段。
                                // 这里明确使用批次状态，不冒充逐文件处理结果。
                                text: root.queueStatus

                                color: app.busy
                                       ? theme.accent
                                       : theme.textSecondary

                                leftPadding: theme.sp3

                                elide: Text.ElideRight
                            }
                        }

                        MouseArea {
                            id: rowMouse

                            anchors.fill: parent

                            hoverEnabled: true

                            acceptedButtons:
                                Qt.LeftButton | Qt.RightButton

                            onClicked: function(mouse) {
                                if (mouse.button === Qt.RightButton) {
                                    root.openItemMenu(
                                        fileDelegate,
                                        mouse,
                                        fileDelegate.index
                                    )
                                } else {
                                    root.selectIndex(
                                        fileDelegate.index,
                                        mouse.modifiers
                                    )
                                }
                            }

                            onDoubleClicked: function(mouse) {
                                if (mouse.button === Qt.LeftButton) {
                                    root.openLocation(
                                        fileDelegate.modelData.path
                                    )
                                }
                            }
                        }

                        ToolTip.visible: rowMouse.containsMouse
                        ToolTip.delay: 700

                        ToolTip.text: fileDelegate.modelData.path
                    }
                }

                // ------------------------------------------------
                // 空态：不接管鼠标，不创建第二个拖放区域。
                // ------------------------------------------------

                Column {
                    id: emptyState

                    anchors.centerIn: parent

                    visible: root.rows.length === 0
                             && !root.api.scanning

                    spacing: bodyArea.height < 210
                             ? theme.sp1
                             : theme.sp2

                    FileGlyph {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        width: bodyArea.height < 210 ? 32 : 44
                        height: width

                        ink: theme.textTertiary
                    }

                    Item {
                        width: 1

                        height: bodyArea.height < 210
                                ? 0
                                : theme.sp1
                    }

                    Text {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        text: "添加负荷数据文件"

                        color: theme.textPrimary

                        font.pixelSize: theme.fDialogTitle
                        font.weight: Font.DemiBold
                    }

                    Text {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        text: "将 Excel、CSV 文件或文件夹拖到这里，\n"
                              + "或点击工具栏中的「添加文件」。"

                        color: theme.textSecondary

                        font.pixelSize: theme.fBody

                        horizontalAlignment: Text.AlignHCenter

                        lineHeight: 1.3
                    }

                    Item {
                        width: 1

                        height: bodyArea.height < 210
                                ? 0
                                : theme.sp1
                    }

                    Text {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        text: "支持 XLSX、XLS、XLSM、XLSB、CSV"

                        color: theme.textTertiary

                        font.pixelSize: theme.fCaption
                    }
                }

                // ------------------------------------------------
                // 文件扫描态
                // ------------------------------------------------

                Column {
                    id: scanningState

                    anchors.centerIn: parent

                    visible: !!root.api.scanning

                    spacing: theme.sp3

                    BusyIndicator {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        width: 32
                        height: 32

                        running: scanningState.visible
                    }

                    Text {
                        anchors.horizontalCenter:
                            parent.horizontalCenter

                        text: "正在读取文件信息…"

                        color: theme.textSecondary

                        font.pixelSize: theme.fBody
                    }
                }
            }
        }
    }

    // ============================================================
    // 文件行右键菜单
    // ============================================================

    Menu {
        id: itemMenu

        parent: root

        MenuItem {
            text: "打开文件所在位置"

            enabled: root.contextPath.length > 0

            onTriggered: root.openLocation(root.contextPath)
        }

        MenuItem {
            text: "文件详情..."

            enabled: root.contextPath.length > 0

            onTriggered: root.showDetails(root.contextPath)
        }

        MenuSeparator {}

        MenuItem {
            text: "全选"

            enabled: root.rows.length > 0

            onTriggered: root.selectAll()
        }

        MenuItem {
            text: root.selectedPaths.length > 1
                  ? "移除选中的 "
                    + root.selectedPaths.length
                    + " 个文件"
                  : "从列表中移除"

            enabled: root.editable
                     && root.selectedPaths.length > 0

            onTriggered: root.removeSelection()
        }
    }

    // ============================================================
    // 空白区域右键菜单
    // ============================================================

    Menu {
        id: emptyMenu

        parent: root

        MenuItem {
            text: "添加文件..."

            enabled: root.editable

            onTriggered: root.addRequested()
        }

        MenuItem {
            text: "添加文件夹..."

            enabled: root.editable

            onTriggered: root.addFolderRequested()
        }

        MenuSeparator {}

        MenuItem {
            text: "全选"

            enabled: root.rows.length > 0

            onTriggered: root.selectAll()
        }

        MenuItem {
            text: "清空列表"

            enabled: root.editable && root.rows.length > 0

            onTriggered: root.requestClear()
        }
    }

    // ============================================================
    // 文件详情
    // ============================================================

    Dialog {
        id: detailsDialog

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true

        title: "文件详情"

        closePolicy: Popup.CloseOnEscape

        width: Math.min(
            520,
            parent.width - 48
        )

        padding: theme.sp4

        background: Rectangle {
            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: theme.sp3

            Text {
                Layout.fillWidth: true

                text: root.detailRow
                      ? root.detailRow.name || ""
                      : ""

                textFormat: Text.PlainText

                color: theme.textPrimary

                font.pixelSize: theme.fSectionTitle
                font.weight: Font.DemiBold

                wrapMode: Text.WrapAnywhere
            }

            Text {
                text: "完整路径"

                color: theme.textSecondary
                font.pixelSize: theme.fControl
            }

            ScrollView {
                Layout.fillWidth: true

                Layout.preferredHeight: Math.min(
                    128,
                    Math.max(
                        48,
                        detailPath.contentHeight + 16
                    )
                )

                contentWidth: availableWidth

                clip: true

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                TextArea {
                    id: detailPath

                    text: root.detailRow
                          ? root.detailRow.path || ""
                          : ""

                    textFormat: TextEdit.PlainText

                    color: theme.textPrimary

                    font.pixelSize: theme.fControl

                    readOnly: true
                    selectByMouse: true

                    wrapMode: TextEdit.WrapAnywhere

                    padding: theme.sp2

                    background: Rectangle {
                        color: theme.surfaceInput

                        radius: theme.radiusCtl

                        border.width: 1
                        border.color: theme.border
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp3

                Text {
                    text: "大小"

                    color: theme.textSecondary
                    font.pixelSize: theme.fControl
                }

                Text {
                    text: root.detailRow
                          ? root.detailRow.size_text || "—"
                          : "—"

                    color: theme.textPrimary
                    font.pixelSize: theme.fControl
                }

                Item {
                    Layout.fillWidth: true
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp2

                LgBtn {
                    text: "打开所在位置"

                    variant: "secondary"

                    enabled: !!root.detailRow

                    onClicked: {
                        if (root.detailRow)
                            root.openLocation(root.detailRow.path)
                    }
                }

                LgBtn {
                    text: "复制路径"

                    variant: "secondary"

                    onClicked: {
                        detailPath.selectAll()
                        detailPath.copy()
                        detailPath.deselect()
                    }
                }

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "关闭"

                    variant: "primary"

                    onClicked: detailsDialog.close()
                }
            }
        }

        onClosed: root.detailRow = null
    }

    // ============================================================
    // 清空队列确认
    // ============================================================

    Dialog {
        id: confirmClear

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true

        closePolicy: Popup.CloseOnEscape

        width: Math.min(
            400,
            parent.width - 40
        )

        padding: theme.sp4

        background: Rectangle {
            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: theme.sp4

            Text {
                Layout.fillWidth: true

                text: "确认清空列表"

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold
            }

            Text {
                Layout.fillWidth: true

                text: "确定从列表中移除全部 "
                      + root.rows.length
                      + " 个文件？\n此操作不会删除磁盘上的原始文件。"

                color: theme.textSecondary

                font.pixelSize: theme.fBody

                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp2

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    variant: "secondary"

                    onClicked: confirmClear.close()
                }

                LgBtn {
                    text: "清空"

                    variant: "danger"

                    enabled: root.editable && root.rows.length > 0

                    onClicked: {
                        root.clearSelection()
                        root.api.clearFiles()

                        confirmClear.close()
                    }
                }
            }
        }
    }
}
```

### 文件: pro/qml/MainLogModel.qml

```qml
import QtQuick

ListModel {
    id: root

    property int maximumBlockCount: 2000

    // 统计当前保留日志中的结构化错误消息数量。
    // 多行错误只计一次，不通过普通日志中的自然语言猜测错误。
    property int errorCount: 0

    signal appended()

    function timestamp() {
        return Qt.formatTime(
            new Date(),
            "HH:mm:ss"
        )
    }

    function appendMessage(message) {
        appendTimestampedMessage(
            "[" + timestamp() + "] " + String(message),
            false
        )
    }

    function appendError(message) {
        appendTimestampedMessage(
            "[" + timestamp() + "] [错误] " + String(message),
            true
        )
    }

    function appendTimestampedMessage(message, isError) {
        const lines = String(message)
            .replace(/\r\n/g, "\n")
            .replace(/\r/g, "\n")
            .split("\n")

        const errorMessage = isError === true

        for (let index = 0; index < lines.length; ++index) {
            append({
                line: lines[index],
                errorLine: errorMessage,
                errorStart: errorMessage && index === 0
            })
        }

        if (errorMessage)
            ++errorCount

        const limit = Math.max(1, maximumBlockCount)
        const excess = count - limit

        if (excess > 0) {
            let removedErrors = 0

            for (let index = 0; index < excess; ++index) {
                if (get(index).errorStart)
                    ++removedErrors
            }

            remove(0, excess)

            errorCount = Math.max(
                0,
                errorCount - removedErrors
            )
        }

        appended()
    }

    function clearMessages() {
        clear()

        errorCount = 0
    }
}
```

### 文件: pro/qml/MainNoticeQueue.qml

```qml
import QtQuick

QtObject {
    id: root

    required property var tools

    property var pending: []
    property var current: null

    readonly property bool active: current !== null

    signal displayRequested()

    signal returnPreviewRequested()
    signal closeRequested()

    signal logRequested(string message)
    signal statusRequested(string message)

    // QML 内部信号，用于主窗错误提示条和结构化日志计数。
    // 不要求 Python bridge 新增信号。
    signal errorReported(string title, string message)

    function enqueue(item) {
        const next = pending.slice()

        next.push(item)

        pending = next

        if (current === null)
            advance()
    }

    function advance() {
        if (current !== null || pending.length === 0)
            return

        const next = pending.slice()
        const item = next.shift()

        pending = next
        current = item

        displayRequested()
    }

    function information(title, message) {
        enqueue({
            kind: "information",
            title: String(title || "提示"),
            message: String(message || "")
        })
    }

    function warning(title, message) {
        enqueue({
            kind: "warning",
            title: String(title || "提示"),
            message: String(message || "")
        })
    }

    function error(title, message) {
        const errorTitle = String(title || "错误")
        const errorMessage = String(message || "")

        errorReported(
            errorTitle,
            errorMessage
        )

        enqueue({
            kind: "error",
            title: errorTitle,
            message: errorMessage
        })
    }

    function question(title, message, callback) {
        enqueue({
            kind: "question",
            title: String(title || "确认"),
            message: String(message || ""),
            callback: callback
        })
    }

    function generation(message, directory, report, canReturn) {
        enqueue({
            kind: "generation",
            title: "生成完成",
            message: String(message || ""),
            directory: directory,
            report: report,
            canReturn: canReturn
        })
    }

    function resolve(action) {
        if (current === null)
            return

        const item = current

        // 先释放当前通知，允许回调过程中安全入队下一条消息。
        current = null

        if (item.kind === "question") {
            if (typeof item.callback === "function")
                item.callback(action === "yes")
        } else if (item.kind === "generation") {
            if (action === "openDirectory") {
                if (item.directory)
                    tools.openDirectory(item.directory)
            } else if (action === "copyDirectory") {
                if (item.directory)
                    tools.copyDirectory(item.directory)
            } else if (action === "openReport") {
                if (item.report)
                    tools.openReport(item.report)
            } else if (action === "returnPreview") {
                if (item.canReturn)
                    returnPreviewRequested()
            }
        }

        Qt.callLater(advance)
    }

    property Connections toolConnections: Connections {
        target: root.tools

        function onInformationRequested(title, message) {
            root.information(
                title,
                message
            )
        }

        function onWarningRequested(title, message) {
            root.warning(
                title,
                message
            )
        }

        function onErrorRequested(title, message) {
            root.error(
                title,
                message
            )
        }

        function onImportConfirmRequested(message) {
            root.question(
                "确认",
                message,
                function(accepted) {
                    root.tools.resolveImportConfig(accepted)
                }
            )
        }

        function onRelaunchConfirmRequested(message) {
            root.question(
                "管理员权限会限制拖放",
                message,
                function(accepted) {
                    root.tools.resolveRelaunch(accepted)
                }
            )
        }

        function onGenerationDialogRequested(
            message,
            directory,
            report,
            canReturn
        ) {
            root.generation(
                message,
                directory,
                report,
                canReturn
            )
        }

        function onCloseRequested() {
            root.closeRequested()
        }

        function onLogRequested(message) {
            root.logRequested(message)
        }

        function onStatusRequested(message) {
            root.statusRequested(message)
        }
    }
}
```

### 文件: pro/qml/DropOverlay.qml

```qml
import QtQuick
import QtQuick.Controls

Item {
    id: root

    property var api: app.input

    property bool accepting:
        !app.busy && !api.scanning

    // 可将视觉反馈定位到文件工作区，同时保持拖放接收区域不变。
    property Item highlightTarget: root

    readonly property bool dragActive:
        dropTarget.containsDrag
        && accepting

    signal importStarted()

    z: 10000

    function copyUrls(urls) {
        const result = []

        for (let i = 0; i < urls.length; ++i)
            result.push(urls[i])

        return result
    }

    DropArea {
        id: dropTarget

        anchors.fill: parent

        enabled: root.accepting

        onEntered: function(drag) {
            if (!root.accepting || !drag.hasUrls) {
                drag.accepted = false
                return
            }

            const urls = root.copyUrls(drag.urls)

            if (urls.length === 0 || !root.api.canDrop(urls)) {
                drag.accepted = false
                return
            }

            drag.acceptProposedAction()
        }

        onDropped: function(drop) {
            if (!root.accepting || !drop.hasUrls) {
                drop.accepted = false
                return
            }

            const urls = root.copyUrls(drop.urls)

            if (urls.length === 0 || !root.api.canDrop(urls)) {
                drop.accepted = false
                return
            }

            drop.acceptProposedAction()

            root.importStarted()

            root.api.dropFiles(urls)
        }
    }

    // 纯视觉反馈层：
    // 不创建额外 Window、Popup、MouseArea 或第二个 DropArea。
    //
    // 通过显式 parent 绑定到文件工作区，使高亮范围与工作区一致。
    Item {
        id: highlightLayer

        parent: root.highlightTarget
                ? root.highlightTarget
                : root

        anchors.fill: parent

        visible: root.dragActive

        z: 10000

        Rectangle {
            anchors.fill: parent

            color: theme.selection

            opacity: 0.65

            radius: theme.radiusWork
        }

        Rectangle {
            anchors.fill: parent

            color: theme.transparent

            radius: theme.radiusWork

            border.width: 2
            border.color: theme.accent
        }

        Rectangle {
            id: dropHint

            anchors.centerIn: parent

            width: Math.min(
                280,
                Math.max(0, parent.width - 32)
            )

            height: 52

            visible: parent.height >= 100
                     && parent.width >= 240

            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.accent

            Row {
                anchors.centerIn: parent

                spacing: theme.sp2

                Item {
                    width: 18
                    height: 20

                    Rectangle {
                        anchors.centerIn: parent

                        width: 16
                        height: 2

                        radius: 1

                        color: theme.accent
                    }

                    Rectangle {
                        anchors.centerIn: parent

                        width: 2
                        height: 16

                        radius: 1

                        color: theme.accent
                    }
                }

                Text {
                    height: 20

                    text: "释放以添加文件"

                    color: theme.textPrimary

                    font.pixelSize: theme.fBodyStrong
                    font.weight: Font.DemiBold

                    verticalAlignment: Text.AlignVCenter
                }
            }
        }
    }
}
```

### 改了什么 / 哪些接口保持

- 按提供的完整源码重写全部 6 个 QML 文件，窗口默认 `1120×760`，最小 `960×600`。
- 恢复纵向工作区：菜单、文件工具条、文件队列、任务操作栏、折叠日志、状态栏。
- 移除常驻品牌、开发版本、主题及策略按钮；策略管理仅保留工具菜单入口。
- 文件队列支持可拖动列宽、窄窗隐藏路径列、多选、键盘导航、右键菜单及文件详情。
- 保留双主题、配置导入导出、快速模式、生成通知、失败重试和原有流程对话框接线。
- 保留 `toolsBridge`、两个 `tools: win.toolsBridge`、`required property var tools` 及日志折叠测试锚点。
- 日志默认折叠，使用 `QtCore.Settings` 保存展开偏好与主窗口密度配置。
- 拖放沿用 `canDrop()` / `dropFiles()`，文件夹选择复用同一后台链路。
- **后台能力边界**：未提供系统主题跟随、扫描取消、逐文件处理状态接口，因此不虚构这些能力；错误计数依据真实错误通知。
- 原有 `returnPreviewRequested()` 信号保持不变，未新增未经确认的后台调用。
- 未在实际项目环境执行 `qmllint`、PySide6 启动验证或 pytest，以上为完整替换源码，非已通过测试的声明。