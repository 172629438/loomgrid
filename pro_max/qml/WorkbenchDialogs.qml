import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native
import QtCore as Core
import QtQuick.Effects
import "../../qml_kit"

Item {
    id: root

    property var notices: []
    property var currentNotice: ({})
    property var result: ({})
    property var batchDirs: []
    property int tourStep: 0
    // 主窗工作区（不含弹层）：模态玻璃背景的取景源，由 Main.qml 注入。
    property Item backdropSource: null

    readonly property bool closeQuestionActive:
        noticeDialog.visible && currentNotice.title === "确认退出"

    readonly property bool modalOpen:
        noticeDialog.visible || settingsDlg.visible
        || helpDlg.visible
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
        motionBox.checked = s.enable_particles
        skipBox.checked = s.skip_animation
        debugBox.checked = s.debug
        welcomeBox.checked = s.show_welcome
        chartDarkBox.checked = s.chart_dark_theme
        autoOutputBox.checked = s.auto_open_dir
        // 界面配色：菜单即时切换，这里显示当前生效值。
        paletteBox.currentIndex = Math.max(
                    0, paletteBox.paletteKeys.indexOf(app.paletteName))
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
                + "使用添加文件或拖放，将 CSV、XLS、XLSX、XLSM、XLSB 文件导入工作台。"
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
            if (welcomeDlg.visible)
                return

            // 首次引导默认不重复显示。
            // 完成过引导后，尊重用户明确保存的显示偏好。
            welcomeAgain.checked = welcomeState.hasDismissed
                    && app.settings.show_welcome === true

            welcomeDlg.open()
        }

        function onCompleted(result) {
            root.result = result
            resultDlg.open()
        }
    }

    // Apple 式毛玻璃弹层背景：真实取景主窗工作区 → MultiEffect 模糊 → 半透明玻璃渐变 + 亮边 + 顶边高光。
    // 没有 backdropSource（单测/预览）时退化为纯玻璃渐变，不影响布局与交互。
    component GlassBackground: Item {
        id: glass

        property real panelRadius: theme.radiusPanel

        // 取景矩形必须随弹层定位/尺寸刷新（mapToItem 的结果不是响应式绑定）。
        function refreshBackdrop() {
            if (!root.backdropSource)
                return
            var p = glass.mapToItem(root.backdropSource, 0, 0)
            backdropShot.sourceRect = Qt.rect(p.x, p.y, glass.width, glass.height)
            backdropShot.scheduleUpdate()
        }

        onVisibleChanged: {
            if (visible)
                Qt.callLater(refreshBackdrop)
        }
        onXChanged: { if (visible) refreshBackdrop() }
        onYChanged: { if (visible) refreshBackdrop() }
        onWidthChanged: { if (visible) refreshBackdrop() }
        onHeightChanged: { if (visible) refreshBackdrop() }

        ShaderEffectSource {
            id: backdropShot

            anchors.fill: parent
            z: 1
            sourceItem: root.backdropSource
            live: false
            visible: root.backdropSource !== null
            sourceRect: Qt.rect(0, 0, glass.width, glass.height)
        }

        MultiEffect {
            anchors.fill: parent
            z: 2
            source: backdropShot
            visible: root.backdropSource !== null
            blurEnabled: true
            blur: theme.glassBlur || 1.0
            blurMax: 64
        }

        Rectangle {
            anchors.fill: parent
            z: 3
            radius: glass.panelRadius

            gradient: Gradient {
                GradientStop { position: 0.0; color: theme.glassTop }
                GradientStop { position: 1.0; color: theme.glassBottom }
            }

            border.width: 1
            border.color: theme.glassBorder

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: parent.radius
                anchors.rightMargin: parent.radius
                height: 1
                color: theme.glassHighlight
                opacity: 0.9
            }
        }
    }

    component Modal: Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        focus: true
        padding: 18

        Overlay.modal: Rectangle { color: theme.glassScrim }

        background: GlassBackground { }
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

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: "否"
                    visible: root.currentNotice.token !== undefined
                    highlighted: !root.currentNotice.defaultYes
                    onClicked: root.respond(false)
                }

                LgButton {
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
        width: Math.min(590, root.width - 60)
        height: Math.min(620, root.height - 40)
        title: "系统设置"

        standardButtons: Dialog.Ok | Dialog.Cancel

        onAccepted: app.saveSettings({
            "scan_workers": scanSpin.value,
            "plot_processes": plotSpin.value,
            "enable_particles": motionBox.checked,
            "skip_animation": skipBox.checked,
            "debug": debugBox.checked,
            "show_welcome": welcomeBox.checked,
            "chart_dark_theme": chartDarkBox.checked,
            "auto_open_dir": autoOutputBox.checked,
            "ui_palette": paletteBox.paletteKeys[paletteBox.currentIndex],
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

                    LgSpin {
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

                    LgSpin {
                        id: plotSpin
                        editable: true
                        from: 1
                        to: 8
                    }
                }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Label {
                        text: "界面配色"
                        color: theme.textPrimary
                        Layout.fillWidth: true
                    }

                    // 当前配色的气质标签 + 强调色样，选之前就知道它是什么味道。
                    Label {
                        text: theme.paletteMood || ""
                        color: theme.textTertiary
                        font.pixelSize: theme.fCaption
                    }

                    Rectangle {
                        Layout.preferredWidth: 10
                        Layout.preferredHeight: 10
                        radius: 5
                        color: theme.accent
                        border.width: 1
                        border.color: theme.accentEdge
                    }

                    LgCombo {
                        id: paletteBox
                        Layout.preferredWidth: 160
                        model: ["曜石黄铜", "墨玉青", "赤铜岩", "冷钢蓝"]
                        property var paletteKeys: [
                            "obsidian", "jade", "copper", "steel"
                        ]
                    }
                }
                LgCheck {
                    implicitHeight: theme.ctlSm
                    id: motionBox
                    text: "启用界面动效"
                }

                LgCheck {
                    implicitHeight: theme.ctlSm
                    id: skipBox
                    text: "跳过窗口入场动效"
                }

                LgCheck {
                    implicitHeight: theme.ctlSm
                    id: debugBox
                    text: "调试模式"
                }

                LgCheck {
                    implicitHeight: theme.ctlSm
                    id: welcomeBox
                    text: "启动时显示欢迎对话框"
                }

                LgCheck {
                    implicitHeight: theme.ctlSm
                    id: chartDarkBox
                    text: "默认使用暗色图表（独立于界面主题）"
                }

                LgCheck {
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

                    LgTextField {
                        id: logPath
                        Layout.fillWidth: true
                        selectByMouse: true
                    }

                    LgButton {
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

    // -----------------------------------------------------------------
    // C9 · 非阻塞首次引导
    //
    // show_welcome 仍由 AppBridge 负责读取和保存。
    // 本地仅记录是否完成过首次引导，用于区分默认 True 与后续主动勾选。
    // -----------------------------------------------------------------

    Core.Settings {
        id: welcomeState

        location: Core.StandardPaths.writableLocation(
                      Core.StandardPaths.AppConfigLocation)
                  + "/loomgrid-pro-max-welcome.ini"

        category: "QuickStart"

        property bool hasDismissed: false
    }

    // 欢迎层专用按钮，不改变其他对话框的 Button 样式。
    component WelcomeButton: Button {
        id: welcomeButton

        implicitWidth: Math.max(
                           88,
                           implicitContentWidth + leftPadding + rightPadding)
        implicitHeight: 34

        leftPadding: 14
        rightPadding: 14
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        font.pixelSize: 13
        font.weight: Font.Medium

        contentItem: Text {
            text: welcomeButton.text
            font: welcomeButton.font

            color: welcomeButton.highlighted
                   ? "#ffffff"
                   : theme.textPrimary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
            opacity: welcomeButton.enabled ? 1.0 : 0.45
        }

        background: Rectangle {
            radius: 2

            color: {
                if (welcomeButton.highlighted) {
                    if (welcomeButton.down)
                        return Qt.darker(theme.accent, 1.18)

                    if (welcomeButton.hovered)
                        return Qt.darker(theme.accent, 1.08)

                    return theme.accent
                }

                if (welcomeButton.down)
                    return Qt.alpha(theme.accent, 0.14)

                if (welcomeButton.hovered)
                    return Qt.alpha(theme.accent, 0.08)

                return welcomeButton.flat
                        ? "transparent"
                        : theme.bgPanel
            }

            border.width: welcomeButton.visualFocus ? 2 : 1

            border.color: {
                if (welcomeButton.visualFocus)
                    return theme.accent

                if (welcomeButton.highlighted || welcomeButton.flat)
                    return "transparent"

                return welcomeButton.hovered
                        ? theme.accent
                        : theme.lineSubtle
            }

            opacity: welcomeButton.enabled ? 1.0 : 0.45
        }
    }

    Popup {
        id: welcomeDlg

        parent: Overlay.overlay
        anchors.centerIn: parent

        width: Math.min(520, root.width - 60)
        height: Math.min(340, Math.max(0, root.height - 40))

        padding: 24

        // 非模态、不遮暗主窗口、不抢占启动时的键盘焦点。
        modal: false
        dim: false
        focus: false

        // 点击外部仍可操作主窗口，不因此意外关闭引导。
        closePolicy: Popup.CloseOnEscape

        // 所有关闭路径统一写回偏好，并在关闭后继续启动流程。
        onClosed: {
            app.setWelcomeVisible(welcomeAgain.checked)

            welcomeState.hasDismissed = true
            welcomeState.sync()

            Qt.callLater(function() {
                app.afterWelcome()
            })
        }

        background: GlassBackground { }

        contentItem: ScrollView {
            id: welcomeScroll

            clip: true

            contentWidth: availableWidth
            contentHeight: welcomeContent.implicitHeight

            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            ColumnLayout {
                id: welcomeContent

                width: Math.max(
                           0,
                           welcomeScroll.availableWidth
                           - welcomeScroll.effectiveScrollBarWidth)

                spacing: 10

                // 标题与关闭入口。
                RowLayout {
                    Layout.fillWidth: true
                    Layout.minimumHeight: 28

                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: "开始使用 LoomGrid Pro Max"

                        color: theme.textPrimary

                        font.pixelSize: 20
                        font.weight: Font.DemiBold

                        wrapMode: Text.Wrap
                        verticalAlignment: Text.AlignVCenter
                    }

                    WelcomeButton {
                        implicitWidth: 28
                        implicitHeight: 28

                        leftPadding: 0
                        rightPadding: 0

                        flat: true
                        text: "×"

                        Accessible.name: "关闭引导"

                        ToolTip.visible: hovered
                        ToolTip.delay: 500
                        ToolTip.text: "关闭引导"

                        onClicked: welcomeDlg.close()
                    }
                }

                // 产品说明。
                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: "导入负荷数据，完成曲线核对、储能分析与结果导出。"

                    color: theme.textSecondary
                    font.pixelSize: 14

                    wrapMode: Text.Wrap
                }

                // 三步快速入门，仅使用中性编号与线条。
                ColumnLayout {
                    Layout.fillWidth: true

                    spacing: 0

                    Repeater {
                        model: [
                            "添加 Excel 或 CSV 文件",
                            "核对字段映射与负荷曲线",
                            "生成图表或进入专业分析"
                        ]

                        delegate: RowLayout {
                            id: welcomeStep

                            required property int index
                            required property string modelData

                            Layout.fillWidth: true
                            Layout.minimumHeight: 34

                            spacing: 10

                            Rectangle {
                                implicitWidth: 20
                                implicitHeight: 20

                                Layout.minimumWidth: 20
                                Layout.maximumWidth: 20
                                Layout.minimumHeight: 20
                                Layout.maximumHeight: 20

                                Layout.alignment: Qt.AlignVCenter

                                radius: 10
                                color: "transparent"

                                border.width: 1
                                border.color: theme.lineSubtle

                                Text {
                                    anchors.centerIn: parent

                                    text: String(welcomeStep.index + 1)

                                    color: theme.textSecondary

                                    font.pixelSize: 12
                                    font.weight: Font.Medium
                                }
                            }

                            Text {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.alignment: Qt.AlignVCenter

                                text: welcomeStep.modelData

                                color: theme.textPrimary
                                font.pixelSize: 14

                                wrapMode: Text.Wrap
                            }
                        }
                    }
                }

                // 首次使用提示。
                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: "首次使用建议关闭快速模式，以便检查数据。"

                    color: theme.textSecondary
                    font.pixelSize: 13

                    wrapMode: Text.Wrap
                }

                // 操作区。极窄窗口下自动切换为单列。
                GridLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    columns: welcomeContent.width >= 220 ? 2 : 1

                    columnSpacing: 8
                    rowSpacing: 8

                    WelcomeButton {
                        Layout.alignment: Qt.AlignLeft | Qt.AlignVCenter
                        Layout.maximumWidth: welcomeContent.width

                        text: "查看手册"

                        onClicked: root.openManual()
                    }

                    WelcomeButton {
                        Layout.alignment: Qt.AlignRight | Qt.AlignVCenter
                        Layout.maximumWidth: welcomeContent.width

                        text: "关闭引导"
                        highlighted: true

                        onClicked: welcomeDlg.close()
                    }
                }

                // 首次默认不勾选；后续由已保存的显示偏好初始化。
                LgCheck {
                    id: welcomeAgain

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 28

                    padding: 0
                    spacing: 8

                    checked: false

                    text: "下次启动时显示欢迎页"

                    font.pixelSize: 13

                    contentItem: Text {
                        text: welcomeAgain.text
                        font: welcomeAgain.font

                        color: theme.textSecondary

                        leftPadding: welcomeAgain.indicator.width
                                     + welcomeAgain.spacing

                        verticalAlignment: Text.AlignVCenter
                        wrapMode: Text.Wrap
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

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: "上一步"
                    enabled: root.tourStep > 0
                    onClicked: root.tourStep--
                }

                Item { Layout.fillWidth: true }

                LgButton {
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
        height: Math.min(450, root.height - 40)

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

            LgTextField {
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
                    wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.PlainText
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

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: "打开文件夹"
                    onClicked: app.openOutput()
                }

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: "复制路径"
                    onClicked: app.copyText(root.result.output_dir)
                }

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: "打开报告"
                    enabled: !!root.result.report
                    onClicked: app.openPath(root.result.report)
                }

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: "Excel 明细"
                    enabled: !!root.result.excel
                    onClicked: app.openPath(root.result.excel)
                }

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: "重试失败项"
                    visible: root.result.canRetry === true

                    onClicked: {
                        resultDlg.close()
                        retryEncoding.currentIndex = Math.max(
                                    0, retryEncoding.find(
                                        app.settings.last_csv_encoding))
                        retryDlg.open()
                    }
                }

                LgButton {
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

            LgCombo {
                id: retryEncoding
                Layout.fillWidth: true

                model: [
                    "auto", "utf-8", "utf-8-sig",
                    "gb18030", "gbk", "gb2312", "latin1"
                ]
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

            LgButton {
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

                    LgButton {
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

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: "取消"
                    onClicked: batchDlg.close()
                }

                LgButton {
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

            if (folderPicker.targetKind === "log") {
                logPath.text = folder
            } else if (root.batchDirs.indexOf(folder) < 0) {
                root.batchDirs = root.batchDirs.concat([folder])
            }
        }
    }
}
