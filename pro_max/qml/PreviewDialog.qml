import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtCore
import "strategy" as Strategy

ApplicationWindow {
    id: root

    required property var host

    readonly property var b: host.preview
    readonly property var v: b.view
    readonly property var f: v.form || ({})

    // 2026-12-26 UI 审查：原写的 theme.bg / theme.bgCard / theme.bgSoft / theme.text /
    // theme.line / theme.radM / theme.fsBody 都不在 lgui.theme.theme_map 里（代码的 token 名
    // 是 bgBase / bgPanel / bgRaised / textPrimary / textSecondary / lineSubtle / rad2 / fs3）→
    // 全部落到 palette.* 兜底 → 预览窗口永远是系统默认亮色（深色主题下白底黑字，主题没生效）。
    readonly property color bg:
        theme.bgBase || palette.window

    readonly property color surface:
        theme.bgPanel || palette.base

    readonly property color raised:
        theme.bgRaised || palette.alternateBase

    readonly property color fg:
        theme.textPrimary || palette.text

    readonly property color muted:
        theme.textSecondary || palette.mid

    readonly property color accent:
        theme.accent || palette.highlight

    readonly property color borderColor:
        theme.lineSubtle || palette.mid

    readonly property color danger:
        theme.danger || "#C0392B"

    readonly property int radius:
        theme.rad2 || 8

    readonly property int bodySize:
        theme.fs3 || 13

    // 2026-12-26 GPT 看图：预览窗里还残留浅色 Basic 控件（ComboBox/TextField 默认配色）。
    // 把 palette 接到主题色（Pro 的 PreviewDialog 早就有这十条，Pro Max 漏了）。
    palette.window: bg
    palette.windowText: fg
    palette.base: surface
    palette.text: fg
    palette.button: raised
    palette.buttonText: fg
    palette.highlight: accent
    palette.highlightedText: theme.accentInk || "#1A1408"
    palette.placeholderText: muted
    palette.mid: borderColor

    property bool compact: false
    property bool gridMode: false
    property bool programmaticClose: false

    property int currentTab: 0

    visible: false
    width: 1400
    height: 900
    minimumWidth: 1000
    minimumHeight: 560

    color: bg

    modality: Qt.WindowModal

    flags: Qt.Window
           | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint
           | Qt.WindowMinMaxButtonsHint
           | Qt.WindowCloseButtonHint

    title: "负荷曲线预览与设置"

    Settings {
        id: saved
        category: "ProMaxPreview"

        property real splitRatio: 0.34
    }

    function showPreview() {
        if (!b.active)
            return

        compact = false
        gridMode = false
        currentTab = 0

        programmaticClose = false

        showMaximized()
        raise()
        requestActivate()

        Qt.callLater(function() {
            sidebar.SplitView.preferredWidth =
                Math.max(365, split.width * saved.splitRatio)
        })
    }

    function closeFromBridge() {
        if (split.width > 0 && !compact) {
            saved.splitRatio = Math.max(
                0.24,
                Math.min(0.60, sidebar.width / split.width)
            )
        }

        programmaticClose = true
        popups.dismissAll()
        hide()
        programmaticClose = false
    }

    function setHighlight(index) {
        const modes = [
            "none", "weekend", "holiday", "grouped"
        ]

        if (index >= 2 && !b.capabilities.holiday)
            return

        b.setField("highlight_mode", modes[index])
    }

    function requestCancel() {
        if (b.active)
            b.reject()
    }

    function switchGrid(enabled) {
        gridMode = enabled
        b.setGridMode(enabled)
    }

    onClosing: function(close) {
        // !visible：Qt 的 Quit 广播会 close() 每个还持平台句柄的顶层窗口，
        // 隐藏的窗口不能再把整个 Quit ignore 掉。
        if (programmaticClose || !b.active || !visible) {
            close.accepted = true
            return
        }

        close.accepted = false
        requestCancel()
    }

    Connections {
        target: root.host

        function onDialogRequested(token, kind, payload) {
            if (kind === "preview" && root.b.active)
                root.showPreview()
        }
    }

    Connections {
        target: root.b

        function onFinished() {
            root.closeFromBridge()
        }
    }

    Shortcut {
        sequence: "Escape"
        enabled: root.visible && !popups.modalOpen

        onActivated: root.requestCancel()
    }

    Shortcut {
        sequence: "Ctrl+1"
        enabled: root.visible && !popups.modalOpen
        onActivated: root.setHighlight(0)
    }

    Shortcut {
        sequence: "Ctrl+2"
        enabled: root.visible && !popups.modalOpen
        onActivated: root.setHighlight(1)
    }

    Shortcut {
        sequence: "Ctrl+3"
        enabled: root.visible && !popups.modalOpen
        onActivated: root.setHighlight(2)
    }

    Shortcut {
        sequence: "Ctrl+4"
        enabled: root.visible && !popups.modalOpen
        onActivated: root.setHighlight(3)
    }

    Shortcut {
        sequence: "Left"

        enabled: root.visible
                 && !popups.modalOpen
                 && !root.b.busy
                 && !root.editingText()

        onActivated: root.b.move(-1)
    }

    Shortcut {
        sequence: "Right"

        enabled: root.visible
                 && !popups.modalOpen
                 && !root.b.busy
                 && !root.editingText()

        onActivated: root.b.move(1)
    }

    function editingText() {
        const item = root.activeFocusItem

        return item
               && (
                   item instanceof TextInput
                   || item instanceof TextEdit
               )
    }

    header: ToolBar {
        background: Rectangle {
            color: root.surface
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14

            spacing: 8

            Label {
                text: "负荷曲线预览"
                color: root.fg
                font.bold: true
                font.pixelSize: root.bodySize + 3
            }

            Label {
                text: root.v.asset
                      ? root.v.asset + "  ·  " + root.v.month
                      : ""

                color: root.muted

                Layout.fillWidth: true

                elide: Text.ElideMiddle
            }

            Label {
                text: root.b.cacheProgress
                color: root.accent
                font.pixelSize: root.bodySize
            }

            BusyIndicator {
                running: root.b.busy
                visible: running

                Layout.preferredWidth: 24
                Layout.preferredHeight: 24
            }

            // B8-05：专业分析入口（Ultra ProfessionalWindow）
            Button {
                implicitHeight: theme.ctlMd
                text: "专业分析"
                enabled: root.b.active

                onClicked: profMenu.open()

                Menu {
                    id: profMenu
                    y: parent.height

                    MenuItem {
                        text: "模式 A · 需量管理"
                        onTriggered: root.b.openProfessional("A")
                    }

                    MenuItem {
                        text: "模式 B · 纯光伏消纳"
                        onTriggered: root.b.openProfessional("B")
                    }

                    MenuItem {
                        text: "模式 C · 光伏 + 峰谷"
                        onTriggered: root.b.openProfessional("C")
                    }
                }
            }

            Strategy.StrategyButton {
                text: "充放电策略管理"
                skin: root.host.skin
                onClicked: strategyManager.openManager()
            }
        }
    }

    SplitView {
        id: split

        anchors.fill: parent
        anchors.margins: 8

        orientation: Qt.Horizontal

        handle: Rectangle {
            implicitWidth: 6

            color: SplitHandle.hovered
                   ? root.accent
                   : root.borderColor
        }

        Rectangle {
            id: sidebar

            visible: !root.compact

            SplitView.minimumWidth: 365
            SplitView.preferredWidth: 455
            SplitView.maximumWidth: Math.max(
                365, split.width * 0.60
            )

            color: root.surface

            radius: root.radius

            border.color: root.borderColor

            RowLayout {
                anchors.fill: parent
                spacing: 0

                Rectangle {
                    Layout.preferredWidth: 62
                    Layout.fillHeight: true

                    color: root.raised
                    radius: root.radius

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 5

                        spacing: 5

                        Repeater {
                            model: [
                                {
                                    icon: "",
                                    label: "数据",
                                    tip: "数据分组与导航"
                                },
                                {
                                    icon: "",
                                    label: "曲线",
                                    tip: "曲线显示与数据处理"
                                },
                                {
                                    icon: "",
                                    label: "策略",
                                    tip: "省份策略与倍率"
                                },
                                {
                                    icon: "",
                                    label: "输出",
                                    tip: "模板、输出与导出"
                                }
                            ]

                            delegate: Button {
                                id: tabBtn
                                required property int index
                                required property var modelData

                                Layout.fillWidth: true
                                Layout.preferredHeight: 66

                                text: modelData.icon
                                      + "\n"
                                      + modelData.label

                                highlighted: root.currentTab === index

                                // 2026-12-26 GPT 看图：选中的页签反而比未选中还暗（Basic 的 highlighted 只管一点点）。
                                // 改成显式：选中 = accent 底 + accentInk 字；未选 = raised 底 + muted 字。
                                background: Rectangle {
                                    radius: 8
                                    color: tabBtn.highlighted ? root.accent : root.raised
                                    border.width: 1
                                    border.color: tabBtn.highlighted ? root.accent : root.borderColor
                                }

                                contentItem: Text {
                                    text: tabBtn.text
                                    font.pixelSize: 12
                                    font.bold: tabBtn.highlighted
                                    color: tabBtn.highlighted
                                           ? (theme.accentInk || "#1A1408")
                                           : root.muted
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }

                                ToolTip.visible: hovered
                                ToolTip.text: modelData.tip

                                onClicked: root.currentTab = index
                            }
                        }

                        Item {
                            Layout.fillHeight: true
                        }
                    }
                }

                StackLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Layout.margins: 10

                    currentIndex: root.currentTab

                    PreviewDataPanel {
                        ui: root
                        dialogs: popups
                    }

                    PreviewCurvePanel {
                        ui: root
                        dialogs: popups
                    }

                    PreviewStrategyPanel {
                        ui: root
                        dialogs: popups
                    }

                    PreviewOutputPanel {
                        ui: root
                        dialogs: popups
                    }
                }
            }
        }

        PreviewChart {
            id: chart

            ui: root
            dialogs: popups

            SplitView.fillWidth: true
            SplitView.minimumWidth: 420
        }
    }

    footer: ToolBar {
        background: Rectangle {
            color: root.surface
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14

            spacing: 10

            Label {
                text: "已勾选 "
                      + (root.v.selectedCount || 0)
                      + " / "
                      + (root.v.validCount || 0)
                      + " 组"

                color: root.accent
                font.bold: true
            }

            Label {
                text: "图表区：滚轮切换分组　Ctrl+滚轮缩放"

                color: root.muted
                font.pixelSize: Math.max(10, root.bodySize - 2)
            }

            Label {
                Layout.fillWidth: true

                text: root.b.busy
                      ? "正在处理，请稍候…"
                      : (root.f.output_dir || "")

                color: root.muted
                elide: Text.ElideMiddle
            }

            Button {
                text: "恢复默认"
                implicitHeight: theme.ctlMd

                enabled: root.b.active && !root.b.busy

                onClicked: popups.confirm(
                    "恢复默认",
                    "恢复倍率、容量设置、标题和初始输出目录？",
                    function() {
                        root.b.resetDefaults()
                    }
                )
            }

            Button {
                text: "取消"
                implicitHeight: theme.ctlMd

                enabled: root.b.active

                onClicked: root.requestCancel()
            }

            Button {
                text: "生成图表"
                implicitHeight: theme.ctlMd

                highlighted: true

                enabled: root.b.active
                         && !root.b.busy
                         && (root.v.selectedCount || 0) > 0

                onClicked: root.b.finish()
            }
        }
    }

    PreviewPopups {
        id: popups
        ui: root
    }

    ProfessionalWindow {
        id: professionalWindow
        bridge: root.b.professional
        skin: root.host.skin
    }

    Strategy.StrategyManager {
        id: strategyManager
        api: strategyApi
        skin: root.host.skin
        transientParent: root
    }

    // C1：capabilities.strategyManager——invoke("strategy") 发信号 → 打开策略管理器
    Connections {
        target: root.b

        function onStrategyManagerRequested() {
            strategyManager.openManager()
        }
    }
}
