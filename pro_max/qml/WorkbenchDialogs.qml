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
