import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "strategy"

ApplicationWindow {
    id: win
    width: 1120
    height: 760
    minimumWidth: 960
    minimumHeight: 560
    visible: true
    title: "LoomGrid Pro"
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

    property string logBuffer: ""
    // compact 断点：窄窗自动收起日志面板（可手动展开）
    property bool logExpanded: true
    onWidthChanged: if (width < 1000) logExpanded = false

    // 子组件属性与 context property 同名（tools）时，`tools: tools` 会自引用成 undefined
    // （Qt 6 绑定作用域先看对象自身属性）。由根窗口接住 context property，再显式传下去。
    readonly property var toolsBridge: tools

    menuBar: MainMenuBar {
        tools: win.toolsBridge
        editable: !app.busy && !app.input.scanning
        hasFiles: app.files.length > 0
        canStart: !app.busy && !app.input.scanning && app.files.length > 0
        darkMode: app.themeName === "deep"
        onAddRequested: fileDialog.open()
        onClearRequested: filePanel.requestClear()
        onStartRequested: app.start()
        onToggleThemeRequested: app.toggleTheme()
        onExitRequested: win.close()
    }

    MainLogModel { id: logModel }

    MainNoticeQueue {
        id: notices
        tools: win.toolsBridge
    }

    Connections {
        target: notices
        function onLogRequested(message) { logModel.appendMessage(message) }
        function onStatusRequested(message) { win.logBuffer += message + "\n" }
        function onDisplayRequested() { noticeDialog.open() }
        function onCurrentChanged() {
            if (notices.current === null)
                noticeDialog.close()
        }
        function onCloseRequested() { win.close() }
    }

    Dialog {
        id: noticeDialog

        property var item: notices.current

        modal: true
        anchors.centerIn: parent
        width: Math.min(560, win.width - 48)
        closePolicy: Popup.NoAutoClose
        title: item ? (item.title || "提示") : "提示"
        padding: 20

        background: Rectangle {
            color: theme.bgPanel
            radius: 12
            border.width: 1
            border.color: theme.lineSubtle
        }

        contentItem: ColumnLayout {
            spacing: 12

            ScrollView {
                Layout.fillWidth: true
                Layout.maximumHeight: 320
                clip: true

                TextArea {
                    text: noticeDialog.item ? (noticeDialog.item.message || "") : ""
                    color: theme.textPrimary
                    readOnly: true
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap
                    background: null
                }
            }

            Flow {
                Layout.fillWidth: true
                spacing: 8

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                    text: "打开输出目录"
                    onClicked: notices.resolve("openDirectory")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                    text: "复制路径"
                    variant: "secondary"
                    onClicked: notices.resolve("copyDirectory")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                             && !!noticeDialog.item.report
                    text: "打开报告"
                    variant: "secondary"
                    onClicked: notices.resolve("openReport")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                             && app.canRetryFailed
                    text: "重试失败项"
                    variant: "secondary"
                    onClicked: {
                        notices.resolve("close")
                        app.retryFailed()
                    }
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "generation"
                             && !!noticeDialog.item.canReturn
                    text: "返回预览"
                    variant: "secondary"
                    onClicked: notices.resolve("returnPreview")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "question"
                    text: "确认"
                    onClicked: notices.resolve("yes")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind === "question"
                    text: "取消"
                    variant: "secondary"
                    onClicked: notices.resolve("no")
                }

                LgBtn {
                    visible: noticeDialog.item !== null
                             && noticeDialog.item.kind !== "question"
                    text: "关闭"
                    onClicked: notices.resolve("close")
                }
            }
        }
    }

    Component.onCompleted: app.enableUiDialogs()

    // LgBtn 已提到 pro/qml/LgBtn.qml（Main / PreviewDialog / ExportConfirmDialog 共用）

    StrategyManager {
        id: strategyManager
        transientParent: win
    }

    Connections {
        target: app.strategy

        function onStrategySelected(province) {
            win.logBuffer += "已选择时段策略：" + province + "\n"
        }

        function onStrategySaved(province) {
            win.logBuffer += "已保存时段策略：" + province + "\n"
        }
    }

    FileDialog {
        id: fileDialog
        title: "选择负荷数据文件"
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Excel / CSV (*.xlsx *.xls *.csv)", "所有文件 (*)"]
        onAccepted: app.addFiles(selectedFiles)
    }

    Connections {
        target: app
        function onLogLine(line) { win.logBuffer += line + "\n"; logModel.appendMessage(line) }
        function onDialogRequested(token, kind, payload) {
            if (kind === "preview") {
                if (payload && payload.resume_preview === true) {
                    // 从导出确认「返回预览窗口」：复用上次会话，新 token 重绑
                    if (app.preview.resumeFor(token, (payload.highlight_flags || {}))) {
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
            }
            else if (kind === "export_confirm") exportDlg.openFor(token, payload)
            else if (kind === "mapping") mappingDlg.openFor(token, payload)
        }
    }

    header: Rectangle {
        height: 56
        color: theme.bgPanel

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: theme.lineSubtle
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 20
            anchors.rightMargin: 20
            spacing: 12

            Rectangle { width: 6; height: 22; radius: 3; color: theme.accent }
            Text { text: "LoomGrid"; color: theme.textPrimary; font.pixelSize: theme.fs5; font.bold: true }
            Text { text: "Pro"; color: theme.accent; font.pixelSize: theme.fs5; font.bold: true }
            Text { text: "负荷曲线批量生成 · refactor of Fusion v2.3.40"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
            Item { Layout.fillWidth: true }
            LgBtn {
                text: app.strategy.selected
                      ? "时段策略 · " + app.strategy.selected
                      : "时段策略"
                variant: "secondary"
                onClicked: strategyManager.openManager()
            }
            LgBtn { text: "打开输出"; variant: "ghost"; onClicked: tools.openOutput() }
            LgBtn { text: "切换主题"; variant: "ghost"; onClicked: app.toggleTheme() }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 16

        // 左：文件（FileListPanel：多选 / 右键菜单 / 全选 / Delete / 清空确认）
        // 2026-12-26 GPT：左欄 380 固定 → 窄窗时右欄被挤。改成随窗宽收（1120 时仍是 380，960 时 ≈326，地板 260）。
        FileListPanel {
            id: filePanel
            Layout.preferredWidth: Math.max(260, Math.min(380, win.width * 0.34))
            Layout.minimumWidth: 260
            Layout.fillHeight: true
            onAddRequested: fileDialog.open()
        }

        // 右：状态 + 日志
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 96
                color: theme.bgPanel
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 8

                    RowLayout {
                        spacing: 10
                        Text { text: "状态"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
                        Rectangle {
                            width: statusText.implicitWidth + 16
                            height: 22
                            radius: theme.rad1
                            color: theme.bgRaised
                            border.width: 1
                            border.color: app.busy ? theme.accent : theme.lineStrong
                            Text {
                                id: statusText
                                anchors.centerIn: parent
                                text: app.status
                                color: app.busy ? theme.accent : theme.textPrimary
                                font.pixelSize: theme.fs2
                            }
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: app.progressMax > 0 ? app.progress + " / " + app.progressMax : ""
                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }
                        // 2026-12-26 compact 断点：窄窗（<1000）自动收起日志，按钮可手动展开
                        LgBtn {
                            text: win.logExpanded ? "收起日志" : "展开日志"
                            variant: "secondary"
                            size: "sm"
                            onClicked: win.logExpanded = !win.logExpanded
                        }
                    }

                    ProgressBar {
                        Layout.fillWidth: true
                        from: 0
                        to: Math.max(1, app.progressMax)
                        value: app.progress
                        visible: app.progressMax > 0
                    }
                }
            }

            Rectangle {
                visible: win.logExpanded
                Layout.fillWidth: true
                Layout.fillHeight: win.logExpanded
                color: theme.bgPanel
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ListView {
                    id: logArea
                    anchors.fill: parent
                    anchors.margins: 12
                    clip: true
                    model: logModel
                    delegate: Text {
                        required property string line
                        text: line
                        color: theme.textSecondary
                        font.pixelSize: theme.fs2
                        width: logArea.width
                        wrapMode: Text.Wrap
                    }
                }
            }

            RowLayout {
                spacing: 10
                LgBtn {
                    text: "开始处理"
                    variant: "primary"
                    enabled: !app.busy && !app.input.scanning && app.files.length > 0
                    onClicked: app.start()
                }
                LgBtn {
                    text: "取消"
                    variant: "danger"
                    enabled: app.busy
                    onClicked: app.cancel()
                }
                CheckBox {
                    text: "快速模式（跳过预览设置，仍会显示导出确认）"
                    implicitHeight: theme.ctlSm
                    checked: tools.quickMode
                    onToggled: tools.setQuickMode(checked)
                }
                Item { Layout.fillWidth: true }
                Text { text: "v0.3 Beta · ADR-0001"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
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

    DropOverlay {
        id: windowDropOverlay
        anchors.fill: parent
        accepting: !app.busy && !app.input.scanning
    }

}
