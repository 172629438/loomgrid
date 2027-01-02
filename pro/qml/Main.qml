import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as NativeDialogs
import QtCore as Core
import "strategy"
import "../../qml_kit"

ApplicationWindow {
    id: win

    width: 1120
    height: 760
    minimumWidth: 960
    minimumHeight: 600
    visible: true

    title: qsTr("LoomGrid Pro — 负荷曲线批量生成")
    color: theme.bg

    // 工作区环境光：极轻的纵向明暗过渡，给纸面/石墨底一点深度，不抢内容。
    background: Rectangle {
        gradient: Gradient {
            GradientStop { position: 0.0; color: theme.bgTop }
            GradientStop { position: 1.0; color: theme.bgBottom }
        }
    }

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

    // 关窗动画放行标志：退场动画结束后才允许真正关闭。
    property bool allowClose: false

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
            return qsTr("正在读取文件信息…")

        if (running && cancellationRequested)
            return qsTr("正在取消处理…")

        if (running)
            return app.status || qsTr("正在处理")

        if (transientStatus.length > 0)
            return transientStatus

        return app.status || qsTr("就绪")
    }

    readonly property string fileSummary: {
        let text = fileCount > 0
                   ? qsTr("共 ") + fileCount + qsTr(" 个文件")
                   : qsTr("0 个文件")

        if (fileCount > 0 && filePanel.stats.size_text)
            text += "  ·  " + filePanel.stats.size_text

        if (filePanel.stats.unknown)
            text += "  ·  " + filePanel.stats.unknown + qsTr(" 个大小未知")

        return text + qsTr("  ·  已选 ") + selectedCount + qsTr(" 个")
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
        // 第 7 轮：重推 theme_map(name, compact) → theme.compact 与 A5.1 度量一起变
        app.setCompact(compact === true)
    }

    function setDensityFollow() {
        // 跟随设计系统：密度交回主题默认（三档菜单第一项）
        densityOverride = -1
        workspaceSettings.density = -1
        app.setCompact(false)
    }

    function resetLayout() {
        if (visibility === Window.Maximized
                || visibility === Window.FullScreen) {
            showNormal()
        }

        width = 1120
        height = 760

        setDensityFollow()

        setLogExpanded(false)

        filePanel.resetColumns()

        showStatus(qsTr("已重置窗口布局"))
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
            qsTr("取消处理"),
            qsTr("确定取消当前处理任务？\n已经完成的输出文件将保留。"),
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
            qsTr("使用手册"),
            qsTr("添加文件\n")
            + qsTr("点击工具栏中的「添加文件」，或将 Excel、CSV 文件及文件夹拖入文件区。\n\n")
            + qsTr("检查文件\n")
            + qsTr("单击选择文件，按住 Ctrl 可多选，按住 Shift 可连续选择。")
            + qsTr("双击文件可打开所在位置，右键可查看完整路径和文件详情。\n\n")
            + qsTr("开始处理\n")
            + qsTr("点击「开始处理」，根据提示完成字段映射、预览及导出确认。\n\n")
            + qsTr("快速模式\n")
            + qsTr("启用后跳过预览设置，但仍需确认生成。\n\n")
            + qsTr("查看结果\n")
            + qsTr("生成完成后可打开输出目录。处理过程及错误信息可在「处理日志」中查看。")
        )
    }

    function showShortcuts() {
        notices.information(
            qsTr("快捷键说明"),
            qsTr("Ctrl+O          添加文件\n")
            + qsTr("Ctrl+A          全选文件\n")
            + qsTr("Del               移除选中\n")
            + qsTr("Backspace    移除选中（文件列表内）\n")
            + qsTr("Ctrl+Enter    开始处理\n")
            + qsTr("F5                开始处理（兼容快捷键）\n")
            + qsTr("Ctrl+L          展开或收起处理日志\n")
            + qsTr("Ctrl+T          切换浅色与深色主题\n")
            + qsTr("Esc              取消运行任务 / 取消文件选择\n")
            + qsTr("F1                使用手册\n")
            + qsTr("Alt+F4          退出\n")
            + qsTr("Ctrl+Q          退出（兼容快捷键）")
        )
    }

    function showGenerationResult() {
        if (!hasGenerationResult)
            return

        notices.information(
            qsTr("处理结果"),
            generationResult.message
            + (
                generationResult.directory
                ? qsTr("\n\n输出目录：\n") + generationResult.directory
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
        windowFade.enter()

        densityOverride = workspaceSettings.density
        logExpanded = width >= 1000 && workspaceSettings.logOpen

        app.setCompact(compactMode)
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
        paletteName: app.paletteName
        compactMode: win.compactMode
        densityOverride: win.densityOverride
        logExpanded: win.logExpanded

        onAddRequested: win.requestAddFiles()
        onAddFolderRequested: win.requestAddFolder()

        onRemoveRequested: filePanel.removeSelection()
        onClearRequested: filePanel.requestClear()
        onSelectAllRequested: filePanel.selectAll()

        onStartRequested: win.startProcessing()

        onToggleThemeRequested: app.toggleTheme()
        onFollowSystemThemeRequested: app.followSystemTheme()
        onPaletteRequested: function(key) { app.setPalette(key) }
        onToggleLogRequested: win.toggleLog()

        onDensityRequested: function(compact) {
            win.setCompactMode(compact)
        }

        onDensityFollowRequested: win.setDensityFollow()

        onResetLayoutRequested: win.resetLayout()

        onStrategyRequested: strategyManager.openManager()

        onStrategyStudioRequested: strategyManager.openGenerator("")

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

        implicitHeight: theme.toolbarHeight   // A5.1：主工具条 44 标准 / 36 紧凑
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

                text: qsTr("添加文件...")
                enabled: win.editable

                implicitHeight: theme.controlHeight
                implicitWidth: addContent.implicitWidth + 20

                leftPadding: 10
                rightPadding: 10
                topPadding: 0
                bottomPadding: 0

                Accessible.name: qsTr("添加文件")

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
                ToolTip.text: qsTr("添加文件 (Ctrl+O)")

                onClicked: win.requestAddFiles()
            }

            LgButton {
                text: qsTr("移除选中")
                variant: "ghost"

                enabled: win.editable && win.selectedCount > 0

                onClicked: filePanel.removeSelection()
            }

            LgButton {
                text: qsTr("清空列表")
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

            LgButton {
                text: qsTr("打开输出目录")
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
                    message: String(item.message || qsTr("生成完成")),
                    directory: item.directory || "",
                    report: item.report || "",
                    signature: win.queueSignature
                }

                win.showStatus(
                    app.canRetryFailed
                    ? qsTr("处理完成，部分文件失败")
                    : qsTr("生成完成")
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
                         ? qsTr("批次处理中")
                         : win.hasGenerationResult
                           ? qsTr("见处理结果")
                           : qsTr("待处理")

            onAddRequested: win.requestAddFiles()
            onAddFolderRequested: win.requestAddFolder()

            onDismissErrorRequested: win.lastError = ""

            onErrorDetailsRequested: {
                notices.information(
                    qsTr("错误详情"),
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

                LgCheck {
                    id: quickModeCheck

                    text: qsTr("快速模式")

                    enabled: win.editable
                    checked: win.toolsBridge.quickMode

                    implicitHeight: theme.controlHeight

                    // A5.1：复选框可见方框 16/18
                    indicator.width: theme.checkBoxSize
                    indicator.height: theme.checkBoxSize

                    font.pixelSize: theme.fControl

                    leftPadding: 0
                    rightPadding: 0

                    onToggled: {
                        win.toolsBridge.setQuickMode(checked)
                    }

                    ToolTip.visible: hovered
                    ToolTip.delay: 700
                    ToolTip.text: qsTr("跳过预览设置，仍需确认生成")
                }

                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: !win.hasGenerationResult

                    text: qsTr("跳过预览，仍需确认生成")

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

                LgButton {
                    visible: win.hasGenerationResult

                    text: qsTr("查看结果")
                    variant: "ghost"

                    onClicked: win.showGenerationResult()
                }

                LgButton {
                    visible: win.hasGenerationResult
                             && app.canRetryFailed

                    text: qsTr("重试失败项")
                    variant: "secondary"

                    enabled: win.editable

                    onClicked: win.retryFailed()
                }

                LgButton {
                    visible: win.hasGenerationResult
                             && !app.canRetryFailed

                    text: qsTr("打开输出目录")
                    variant: "secondary"

                    onClicked: win.openResultDirectory()
                }

                LgButton {
                    id: startButton

                    Layout.preferredWidth: 116
                    Layout.preferredHeight: theme.primaryHeight

                    text: qsTr("开始处理")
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
                              ? qsTr("正在取消处理…")
                              : qsTr("正在处理")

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

                    LgButton {
                        visible: !win.cancellationRequested

                        text: qsTr("取消处理")
                        variant: "secondary"

                        onClicked: win.requestCancel()
                    }
                }

                Rectangle {
                    id: progressTrack

                    Layout.fillWidth: true
                    Layout.preferredHeight: 3

                    color: theme.borderSubtle
                    radius: 1.5

                    clip: true

                    Rectangle {
                        visible: win.progressKnown

                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        width: parent.width * win.progressRatio

                        radius: 1.5
                        // 进度填充用强调色横向渐变：从左端深到右端亮，读作“能量在前进”。
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.0; color: theme.accentBottom }
                            GradientStop { position: 1.0; color: theme.accentTop }
                        }

                        // 进度推进平滑跟随，不逐格跳动；只动宽度的小轨道。
                        Behavior on width {
                            NumberAnimation {
                                duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                easing.type: Easing.OutCubic
                            }
                        }
                    }

                    Rectangle {
                        id: indeterminateIndicator

                        visible: !win.progressKnown

                        width: Math.max(48, progressTrack.width * 0.22)
                        height: progressTrack.height

                        radius: 1.5
                        gradient: Gradient {
                            orientation: Gradient.Horizontal
                            GradientStop { position: 0.0; color: theme.accentBottom }
                            GradientStop { position: 1.0; color: theme.accentTop }
                        }

                        NumberAnimation on x {
                            running: win.running && !win.progressKnown && theme.motionOn

                            from: -indeterminateIndicator.width
                            to: progressTrack.width

                            duration: 1500
                            loops: Animation.Infinite

                            easing.type: Easing.InOutCubic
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

            text: qsTr("处理日志")

            leftPadding: theme.sp4
            rightPadding: theme.sp4
            topPadding: 0
            bottomPadding: 0

            Accessible.name: win.logExpanded ? qsTr("收起日志") : qsTr("展开日志")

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
                    text: qsTr("处理日志")

                    color: theme.textPrimary

                    font.pixelSize: theme.fControl
                    font.weight: Font.DemiBold
                }

                Text {
                    visible: logModel.count > 0

                    text: logModel.count + qsTr(" 条")

                    color: theme.textTertiary

                    font.pixelSize: theme.fCaption
                }

                Item {
                    Layout.fillWidth: true
                }

                Text {
                    text: logModel.errorCount + qsTr(" 条错误")

                    color: logModel.errorCount > 0
                           ? theme.danger
                           : theme.textSecondary

                    font.pixelSize: theme.fCaption
                }
            }

            ToolTip.visible: hovered
            ToolTip.delay: 700

            ToolTip.text: (
                win.logExpanded ? qsTr("收起日志") : qsTr("展开日志")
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

                ScrollBar.vertical: ScrollBar {
                    width: theme.scrollbarWidth   // A5.1：滚动条交互宽度 12/14
                }

                delegate: Text {
                    required property string line
                    required property bool errorLine

                    width: Math.max(0, logArea.width - 16)
                    // A5.1：日志行高 21/24（文本自然高度不够时托底）
                    height: Math.max(theme.logRowHeight, implicitHeight)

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

                text: qsTr("暂无处理日志")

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

        title: qsTr("选择负荷数据文件")

        fileMode: NativeDialogs.FileDialog.OpenFiles

        nameFilters: [
            "Excel / CSV (*.xlsx *.xls *.xlsm *.xlsb *.csv)",
            qsTr("Excel 文件 (*.xlsx *.xls *.xlsm *.xlsb)"),
            qsTr("CSV 文件 (*.csv)"),
            qsTr("所有文件 (*)")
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

        title: qsTr("选择负荷数据文件夹")

        onAccepted: {
            if (!win.editable)
                return

            const urls = [selectedFolder]

            // 复用现有文件夹拖放链路，不新增后台方法。
            if (!app.input.canDrop(urls)) {
                notices.warning(
                    qsTr("无法添加文件夹"),
                    qsTr("所选文件夹无法读取，或不包含支持的数据文件。")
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
        enter: LgPopupIn {}
        exit: LgPopupOut {}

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

        title: item ? (item.title || qsTr("提示")) : qsTr("提示")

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
                    Accessible.name: qsTr("通知内容")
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

                LgButton {
                    visible: noticeDialog.generation
                             && !!noticeDialog.item.directory

                    text: qsTr("打开输出目录")
                    variant: "primary"

                    onClicked: notices.resolve("openDirectory")
                }

                LgButton {
                    visible: noticeDialog.generation
                             && !!noticeDialog.item.directory

                    text: qsTr("复制路径")
                    variant: "secondary"

                    onClicked: notices.resolve("copyDirectory")
                }

                LgButton {
                    visible: noticeDialog.generation
                             && !!noticeDialog.item.report

                    text: qsTr("打开报告")
                    variant: "secondary"

                    onClicked: notices.resolve("openReport")
                }

                LgButton {
                    visible: noticeDialog.generation
                             && app.canRetryFailed

                    text: qsTr("重试失败项")
                    variant: "secondary"

                    enabled: win.editable

                    onClicked: {
                        notices.resolve("close")
                        win.retryFailed()
                    }
                }

                LgButton {
                    visible: noticeDialog.generation
                             && !!noticeDialog.item.canReturn

                    text: qsTr("返回预览")
                    variant: "secondary"

                    onClicked: notices.resolve("returnPreview")
                }

                LgButton {
                    visible: noticeDialog.errorNotice
                             || (
                                 noticeDialog.generation
                                 && app.canRetryFailed
                             )

                    text: qsTr("复制错误信息")
                    variant: "secondary"

                    onClicked: {
                        noticeMessage.selectAll()
                        noticeMessage.copy()
                        noticeMessage.deselect()

                        win.showStatus(qsTr("已复制错误信息"))
                    }
                }

                LgButton {
                    visible: noticeDialog.question

                    text: qsTr("确认")
                    variant: "primary"

                    onClicked: notices.resolve("yes")
                }

                LgButton {
                    visible: noticeDialog.question

                    text: qsTr("取消")
                    variant: "secondary"

                    onClicked: notices.resolve("no")
                }

                LgButton {
                    visible: !!noticeDialog.item
                             && !noticeDialog.question

                    text: qsTr("关闭")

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
                qsTr("已选择时段策略：") + province
            )
        }

        function onStrategySaved(province) {
            logModel.appendMessage(
                qsTr("已保存时段策略：") + province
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

    // 窗口进场：内容淡入 + 0.985→1；退场：160ms 淡出后再真正关窗。
    LgWindowFade {
        id: windowFade

        target: win.contentItem
        inDuration: 300
        outDuration: 160
    }

    Connections {
        target: windowFade

        function onFinished() {
            if (win.allowClose)
                return

            win.allowClose = true
            win.close()

            // 直接退出事件循环，避免其它顶层窗口否决退出广播。
            Qt.exit(0)
        }
    }

    onClosing: function(close) {
        // Quit 广播（app.quitRequested）或隐藏态被程序化 close 时必须放行，
        // 否则 Qt 6.11 的退出请求会被否决、app.exec() 永不返回。
        if (win.allowClose || !win.visible || app.quitRequested) {
            close.accepted = true
            return
        }

        close.accepted = false
        windowFade.leave()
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
