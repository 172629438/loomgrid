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

