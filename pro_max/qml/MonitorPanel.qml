// REPLACE: pro_max/qml/MonitorPanel.qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

Rectangle {
    id: root

    color: theme.surface

    // 面板顶部极轻的受光渐变：让表面像材质，不像平涂色块。
    gradient: Gradient {
        GradientStop { position: 0.0; color: theme.surfaceTop }
        GradientStop { position: 0.16; color: theme.surface }
        GradientStop { position: 1.0; color: theme.surface }
    }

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
    property string logLevel: qsTr("全部")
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
            return qsTr("处理失败")

        if (cancelling)
            return qsTr("正在取消")

        if (running)
            return qsTr("正在处理")

        if (completed)
            return errorCount > 0 ? qsTr("处理结束") : qsTr("处理完成")

        if (completedCount > 0)
            return qsTr("已有处理结果")

        return qsTr("等待开始")
    }

    readonly property string taskDescription: {
        if (failed)
            return app.status || qsTr("请查看处理日志")

        if (hasResults)
            return qsTr("成功 ") + successCount
                    + qsTr("  ·  警告 ") + warningCount
                    + qsTr("  ·  失败 ") + errorCount

        return fileCount > 0
                ? qsTr("已添加 ") + fileCount + qsTr(" 个文件")
                : qsTr("尚未添加文件")
    }

    readonly property string currentTaskText: {
        if (app.phase && String(app.phase).length)
            return String(app.phase)

        if (app.status && String(app.status).length)
            return String(app.status)

        return qsTr("正在准备任务")
    }

    readonly property string progressText: {
        // 文件完成数来自已有 fileRows 状态。
        // 只有进度上限与文件总数一致时才将 progress 作为文件数量使用。
        if (fileCount > 0 && app.progressMax === fileCount) {
            var count = Math.max(
                        completedCount,
                        Math.min(fileCount, Math.max(0, app.progress)))

            return qsTr("已完成 ") + Math.floor(count) + " / " + fileCount
        }

        if (fileCount > 0 && completedCount > 0)
            return qsTr("已完成 ") + completedCount + " / " + fileCount

        if (app.progressMax > 0)
            return qsTr("进度 ") + app.progress + " / " + app.progressMax

        return qsTr("正在准备")
    }

    readonly property int panelInset:
        width < 320 ? 12 : theme.workspacePadding   // A5.1 工作区边距 12/16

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
        qsTr("全部"),
        "info",
        "warning",
        "error",
        "title",
        "success"
    ]

    readonly property var levelLabels: [
        qsTr("全部"),
        qsTr("信息"),
        qsTr("警告"),
        qsTr("错误"),
        qsTr("标题"),
        qsTr("成功")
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

    component PanelCombo: LgCombo {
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

            if (logLevel !== qsTr("全部") && logLevel !== severity)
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
        logLevel = qsTr("全部")

        Qt.callLater(function() {
            root.rebuildLogs()
            Qt.callLater(root.positionAtLastError)
        })
    }

    function revealLastError() {
        logExpanded = true

        if (logLevel !== qsTr("全部") && logLevel !== "error") {
            logLevel = qsTr("全部")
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
                        text: root.stacked ? root.taskTitle : qsTr("任务")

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
                        text: qsTr("分析引擎")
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

                        model: [qsTr("基础"), qsTr("专业")]

                        currentIndex: root.engineMode === "professional"
                                      ? 1 : 0

                        onActivated: function(index) {
                            root.engineRequested(
                                        index === 0 ? "basic" : "professional")
                        }

                        Accessible.name: qsTr("分析引擎")

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text:
                            qsTr("基础：日常负荷查看与快速空间估算\n")
                            + qsTr("专业：储能诊断、经济测算与优化分析")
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

                    Accessible.name: qsTr("任务进度")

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
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0.0; color: theme.accentBottom }
                                GradientStop { position: 1.0; color: theme.accentTop }
                            }

                            Behavior on width {
                                enabled: theme.motionOn
                                NumberAnimation {
                                    duration: theme.motionState || theme.dur2
                                    easing.type: Easing.OutCubic
                                }
                            }
                        }

                        Rectangle {
                            id: indeterminateBar

                            visible: progress.indeterminate

                            width: parent.width * 0.24
                            height: parent.height

                            radius: 2.5
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0.0; color: theme.accentBottom }
                                GradientStop { position: 1.0; color: theme.accentTop }
                            }

                            // 无确定进度时使用移动短条，不伪造完成百分比；
                            // reduced-motion 时停在起点，不持续振荡。
                            SequentialAnimation on x {
                                running: progress.indeterminate
                                         && progress.visible
                                         && root.visible
                                         && theme.motionOn

                                loops: Animation.Infinite

                                NumberAnimation {
                                    from: 0
                                    to: Math.max(
                                            0,
                                            progress.availableWidth
                                            - indeterminateBar.width)

                                    duration: 1100
                                    easing.type: Easing.InOutCubic
                                }

                                NumberAnimation {
                                    to: 0
                                    duration: 1100
                                    easing.type: Easing.InOutCubic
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

                    text: qsTr("当前：") + root.currentTaskText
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
                        text: qsTr("成功 ") + root.successCount

                        color: root.successCount > 0
                               ? theme.ok : theme.textSecondary

                        font.pixelSize: theme.fCaption
                    }

                    Text {
                        text: qsTr("警告 ") + root.warningCount

                        color: root.warningCount > 0
                               ? theme.warn : theme.textSecondary

                        font.pixelSize: theme.fCaption
                    }

                    Text {
                        text: qsTr("失败 ") + root.errorCount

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
                        text: qsTr("打开目录")

                        outlined: true
                        enabled: root.outputEnabled

                        onClicked: root.openOutputRequested()
                    }

                    PanelButton {
                        visible: root.errorCount > 0

                        text: qsTr("选中失败项")
                        accentText: true
                        enabled: root.engineEnabled

                        onClicked: root.selectFailuresRequested()
                    }

                    PanelButton {
                        visible: root.failed && root.errorCount === 0

                        text: qsTr("查看错误")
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

                    text: qsTr("处理日志")

                    Accessible.name: root.logExpanded
                                     ? qsTr("收起处理日志") : qsTr("展开处理日志")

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

                    text: qsTr("已暂停")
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

                    Accessible.name: qsTr("日志级别")

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: qsTr("筛选日志级别")
                }

                PanelButton {
                    id: pauseButton

                    visible: root.logExpanded

                    leftPadding: root.width < 320 ? 5 : 8
                    rightPadding: leftPadding

                    text: root.logsPaused ? qsTr("恢复") : qsTr("暂停")
                    accentText: root.logsPaused

                    onClicked: root.setLogsPaused(!root.logsPaused)

                    Accessible.name: root.logsPaused
                                     ? qsTr("恢复日志显示") : qsTr("暂停日志显示")

                    ToolTip.visible: hovered
                    ToolTip.delay: 500

                    ToolTip.text: root.logsPaused
                                  ? qsTr("恢复日志显示")
                                  : qsTr("暂停日志显示，不取消处理任务")
                }

                PanelButton {
                    id: logMoreButton

                    // A5.1：图标按钮 28×28 / 32×32
                    implicitWidth: theme.iconButtonSize
                    implicitHeight: theme.iconButtonSize

                    leftPadding: 0
                    rightPadding: 0

                    text: "…"

                    Accessible.name: qsTr("更多日志命令")

                    onClicked: logMenu.popup(
                                   logMoreButton,
                                   0,
                                   logMoreButton.height)

                    LgMenu {
                        id: logMenu

                        LgMenuItem {
                            text: root.logExpanded
                                  ? qsTr("收起日志") : qsTr("展开日志")

                            onTriggered: root.toggleLogs()
                        }

                        LgMenuItem {
                            text: root.logsPaused
                                  ? qsTr("恢复日志显示") : qsTr("暂停日志显示")

                            onTriggered: root.setLogsPaused(!root.logsPaused)
                        }

                        MenuSeparator {}

                        LgMenuItem {
                            text: qsTr("定位最近错误")

                            enabled: logs.count > 0 || root.failed

                            onTriggered: root.revealLastError()
                        }

                        LgMenuItem {
                            text: qsTr("滚动到底部")
                            enabled: logs.count > 0

                            onTriggered: {
                                root.logExpanded = true
                                Qt.callLater(root.positionAtEnd)
                            }
                        }

                        MenuSeparator {}

                        LgMenuItem {
                            text: qsTr("打开日志目录")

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

                Accessible.name: qsTr("处理日志内容")

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                    width: theme.scrollbarWidth   // A5.1：滚动条交互宽度 12/14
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
                                theme.logRowHeight,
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

                visible: logs.count === 0 && root.logLevel !== qsTr("全部")

                text: qsTr("没有匹配当前级别的日志")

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
