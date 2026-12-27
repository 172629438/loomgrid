### 文件: pro_max/qml/PreviewDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "strategy" as Strategy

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

            border.width: tabControl.visualFocus ? 2 : 0
            border.color: theme.focus

            Rectangle {
                anchors.bottom: parent.bottom
                anchors.horizontalCenter: parent.horizontalCenter

                width: Math.min(parent.width - 12, 32)
                height: 3

                radius: 1.5

                visible: tabControl.selected
                color: theme.accent
            }
        }

        contentItem: Text {
            text: tabControl.text
            font: tabControl.font

            color: tabControl.selected
                   ? theme.accent
                   : theme.textSecondary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
        }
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

                            SpinBox {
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

                        Menu {
                            id: profMenu

                            y: professionalButton.height + 4

                            MenuItem {
                                text: "分析当前"

                                enabled: root.b.active
                                         && !root.b.busy
                                         && !!root.b.capabilities.professional

                                onTriggered: root.b.invoke("analyze")
                            }

                            MenuSeparator {}

                            MenuItem {
                                text: "模式 A · 需量管理"

                                enabled: root.b.active

                                onTriggered:
                                    root.b.openProfessional("A")
                            }

                            MenuItem {
                                text: "模式 B · 纯光伏消纳"

                                enabled: root.b.active

                                onTriggered:
                                    root.b.openProfessional("B")
                            }

                            MenuItem {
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

            visible: root.temporaryPanelOpen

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

            visible: root.navigationVisible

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

                TextField {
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

            visible: root.settingsVisible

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

            color: theme.surface

            radius: theme.radiusPanel

            border.color: root.settingsFloating
                          ? theme.borderStrong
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

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: theme.tabHeight

                    Layout.leftMargin: 6
                    Layout.rightMargin: 6

                    spacing: 2

                    Repeater {
                        model: [
                            "数据",
                            "曲线",
                            "策略",
                            "输出"
                        ]

                        delegate: PanelTab {
                            required property int index
                            required property var modelData

                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            Layout.preferredWidth: 1

                            text: modelData

                            selected: root.currentTab === index

                            onClicked: root.currentTab = index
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

                Menu {
                    id: generationMenu

                    x: generationMore.width - width
                    y: -height - 4

                    MenuItem {
                        text: "脱敏生成"

                        enabled: root.b.active
                                 && !root.b.busy
                                 && !!root.b.capabilities.desensitize

                        onTriggered:
                            root.b.invoke("desensitize")
                    }

                    MenuSeparator {}

                    MenuItem {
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
```

### 文件: pro_max/qml/PreviewChart.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v

    property real zoomLevel: 1.0

    readonly property real minimumZoom: 0.1
    readonly property real maximumZoom: 10.0

    property int zoomRevision: 0

    property bool detailsExpanded: true
    property int detailsTab: 1

    readonly property bool menuOpen: chartMenu.visible

    readonly property bool narrowLayout: ui.narrowLayout

    readonly property bool compactToolbar: width < 680

    readonly property bool singleMode: !ui.gridMode

    readonly property string liveImageUrl:
        String(b.imageUrl || "")

    readonly property string message:
        String(b.chartMessage || "")

    readonly property bool renderingMessage:
        message.indexOf("正在") === 0

    readonly property bool renderFailed:
        message.indexOf("渲染错误") === 0

    // 请求地址与桥接层的瞬时空地址分离。
    // 在后台切换分组、重采样或重新渲染时保留上一张图。
    property string requestedImageUrl: ""

    readonly property bool imageLoading:
        chartImage.status === Image.Loading

    readonly property bool imageLoadFailed:
        chartImage.status === Image.Error
        && requestedImageUrl.length > 0
        && liveImageUrl.length > 0

    readonly property bool updating:
        singleMode
        && !renderFailed
        && (
            b.busy
            || renderingMessage
            || imageLoading
        )

    readonly property bool hasDisplayImage:
        requestedImageUrl.length > 0
        && !imageLoadFailed
        && !renderFailed
        && (
            liveImageUrl.length > 0
            || updating
        )

    readonly property bool currentImageReady:
        singleMode
        && liveImageUrl.length > 0
        && liveImageUrl === requestedImageUrl
        && chartImage.status === Image.Ready
        && !b.busy
        && !renderingMessage
        && !renderFailed

    readonly property bool canZoom:
        singleMode && hasDisplayImage

    readonly property bool showInitialState:
        singleMode
        && (
            !hasDisplayImage
            || (
                imageLoading
                && !hasCompletedImage
            )
        )

    property bool hasCompletedImage: false

    readonly property int dateCount: dateList.count

    readonly property int detailHeight:
        Math.max(
            96,
            Math.min(144, Math.round(height * 0.18))
        )

    readonly property int displayedDetailsHeight:
        ui.compact
        ? 0
        : detailsExpanded
          ? detailHeight
          : 36

    readonly property string zoomText:
        Math.round(zoomLevel * 100) + "%"

    color: theme.surface
    radius: theme.radiusPanel

    border.color: theme.borderSubtle

    clip: true

    // 独立工具按钮，避免 Basic 默认 highlighted 颜色不明确。
    component ChartButton: Button {
        id: control

        property bool selected: false
        property string tip: ""

        hoverEnabled: true

        implicitHeight: 30

        implicitWidth: Math.max(
            30,
            contentItem.implicitWidth + leftPadding + rightPadding
        )

        leftPadding: 9
        rightPadding: 9
        topPadding: 0
        bottomPadding: 0

        font.pixelSize: theme.fControl
        font.bold: selected

        Accessible.name: text

        background: Rectangle {
            radius: theme.radiusCtl

            color: {
                if (!control.enabled)
                    return theme.transparent

                if (control.down)
                    return theme.surfacePressed

                if (control.selected)
                    return control.hovered
                           ? theme.selectionHover
                           : theme.selection

                return control.hovered
                       ? theme.surfaceHover
                       : theme.transparent
            }

            border.width: control.visualFocus ? 2 : 1

            border.color: control.visualFocus
                          ? theme.focus
                          : control.selected
                            ? theme.accent
                            : theme.transparent
        }

        contentItem: Text {
            text: control.text
            font: control.font

            color: !control.enabled
                   ? theme.textDisabled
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

    component ChartDivider: Rectangle {
        implicitWidth: 1
        implicitHeight: 20

        color: theme.borderSubtle
    }

    component DetailTab: Button {
        id: control

        property bool selected: false

        hoverEnabled: true

        implicitHeight: 34
        implicitWidth: contentItem.implicitWidth + 20

        leftPadding: 10
        rightPadding: 10
        topPadding: 0
        bottomPadding: 0

        font.pixelSize: theme.fControl
        font.bold: selected

        background: Rectangle {
            radius: theme.radiusCtl

            color: control.down
                   ? theme.surfacePressed
                   : control.hovered
                     ? theme.surfaceHover
                     : theme.transparent

            border.width: control.visualFocus ? 2 : 0
            border.color: theme.focus

            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom

                width: parent.width - 20
                height: 2

                radius: 1

                visible: control.selected

                color: theme.accent
            }
        }

        contentItem: Text {
            text: control.text
            font: control.font

            color: control.selected
                   ? theme.accent
                   : theme.textSecondary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            textFormat: Text.PlainText
        }
    }

    function fit() {
        ++zoomRevision

        viewport.cancelFlick()

        zoomLevel = 1.0

        viewport.contentX = 0
        viewport.contentY = 0
    }

    function zoom(factor) {
        if (!Number.isFinite(factor) || factor <= 0)
            return

        const next = Math.max(
            minimumZoom,
            Math.min(maximumZoom, zoomLevel * factor)
        )

        if (Math.abs(next - zoomLevel) < 0.000001)
            return

        viewport.cancelFlick()

        // 使用图像坐标而不是整个 Flickable 的坐标保存视觉中心，
        // 避免图像从居中适应切换为可滚动状态时发生偏移。
        const oldWidth = Math.max(1, chartImage.width)
        const oldHeight = Math.max(1, chartImage.height)

        const centerX = viewport.contentX + viewport.width / 2
        const centerY = viewport.contentY + viewport.height / 2

        const rx = (centerX - chartImage.x) / oldWidth
        const ry = (centerY - chartImage.y) / oldHeight

        const revision = ++zoomRevision

        zoomLevel = next

        Qt.callLater(function() {
            if (revision !== root.zoomRevision)
                return

            const targetX = chartImage.x
                            + rx * chartImage.width
                            - viewport.width / 2

            const targetY = chartImage.y
                            + ry * chartImage.height
                            - viewport.height / 2

            viewport.contentX = Math.max(
                0,
                Math.min(
                    Math.max(0, viewport.contentWidth - viewport.width),
                    targetX
                )
            )

            viewport.contentY = Math.max(
                0,
                Math.min(
                    Math.max(0, viewport.contentHeight - viewport.height),
                    targetY
                )
            )
        })
    }

    function resetSession() {
        dismissMenus()

        detailsExpanded = !ui.narrowLayout
        detailsTab = 1

        hasCompletedImage = false

        requestedImageUrl = ""

        fit()

        if (liveImageUrl.length > 0)
            requestedImageUrl = liveImageUrl

        dateList.positionViewAtBeginning()
        grid.positionViewAtBeginning()
    }

    function clearSession() {
        dismissMenus()

        ++zoomRevision

        viewport.cancelFlick()

        requestedImageUrl = ""
        hasCompletedImage = false

        zoomLevel = 1.0

        viewport.contentX = 0
        viewport.contentY = 0
    }

    function dismissMenus() {
        chartMenu.close()
    }

    function syncImage() {
        if (!ui.visible || !b.active)
            return

        if (liveImageUrl.length > 0) {
            if (requestedImageUrl !== liveImageUrl)
                requestedImageUrl = liveImageUrl

            return
        }

        // 异步更新期间不清除已完成的图像。
        if (b.busy || renderingMessage)
            return

        // 等待同一轮桥接属性更新完成，避免瞬时空地址引起闪白。
        Qt.callLater(function() {
            if (!root.ui.visible || !root.b.active)
                return

            if (root.liveImageUrl.length === 0
                    && !root.b.busy
                    && !root.renderingMessage) {
                root.requestedImageUrl = ""
                root.hasCompletedImage = false
            }
        })
    }

    function retryImage() {
        if (!b.active || b.busy)
            return

        if (imageLoadFailed) {
            requestedImageUrl = ""
            hasCompletedImage = false
        }

        b.retryCurrent()

        Qt.callLater(root.syncImage)
    }

    function showDetails(index) {
        if (detailsExpanded && detailsTab === index) {
            detailsExpanded = false
            return
        }

        detailsTab = index
        detailsExpanded = true
    }

    function moveByWheel(delta) {
        if (!b.active || b.busy || delta === 0)
            return

        if (delta > 0) {
            if (ui.canMovePrevious)
                b.move(-1)
        } else {
            if (ui.canMoveNext)
                b.move(1)
        }
    }

    onLiveImageUrlChanged: syncImage()

    onMessageChanged: syncImage()

    onNarrowLayoutChanged: {
        detailsExpanded = !narrowLayout
    }

    Component.onCompleted: {
        detailsExpanded = !narrowLayout
        syncImage()
    }

    Connections {
        target: root.b

        function onBusyChanged() {
            root.syncImage()
        }
    }

    Connections {
        target: root.ui

        function onVisibleChanged() {
            if (root.ui.visible)
                root.syncImage()
        }

        function onCurrentGroupChanged() {
            dateList.positionViewAtBeginning()
        }

        function onGridModeChanged() {
            chartMenu.close()

            if (root.ui.gridMode)
                grid.positionViewAtBeginning()
            else
                root.syncImage()
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 1

        spacing: 0

        // ========================================================
        // 图表工具条：固定 40 px，不使用 Flow 换行
        // ========================================================

        Item {
            id: chartToolbar

            Layout.fillWidth: true
            Layout.preferredHeight: 40
            Layout.minimumHeight: 40
            Layout.maximumHeight: 40

            clip: true

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 6
                anchors.rightMargin: 6

                spacing: root.compactToolbar ? 2 : 4

                ChartButton {
                    visible: !root.ui.compact

                    text: "数据"

                    selected: root.ui.navigationVisible

                    tip: selected
                         ? "收起数据导航"
                         : "打开数据分组导航"

                    onClicked: root.ui.toggleNavigation()
                }

                ChartButton {
                    visible: !root.ui.compact

                    text: "设置"

                    selected: root.ui.settingsVisible

                    tip: selected
                         ? "收起预览设置"
                         : "打开预览设置"

                    onClicked: root.ui.toggleSettings()
                }

                ChartDivider {
                    visible: !root.ui.compact

                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                }

                // <900：分组切换移入图表工具条，避免顶部拥挤。
                ChartButton {
                    visible: root.narrowLayout

                    text: "上一组"

                    enabled: root.ui.canMovePrevious

                    tip: "上一组（左方向键）"

                    onClicked: root.b.move(-1)
                }

                ChartButton {
                    visible: root.narrowLayout

                    text: "下一组"

                    enabled: root.ui.canMoveNext

                    tip: "下一组（右方向键）"

                    onClicked: root.b.move(1)
                }

                ChartDivider {
                    visible: root.narrowLayout

                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                }

                ChartButton {
                    text: "适应窗口"

                    enabled: root.singleMode

                    tip: "恢复适应窗口的图表尺寸"

                    onClicked: root.fit()
                }

                ChartButton {
                    Layout.preferredWidth: 30

                    leftPadding: 0
                    rightPadding: 0

                    text: "−"

                    font.pixelSize: theme.fSectionTitle

                    enabled: root.canZoom
                             && root.zoomLevel > root.minimumZoom

                    tip: "缩小（Ctrl + 滚轮）"

                    Accessible.name: "缩小"

                    onClicked: root.zoom(1 / 1.2)
                }

                ChartButton {
                    Layout.preferredWidth: 52

                    leftPadding: 0
                    rightPadding: 0

                    text: root.zoomText

                    font.pixelSize: theme.fCaption

                    enabled: root.singleMode

                    tip: "重置缩放比例"

                    Accessible.name: "重置缩放比例"

                    onClicked: root.fit()
                }

                ChartButton {
                    Layout.preferredWidth: 30

                    leftPadding: 0
                    rightPadding: 0

                    text: "+"

                    font.pixelSize: theme.fSectionTitle

                    enabled: root.canZoom
                             && root.zoomLevel < root.maximumZoom

                    tip: "放大（Ctrl + 滚轮）"

                    Accessible.name: "放大"

                    onClicked: root.zoom(1.2)
                }

                ChartDivider {
                    Layout.leftMargin: 2
                    Layout.rightMargin: 2
                }

                ChartButton {
                    text: root.ui.gridMode
                          ? "单张视图"
                          : "网格视图"

                    selected: root.ui.gridMode

                    enabled: root.b.active

                    tip: root.ui.gridMode
                         ? "返回当前分组的单张预览"
                         : "以网格浏览多个分组"

                    onClicked:
                        root.ui.switchGrid(!root.ui.gridMode)
                }

                // 当前文件只具备静态 Image 预览实现。
                // 保留入口及原有文案，不提供没有处理逻辑的可点击按钮。
                Item {
                    Layout.preferredWidth:
                        interactionButton.implicitWidth

                    Layout.preferredHeight: 30

                    ChartButton {
                        id: interactionButton

                        anchors.fill: parent

                        text: "交互模式"

                        enabled: false
                    }

                    HoverHandler {
                        id: interactionHover
                    }

                    ToolTip.visible: interactionHover.hovered
                    ToolTip.delay: 400

                    ToolTip.text:
                        root.b.capabilities.plotly
                        ? "当前预览使用静态图表，暂不支持交互模式。"
                        : "当前环境不支持交互模式，可使用缩放和拖动查看图表。"
                }

                Item {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                }

                ChartButton {
                    id: exportButton

                    text: "导出"

                    enabled: root.currentImageReady

                    tip: "复制图像或导出图表及数据"

                    onClicked: {
                        chartMenu.popup(
                            exportButton,
                            exportButton.width - chartMenu.width,
                            exportButton.height + 4
                        )
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            color: theme.borderSubtle
        }

        // ========================================================
        // 主画布
        // ========================================================

        Rectangle {
            id: canvas

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumWidth: 0
            Layout.minimumHeight: 100

            color: theme.surfaceSubtle

            clip: true

            // ----------------------------------------------------
            // 单张预览
            // ----------------------------------------------------

            Flickable {
                id: viewport

                anchors.fill: parent
                anchors.margins: 4

                visible: root.singleMode

                clip: true

                boundsBehavior: Flickable.StopAtBounds

                flickableDirection: Flickable.AutoFlickDirection

                contentWidth: Math.max(
                    width,
                    chartImage.width
                )

                contentHeight: Math.max(
                    height,
                    chartImage.height
                )

                ScrollBar.vertical: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                ScrollBar.horizontal: ScrollBar {
                    policy: ScrollBar.AsNeeded
                }

                Image {
                    id: chartImage

                    readonly property real originalWidth:
                        Math.max(1, sourceSize.width)

                    readonly property real originalHeight:
                        Math.max(1, sourceSize.height)

                    readonly property real fitScale:
                        Math.max(
                            0,
                            Math.min(
                                viewport.width / originalWidth,
                                viewport.height / originalHeight
                            )
                        )

                    source: root.requestedImageUrl

                    visible: root.hasDisplayImage

                    cache: false

                    asynchronous: true

                    // Qt 6.11：切换异步图片时保留既有纹理，
                    // 避免连续切组、拟合或重采样导致画布闪白。
                    retainWhileLoading: true

                    smooth: true
                    mipmap: true

                    fillMode: Image.PreserveAspectFit

                    width: originalWidth
                           * fitScale
                           * root.zoomLevel

                    height: originalHeight
                            * fitScale
                            * root.zoomLevel

                    x: Math.max(
                        0,
                        (viewport.width - width) / 2
                    )

                    y: Math.max(
                        0,
                        (viewport.height - height) / 2
                    )

                    onStatusChanged: {
                        if (status === Image.Ready) {
                            root.hasCompletedImage = true
                            root.fit()
                        }
                    }
                }

                // 普通滚轮：切换分组。
                WheelHandler {
                    target: null

                    acceptedModifiers: Qt.NoModifier

                    onWheel: function(event) {
                        if (event.angleDelta.y === 0)
                            return

                        root.moveByWheel(event.angleDelta.y)

                        event.accepted = true
                    }
                }

                // Ctrl + 滚轮：围绕当前视觉中心缩放。
                WheelHandler {
                    target: null

                    acceptedModifiers: Qt.ControlModifier

                    onWheel: function(event) {
                        if (event.angleDelta.y === 0)
                            return

                        if (root.canZoom) {
                            root.zoom(
                                event.angleDelta.y > 0
                                ? 1.1
                                : 1 / 1.1
                            )
                        }

                        event.accepted = true
                    }
                }

                TapHandler {
                    acceptedButtons: Qt.RightButton

                    onTapped: function(point, button) {
                        if (root.currentImageReady)
                            chartMenu.popup()
                    }
                }
            }

            // ----------------------------------------------------
            // 初始加载、空状态及错误恢复
            // ----------------------------------------------------

            ColumnLayout {
                id: initialState

                anchors.centerIn: parent

                width: Math.max(
                    0,
                    Math.min(440, parent.width - 40)
                )

                spacing: 10

                visible: root.showInitialState

                BusyIndicator {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredWidth: 32
                    Layout.preferredHeight: 32

                    running: initialState.visible
                             && root.updating
                             && !root.imageLoadFailed

                    visible: running
                }

                Label {
                    Layout.fillWidth: true

                    text: {
                        if (root.renderFailed)
                            return root.message

                        if (root.imageLoadFailed)
                            return "图表加载失败，请重新加载。"

                        if (root.message.length > 0)
                            return root.message

                        if (root.updating)
                            return "正在加载图表…"

                        if (root.ui.groupCount === 0)
                            return "暂无可预览的数据"

                        return "当前分组暂无预览图表"
                    }

                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter

                    color: root.renderFailed || root.imageLoadFailed
                           ? theme.danger
                           : theme.textSecondary

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText

                    font.pixelSize: theme.fBodyStrong
                }

                Button {
                    id: retryButton

                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredHeight: theme.controlHeight

                    visible: root.renderFailed || root.imageLoadFailed

                    text: "重新加载"

                    enabled: root.b.active && !root.b.busy

                    hoverEnabled: true

                    leftPadding: 16
                    rightPadding: 16

                    background: Rectangle {
                        radius: theme.radiusCtl

                        color: retryButton.down
                               ? theme.surfacePressed
                               : retryButton.hovered
                                 ? theme.surfaceHover
                                 : theme.surfaceRaised

                        border.color: retryButton.visualFocus
                                      ? theme.focus
                                      : theme.border
                    }

                    contentItem: Text {
                        text: retryButton.text

                        color: retryButton.enabled
                               ? theme.textPrimary
                               : theme.textDisabled

                        font.pixelSize: theme.fControl

                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }

                    onClicked: root.retryImage()
                }
            }

            // ----------------------------------------------------
            // 后台更新：保留原图，只显示轻量状态提示
            // ----------------------------------------------------

            Rectangle {
                id: updateBadge

                anchors.top: parent.top
                anchors.right: parent.right

                anchors.topMargin: 12
                anchors.rightMargin: 12

                visible: root.singleMode
                         && root.updating
                         && root.hasCompletedImage
                         && root.hasDisplayImage
                         && !root.showInitialState

                width: Math.min(
                    Math.max(0, parent.width - 24),
                    Math.max(
                        136,
                        Math.min(
                            360,
                            updateLabel.implicitWidth + 50
                        )
                    )
                )

                height: 34

                radius: theme.radiusMenu

                color: theme.surfaceRaised

                border.color: theme.border

                RowLayout {
                    anchors.fill: parent

                    anchors.leftMargin: 9
                    anchors.rightMargin: 12

                    spacing: 7

                    BusyIndicator {
                        Layout.preferredWidth: 18
                        Layout.preferredHeight: 18

                        running: updateBadge.visible
                    }

                    Label {
                        id: updateLabel

                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: root.renderingMessage
                              ? root.message
                              : "正在更新图表…"

                        color: theme.textSecondary

                        font.pixelSize: theme.fCaption

                        elide: Text.ElideRight
                        textFormat: Text.PlainText

                        HoverHandler {
                            id: updateHover
                        }

                        ToolTip.visible:
                            updateHover.hovered && truncated

                        ToolTip.text: text
                    }
                }
            }

            // ----------------------------------------------------
            // 网格预览
            // ----------------------------------------------------

            ColumnLayout {
                id: gridContainer

                anchors.fill: parent
                anchors.margins: 8

                visible: root.ui.gridMode

                spacing: 6

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 0

                    GridView {
                        id: grid

                        anchors.fill: parent

                        readonly property int columns:
                            width >= 1120 ? 4
                            : width >= 720 ? 3
                            : width >= 420 ? 2
                            : 1

                        clip: true

                        boundsBehavior: Flickable.StopAtBounds

                        cellWidth:
                            Math.max(
                                1,
                                Math.floor(
                                    Math.max(1, width - 10)
                                    / columns
                                )
                            )

                        cellHeight: Math.max(
                            156,
                            Math.min(250, cellWidth * 0.72)
                        )

                        model: root.ui.gridMode
                               ? root.b.gridRows
                               : []

                        ScrollBar.vertical: ScrollBar {
                            policy: ScrollBar.AsNeeded
                        }

                        delegate: Item {
                            id: tile

                            required property var modelData

                            readonly property int groupIndex:
                                Number(modelData.groupIndex)

                            readonly property bool current:
                                groupIndex === root.ui.currentGroup

                            readonly property string imageAddress:
                                String(modelData.url || "")

                            readonly property string titleText: {
                                const asset = String(
                                    modelData.asset || ""
                                )

                                const month = String(
                                    modelData.month || ""
                                )

                                let title = String(groupIndex + 1)

                                if (asset)
                                    title += " · " + asset

                                if (month)
                                    title += " · " + month

                                return title
                            }

                            width: grid.cellWidth
                            height: grid.cellHeight

                            Rectangle {
                                id: tileCard

                                anchors.fill: parent
                                anchors.margins: 4

                                color: tileHover.hovered
                                       ? theme.surfaceHover
                                       : theme.surface

                                radius: theme.radiusPanel

                                border.width: tile.current ? 2 : 1

                                border.color: tile.current
                                              ? theme.accent
                                              : tileHover.hovered
                                                ? theme.borderStrong
                                                : theme.borderSubtle

                                clip: true

                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: 7

                                    spacing: 5

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true

                                        Layout.minimumWidth: 0
                                        Layout.minimumHeight: 0

                                        Image {
                                            id: tileImage

                                            anchors.fill: parent

                                            source: tile.imageAddress

                                            cache: false
                                            asynchronous: true

                                            retainWhileLoading: true

                                            smooth: true

                                            fillMode:
                                                Image.PreserveAspectFit
                                        }

                                        BusyIndicator {
                                            anchors.centerIn: parent

                                            width: 24
                                            height: 24

                                            running:
                                                gridContainer.visible
                                                && tileImage.status
                                                   === Image.Loading

                                            visible: running
                                        }

                                        Label {
                                            anchors.centerIn: parent

                                            width: Math.max(
                                                0,
                                                parent.width - 16
                                            )

                                            visible:
                                                !tile.imageAddress
                                                || tileImage.status
                                                   === Image.Error

                                            text: tileImage.status
                                                  === Image.Error
                                                  ? "图表加载失败"
                                                  : String(
                                                        tile.modelData.status
                                                        || "暂无预览"
                                                    )

                                            color: tileImage.status
                                                   === Image.Error
                                                   ? theme.danger
                                                   : theme.textSecondary

                                            font.pixelSize: theme.fCaption

                                            horizontalAlignment:
                                                Text.AlignHCenter

                                            wrapMode: Text.Wrap
                                            textFormat: Text.PlainText
                                        }
                                    }

                                    Rectangle {
                                        Layout.fillWidth: true
                                        Layout.preferredHeight: 1

                                        color: theme.borderSubtle
                                    }

                                    Label {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredHeight: 23

                                        text: tile.titleText

                                        horizontalAlignment:
                                            Text.AlignHCenter

                                        verticalAlignment:
                                            Text.AlignVCenter

                                        color: tile.current
                                               ? theme.accent
                                               : theme.textPrimary

                                        font.pixelSize: theme.fCaption
                                        font.bold: tile.current

                                        textFormat: Text.PlainText

                                        elide: Text.ElideMiddle
                                    }
                                }

                                HoverHandler {
                                    id: tileHover

                                    cursorShape: root.b.busy
                                                 ? Qt.ArrowCursor
                                                 : Qt.PointingHandCursor
                                }

                                TapHandler {
                                    enabled: root.b.active
                                             && !root.b.busy

                                    acceptedButtons: Qt.LeftButton

                                    onTapped: {
                                        root.ui.switchGrid(false)
                                        root.b.navigate(tile.groupIndex)
                                    }
                                }

                                ToolTip.visible: tileHover.hovered
                                ToolTip.delay: 650

                                ToolTip.text: tile.titleText
                            }
                        }
                    }

                    ColumnLayout {
                        anchors.centerIn: parent

                        visible: root.ui.gridMode && grid.count === 0

                        spacing: 8

                        BusyIndicator {
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredWidth: 30
                            Layout.preferredHeight: 30

                            running: root.ui.gridMode
                                     && grid.count === 0
                                     && root.b.busy

                            visible: running
                        }

                        Label {
                            Layout.alignment: Qt.AlignHCenter

                            text: root.b.busy
                                  ? "正在加载网格预览…"
                                  : "暂无网格预览"

                            color: theme.textSecondary

                            font.pixelSize: theme.fBody
                        }
                    }
                }

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.preferredHeight: 34

                    spacing: 10

                    ChartButton {
                        text: "上一页"

                        enabled: root.b.gridPage > 0
                                 && !root.b.busy

                        onClicked: {
                            root.b.setGridPage(root.b.gridPage - 1)

                            grid.positionViewAtBeginning()
                        }
                    }

                    Label {
                        Layout.minimumWidth: 68

                        text: root.b.gridPages > 0
                              ? (root.b.gridPage + 1)
                                + " / "
                                + root.b.gridPages
                              : "0 / 0"

                        color: theme.textSecondary

                        font.pixelSize: theme.fControl

                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }

                    ChartButton {
                        text: "下一页"

                        enabled: root.b.gridPage
                                 < root.b.gridPages - 1
                                 && !root.b.busy

                        onClicked: {
                            root.b.setGridPage(root.b.gridPage + 1)

                            grid.positionViewAtBeginning()
                        }
                    }
                }
            }
        }

        // ========================================================
        // 可折叠底部详情
        // 专注模式完全隐藏；窄窗口默认折叠。
        // ========================================================

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            visible: !root.ui.compact

            color: theme.borderSubtle
        }

        Item {
            id: details

            Layout.fillWidth: true

            Layout.preferredHeight: root.displayedDetailsHeight
            Layout.minimumHeight: root.displayedDetailsHeight
            Layout.maximumHeight: root.displayedDetailsHeight

            visible: !root.ui.compact

            clip: true

            ColumnLayout {
                anchors.fill: parent

                spacing: 0

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 36
                    Layout.minimumHeight: 36

                    Layout.leftMargin: 6
                    Layout.rightMargin: 6

                    spacing: 2

                    DetailTab {
                        text: "数据摘要"

                        selected: root.detailsExpanded
                                  && root.detailsTab === 0

                        onClicked: root.showDetails(0)
                    }

                    DetailTab {
                        text: "日期状态"

                        selected: root.detailsExpanded
                                  && root.detailsTab === 1

                        onClicked: root.showDetails(1)
                    }

                    Label {
                        visible: root.dateCount > 0

                        text: String(root.dateCount)

                        color: theme.textTertiary

                        font.pixelSize: theme.fCaption
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0
                    }

                    Label {
                        visible: root.width >= 760
                                 && !root.ui.gridMode

                        text: "滚轮切换分组　Ctrl + 滚轮缩放"

                        color: theme.textTertiary

                        font.pixelSize: theme.fCaption

                        elide: Text.ElideRight
                    }

                    Label {
                        Layout.leftMargin: 8

                        visible: root.width >= 460

                        text: "已选择 "
                              + root.ui.selectedCount
                              + " 组"

                        color: theme.textSecondary

                        font.pixelSize: theme.fCaption
                    }

                    ChartButton {
                        text: root.detailsExpanded
                              ? "收起"
                              : "展开"

                        tip: root.detailsExpanded
                             ? "收起底部详情"
                             : "展开底部详情"

                        onClicked:
                            root.detailsExpanded =
                                !root.detailsExpanded
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1

                    visible: root.detailsExpanded

                    color: theme.borderSubtle
                }

                StackLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Layout.minimumWidth: 0
                    Layout.minimumHeight: 0

                    Layout.leftMargin: 12
                    Layout.rightMargin: 10
                    Layout.topMargin: 5
                    Layout.bottomMargin: 5

                    visible: root.detailsExpanded

                    currentIndex: root.detailsTab

                    clip: true

                    // ------------------------------------------------
                    // 数据摘要：仅呈现桥接层已有的真实数据。
                    // ------------------------------------------------

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        RowLayout {
                            anchors.fill: parent

                            spacing: 16

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                spacing: 5

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.ui.objectTitle

                                    color: theme.textPrimary

                                    font.pixelSize: theme.fBodyStrong
                                    font.bold: true

                                    textFormat: Text.PlainText
                                    elide: Text.ElideMiddle
                                }

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.ui.groupCount > 0
                                          ? "当前分组 "
                                            + (root.ui.currentGroup + 1)
                                            + " / "
                                            + root.ui.groupCount
                                          : "暂无数据分组"

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fCaption

                                    elide: Text.ElideRight
                                }
                            }

                            ChartDivider {
                                Layout.preferredHeight: 34
                            }

                            ColumnLayout {
                                Layout.preferredWidth: 90

                                spacing: 4

                                Label {
                                    text: "日期记录"

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fCaption
                                }

                                Label {
                                    text: root.dateCount + " 条"

                                    color: theme.textPrimary

                                    font.pixelSize: theme.fBodyStrong
                                    font.bold: true
                                }
                            }

                            ChartDivider {
                                Layout.preferredHeight: 34
                            }

                            ColumnLayout {
                                Layout.preferredWidth: 110

                                spacing: 4

                                Label {
                                    text: "已勾选分组"

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fCaption
                                }

                                Label {
                                    text: root.ui.selectedCount
                                          + " / "
                                          + root.ui.validCount

                                    color: theme.accent

                                    font.pixelSize: theme.fBodyStrong
                                    font.bold: true
                                }
                            }
                        }
                    }

                    // ------------------------------------------------
                    // 日期状态：保留原有 text / color / tag 显示。
                    // ------------------------------------------------

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        ListView {
                            id: dateList

                            anchors.fill: parent

                            clip: true

                            boundsBehavior: Flickable.StopAtBounds

                            model: root.b.dateRows

                            spacing: 2

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: dateRow

                                required property var modelData

                                readonly property bool tagged:
                                    Boolean(modelData.tag)

                                width: Math.max(
                                    0,
                                    dateList.width - 10
                                )

                                height: 25

                                radius: theme.radiusCtl

                                color: dateHover.hovered
                                       ? theme.surfaceHover
                                       : theme.transparent

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 6
                                    anchors.rightMargin: 6

                                    spacing: 10

                                    Label {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: String(
                                            dateRow.modelData.text || ""
                                        )

                                        color: dateRow.modelData.color
                                               || theme.textPrimary

                                        font.family: "Consolas"

                                        font.pixelSize: theme.fMono
                                        font.bold: dateRow.tagged

                                        textFormat: Text.PlainText

                                        elide: Text.ElideRight

                                        verticalAlignment:
                                            Text.AlignVCenter
                                    }

                                    Rectangle {
                                        visible: dateRow.tagged

                                        Layout.preferredWidth:
                                            Math.min(
                                                dateRow.width * 0.48,
                                                tagLabel.implicitWidth + 16
                                            )

                                        Layout.preferredHeight: 21

                                        radius: theme.radiusCtl

                                        color: theme.surfaceSubtle

                                        Label {
                                            id: tagLabel

                                            anchors.fill: parent

                                            anchors.leftMargin: 8
                                            anchors.rightMargin: 8

                                            text: dateRow.tagged
                                                  ? String(
                                                        dateRow.modelData.tag
                                                    )
                                                  : ""

                                            color: theme.textSecondary

                                            font.pixelSize: theme.fCaption

                                            textFormat: Text.PlainText

                                            elide: Text.ElideRight

                                            verticalAlignment:
                                                Text.AlignVCenter
                                        }
                                    }
                                }

                                HoverHandler {
                                    id: dateHover
                                }

                                ToolTip.visible:
                                    dateHover.hovered && dateRow.tagged

                                ToolTip.delay: 500

                                ToolTip.text:
                                    String(dateRow.modelData.text || "")
                                    + (
                                        dateRow.tagged
                                        ? "（"
                                          + String(dateRow.modelData.tag)
                                          + "）"
                                        : ""
                                    )
                            }
                        }

                        Label {
                            anchors.centerIn: parent

                            visible: dateList.count === 0

                            text: root.b.busy
                                  ? "正在更新日期状态…"
                                  : "当前分组暂无日期记录"

                            color: theme.textTertiary

                            font.pixelSize: theme.fCaption
                        }
                    }
                }
            }
        }
    }

    // ============================================================
    // 图表右键菜单、工具条导出菜单共用同一组操作。
    // ============================================================

    Menu {
        id: chartMenu

        MenuItem {
            text: "复制图像"

            enabled: root.currentImageReady

            onTriggered: root.b.copyImage()
        }

        MenuItem {
            text: "另存为 PNG 图片…"

            enabled: root.currentImageReady

            onTriggered: root.dialogs.saveChart("png")
        }

        MenuSeparator {}

        MenuItem {
            text: "另存为 SVG…"

            enabled: root.currentImageReady
                     && !!root.b.capabilities.vector

            onTriggered: root.dialogs.saveChart("svg")
        }

        MenuItem {
            text: "另存为 PDF…"

            enabled: root.currentImageReady
                     && !!root.b.capabilities.vector

            onTriggered: root.dialogs.saveChart("pdf")
        }

        MenuSeparator {}

        MenuItem {
            text: "导出数据为 CSV…"

            enabled: root.currentImageReady

            onTriggered: root.dialogs.saveChart("csv")
        }
    }
}
```

### 改了什么 / 接口保持

- **响应式工作台**：落实 1320、1080、900 三个断点，最小窗口宽度降至 720，798 px 下默认全宽图表。
- **布局**：数据导航 224–264、设置 296–336、对象栏 44、图表工具条 40、底栏 56、可折叠详情 96–144。
- **操作归位**：专业分析移入顶部对象栏，策略管理移入策略页，映射移入数据区域，脱敏生成移入输出页和生成菜单。
- **专注模式**：隐藏两侧面板、流程步骤及底部图表详情，保留工具条与退出入口。
- **图表体验**：使用 Qt 6.11 的 `retainWhileLoading` 保留旧图，增加轻量更新提示、加载失败重试和自适应网格。
- **接口保持**：保留原有根类型、required 属性、对外函数、四个面板、快捷键、关闭判断及生成流程，未新增 Python bridge 方法。
- **能力边界**：左侧使用组号和已加载的真实名称导航；不伪造完整分组名称、功率范围、采样精度及数据质量指标。
- **交互模式**：现有代码没有实际交互图表入口，因此明确禁用并提供 Tooltip。
- **后续批次**：四个设置面板内部的分组、拟合锁定、融合错误提示等留给 10b，不在本批虚构实现。
- **验证说明**：以上为完整替换源码，尚未在实际 PySide6 工程中运行 qmllint、e2e 或截图回归。