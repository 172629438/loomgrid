import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "strategy" as Strategy
import "../../qml_kit"

ApplicationWindow {
    id: root

    required property var host

    readonly property var b: host.preview
    readonly property var v: b.view
    readonly property var f: v.form || ({})

    // 保留子面板、弹窗及图表依赖的原有 ui 属性。
    readonly property color bg: theme.bg
    readonly property color surface: theme.surface
    readonly property color raised: theme.surfaceRaised
    readonly property color fg: theme.textPrimary
    readonly property color muted: theme.textSecondary
    readonly property color accent: theme.accent
    readonly property color borderColor: theme.borderSubtle
    readonly property color danger: theme.danger
    readonly property int radius: theme.radiusPanel
    readonly property int bodySize: theme.fBody

    palette.window: bg
    palette.windowText: fg
    palette.base: theme.surfaceInput
    palette.alternateBase: theme.surfaceSubtle
    palette.text: fg
    palette.button: raised
    palette.buttonText: fg
    palette.highlight: accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.border
    palette.light: theme.borderSubtle
    palette.dark: theme.borderStrong
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary
    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled

    font.pixelSize: theme.fBody

    property bool compact: false
    property bool gridMode: false
    property bool programmaticClose: false

    property int currentTab: 0

    // C12 响应式断点：
    // 3：数据导航 + 图表 + 设置
    // 2：数据导航或设置 + 图表
    // 1：图表优先，最多展开一个辅助面板
    // 0：全宽图表，辅助面板使用临时覆盖层
    readonly property int layoutBand:
        width >= 1320 ? 3
        : width >= 1080 ? 2
        : width >= 900 ? 1
        : 0

    readonly property bool wideLayout: layoutBand === 3
    readonly property bool narrowLayout: layoutBand === 0

    readonly property int workspaceGap: 8

    readonly property int navigationWidth:
        Math.max(224, Math.min(264, Math.round(width * 0.17)))

    readonly property int settingsWidth:
        Math.max(296, Math.min(336, Math.round(width * 0.23)))

    property bool navigationRequested: true
    property bool settingsRequested: true

    readonly property bool navigationVisible:
        !compact
        && navigationRequested
        && (wideLayout || !settingsRequested)

    readonly property bool settingsVisible:
        !compact && settingsRequested

    readonly property bool navigationDocked:
        navigationVisible
        && layoutBand > 0
        && width - navigationWidth - workspaceGap * 3 >= 620

    readonly property bool settingsDocked:
        settingsVisible
        && layoutBand > 0
        && width - settingsWidth - workspaceGap * 3 >= 620

    readonly property bool navigationFloating:
        navigationVisible && !navigationDocked

    readonly property bool settingsFloating:
        settingsVisible && !settingsDocked

    readonly property bool temporaryPanelOpen:
        navigationFloating || settingsFloating

    readonly property int groupCount:
        Math.max(0, Number(v.count || 0))

    readonly property int currentGroup:
        Math.max(0, Number(v.current || 0))

    readonly property int selectedCount:
        Math.max(0, Number(v.selectedCount || 0))

    readonly property int validCount:
        Math.max(0, Number(v.validCount || 0))

    readonly property string objectTitle: {
        const asset = String(v.asset || "")
        const month = String(v.month || "")

        if (asset && month)
            return asset + " · " + month

        if (asset)
            return asset

        if (month)
            return month

        return "负荷曲线预览"
    }

    readonly property bool canMovePrevious:
        b.active && !b.busy && currentGroup > 0

    readonly property bool canMoveNext:
        b.active
        && !b.busy
        && currentGroup < groupCount - 1

    readonly property bool shortcutsEnabled:
        root.visible
        && root.b.active
        && !popups.modalOpen
        && !profMenu.visible
        && !generationMenu.visible
        && !chart.menuOpen

    // 桥接层没有暴露完整的分组模型。
    // 使用当前分组及已加载网格中的真实名称建立轻量索引；
    // 未加载的分组保留按编号直接导航的能力。
    property var groupTitles: ({})

    readonly property var visibleGridRows:
        gridMode ? b.gridRows : []

    visible: false

    width: 1440
    height: 900

    minimumWidth: 720
    minimumHeight: 520

    color: bg

    modality: Qt.WindowModal

    flags: Qt.Window
           | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint
           | Qt.WindowMinMaxButtonsHint
           | Qt.WindowCloseButtonHint

    title: "负荷曲线预览与设置"

    // 本窗口统一按钮样式，避免 Basic 默认按钮在深色主题下失配。
    component WorkButton: Button {
        id: control

        property bool primary: false
        property bool subtle: false
        property bool selected: false
        property string tip: ""

        hoverEnabled: true

        implicitHeight: control.primary
                        ? theme.primaryHeight
                        : theme.controlHeight

        implicitWidth: Math.max(
            32,
            contentItem.implicitWidth + leftPadding + rightPadding
        )

        leftPadding: 12
        rightPadding: 12
        topPadding: 0
        bottomPadding: 0

        font.pixelSize: theme.fControl
        font.bold: primary || selected

        Accessible.name: text

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled)
                    return control.subtle
                           ? theme.transparent
                           : theme.disabledBg

                if (control.primary) {
                    if (control.down)
                        return theme.accentPressed

                    if (control.hovered)
                        return theme.accentHover

                    return theme.accent
                }

                if (control.down)
                    return theme.surfacePressed

                if (control.selected)
                    return control.hovered
                           ? theme.selectionHover
                           : theme.selection

                if (control.hovered)
                    return theme.surfaceHover

                return control.subtle
                       ? theme.transparent
                       : theme.surfaceRaised
            }

            border.width: control.visualFocus ? 2 : 1

            border.color: {
                if (control.visualFocus)
                    return theme.focus

                if (control.primary || control.subtle)
                    return theme.transparent

                if (control.selected)
                    return theme.accent

                return theme.border
            }
        }

        contentItem: Text {
            text: control.text

            font: control.font

            color: !control.enabled
                   ? theme.textDisabled
                   : control.primary
                     ? theme.onAccent
                     : control.selected
                       ? theme.accent
                       : theme.textPrimary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }

        ToolTip.visible: hovered && tip.length > 0
        ToolTip.delay: 500
        ToolTip.text: tip
    }

    component SeparatorLine: Rectangle {
        implicitHeight: 1
        implicitWidth: 1

        color: theme.borderSubtle
    }

    component PanelTab: Button {
        id: tabControl

        property bool selected: false

        hoverEnabled: true
        focusPolicy: Qt.StrongFocus

        implicitHeight: theme.tabHeight
        implicitWidth: 56

        padding: 0

        font.pixelSize: theme.fControl
        font.bold: selected

        background: Rectangle {
            radius: theme.radiusCtl

            color: tabControl.down
                   ? theme.surfacePressed
                   : tabControl.hovered
                     ? theme.surfaceHover
                     : theme.transparent

            Behavior on color {
                ColorAnimation { duration: theme.motionOn ? theme.dur1 : 0 }
            }

            border.width: tabControl.visualFocus ? 2 : 0
            border.color: theme.focus
        }

        contentItem: Text {
            text: tabControl.text
            font: tabControl.font

            color: tabControl.selected
                   ? theme.accent
                   : theme.textSecondary

            Behavior on color {
                ColorAnimation { duration: theme.motionOn ? theme.dur1 : 0 }
            }

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
        }
    }

    function selectSettingsTab(index, focusTab) {
        var target = Math.max(0, Math.min(3, Number(index)))
        root.currentTab = target
        if (focusTab) {
            var item = settingsTabs.itemAt(target)
            if (item)
                item.forceActiveFocus()
        }
    }

    onCurrentTabChanged: {
        if (!stack)
            return
        if (!theme.motionOn) {
            stack.opacity = 1
            return
        }
        tabFadeIn.stop()
        stack.opacity = 0.35
        tabFadeIn.start()
    }

    NumberAnimation {
        id: tabFadeIn
        target: stack
        property: "opacity"
        to: 1
        duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
        easing.type: Easing.OutCubic
    }

    function resetResponsivePanels() {
        navigationRequested = layoutBand >= 2
        settingsRequested = layoutBand === 3
    }

    function toggleNavigation() {
        if (compact)
            compact = false

        const opening = !navigationVisible

        if (opening && !wideLayout)
            settingsRequested = false

        navigationRequested = opening

        if (opening)
            Qt.callLater(root.positionCurrentGroup)
    }

    function toggleSettings() {
        if (compact)
            compact = false

        const opening = !settingsVisible

        if (opening && layoutBand <= 1)
            navigationRequested = false

        settingsRequested = opening
    }

    function closeNavigation() {
        navigationRequested = false
    }

    function closeSettings() {
        settingsRequested = false
    }

    function closeTemporaryPanels() {
        if (navigationFloating)
            navigationRequested = false

        if (settingsFloating)
            settingsRequested = false
    }

    function toggleFocusMode() {
        compact = !compact

        if (!compact && navigationVisible)
            Qt.callLater(root.positionCurrentGroup)
    }

    function showPreview() {
        if (!b.active)
            return

        compact = false
        gridMode = false
        currentTab = 0

        programmaticClose = false

        groupTitles = ({})
        navigationSearch.clear()

        resetResponsivePanels()

        chart.resetSession()

        showMaximized()
        raise()
        requestActivate()
        windowFade.enter()

        Qt.callLater(function() {
            if (!root.visible || !root.b.active)
                return

            root.resetResponsivePanels()
            root.rememberGroupTitles()
            root.positionCurrentGroup()
        })
    }

    function closeFromBridge() {
        programmaticClose = true

        profMenu.close()
        generationMenu.close()

        chart.dismissMenus()
        popups.dismissAll()

        // 退场：淡出 150ms 后再 hide 并清理会话；reduced-motion 直接收尾。
        if (theme.motionOn && visible) {
            windowFade.leave()
            return
        }

        finishCloseFromBridge()
    }

    function finishCloseFromBridge() {
        hide()

        chart.clearSession()

        navigationSearch.clear()
        groupTitles = ({})

        programmaticClose = false
    }

    function setHighlight(index) {
        const modes = [
            "none",
            "weekend",
            "holiday",
            "grouped"
        ]

        if (index < 0 || index >= modes.length)
            return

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

        if (enabled)
            Qt.callLater(root.rememberGroupTitles)
    }

    function editingText() {
        const item = root.activeFocusItem

        return item
               && (
                   item instanceof TextInput
                   || item instanceof TextEdit
               )
    }

    function requestRemap() {
        if (!b.active || b.busy)
            return

        popups.confirm(
            "重新配置映射",
            "将关闭当前预览并重新开始文件映射，继续？",
            function() {
                if (root.b.active && !root.b.busy)
                    root.b.remap()
            }
        )
    }

    function requestResetDefaults() {
        if (!b.active || b.busy)
            return

        popups.confirm(
            "恢复默认",
            "恢复倍率、容量设置、标题和初始输出目录？",
            function() {
                if (root.b.active && !root.b.busy)
                    root.b.resetDefaults()
            }
        )
    }

    function navigateTo(index) {
        if (!b.active || b.busy)
            return

        if (index < 0 || index >= groupCount)
            return

        if (gridMode)
            switchGrid(false)

        b.navigate(index)

        if (navigationFloating)
            closeNavigation()
    }

    function rememberGroupTitles() {
        if (!root.visible || !b.active)
            return

        const entries = groupTitles

        let changed = false

        function remember(index, asset, month) {
            if (!Number.isInteger(index))
                return

            if (index < 0 || index >= root.groupCount)
                return

            const assetText = String(asset || "")
            const monthText = String(month || "")

            if (!assetText && !monthText)
                return

            const title = assetText && monthText
                          ? assetText + " · " + monthText
                          : assetText || monthText

            if (entries[index] !== title) {
                entries[index] = title
                changed = true
            }
        }

        if (!b.busy) {
            remember(
                root.currentGroup,
                root.v.asset,
                root.v.month
            )
        }

        const rows = root.visibleGridRows

        if (rows && typeof rows.length === "number") {
            for (let i = 0; i < rows.length; ++i) {
                const row = rows[i]

                if (!row || row.groupIndex === undefined)
                    continue

                remember(
                    Number(row.groupIndex),
                    row.asset,
                    row.month
                )
            }
        }

        if (changed)
            groupTitles = Object.assign({}, entries)
    }

    function filteredGroups(query) {
        const keyword = String(query || "")
                        .trim()
                        .toLowerCase()

        const total = root.groupCount

        if (!keyword)
            return total

        const result = []
        const titles = root.groupTitles

        const numeric = /^[0-9]+$/.test(keyword)

        for (let i = 0; i < total; ++i) {
            const numberText = String(i + 1)
            const name = String(titles[i] || "").toLowerCase()

            if ((numeric && numberText.indexOf(keyword) >= 0)
                    || name.indexOf(keyword) >= 0) {
                result.push(i)
            }
        }

        return result
    }

    function positionCurrentGroup() {
        if (!navigationVisible || navigationList.count <= 0)
            return

        const query = navigationSearch.text.trim()

        if (!query) {
            if (currentGroup < navigationList.count) {
                navigationList.positionViewAtIndex(
                    currentGroup,
                    ListView.Contain
                )
            }

            return
        }

        const rows = navigationList.model

        if (!rows || typeof rows.indexOf !== "function")
            return

        const index = rows.indexOf(currentGroup)

        if (index >= 0) {
            navigationList.positionViewAtIndex(
                index,
                ListView.Contain
            )
        }
    }

    onLayoutBandChanged: {
        resetResponsivePanels()

        if (visible)
            Qt.callLater(root.positionCurrentGroup)
    }

    onVChanged: {
        if (visible)
            Qt.callLater(root.rememberGroupTitles)
    }

    onCurrentGroupChanged: {
        if (visible) {
            Qt.callLater(root.rememberGroupTitles)
            Qt.callLater(root.positionCurrentGroup)
        }
    }

    onVisibleGridRowsChanged: {
        if (visible && gridMode)
            Qt.callLater(root.rememberGroupTitles)
    }

    onNavigationVisibleChanged: {
        if (navigationVisible && visible)
            Qt.callLater(root.positionCurrentGroup)
    }

    onClosing: function(close) {
        // 隐藏窗口不能阻止 Qt 的全局 Quit 广播。
        if (programmaticClose || !b.active || !visible) {
            close.accepted = true
            return
        }

        close.accepted = false
        requestCancel()
    }

    onVisibleChanged: {
        if (visible)
            windowFade.enter()
    }

    LgWindowFade {
        id: windowFade

        target: root.contentItem
        inDuration: 240
        outDuration: 150
    }

    Connections {
        target: windowFade

        function onFinished() {
            if (root.visible && root.programmaticClose)
                root.finishCloseFromBridge()
        }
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

        function onStrategyManagerRequested() {
            strategyManager.openManager()
        }
    }

    Shortcut {
        sequence: "Escape"

        enabled: root.shortcutsEnabled

        onActivated: {
            if (root.temporaryPanelOpen) {
                root.closeTemporaryPanels()
                return
            }

            if (root.compact) {
                root.compact = false
                return
            }

            root.requestCancel()
        }
    }

    Shortcut {
        sequence: "Ctrl+1"
        enabled: root.shortcutsEnabled
        onActivated: root.setHighlight(0)
    }

    Shortcut {
        sequence: "Ctrl+2"
        enabled: root.shortcutsEnabled
        onActivated: root.setHighlight(1)
    }

    Shortcut {
        sequence: "Ctrl+3"
        enabled: root.shortcutsEnabled
        onActivated: root.setHighlight(2)
    }

    Shortcut {
        sequence: "Ctrl+4"
        enabled: root.shortcutsEnabled
        onActivated: root.setHighlight(3)
    }

    Shortcut {
        sequence: "Left"

        enabled: root.shortcutsEnabled
                 && root.canMovePrevious
                 && !root.editingText()
                 && !root.temporaryPanelOpen

        onActivated: root.b.move(-1)
    }

    Shortcut {
        sequence: "Right"

        enabled: root.shortcutsEnabled
                 && root.canMoveNext
                 && !root.editingText()
                 && !root.temporaryPanelOpen

        onActivated: root.b.move(1)
    }

    // ============================================================
    // 顶部：流程步骤 + 当前对象操作栏
    // ============================================================

    header: ToolBar {
        id: previewHeader

        readonly property bool showSteps:
            root.layoutBand >= 2 && !root.compact

        implicitHeight: 44 + (showSteps ? 36 : 0)

        padding: 0

        background: Rectangle {
            color: theme.surface

            SeparatorLine {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
            }
        }

        contentItem: ColumnLayout {
            spacing: 0

            Item {
                visible: previewHeader.showSteps

                Layout.fillWidth: true
                Layout.preferredHeight: 36

                RowLayout {
                    anchors.centerIn: parent

                    spacing: 12

                    Repeater {
                        model: [
                            "字段映射",
                            "曲线预览",
                            "生成确认",
                            "生成"
                        ]

                        delegate: RowLayout {
                            id: step

                            required property int index
                            required property var modelData

                            readonly property bool current:
                                index === 1

                            readonly property bool completed:
                                index < 1

                            spacing: 8

                            Rectangle {
                                Layout.preferredWidth: 22
                                Layout.preferredHeight: 22

                                radius: 11

                                color: step.current
                                       ? theme.accent
                                       : step.completed
                                         ? theme.selection
                                         : theme.surfaceSubtle

                                border.width: step.current ? 0 : 1

                                border.color: step.completed
                                              ? theme.accent
                                              : theme.borderSubtle

                                Label {
                                    anchors.centerIn: parent

                                    text: String(step.index + 1)

                                    color: step.current
                                           ? theme.onAccent
                                           : step.completed
                                             ? theme.accent
                                             : theme.textTertiary

                                    font.pixelSize: theme.fCaption
                                    font.bold: step.current
                                }
                            }

                            Label {
                                text: step.modelData

                                color: step.current
                                       ? theme.textPrimary
                                       : step.completed
                                         ? theme.textSecondary
                                         : theme.textTertiary

                                font.pixelSize: theme.fControl
                                font.bold: step.current
                            }

                            Rectangle {
                                visible: step.index < 3

                                Layout.leftMargin: 8
                                Layout.preferredWidth: 52
                                Layout.preferredHeight: 1

                                color: step.completed
                                       ? theme.accent
                                       : theme.border
                            }
                        }
                    }
                }

                SeparatorLine {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 44

                RowLayout {
                    anchors.fill: parent

                    anchors.leftMargin: root.narrowLayout ? 10 : 16
                    anchors.rightMargin: root.narrowLayout ? 10 : 16

                    spacing: 6

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: root.objectTitle

                        color: theme.textPrimary

                        font.pixelSize: root.narrowLayout
                                        ? theme.fBodyStrong
                                        : theme.fSectionTitle

                        font.bold: true

                        elide: Text.ElideMiddle
                        textFormat: Text.PlainText

                        HoverHandler {
                            id: objectHover
                        }

                        ToolTip.visible: truncated && objectHover.hovered
                        ToolTip.delay: 500
                        ToolTip.text: text
                    }

                    BusyIndicator {
                        Layout.preferredWidth: 20
                        Layout.preferredHeight: 20

                        running: root.b.busy && root.visible
                        visible: running
                    }

                    WorkButton {
                        visible: !root.narrowLayout

                        text: "上一组"

                        subtle: true

                        enabled: root.canMovePrevious

                        tip: "上一组（左方向键）"

                        onClicked: root.b.move(-1)
                    }

                    Rectangle {
                        Layout.preferredWidth:
                            root.narrowLayout ? 148 : 166

                        Layout.preferredHeight: 32

                        radius: theme.radiusCtl

                        color: theme.surfaceInput
                        border.color: jump.activeFocus
                                      ? theme.focus
                                      : theme.border

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 2
                            anchors.rightMargin: 8

                            spacing: 4

                            LgSpin {
                                id: jump

                                Layout.preferredWidth:
                                    root.narrowLayout ? 90 : 104

                                Layout.preferredHeight: 30

                                editable: true

                                from: 1
                                to: Math.max(1, root.groupCount)

                                value: Math.min(
                                    to,
                                    root.currentGroup + 1
                                )

                                enabled: root.b.active
                                         && !root.b.busy
                                         && root.groupCount > 0

                                font.pixelSize: theme.fControl

                                background: Rectangle {
                                    color: theme.transparent
                                    radius: theme.radiusCtl
                                }

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "输入组号直接跳转"

                                onValueModified: {
                                    if (value - 1 !== root.currentGroup)
                                        root.navigateTo(value - 1)
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                text: "/ " + root.groupCount

                                color: theme.textSecondary

                                font.pixelSize: theme.fControl

                                horizontalAlignment: Text.AlignHCenter
                                verticalAlignment: Text.AlignVCenter

                                elide: Text.ElideRight
                            }
                        }
                    }

                    WorkButton {
                        visible: !root.narrowLayout

                        text: "下一组"

                        subtle: true

                        enabled: root.canMoveNext

                        tip: "下一组（右方向键）"

                        onClicked: root.b.move(1)
                    }

                    SeparatorLine {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: 22

                        Layout.leftMargin: 4
                        Layout.rightMargin: 4
                    }

                    WorkButton {
                        id: professionalButton

                        text: "专业分析"

                        enabled: root.b.active

                        tip: "选择专业分析模式或分析当前分组"

                        onClicked: profMenu.open()

                        LgMenu {
                            id: profMenu

                            y: professionalButton.height + 4

                            LgMenuItem {
                                text: "分析当前"

                                enabled: root.b.active
                                         && !root.b.busy
                                         && !!root.b.capabilities.professional

                                onTriggered: root.b.invoke("analyze")
                            }

                            MenuSeparator {}

                            LgMenuItem {
                                text: "模式 A · 需量管理"

                                enabled: root.b.active

                                onTriggered:
                                    root.b.openProfessional("A")
                            }

                            LgMenuItem {
                                text: "模式 B · 纯光伏消纳"

                                enabled: root.b.active

                                onTriggered:
                                    root.b.openProfessional("B")
                            }

                            LgMenuItem {
                                text: "模式 C · 光伏 + 峰谷"

                                enabled: root.b.active

                                onTriggered:
                                    root.b.openProfessional("C")
                            }
                        }
                    }

                    WorkButton {
                        text: root.compact
                              ? "退出专注"
                              : "专注模式"

                        selected: root.compact

                        tip: root.compact
                             ? "恢复数据导航、设置和日期状态"
                             : "隐藏辅助面板，扩大图表区域"

                        onClicked: root.toggleFocusMode()
                    }
                }
            }
        }
    }

    // ============================================================
    // 主工作区
    //
    // 图表始终为独立、稳定的实例。
    // 改变断点或展开临时面板不重建图表和四个设置面板。
    // ============================================================

    Item {
        id: workspace

        anchors.fill: parent

        clip: true

        PreviewChart {
            id: chart

            ui: root
            dialogs: popups

            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left
            anchors.right: parent.right

            anchors.topMargin: root.workspaceGap
            anchors.bottomMargin: root.workspaceGap

            anchors.leftMargin:
                root.navigationDocked
                ? root.navigationWidth + root.workspaceGap * 2
                : root.workspaceGap

            anchors.rightMargin:
                root.settingsDocked
                ? root.settingsWidth + root.workspaceGap * 2
                : root.workspaceGap

            z: 0
        }

        // 窄窗口临时面板遮罩，不改变底层图表的可用尺寸。
        Rectangle {
            id: temporaryScrim

            anchors.fill: parent

            z: 10

            visible: opacity > 0.01
            opacity: root.temporaryPanelOpen ? 1 : 0

            Behavior on opacity {
                NumberAnimation {
                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                    easing.type: Easing.OutCubic
                }
            }

            color: Qt.rgba(
                theme.textPrimary.r,
                theme.textPrimary.g,
                theme.textPrimary.b,
                0.13
            )

            MouseArea {
                anchors.fill: parent

                acceptedButtons: Qt.AllButtons

                onClicked: root.closeTemporaryPanels()

                onWheel: function(wheel) {
                    wheel.accepted = true
                }
            }
        }

        // ========================================================
        // 左侧：数据分组导航
        // ========================================================

        Rectangle {
            id: navigationPanel

            visible: opacity > 0.01
            opacity: root.navigationVisible ? 1 : 0

            transform: Translate {
                x: root.navigationVisible ? 0 : -(theme.motionLift || 6)
                Behavior on x {
                    NumberAnimation {
                        duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                        easing.type: Easing.OutCubic
                    }
                }
            }

            Behavior on opacity {
                NumberAnimation {
                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                    easing.type: Easing.OutCubic
                }
            }

            z: root.navigationFloating ? 20 : 2

            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.left: parent.left

            anchors.topMargin: root.workspaceGap
            anchors.bottomMargin: root.workspaceGap
            anchors.leftMargin: root.workspaceGap

            width: root.navigationFloating
                   ? Math.min(
                         296,
                         workspace.width - root.workspaceGap * 2
                     )
                   : root.navigationWidth

            color: theme.surface

            radius: theme.radiusPanel

            border.color: root.navigationFloating
                          ? theme.borderStrong
                          : theme.borderSubtle

            clip: true

            // 面板空白区域不穿透到遮罩或图表。
            MouseArea {
                anchors.fill: parent

                acceptedButtons: Qt.AllButtons

                onWheel: function(wheel) {
                    wheel.accepted = true
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 44

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 6

                        spacing: 6

                        Label {
                            text: "分组"

                            color: theme.textPrimary

                            font.pixelSize: theme.fSectionTitle
                            font.bold: true
                        }

                        Rectangle {
                            Layout.preferredWidth:
                                Math.max(28, groupCountLabel.implicitWidth + 14)

                            Layout.preferredHeight: 22

                            radius: 11

                            color: theme.surfaceSubtle

                            Label {
                                id: groupCountLabel

                                anchors.centerIn: parent

                                text: String(root.groupCount)

                                color: theme.textSecondary

                                font.pixelSize: theme.fCaption
                                font.bold: true
                            }
                        }

                        Item {
                            Layout.fillWidth: true
                        }

                        WorkButton {
                            Layout.preferredWidth: 30
                            Layout.preferredHeight: 30

                            leftPadding: 0
                            rightPadding: 0

                            subtle: true

                            text: "×"

                            font.pixelSize: theme.fSectionTitle

                            tip: "关闭数据导航"

                            Accessible.name: "关闭数据导航"

                            onClicked: root.closeNavigation()
                        }
                    }
                }

                LgTextField {
                    id: navigationSearch

                    Layout.fillWidth: true
                    Layout.leftMargin: 10
                    Layout.rightMargin: 10
                    Layout.bottomMargin: 10
                    Layout.preferredHeight: theme.inputHeight

                    placeholderText: "搜索组号或已加载名称"

                    selectByMouse: true

                    color: theme.textPrimary
                    placeholderTextColor: theme.textTertiary

                    selectionColor: theme.accent
                    selectedTextColor: theme.onAccent

                    font.pixelSize: theme.fControl

                    leftPadding: 10
                    rightPadding: text.length > 0 ? 30 : 10

                    background: Rectangle {
                        radius: theme.radiusCtl

                        color: theme.surfaceInput

                        border.width: navigationSearch.activeFocus ? 2 : 1

                        border.color: navigationSearch.activeFocus
                                      ? theme.focus
                                      : theme.border
                    }

                    WorkButton {
                        anchors.right: parent.right
                        anchors.rightMargin: 2
                        anchors.verticalCenter: parent.verticalCenter

                        width: 26
                        height: 26

                        visible: navigationSearch.text.length > 0

                        leftPadding: 0
                        rightPadding: 0

                        subtle: true

                        text: "×"

                        tip: "清除搜索"

                        Accessible.name: "清除搜索"

                        onClicked: {
                            navigationSearch.clear()
                            navigationSearch.forceActiveFocus()
                        }
                    }

                    onAccepted: {
                        const keyword = text.trim()

                        if (/^[0-9]+$/.test(keyword)) {
                            const index = Number(keyword) - 1

                            if (index >= 0 && index < root.groupCount) {
                                root.navigateTo(index)
                                return
                            }
                        }

                        if (keyword && navigationList.count === 1)
                            root.navigateTo(navigationList.model[0])
                    }

                    onTextChanged: {
                        if (text.trim().length === 0)
                            Qt.callLater(root.positionCurrentGroup)
                        else
                            navigationList.positionViewAtBeginning()
                    }
                }

                SeparatorLine {
                    Layout.fillWidth: true
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 0

                    ListView {
                        id: navigationList

                        anchors.fill: parent

                        anchors.topMargin: 6
                        anchors.bottomMargin: 6
                        anchors.leftMargin: 6
                        anchors.rightMargin: 6

                        clip: true

                        spacing: 3

                        boundsBehavior: Flickable.StopAtBounds

                        model: root.filteredGroups(navigationSearch.text)

                        ScrollBar.vertical: ScrollBar {
                            policy: ScrollBar.AsNeeded
                        }

                        delegate: ItemDelegate {
                            id: groupDelegate

                            required property int index
                            required property var modelData

                            readonly property int groupIndex:
                                Number(modelData)

                            readonly property bool current:
                                groupIndex === root.currentGroup

                            readonly property string knownTitle:
                                current
                                && (root.v.asset || root.v.month)
                                ? root.objectTitle
                                : String(
                                      root.groupTitles[groupIndex] || ""
                                  )

                            width: navigationList.width - 8
                            height: 44

                            hoverEnabled: true

                            enabled: root.b.active && !root.b.busy

                            padding: 0

                            Accessible.name:
                                knownTitle
                                ? "第 " + (groupIndex + 1)
                                  + " 组，" + knownTitle
                                : "第 " + (groupIndex + 1) + " 组"

                            background: Rectangle {
                                radius: theme.radiusCtl

                                color: groupDelegate.current
                                       ? groupDelegate.hovered
                                         ? theme.selectionHover
                                         : theme.selection
                                       : groupDelegate.down
                                         ? theme.surfacePressed
                                         : groupDelegate.hovered
                                           ? theme.surfaceHover
                                           : theme.transparent

                                border.width:
                                    groupDelegate.visualFocus ? 2 : 0

                                border.color: theme.focus

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.verticalCenter:
                                        parent.verticalCenter

                                    width: 3
                                    height: 22

                                    radius: 1.5

                                    color: theme.accent

                                    visible: groupDelegate.current
                                }
                            }

                            contentItem: RowLayout {
                                spacing: 8

                                Label {
                                    Layout.leftMargin: 10
                                    Layout.preferredWidth: 32

                                    text: String(
                                        groupDelegate.groupIndex + 1
                                    )

                                    color: groupDelegate.current
                                           ? theme.accent
                                           : theme.textTertiary

                                    font.pixelSize: theme.fCaption
                                    font.bold: groupDelegate.current

                                    horizontalAlignment:
                                        Text.AlignHCenter

                                    elide: Text.ElideRight
                                }

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                    Layout.rightMargin: 8

                                    text: groupDelegate.knownTitle
                                          || (
                                              "第 "
                                              + (groupDelegate.groupIndex + 1)
                                              + " 组"
                                          )

                                    color: groupDelegate.current
                                           ? theme.textPrimary
                                           : groupDelegate.knownTitle
                                             ? theme.textPrimary
                                             : theme.textSecondary

                                    font.pixelSize: theme.fBody
                                    font.bold: groupDelegate.current

                                    textFormat: Text.PlainText

                                    elide: Text.ElideMiddle
                                }
                            }

                            ToolTip.visible:
                                hovered && knownTitle.length > 0

                            ToolTip.delay: 600

                            ToolTip.text: knownTitle

                            onClicked:
                                root.navigateTo(groupDelegate.groupIndex)
                        }
                    }

                    Label {
                        anchors.centerIn: parent

                        width: parent.width - 32

                        visible: navigationList.count === 0

                        text: root.groupCount === 0
                              ? "暂无数据分组"
                              : "没有匹配的分组"

                        color: theme.textTertiary

                        font.pixelSize: theme.fBody

                        horizontalAlignment: Text.AlignHCenter

                        wrapMode: Text.Wrap
                    }
                }

                SeparatorLine {
                    Layout.fillWidth: true
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 46

                    Layout.leftMargin: 8
                    Layout.rightMargin: 8

                    spacing: 4

                    WorkButton {
                        Layout.fillWidth: true

                        text: "定位当前"

                        subtle: true

                        enabled: root.groupCount > 0

                        tip: "清除搜索并定位当前预览分组"

                        onClicked: {
                            navigationSearch.clear()
                            Qt.callLater(root.positionCurrentGroup)
                        }
                    }

                    WorkButton {
                        Layout.fillWidth: true

                        text: "重配映射"

                        subtle: true

                        enabled: root.b.active && !root.b.busy

                        tip: "重新配置字段映射"

                        onClicked: root.requestRemap()
                    }
                }
            }
        }

        // ========================================================
        // 右侧：预览设置
        // 四个既有面板保持实例、ui 和 dialogs 接口。
        // ========================================================

        Rectangle {
            id: settingsPanel

            visible: opacity > 0.01
            opacity: root.settingsVisible ? 1 : 0

            transform: Translate {
                x: root.settingsVisible ? 0 : (theme.motionLift || 6)
                Behavior on x {
                    NumberAnimation {
                        duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                        easing.type: Easing.OutCubic
                    }
                }
            }

            Behavior on opacity {
                NumberAnimation {
                    duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                    easing.type: Easing.OutCubic
                }
            }

            z: root.settingsFloating ? 20 : 2

            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.right: parent.right

            anchors.topMargin: root.workspaceGap
            anchors.bottomMargin: root.workspaceGap
            anchors.rightMargin: root.workspaceGap

            width: root.settingsFloating
                   ? Math.min(
                         336,
                         workspace.width - root.workspaceGap * 2
                     )
                   : root.settingsWidth

            // 玻璃面板材质：上亮下深的玻璃渐变 + 亮边；不透明，保证高密度参数可读。
            gradient: Gradient {
                GradientStop { position: 0.0; color: theme.glassPaneTop }
                GradientStop { position: 1.0; color: theme.glassPaneBottom }
            }

            radius: theme.radiusPanel

            border.color: root.settingsFloating
                          ? theme.glassBorder
                          : theme.borderSubtle

            clip: true

            MouseArea {
                anchors.fill: parent

                acceptedButtons: Qt.AllButtons

                onWheel: function(wheel) {
                    wheel.accepted = true
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 44

                    RowLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 6

                        spacing: 6

                        Label {
                            Layout.fillWidth: true

                            text: "预览设置"

                            color: theme.textPrimary

                            font.pixelSize: theme.fSectionTitle
                            font.bold: true
                        }

                        WorkButton {
                            Layout.preferredWidth: 30
                            Layout.preferredHeight: 30

                            leftPadding: 0
                            rightPadding: 0

                            text: "×"

                            subtle: true

                            font.pixelSize: theme.fSectionTitle

                            tip: "关闭预览设置"

                            Accessible.name: "关闭预览设置"

                            onClicked: root.closeSettings()
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.tabHeight

                    Layout.leftMargin: 6
                    Layout.rightMargin: 6

                    RowLayout {
                        id: settingsTabRow
                        anchors.fill: parent
                        spacing: 2

                        Repeater {
                            id: settingsTabs
                            model: ["数据", "曲线", "策略", "输出"]

                            delegate: PanelTab {
                                required property int index
                                required property var modelData

                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: 1

                                text: modelData
                                selected: root.currentTab === index

                                onClicked: root.selectSettingsTab(index, false)
                                Keys.onPressed: function(event) {
                                    if (event.key === Qt.Key_Left) {
                                        root.selectSettingsTab(index - 1, true)
                                        event.accepted = true
                                    } else if (event.key === Qt.Key_Right) {
                                        root.selectSettingsTab(index + 1, true)
                                        event.accepted = true
                                    } else if (event.key === Qt.Key_Home) {
                                        root.selectSettingsTab(0, true)
                                        event.accepted = true
                                    } else if (event.key === Qt.Key_End) {
                                        root.selectSettingsTab(3, true)
                                        event.accepted = true
                                    }
                                }
                            }
                        }
                    }

                    // 单一指示条：在四个标签之间平滑滑移，不在每个按钮里各画一条。
                    Rectangle {
                        id: settingsTabInk
                        property var currentItem: settingsTabs.itemAt(root.currentTab)
                        x: settingsTabRow.x + (currentItem ? currentItem.x + 8 : 0)
                        y: parent.height - height
                        width: currentItem ? Math.max(0, currentItem.width - 16) : 0
                        height: theme.indicatorHeight
                        radius: theme.indicatorRadius
                        color: theme.accentTop
                        visible: root.currentTab >= 0 && root.currentTab < settingsTabs.count

                        Behavior on x {
                            NumberAnimation {
                                duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                easing.type: Easing.OutCubic
                            }
                        }
                        Behavior on width {
                            NumberAnimation {
                                duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                easing.type: Easing.OutCubic
                            }
                        }
                    }
                }

                SeparatorLine {
                    Layout.fillWidth: true
                }

                // 与当前设置页相关的全局入口。
                // 不在顶部对象栏常驻策略、映射或输出操作。
                Item {
                    Layout.fillWidth: true

                    Layout.preferredHeight:
                        root.currentTab === 1 ? 0 : 46

                    visible: root.currentTab !== 1

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 10
                        anchors.rightMargin: 10

                        spacing: 6

                        WorkButton {
                            Layout.fillWidth: true

                            visible: root.currentTab === 0

                            text: "重配映射"

                            enabled: root.b.active && !root.b.busy

                            tip: "重新配置映射并返回字段映射步骤"

                            onClicked: root.requestRemap()
                        }

                        Strategy.StrategyButton {
                            Layout.fillWidth: true

                            visible: root.currentTab === 2

                            text: "充放电策略管理"

                            skin: root.host.skin

                            enabled: root.b.active

                            onClicked: strategyManager.openManager()
                        }

                        Strategy.StrategyButton {
                            Layout.fillWidth: true

                            visible: root.currentTab === 2

                            text: "充放策略生成器"

                            skin: root.host.skin

                            enabled: root.b.active

                            onClicked: strategyManager.openGenerator(
                                strategyManager.selectedProvince || ""
                            )
                        }

                        WorkButton {
                            Layout.fillWidth: true

                            visible: root.currentTab === 3

                            text: "脱敏生成"

                            enabled: root.b.active
                                     && !root.b.busy
                                     && !!root.b.capabilities.desensitize

                            tip: "使用脱敏配置生成输出"

                            onClicked:
                                root.b.invoke("desensitize")
                        }
                    }
                }

                StackLayout {
                    id: stack

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 0

                    Layout.leftMargin: 8
                    Layout.rightMargin: 8

                    Layout.topMargin: root.currentTab === 1 ? 10 : 0
                    Layout.bottomMargin: 8

                    currentIndex: root.currentTab

                    clip: true

                    PreviewDataPanel {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        ui: root
                        dialogs: popups
                    }

                    PreviewCurvePanel {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        ui: root
                        dialogs: popups
                    }

                    PreviewStrategyPanel {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        ui: root
                        dialogs: popups
                    }

                    PreviewOutputPanel {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        ui: root
                        dialogs: popups
                    }
                }

                SeparatorLine {
                    Layout.fillWidth: true
                }

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 46

                    Layout.leftMargin: 10
                    Layout.rightMargin: 10

                    spacing: 6

                    WorkButton {
                        text: "恢复默认"

                        subtle: true

                        enabled: root.b.active && !root.b.busy

                        onClicked: root.requestResetDefaults()
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    WorkButton {
                        text: "收起设置"

                        subtle: true

                        tip: "收起设置并扩大图表区域"

                        onClicked: root.closeSettings()
                    }
                }
            }
        }
    }

    // ============================================================
    // 底部操作栏：状态、返回、取消、生成
    // ============================================================

    footer: ToolBar {
        id: previewFooter

        implicitHeight: 56

        padding: 0

        background: Rectangle {
            color: theme.surface

            SeparatorLine {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
            }
        }

        contentItem: RowLayout {
            spacing: root.narrowLayout ? 6 : 10

            Item {
                Layout.preferredWidth: root.narrowLayout ? 4 : 8
            }

            Label {
                text: root.narrowLayout
                      ? "已勾选 " + root.selectedCount + " 组"
                      : "已勾选 "
                        + root.selectedCount
                        + " / "
                        + root.validCount
                        + " 组"

                color: theme.accent

                font.pixelSize: theme.fBodyStrong
                font.bold: true

                verticalAlignment: Text.AlignVCenter
            }

            Label {
                visible: text.length > 0

                Layout.maximumWidth:
                    root.narrowLayout ? 104 : 160

                text: String(root.b.cacheProgress || "")

                color: theme.textSecondary

                font.pixelSize: theme.fStatus

                elide: Text.ElideRight
                textFormat: Text.PlainText

                HoverHandler {
                    id: cacheHover
                }

                ToolTip.visible: truncated && cacheHover.hovered
                ToolTip.text: text
            }

            SeparatorLine {
                visible: root.layoutBand >= 1

                Layout.preferredWidth: 1
                Layout.preferredHeight: 20
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: root.b.busy
                      ? "正在处理，请稍候…"
                      : root.narrowLayout
                        ? ""
                        : String(root.f.output_dir || "")

                color: theme.textSecondary

                font.pixelSize: theme.fStatus

                elide: Text.ElideMiddle

                textFormat: Text.PlainText

                HoverHandler {
                    id: outputHover
                }

                ToolTip.visible:
                    outputHover.hovered && text.length > 0

                ToolTip.delay: 500
                ToolTip.text: text
            }

            WorkButton {
                visible: root.layoutBand >= 2
                         && !root.settingsVisible
                         && !root.compact

                text: "恢复默认"

                subtle: true

                enabled: root.b.active && !root.b.busy

                onClicked: root.requestResetDefaults()
            }

            WorkButton {
                text: "返回"

                enabled: root.b.active && !root.b.busy

                tip: "返回字段映射并重新配置映射"

                onClicked: root.requestRemap()
            }

            WorkButton {
                text: "取消"

                enabled: root.b.active

                tip: "取消本次预览"

                onClicked: root.requestCancel()
            }

            WorkButton {
                id: generationButton

                text: "生成图表"

                primary: true

                leftPadding: 18
                rightPadding: 18

                enabled: root.b.active
                         && !root.b.busy
                         && root.selectedCount > 0

                tip: "进入生成确认"

                onClicked: root.b.finish()
            }

            WorkButton {
                id: generationMore

                text: "更多"

                subtle: true

                leftPadding: 8
                rightPadding: 8

                enabled: root.b.active

                tip: "其他生成与预览操作"

                onClicked: generationMenu.open()

                LgMenu {
                    id: generationMenu

                    x: generationMore.width - width
                    y: -height - 4

                    LgMenuItem {
                        text: "脱敏生成"

                        enabled: root.b.active
                                 && !root.b.busy
                                 && !!root.b.capabilities.desensitize

                        onTriggered:
                            root.b.invoke("desensitize")
                    }

                    MenuSeparator {}

                    LgMenuItem {
                        text: "恢复默认"

                        enabled: root.b.active && !root.b.busy

                        onTriggered: root.requestResetDefaults()
                    }
                }
            }

            Item {
                Layout.preferredWidth: root.narrowLayout ? 4 : 8
            }
        }
    }

    // ============================================================
    // 既有弹窗、专业分析窗口及策略管理器
    // ============================================================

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

}
