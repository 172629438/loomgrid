import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "auxiliary" as Aux

ApplicationWindow {
    id: win

    required property var bridge
    required property var skin

    // ───────────────────────── 数据契约 ─────────────────────────

    readonly property var s: bridge ? (bridge.state || ({})) : ({})
    readonly property var p: s.options || ({})
    readonly property var svc: s.services || ({})
    readonly property var steps: s.steps || ({})
    readonly property var summary: s.summary || ({})
    readonly property var scale: s.scale || ({})
    readonly property var pv: s.pv || ({})
    readonly property var assessment: s.assessment || ({})

    readonly property bool ready: !!s.options
    readonly property bool busy: bridge ? !!bridge.busy : false
    readonly property bool editable: ready && !busy
    readonly property bool professional: p.engine !== "basic"
    readonly property bool economicsAvailable: !!svc.economics
    readonly property bool socAvailable: professional && !!svc.soc

    readonly property bool canSelectSegments:
        p.capacity_mode === "one_one" && p.estimate !== "minimum"

    readonly property int currentPage: navigation.currentIndex
    readonly property bool narrowWindow: width < 1120
    readonly property bool compactCanvas:
        resultCanvas.width < 810 || height < 720

    readonly property int inspectorWidth:
        width >= 1450 ? 336 : (width >= 1250 ? 320 : 300)

    property bool inspectorOpen: true
    property bool narrowInspectorOpen: false

    readonly property bool inspectorVisible:
        narrowWindow ? narrowInspectorOpen : inspectorOpen

    property var lastResult: ({})
    property string exportKind: "space"

    property string transientMessage: ""
    property string transientKind: ""

    readonly property var notices: classifyWarnings(s.warnings || [])

    readonly property string primaryWarning: {
        if (notices.coverage.length > 0)
            return notices.coverage[0]

        if (notices.general.length > 0)
            return notices.general[0]

        return ""
    }

    readonly property int noticeCount:
        notices.coverage.length
        + notices.strategy.length
        + notices.soc.length
        + notices.minimum.length
        + notices.general.length

    readonly property bool strategyPending: notices.strategy.length > 0

    readonly property bool economicPending: {
        let value = String(s.economicText || "").trim()

        return value.length === 0
               || /等待计算|待计算|尚未计算|暂无经济/.test(value)
    }

    readonly property string modeDescription: {
        if (p.mode === "A")
            return "需量管理：利用容量线下空间充电，峰时放电。"

        if (p.mode === "B")
            return "纯光伏：储存光伏返送电量，提高自发自用率。"

        if (p.mode === "C")
            return "光伏+峰谷：光伏充电与谷电充电结合，峰时放电。"

        return "等待加载分析模式。"
    }

    readonly property string planningModeText:
        p.capacity_mode === "one_one"
        ? "一充一放"
        : "两充两放（独立评估）"

    readonly property string estimateText: {
        if (p.estimate === "soc")
            return "SOC仿真"

        if (p.estimate === "full")
            return "满载利用率"

        return "最小可行容量"
    }

    readonly property var chapterDefinitions: [
        { key: "overview", title: "项目概况" },
        { key: "load", title: "负荷特征" },
        { key: "space", title: "充放电空间" },
        { key: "config", title: "推荐配置" },
        { key: "econ", title: "经济指标" },
        { key: "advice", title: "建议" }
    ]

    property var selectedChapters: [
        "overview", "load", "space", "config", "econ", "advice"
    ]

    readonly property var workflow: [
        { key: "import", title: "导入数据", shortTitle: "导入" },
        { key: "analyze", title: "负荷分析", shortTitle: "分析" },
        { key: "config", title: "容量配置", shortTitle: "配置" },
        { key: "econ", title: "经济测算", shortTitle: "经济" },
        { key: "report", title: "报告", shortTitle: "报告" }
    ]

    title: "专业分析 · 模式" + (p.mode || "—")
           + " · " + (s.asset || "LoomGrid Pro Max")

    width: 1500
    height: 920

    minimumWidth: 950
    minimumHeight: 560

    visible: false

    color: theme.bg

    palette.window: theme.bg
    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.base: theme.surfaceInput
    palette.alternateBase: theme.surfaceSubtle
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    font.pixelSize: theme.fBody

    // ───────────────────────── 展示辅助 ─────────────────────────

    function number(value, digits) {
        if (value === undefined || value === null || value === "")
            return "—"

        let numeric = Number(value)

        return isFinite(numeric)
                ? numeric.toFixed(digits)
                : "—"
    }

    function quantity(value, digits, suffix) {
        let formatted = number(value, digits)

        return formatted === "—"
                ? formatted
                : formatted + (suffix || "")
    }

    function valueOr(value, fallback) {
        return value === undefined || value === null
                ? fallback
                : value
    }

    function monthText(values) {
        if (!values || values.length === 0)
            return "—"

        let names = []

        for (let i = 0; i < values.length; ++i)
            names.push(values[i] + "月")

        return names.join("、")
    }

    function listIndex(values, value) {
        if (!values || values.length === 0)
            return -1

        return Math.max(0, values.indexOf(value))
    }

    function classifyWarnings(values) {
        let result = {
            coverage: [],
            strategy: [],
            soc: [],
            minimum: [],
            general: []
        }

        let source = typeof values === "string" ? [values] : values

        if (!source || source.length === undefined)
            return result

        for (let i = 0; i < source.length; ++i) {
            let raw = String(source[i] || "")
            let lines = raw.split(/\r?\n/)

            for (let j = 0; j < lines.length; ++j) {
                let text = lines[j].trim()

                if (!text)
                    continue

                let target

                if (/SOC/i.test(text)
                        && /未接入|不可用|未启用|不支持|未连接|缺少/.test(text)) {
                    target = result.soc
                } else if (/策略|充放时段|充放电时段|时段配置/.test(text)
                           && /未配置|尚未|没有|未选择|缺少|未设置|不存在|未匹配|无可用/.test(text)) {
                    target = result.strategy
                } else if (/月最小值|月度最小值/.test(text)
                           && /无法|未取得|未计算|不可用|暂无|未获得|缺少/.test(text)) {
                    target = result.minimum
                } else if (/经济/.test(text)
                           && /等待计算|待计算|尚未计算/.test(text)) {
                    // 经济测算的正常等待状态在业务页呈现。
                    continue
                } else if (/可靠性|不可靠|样本不足|数据不足|数据量不足|数据天数|有效天数不足|覆盖不足|样本过少/.test(text)
                           || /(?:只有|仅有|仅|不足|少于|低于).{0,16}\d+\s*天/.test(text)
                           || /\d+\s*天.{0,24}(?:负荷数据|数据较少|数据过少|样本)/.test(text)) {
                    target = result.coverage
                } else {
                    target = result.general
                }

                if (target.indexOf(text) < 0)
                    target.push(text)
            }
        }

        return result
    }

    function noticeDetails() {
        let sections = []

        function appendSection(title, messages) {
            if (!messages || messages.length === 0)
                return

            sections.push(title + "\n" + messages.join("\n"))
        }

        appendSection("数据覆盖与可靠性", notices.coverage)
        appendSection("充放时段与策略", notices.strategy)
        appendSection("月度计算", notices.minimum)
        appendSection("功能状态", notices.soc)
        appendSection("其他提示", notices.general)

        return sections.length > 0
                ? sections.join("\n\n")
                : "当前没有其他提示。"
    }

    function setParam(name, value) {
        if (editable)
            bridge.setParameter(name, value)
    }

    function serviceAvailable(name) {
        let actions = svc.actions || []

        return actions.indexOf(name) >= 0
               || ["stress", "settlement", "heatmap"].indexOf(name) >= 0
    }

    function actionAvailable(name, requiresProfessional) {
        return editable
               && (!requiresProfessional || professional)
               && serviceAvailable(name)
    }

    function actionReason(name, requiresProfessional) {
        if (!ready)
            return "请先加载分析数据。"

        if (busy)
            return "当前正在计算。"

        if (requiresProfessional && !professional)
            return "此功能需要专业引擎。"

        if (!serviceAvailable(name))
            return "当前分析服务尚未接入或不可用。"

        return ""
    }

    function run(name) {
        if (editable && serviceAvailable(name))
            bridge.runAction(name, {})
    }

    function toggleMonth(month, checked) {
        let values = (s.selectedMonths || []).slice()
        let index = values.indexOf(month)

        if (checked && index < 0)
            values.push(month)

        if (!checked && index >= 0)
            values.splice(index, 1)

        bridge.setMonths(values)
    }

    function updateChapter(values, key, checked) {
        let selected = values.slice()
        let index = selected.indexOf(key)

        if (checked && index < 0)
            selected.push(key)

        if (!checked && index >= 0)
            selected.splice(index, 1)

        let ordered = []

        for (let i = 0; i < chapterDefinitions.length; ++i) {
            let chapter = chapterDefinitions[i].key

            if (selected.indexOf(chapter) >= 0)
                ordered.push(chapter)
        }

        return ordered
    }

    function setInspectorVisible(value) {
        if (narrowWindow)
            narrowInspectorOpen = value
        else
            inspectorOpen = value
    }

    function goToPage(index) {
        navigation.currentIndex = index
    }

    function revealGroup(index, group) {
        goToPage(index)
        setInspectorVisible(true)
        group.expanded = true

        Qt.callLater(function() {
            let point = group.mapToItem(parameterScroll.contentItem, 0, 0)
            let maximum = Math.max(
                0,
                parameterScroll.contentHeight - parameterScroll.height
            )

            parameterScroll.contentY = Math.max(
                0,
                Math.min(maximum, point.y - 8)
            )
        })
    }

    function doStep(key) {
        if (busy)
            return

        if (key === "import") {
            goToPage(0)
            bridge.reload()
        } else if (key === "analyze" && ready) {
            goToPage(1)
            bridge.recalculate()
        } else if (key === "config" && ready) {
            goToPage(2)
            bridge.calculateCapacity()
        } else if (key === "econ" && ready && economicsAvailable) {
            goToPage(3)
            bridge.updateEconomics()
        } else if (key === "report" && ready) {
            goToPage(4)
            chapterDialog.open()
        }
    }

    function showExport(kind) {
        if (!editable)
            return

        exportKind = kind

        if (kind === "space") {
            saveDialog.title = "导出月度充放电空间"
            saveDialog.nameFilters = ["CSV 文件 (*.csv)"]
        } else if (kind === "proposal") {
            saveDialog.title = "导出方案建议书"
            saveDialog.nameFilters = ["HTML 文件 (*.html)"]
        } else {
            saveDialog.title = "导出专业分析报告"
            saveDialog.nameFilters = [
                "CSV 文件 (*.csv)",
                "Excel 文件 (*.xlsx)"
            ]
        }

        saveDialog.open()
    }

    onClosing: function(close) {
        bridge.closeWorkspace()
    }

    // 进场：内容淡入 + 0.985→1（桥 openRequested → show() 后触发）。
    onVisibleChanged: {
        if (visible)
            windowFade.enter()
    }

    LgWindowFade {
        id: windowFade

        target: win.contentItem
        inDuration: 260
    }

    onCurrentPageChanged: {
        if (parameterScroll)
            parameterScroll.contentY = 0
    }

    // ───────────────────────── Bridge 生命周期 ─────────────────────────

    Connections {
        target: win.bridge

        function onOpenRequested() {
            win.show()
            win.raise()
            win.requestActivate()
        }

        function onResultReady(result) {
            win.lastResult = result || ({})
            resultDialog.open()
        }

        function onMessage(kind, text) {
            win.transientKind = kind || ""
            win.transientMessage = text || ""
            messageTimer.restart()
        }
    }

    Timer {
        id: messageTimer

        interval: 6000

        onTriggered: {
            win.transientMessage = ""
            win.transientKind = ""
        }
    }

    Shortcut {
        sequence: "Ctrl+2"
        enabled: win.editable
        onActivated: win.doStep("analyze")
    }

    Shortcut {
        sequence: "Ctrl+3"
        enabled: win.editable
        onActivated: win.doStep("config")
    }

    Shortcut {
        sequence: "Ctrl+4"
        enabled: win.editable && win.economicsAvailable
        onActivated: win.doStep("econ")
    }

    Shortcut {
        sequence: "Ctrl+Return"
        enabled: win.editable && win.economicsAvailable
        onActivated: win.bridge.runFullFlow()
    }

    // ───────────────────────── 通用控件 ─────────────────────────

    component Caption: Label {
        color: theme.textSecondary
        font.pixelSize: theme.fCaption
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component BodyLabel: Label {
        color: theme.textPrimary
        font.pixelSize: theme.fBody
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component Heading: Label {
        color: theme.textPrimary
        font.pixelSize: theme.fSectionTitle
        font.weight: Font.DemiBold
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component Description: Caption {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        wrapMode: Text.Wrap
        lineHeight: 1.15
    }

    component Rule: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        implicitHeight: 1
        color: theme.borderSubtle
    }

    component Spacer: Item {
        Layout.fillWidth: true
        Layout.minimumWidth: 0
    }

    component ActionButton: Button {
        id: control

        property bool primary: false
        property bool subtle: false
        property string hint: ""

        implicitHeight: primary
                        ? theme.primaryHeight
                        : theme.controlHeight

        leftPadding: 13
        rightPadding: 13
        topPadding: 4
        bottomPadding: 4

        hoverEnabled: true

        contentItem: Text {
            text: control.text

            color: !control.enabled
                   ? theme.textDisabled
                   : control.primary
                     ? theme.onAccent
                     : control.subtle
                       ? theme.accent
                       : theme.textPrimary

            font.pixelSize: theme.fControl
            font.weight: control.primary
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
            textFormat: Text.PlainText
        }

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

                return control.hovered
                        ? theme.borderStrong
                        : theme.border
            }
        }

        ToolTip.visible: hovered && hint.length > 0
        ToolTip.delay: 500
        ToolTip.text: hint
    }

    component ToolAction: ActionButton {
        required property string actionName

        property bool needsProfessional: false

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        enabled: win.actionAvailable(actionName, needsProfessional)

        hint: win.actionReason(actionName, needsProfessional)

        onClicked: win.run(actionName)
    }

    component ChoiceBox: ComboBox {
        id: choice

        implicitHeight: theme.inputHeight

        font.pixelSize: theme.fControl

        hoverEnabled: true

        background: Rectangle {
            radius: theme.radiusCtl

            color: !choice.enabled
                   ? theme.disabledBg
                   : choice.down
                     ? theme.surfacePressed
                     : choice.hovered
                       ? theme.surfaceHover
                       : theme.surfaceInput

            border.width: choice.visualFocus ? 2 : 1

            border.color: choice.visualFocus
                          ? theme.focus
                          : choice.hovered
                            ? theme.borderStrong
                            : theme.border
        }

        contentItem: Text {
            leftPadding: 6
            rightPadding: choice.indicator
                          ? choice.indicator.width + 6
                          : 22

            text: choice.displayText

            color: choice.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            font: choice.font

            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
            textFormat: Text.PlainText
        }
    }

    component ParameterCheck: CheckBox {
        implicitHeight: theme.controlHeight

        font.pixelSize: theme.fControl

        hoverEnabled: true
    }

    component IntegerField: SpinBox {
        implicitHeight: theme.inputHeight
        implicitWidth: 132

        editable: true
        font.pixelSize: theme.fControl
    }

    component NumericField: TextField {
        id: numeric

        required property string param

        property real currentValue: 0
        property real lower: 0
        property real upper: 1000000000
        property int decimals: 2
        property string unit: ""

        property bool dirty: false

        implicitWidth: 136
        implicitHeight: theme.inputHeight

        selectByMouse: true

        color: enabled
               ? theme.textPrimary
               : theme.textDisabled

        font.pixelSize: theme.fControl

        horizontalAlignment: TextInput.AlignRight
        verticalAlignment: TextInput.AlignVCenter

        leftPadding: 8
        rightPadding: unit.length > 0
                      ? unitLabel.implicitWidth + 15
                      : 9

        validator: DoubleValidator {
            bottom: numeric.lower
            top: numeric.upper
            decimals: numeric.decimals

            notation: DoubleValidator.StandardNotation
            locale: "C"
        }

        background: Rectangle {
            radius: theme.radiusCtl

            color: numeric.enabled
                   ? theme.surfaceInput
                   : theme.disabledBg

            border.width: numeric.activeFocus ? 2 : 1

            border.color: numeric.activeFocus
                          ? theme.focus
                          : theme.border
        }

        Caption {
            id: unitLabel

            anchors.right: parent.right
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter

            visible: numeric.unit.length > 0

            text: numeric.unit
            color: theme.textTertiary
        }

        Binding {
            target: numeric
            property: "text"

            when: !numeric.dirty

            value: Number(
                isFinite(numeric.currentValue)
                ? numeric.currentValue
                : 0
            ).toFixed(numeric.decimals)

            restoreMode: Binding.RestoreNone
        }

        function commit() {
            if (!dirty)
                return

            if (acceptableInput && text.trim() !== "") {
                let value = Number(text)

                if (isFinite(value)
                        && value >= lower
                        && value <= upper
                        && value !== currentValue)
                    win.setParam(param, value)
            }

            dirty = false
        }

        onTextEdited: dirty = true

        onEditingFinished: commit()

        onActiveFocusChanged: {
            if (!activeFocus)
                commit()
        }

        Keys.onEscapePressed: function(event) {
            dirty = false
            focus = false
            event.accepted = true
        }
    }

    component FieldRow: RowLayout {
        Layout.fillWidth: true

        spacing: 8
    }

    component FieldLabel: Caption {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        font.pixelSize: theme.fControl

        elide: Text.ElideRight
    }

    component ValueRow: RowLayout {
        id: valueRow

        required property string label
        required property string value

        property bool emphasized: false

        Layout.fillWidth: true

        spacing: 12

        Caption {
            Layout.minimumWidth: 0
            Layout.preferredWidth: 112

            text: valueRow.label
            elide: Text.ElideRight
        }

        BodyLabel {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: valueRow.value

            color: valueRow.emphasized
                   ? theme.accent
                   : theme.textPrimary

            font.weight: valueRow.emphasized
                         ? Font.DemiBold
                         : Font.Normal

            horizontalAlignment: Text.AlignRight
            wrapMode: Text.Wrap
        }
    }

    component SurfacePanel: Rectangle {
        color: theme.surface

        border.width: 1
        border.color: theme.borderSubtle

        radius: theme.radiusPanel
    }

    component StatusPill: Rectangle {
        id: badge

        required property string text
        property string tone: "normal"

        implicitWidth: badgeText.implicitWidth + 18
        implicitHeight: 24

        radius: theme.radiusCtl

        color: tone === "ok"
               ? theme.okBg
               : tone === "warn"
                 ? theme.warnBg
                 : tone === "info"
                   ? theme.infoBg
                   : theme.surfaceSubtle

        Caption {
            id: badgeText

            anchors.centerIn: parent

            text: badge.text

            color: badge.tone === "ok"
                   ? theme.ok
                   : badge.tone === "warn"
                     ? theme.warn
                     : badge.tone === "info"
                       ? theme.info
                       : theme.textSecondary
        }
    }

    component Metric: ColumnLayout {
        id: metric

        required property string label
        required property string value

        property bool emphasized: false

        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.minimumWidth: 0

        spacing: 5

        Caption {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: metric.label
            elide: Text.ElideRight
        }

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: metric.value

            color: metric.emphasized
                   ? theme.accent
                   : theme.textPrimary

            font.pixelSize: theme.fMetric
            font.weight: Font.DemiBold

            minimumPixelSize: theme.fCaption
            fontSizeMode: Text.HorizontalFit

            textFormat: Text.PlainText
            elide: Text.ElideRight
        }
    }

    component MetricDivider: Rectangle {
        Layout.preferredWidth: 1
        Layout.preferredHeight: 42

        color: theme.borderSubtle
    }

    component SectionLabel: RowLayout {
        id: section

        required property string title
        property string detail: ""

        Layout.fillWidth: true

        spacing: 12

        Heading {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: section.title
            elide: Text.ElideRight
        }

        Caption {
            visible: section.detail.length > 0
            text: section.detail
        }
    }

    component WorkspaceTab: TabButton {
        id: tab

        property bool completed: false
        property bool secondary: false

        implicitHeight: secondary ? theme.tabHeight : 44

        leftPadding: secondary ? 14 : 17
        rightPadding: secondary ? 14 : 17

        hoverEnabled: true

        contentItem: Row {
            spacing: 6

            Text {
                anchors.verticalCenter: parent.verticalCenter

                text: tab.text

                color: tab.checked
                       ? theme.accent
                       : theme.textSecondary

                font.pixelSize: theme.fControl

                font.weight: tab.checked
                             ? Font.DemiBold
                             : Font.Normal

                Behavior on color {
                    ColorAnimation {
                        duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0
                    }
                }

                textFormat: Text.PlainText
                verticalAlignment: Text.AlignVCenter
            }

            Rectangle {
                anchors.verticalCenter: parent.verticalCenter

                visible: tab.completed && !tab.secondary

                width: 5
                height: 5

                radius: 3
                color: theme.ok
            }
        }

        background: Rectangle {
            color: tab.down
                   ? theme.surfacePressed
                   : tab.hovered
                     ? theme.surfaceHover
                     : theme.transparent

            Behavior on color {
                ColorAnimation {
                    duration: theme.motionOn ? (theme.motionHover || theme.dur1) : 0
                }
            }

            border.width: tab.visualFocus ? 1 : 0
            border.color: theme.focus

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                anchors.leftMargin: 14
                anchors.rightMargin: 14

                height: theme.indicatorHeight
                radius: theme.indicatorRadius

                visible: opacity > 0.01
                opacity: tab.checked ? 1 : 0
                scale: tab.checked ? 1 : 0.6
                transformOrigin: Item.Bottom
                color: theme.accentTop

                Behavior on opacity {
                    NumberAnimation {
                        duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                        easing.type: Easing.OutCubic
                    }
                }

                Behavior on scale {
                    NumberAnimation {
                        duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                        easing.type: Easing.OutCubic
                    }
                }
            }
        }
    }

    // 无大背景卡片的折叠参数组。
    // 只有原有持久化分组才调用 savePanel。
    component ParameterGroup: ColumnLayout {
        id: group

        required property string title

        property string panelName: ""
        property bool expanded: true
        property string summaryText: ""

        default property alias entries: groupBody.data

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        spacing: 0

        Button {
            id: groupHeader

            Layout.fillWidth: true

            implicitHeight: 38

            leftPadding: 5
            rightPadding: 5

            hoverEnabled: true

            text: group.title

            contentItem: RowLayout {
                spacing: 7

                Label {
                    Layout.preferredWidth: 12

                    text: group.expanded ? "－" : "＋"

                    font.pixelSize: theme.fControl
                    color: theme.textSecondary

                    horizontalAlignment: Text.AlignHCenter
                }

                BodyLabel {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: group.title

                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }

                Caption {
                    visible: !group.expanded
                             && group.summaryText.length > 0

                    Layout.maximumWidth: 112

                    text: group.summaryText

                    color: theme.textTertiary
                    elide: Text.ElideRight
                }
            }

            background: Rectangle {
                radius: theme.radiusCtl

                color: groupHeader.down
                       ? theme.surfacePressed
                       : groupHeader.hovered
                         ? theme.surfaceHover
                         : theme.transparent

                border.width: groupHeader.visualFocus ? 1 : 0
                border.color: theme.focus
            }

            onClicked: {
                group.expanded = !group.expanded

                if (group.panelName.length > 0)
                    win.bridge.savePanel(
                        group.panelName,
                        group.expanded
                    )
            }
        }

        ColumnLayout {
            id: groupBody

            Layout.fillWidth: true
            Layout.minimumWidth: 0

            Layout.leftMargin: 5
            Layout.rightMargin: 5
            Layout.bottomMargin: 12

            visible: group.expanded

            spacing: 8
        }

        Rule {}
    }

    component WorkspaceSheet: Flickable {
        id: sheet

        property int inset: 20
        property int sectionSpacing: 18

        default property alias entries: sheetBody.data

        clip: true

        contentWidth: width
        contentHeight: sheetBody.implicitHeight + 2 * inset

        boundsBehavior: Flickable.StopAtBounds

        flickableDirection: Flickable.VerticalFlick

        ScrollBar.vertical: ScrollBar {
            policy: ScrollBar.AsNeeded
        }

        ColumnLayout {
            id: sheetBody

            x: sheet.inset
            y: sheet.inset

            width: Math.max(
                0,
                sheet.width - 2 * sheet.inset - 5
            )

            spacing: sheet.sectionSpacing
        }
    }

    component ReadOnlyText: ScrollView {
        id: textScroll

        property alias text: textArea.text
        property alias editor: textArea

        clip: true

        contentWidth: availableWidth

        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

        TextArea {
            id: textArea

            width: textScroll.availableWidth

            readOnly: true
            selectByMouse: true

            wrapMode: TextEdit.Wrap
            textFormat: TextEdit.PlainText

            padding: 12

            color: theme.textPrimary
            font.pixelSize: theme.fBody

            background: Rectangle {
                color: theme.surfaceSubtle
                radius: theme.radiusCtl
            }
        }
    }

    component InlineNotice: Rectangle {
        id: notice

        required property string message
        property bool warning: false

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: noticeLabel.implicitHeight + 22

        radius: theme.radiusCtl
        color: warning ? theme.warnBg : theme.infoBg

        Label {
            id: noticeLabel

            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter

            anchors.leftMargin: 12
            anchors.rightMargin: 12

            text: notice.message

            color: notice.warning ? theme.warn : theme.info

            font.pixelSize: theme.fCaption
            textFormat: Text.PlainText

            wrapMode: Text.Wrap
        }
    }

    component StrategyNotice: Rectangle {
        id: strategyNotice

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        visible: win.strategyPending

        implicitHeight: strategyRow.implicitHeight + 16

        color: theme.warnBg
        radius: theme.radiusCtl

        RowLayout {
            id: strategyRow

            anchors.left: parent.left
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter

            anchors.leftMargin: 12
            anchors.rightMargin: 8

            spacing: 10

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: win.notices.strategy.length > 0
                      ? win.notices.strategy[0]
                      : "当前月份尚未配置充放时段。"

                color: theme.warn

                font.pixelSize: theme.fCaption
                textFormat: Text.PlainText

                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
            }

            ActionButton {
                text: "查看配置"

                enabled: !win.busy

                onClicked: win.revealGroup(1, scheduleGroup)
            }

            ActionButton {
                visible: strategyNotice.width >= 790

                text: "策略配置说明…"
                subtle: true

                onClicked: strategyDialog.open()
            }
        }
    }

    component MethodPanel: SurfacePanel {
        id: method

        required property string methodTitle
        required property string description
        required property string buttonText

        property string actionName: ""
        property bool standard: false

        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.minimumWidth: 0

        implicitHeight: methodBody.implicitHeight + 28

        border.color: standard ? theme.accent : theme.borderSubtle

        ColumnLayout {
            id: methodBody

            anchors.fill: parent
            anchors.margins: 14

            spacing: 8

            RowLayout {
                Layout.fillWidth: true

                BodyLabel {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: method.methodTitle

                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }

                StatusPill {
                    visible: method.standard

                    text: "标准"
                    tone: "info"
                }
            }

            Description {
                Layout.minimumHeight: 38

                text: method.description

                maximumLineCount: 3
                elide: Text.ElideRight
            }

            Caption {
                Layout.fillWidth: true

                text: method.standard
                      ? "使用当前规划参数"
                      : win.serviceAvailable(method.actionName)
                        ? "服务可用"
                        : "当前服务未接入"

                color: !method.standard
                       && !win.serviceAvailable(method.actionName)
                       ? theme.textTertiary
                       : theme.textSecondary

                elide: Text.ElideRight
            }

            ActionButton {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: method.buttonText
                primary: method.standard

                implicitHeight: theme.primaryHeight

                enabled: method.standard
                         ? win.editable
                         : win.actionAvailable(method.actionName, false)

                onClicked: {
                    if (method.standard)
                        win.bridge.calculateCapacity()
                    else
                        win.run(method.actionName)
                }
            }
        }
    }

    // ───────────────────────── 工作空间 ─────────────────────────

    ColumnLayout {
        anchors.fill: parent

        spacing: 0

        // ─────────────────────── 对象上下文栏 52 ───────────────────────

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 52

            color: theme.surface

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 20
                anchors.rightMargin: 20

                spacing: 12

                Label {
                    text: "专业分析"

                    font.pixelSize: theme.fPageTitle
                    font.weight: Font.DemiBold

                    color: theme.textPrimary
                }

                Label {
                    text: "/"

                    font.pixelSize: theme.fSectionTitle
                    color: theme.textTertiary
                }

                BodyLabel {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: win.s.asset || "正在加载"

                    font.pixelSize: theme.fSectionTitle

                    elide: Text.ElideMiddle
                }

                StatusPill {
                    visible: win.width >= 1180 && !!win.p.mode

                    text: "模式 " + (win.p.mode || "—")
                }

                Caption {
                    visible: win.width >= 1290

                    text: win.s.province || "未选择省份"
                }

                Rectangle {
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 22

                    color: theme.borderSubtle
                }

                Caption {
                    text: "分析引擎"
                }

                ChoiceBox {
                    id: engineCombo

                    Layout.preferredWidth: 100

                    model: ["基础", "专业"]

                    currentIndex: win.p.engine === "basic" ? 0 : 1

                    enabled: win.editable

                    onActivated: {
                        win.bridge.switchEngine(
                            currentIndex === 0
                            ? "basic"
                            : "professional"
                        )
                    }
                }

                Caption {
                    text: "场景"
                }

                ChoiceBox {
                    Layout.preferredWidth: win.width >= 1250 ? 174 : 138

                    model: win.s.scenarios || ["原始数据"]

                    currentIndex: win.listIndex(
                        win.s.scenarios || ["原始数据"],
                        win.s.scenario
                    )

                    enabled: win.editable

                    onActivated: win.bridge.switchScenario(currentText)
                }

                ActionButton {
                    text: "恢复原始"

                    enabled: win.editable
                             && win.s.scenario !== "原始数据"

                    onClicked: win.bridge.switchScenario("原始数据")
                }
            }
        }

        Rule {}

        // ─────────────────────── 五阶段业务导航 44 ───────────────────────

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44

            color: theme.surface

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 10
                anchors.rightMargin: 20

                spacing: 10

                TabBar {
                    id: navigation

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumWidth: 0

                    currentIndex: 1

                    spacing: 2
                    padding: 0

                    background: Rectangle {
                        color: theme.transparent
                    }

                    WorkspaceTab {
                        width: implicitWidth
                        height: 44

                        text: "导入数据"
                        completed: !!win.steps["import"]
                    }

                    WorkspaceTab {
                        width: implicitWidth
                        height: 44

                        text: "负荷分析"
                        completed: !!win.steps.analyze
                    }

                    WorkspaceTab {
                        width: implicitWidth
                        height: 44

                        text: "容量配置"
                        completed: !!win.steps.config
                    }

                    WorkspaceTab {
                        width: implicitWidth
                        height: 44

                        text: "经济测算"
                        completed: !!win.steps.econ
                    }

                    WorkspaceTab {
                        width: implicitWidth
                        height: 44

                        text: "报告"
                        completed: !!win.steps.report
                    }
                }

                ActionButton {
                    text: win.inspectorVisible ? "收起参数" : "参数"

                    subtle: true

                    onClicked: win.setInspectorVisible(
                        !win.inspectorVisible
                    )
                }

                ActionButton {
                    text: "一键全流程"

                    primary: true

                    enabled: win.editable && win.economicsAvailable

                    hint: win.economicsAvailable
                          ? "执行完整分析流程 · Ctrl+Enter"
                          : "经济测算服务尚未接入"

                    onClicked: win.bridge.runFullFlow()
                }
            }
        }

        Rule {}

        // ─────────────────────── 全局可靠性警告 ───────────────────────
        // 策略、SOC 和经济等待状态不在此处堆叠展示。

        Rectangle {
            id: reliabilityBanner

            Layout.fillWidth: true

            Layout.preferredHeight: Math.max(
                44,
                Math.min(64, warningText.implicitHeight + 16)
            )

            visible: win.primaryWarning.length > 0

            color: theme.warnBg

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 20
                anchors.rightMargin: 16

                spacing: 12

                Rectangle {
                    Layout.preferredWidth: 20
                    Layout.preferredHeight: 20

                    radius: 10
                    color: theme.warn

                    Label {
                        anchors.centerIn: parent

                        text: "!"

                        font.pixelSize: theme.fBody
                        font.weight: Font.Bold

                        color: theme.warnBg
                    }
                }

                Label {
                    id: warningText

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: win.primaryWarning

                    color: theme.warn

                    font.pixelSize: theme.fBody

                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight

                    textFormat: Text.PlainText
                    verticalAlignment: Text.AlignVCenter
                }

                ActionButton {
                    text: win.noticeCount > 1
                          ? "查看其他 " + (win.noticeCount - 1) + " 项提示"
                          : "查看详情"

                    subtle: true

                    onClicked: noticeDialog.open()
                }
            }
        }

        // ─────────────────────── 参数检查器 + 主结果画布 ───────────────────────

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            spacing: 0

            // ─────────────────────── 左侧参数检查器 ───────────────────────

            Rectangle {
                id: inspector

                Layout.preferredWidth: win.inspectorWidth
                Layout.minimumWidth: win.inspectorWidth
                Layout.maximumWidth: win.inspectorWidth

                Layout.fillHeight: true
                Layout.minimumHeight: 0

                visible: win.inspectorVisible

                color: theme.surface

                ColumnLayout {
                    anchors.fill: parent

                    spacing: 0

                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 48

                        Layout.leftMargin: 18
                        Layout.rightMargin: 12

                        spacing: 8

                        Heading {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 0

                            text: [
                                "导入参数",
                                "分析参数",
                                "配置参数",
                                "测算参数",
                                "报告参数"
                            ][win.currentPage] || "参数"

                            elide: Text.ElideRight
                        }

                        ActionButton {
                            text: "收起"

                            subtle: true

                            onClicked: win.setInspectorVisible(false)
                        }
                    }

                    Rule {}

                    WorkspaceSheet {
                        id: parameterScroll

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 0

                        inset: 13
                        sectionSpacing: 0

                        // ───────────── 导入数据：数据选择 ─────────────

                        ParameterGroup {
                            visible: win.currentPage === 0

                            title: "数据选择"

                            ValueRow {
                                label: "分析对象"
                                value: win.s.asset || "—"
                            }

                            ValueRow {
                                label: "当前场景"
                                value: win.s.scenario || "原始数据"
                            }

                            ValueRow {
                                label: "地区"
                                value: win.s.province || "未选择"
                            }

                            Description {
                                text: "使用当前工作区的数据源。切换场景可在顶部上下文栏完成。"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "导入"
                                primary: true

                                enabled: !win.busy

                                onClicked: win.bridge.reload()
                            }
                        }

                        ParameterGroup {
                            visible: win.currentPage === 0

                            title: "导入参数"

                            Description {
                                text: "负荷数据沿用当前工作区的导入与映射结果。可重新加载数据，或补充光伏数据。"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "导入光伏数据"

                                enabled: win.actionAvailable(
                                    "importPv",
                                    false
                                )

                                onClicked: pvDialog.open()
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "查看测算月份"

                                enabled: win.ready

                                onClicked: win.revealGroup(
                                    0,
                                    monthsGroup
                                )
                            }
                        }

                        // ───────────── 负荷分析：运行参数 ─────────────

                        ParameterGroup {
                            id: runtimeGroup

                            visible: win.currentPage === 1

                            title: "运行参数"

                            summaryText: win.quantity(
                                win.s.effectiveRatedPower,
                                1,
                                " kW"
                            )

                            Description {
                                text: win.modeDescription
                            }

                            FieldRow {
                                visible: win.p.mode !== "A"

                                FieldLabel {
                                    text: "额定功率"
                                }

                                NumericField {
                                    param: "rated_power"

                                    currentValue: win.valueOr(
                                        win.p.rated_power,
                                        100
                                    )

                                    lower: 0.1
                                    upper: 1000000
                                    decimals: 2
                                    unit: "kW"

                                    enabled: win.editable
                                }
                            }

                            ValueRow {
                                visible: win.p.mode === "A"

                                label: "当前容量线"

                                value: win.quantity(
                                    win.s.capacityLine,
                                    2,
                                    " kW"
                                )

                                emphasized: true
                            }

                            ParameterCheck {
                                visible: win.p.mode === "C"

                                text: "需量限制"
                                checked: !!win.p.need_capacity

                                enabled: win.editable

                                onClicked: win.setParam(
                                    "need_capacity",
                                    checked
                                )
                            }

                            ParameterCheck {
                                visible: win.p.mode === "C"

                                text: "净需量法"
                                checked: !!win.p.net_demand

                                enabled: win.editable

                                onClicked: win.setParam(
                                    "net_demand",
                                    checked
                                )
                            }

                            ParameterCheck {
                                visible: win.p.mode === "A"

                                text: "降需测算"
                                checked: !!win.p.demand_reduce

                                enabled: win.editable

                                onClicked: win.setParam(
                                    "demand_reduce",
                                    checked
                                )
                            }

                            RowLayout {
                                Layout.fillWidth: true

                                visible: win.p.mode === "A"
                                         && !!win.p.demand_reduce

                                Slider {
                                    id: reductionSlider

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    from: 5
                                    to: 50
                                    stepSize: 1

                                    value: win.valueOr(
                                        win.p.demand_reduce_pct,
                                        20
                                    )

                                    enabled: win.editable

                                    onMoved: win.setParam(
                                        "demand_reduce_pct",
                                        Math.round(value)
                                    )
                                }

                                Caption {
                                    text: Math.round(
                                        reductionSlider.value
                                    ) + "%"
                                }
                            }

                            ToolAction {
                                visible: !!win.p.demand_reduce

                                text: "计算降需收益"
                                actionName: "demandReduction"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "分析"
                                primary: true

                                enabled: win.editable

                                hint: "重新计算负荷分析 · Ctrl+2"

                                onClicked: win.bridge.recalculate()
                            }
                        }

                        // ───────────── 负荷分析：充放时段 ─────────────

                        ParameterGroup {
                            id: scheduleGroup

                            visible: win.currentPage === 1

                            title: "充放时段"

                            summaryText: win.strategyPending
                                         ? "待配置"
                                         : win.s.province || ""

                            ValueRow {
                                label: "地区"
                                value: win.s.province || "未选择"
                            }

                            ValueRow {
                                label: "当前月份"
                                value: win.s.selectedKey || "—"
                            }

                            ValueRow {
                                label: "策略状态"

                                value: win.strategyPending
                                       ? "待配置"
                                       : "沿用当前工作区"
                            }

                            InlineNotice {
                                visible: win.strategyPending

                                warning: true

                                message: win.notices.strategy.join("\n")
                            }

                            Description {
                                text: "时段策略沿用当前工作区配置。调整项目时段后，请重新加载数据。"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "策略配置说明…"

                                onClicked: strategyDialog.open()
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "重新加载数据"

                                enabled: !win.busy

                                onClicked: win.bridge.reload()
                            }
                        }

                        // ───────────── 容量配置：容量规划 ─────────────

                        ParameterGroup {
                            id: planningGroup

                            visible: win.currentPage === 2

                            title: "容量规划"

                            summaryText: win.p.capacity_mode === "one_one"
                                         ? "一充一放"
                                         : "两充两放"

                            Caption {
                                text: "规划模式"
                            }

                            ChoiceBox {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                model: [
                                    "两充两放（独立评估）",
                                    "一充一放"
                                ]

                                currentIndex:
                                    win.p.capacity_mode === "one_one"
                                    ? 1 : 0

                                enabled: win.editable

                                onActivated: win.setParam(
                                    "capacity_mode",
                                    currentIndex === 0
                                    ? "two_two"
                                    : "one_one"
                                )
                            }

                            Caption {
                                text: "评估策略"
                            }

                            ChoiceBox {
                                id: estimateCombo

                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                model: win.socAvailable
                                       ? [
                                             "最小可行容量",
                                             "满载利用率",
                                             "SOC仿真"
                                         ]
                                       : [
                                             "最小可行容量",
                                             "满载利用率"
                                         ]

                                currentIndex: {
                                    if (win.p.estimate === "soc")
                                        return win.socAvailable ? 2 : -1

                                    return win.p.estimate === "full"
                                           ? 1 : 0
                                }

                                displayText: currentIndex < 0
                                             ? "SOC仿真（不可用）"
                                             : currentText

                                enabled: win.editable

                                onActivated: win.setParam(
                                    "estimate",
                                    ["minimum", "full", "soc"][currentIndex]
                                )
                            }

                            Description {
                                visible: !win.socAvailable

                                text: !win.professional
                                      ? "SOC仿真需要专业引擎，静态容量评估仍可使用。"
                                      : "SOC容量评估服务未接入，静态容量评估仍可使用。"
                            }

                            Caption {
                                visible: win.canSelectSegments
                                text: "充电段"
                            }

                            ChoiceBox {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                visible: win.canSelectSegments

                                model: win.s.chargeOptions || []

                                currentIndex: win.listIndex(
                                    win.s.chargeOptions || [],
                                    win.p.charge_option
                                )

                                enabled: win.editable
                                         && !!win.svc.segmentSelection

                                onActivated: win.setParam(
                                    "charge_option",
                                    currentText
                                )
                            }

                            Caption {
                                visible: win.canSelectSegments
                                text: "放电段"
                            }

                            ChoiceBox {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                visible: win.canSelectSegments

                                model: win.s.dischargeOptions || []

                                currentIndex: win.listIndex(
                                    win.s.dischargeOptions || [],
                                    win.p.discharge_option
                                )

                                enabled: win.editable
                                         && !!win.svc.segmentSelection

                                onActivated: win.setParam(
                                    "discharge_option",
                                    currentText
                                )
                            }

                            Description {
                                visible: win.canSelectSegments
                                         && !win.svc.segmentSelection

                                text: "当前服务不支持独立选择充放电段。"
                            }

                            FieldRow {
                                FieldLabel {
                                    text: "目标天数"
                                }

                                IntegerField {
                                    from: 1
                                    to: 365

                                    value: win.valueOr(
                                        win.p.target_days,
                                        330
                                    )

                                    enabled: win.editable

                                    onValueModified: win.setParam(
                                        "target_days",
                                        value
                                    )
                                }
                            }

                            ValueRow {
                                label: "实际数据"

                                value: win.quantity(
                                    win.s.availableDays,
                                    0,
                                    " 天"
                                )
                            }

                            ValueRow {
                                label: "等效分析"

                                value: win.quantity(
                                    win.s.effectiveDays,
                                    0,
                                    " 天"
                                )
                            }
                        }

                        // ───────────── 容量配置：设备参数 ─────────────

                        ParameterGroup {
                            id: deviceGroup

                            visible: win.currentPage === 2
                                     || win.currentPage === 3

                            title: win.currentPage === 3
                                   ? "项目参数"
                                   : "设备参数"

                            summaryText: win.quantity(
                                win.p.config_capacity,
                                1,
                                " kWh"
                            )

                            FieldRow {
                                FieldLabel {
                                    text: "配置容量"
                                }

                                NumericField {
                                    param: "config_capacity"

                                    currentValue: win.valueOr(
                                        win.p.config_capacity,
                                        0
                                    )

                                    lower: 0
                                    upper: 1000000000
                                    decimals: 3

                                    unit: "kWh"

                                    enabled: win.editable
                                }
                            }

                            FieldRow {
                                FieldLabel {
                                    text: "单柜功率"
                                }

                                NumericField {
                                    param: "unit_power"

                                    currentValue: win.valueOr(
                                        win.p.unit_power,
                                        125
                                    )

                                    lower: 0.1
                                    upper: 10000
                                    decimals: 3

                                    unit: "kW"

                                    enabled: win.editable
                                }
                            }

                            FieldRow {
                                FieldLabel {
                                    text: "单柜容量"
                                }

                                NumericField {
                                    param: "unit_capacity"

                                    currentValue: win.valueOr(
                                        win.p.unit_capacity,
                                        261.248
                                    )

                                    lower: 0.1
                                    upper: 10000
                                    decimals: 3

                                    unit: "kWh"

                                    enabled: win.editable
                                }
                            }

                            FieldRow {
                                visible: win.p.mode === "C"

                                FieldLabel {
                                    text: "放电深度 DOD (%)"
                                }

                                IntegerField {
                                    from: 50
                                    to: 100

                                    value: win.valueOr(
                                        win.p.dod,
                                        95
                                    )

                                    enabled: win.editable

                                    onValueModified: win.setParam(
                                        "dod",
                                        value
                                    )
                                }
                            }

                            ValueRow {
                                visible: win.p.mode !== "C"

                                label: "放电深度 DOD"

                                value: win.quantity(
                                    win.scale.dod,
                                    0,
                                    "%"
                                )
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                visible: win.currentPage === 2

                                text: "计算满足天数"

                                enabled: win.editable

                                onClicked: win.bridge.calculateDays()
                            }
                        }

                        ParameterGroup {
                            id: modeGroup

                            visible: win.currentPage === 2

                            title: "模式设置"
                            expanded: false

                            summaryText: "模式 " + (win.p.mode || "—")

                            Description {
                                text: win.modeDescription
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "专业模式选择…"

                                enabled: win.editable

                                onClicked: win.bridge.auxiliary.openMode()
                            }

                            ToolAction {
                                text: "电池选型"
                                actionName: "battery"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "设备比选"
                                actionName: "deviceCompare"
                            }
                        }

                        // ───────────── 经济测算：电价 ─────────────

                        ParameterGroup {
                            visible: win.currentPage === 3

                            title: "电价"

                            ValueRow {
                                label: "地区"
                                value: win.s.province || "未选择"
                            }

                            ValueRow {
                                label: "场景"
                                value: win.s.scenario || "原始数据"
                            }

                            Description {
                                text: "沿用当前项目电价政策，支持导入市场化电价文件。"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "导入电价"

                                enabled: win.actionAvailable(
                                    "importPrice",
                                    false
                                )

                                onClicked: priceDialog.open()
                            }
                        }

                        ParameterGroup {
                            visible: win.currentPage === 3

                            title: "经济分析工具"
                            expanded: false

                            ToolAction {
                                text: "结算明细"
                                actionName: "settlement"
                            }

                            ToolAction {
                                text: "敏感性分析"
                                actionName: "sensitivity"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "边际收益"
                                actionName: "margin"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "压力测试"
                                actionName: "stress"
                                needsProfessional: true
                            }

                            ToolAction {
                                visible: !!win.p.demand_reduce

                                text: "计算降需收益"
                                actionName: "demandReduction"
                            }
                        }

                        // ───────────── 光伏模拟 ─────────────

                        ParameterGroup {
                            id: pvGroup

                            visible: win.currentPage === 1
                                     || win.currentPage === 2

                            title: "光伏模拟"
                            expanded: false

                            summaryText: win.quantity(
                                win.p.pv_capacity,
                                1,
                                " kWp"
                            )

                            Description {
                                visible: win.p.mode === "B"

                                text: "纯光伏模式优先利用光伏返送电量充电，提高自发自用率。"
                            }

                            FieldRow {
                                FieldLabel {
                                    text: "装机容量"
                                }

                                NumericField {
                                    param: "pv_capacity"

                                    currentValue: win.valueOr(
                                        win.p.pv_capacity,
                                        0
                                    )

                                    lower: 0
                                    upper: 50000
                                    decimals: 2

                                    unit: "kWp"

                                    enabled: win.editable
                                }
                            }

                            FieldRow {
                                FieldLabel {
                                    text: "城市"
                                }

                                ChoiceBox {
                                    Layout.preferredWidth: 136
                                    Layout.minimumWidth: 0

                                    model: win.s.pvCities || []

                                    currentIndex: win.listIndex(
                                        win.s.pvCities || [],
                                        win.p.pv_city
                                    )

                                    enabled: win.editable

                                    onActivated: win.setParam(
                                        "pv_city",
                                        currentText
                                    )
                                }
                            }

                            FieldRow {
                                FieldLabel {
                                    text: "系统效率"
                                }

                                NumericField {
                                    param: "pv_efficiency"

                                    currentValue: win.valueOr(
                                        win.p.pv_efficiency,
                                        80
                                    )

                                    lower: 50
                                    upper: 95
                                    decimals: 1

                                    unit: "%"

                                    enabled: win.editable
                                }
                            }

                            Caption {
                                text: "模拟方式"
                            }

                            ChoiceBox {
                                id: pvAlgorithm

                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                model: [
                                    "KLEIN晴空指数",
                                    "Haurwitz晴空",
                                    "Erbs散射 + HDKR",
                                    "月均日照简化",
                                    "pvlib工程级"
                                ]

                                currentIndex: win.valueOr(
                                    win.p.pv_algorithm,
                                    0
                                )

                                enabled: win.editable

                                onActivated: win.setParam(
                                    "pv_algorithm",
                                    currentIndex
                                )
                            }

                            Description {
                                text: [
                                    "按城市月均晴空指数生成典型日曲线。",
                                    "使用太阳高度和晴空辐照物理模型。",
                                    "直射、散射分离及倾斜面辐照估算。",
                                    "基于峰值日照小时快速估算。",
                                    "使用已有 pvlib 工程级服务。"
                                ][pvAlgorithm.currentIndex] || ""
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "导入光伏数据"

                                enabled: win.actionAvailable(
                                    "importPv",
                                    false
                                )

                                onClicked: pvDialog.open()
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "应用光伏并重算"
                                primary: true

                                enabled: win.editable
                                         && (!!win.svc.pv
                                             || !!win.pv.months)

                                onClicked: win.bridge.applyPv()
                            }

                            Description {
                                visible: !!win.pv.months

                                color: theme.accent

                                text: "光伏已应用："
                                      + (win.pv.months || 0)
                                      + "个月\n年估发电量："
                                      + win.quantity(
                                          win.pv.annual_kwh,
                                          0,
                                          " kWh"
                                      )
                                      + "\n自发自用率："
                                      + win.quantity(
                                          win.pv.self_use_rate,
                                          1,
                                          "%"
                                      )
                            }

                            ToolAction {
                                text: "光伏返送详情"
                                actionName: "pvFeedback"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "光伏返送（对话框）"

                                enabled: win.editable

                                onClicked: win.bridge.auxiliary.openFeedback()
                            }
                        }

                        // ───────────── 测算月份 ─────────────

                        ParameterGroup {
                            id: monthsGroup

                            visible: win.currentPage === 0
                                     || win.currentPage === 1

                            title: "测算月份"
                            expanded: false

                            summaryText: "已选 "
                                         + (win.s.selectedMonths || []).length
                                         + " 个月"

                            RowLayout {
                                Layout.fillWidth: true

                                Caption {
                                    Layout.fillWidth: true

                                    text: "可用 "
                                          + (win.s.availableMonths || []).length
                                          + " 个月"
                                }

                                ActionButton {
                                    text: "全选"
                                    subtle: true

                                    enabled: win.editable

                                    onClicked: win.bridge.setMonths(
                                        win.s.availableMonths || []
                                    )
                                }
                            }

                            GridLayout {
                                Layout.fillWidth: true

                                columns: 4

                                rowSpacing: 0
                                columnSpacing: 0

                                Repeater {
                                    model: 12

                                    delegate: ParameterCheck {
                                        required property int index

                                        readonly property int month:
                                            index + 1

                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 1
                                        Layout.minimumWidth: 0

                                        text: month + "月"

                                        font.pixelSize: theme.fCaption

                                        enabled: win.editable
                                                 && (win.s.availableMonths || [])
                                                    .indexOf(month) >= 0

                                        checked: (win.s.selectedMonths || [])
                                                 .indexOf(month) >= 0

                                        onClicked: win.toggleMonth(
                                            month,
                                            checked
                                        )
                                    }
                                }
                            }
                        }

                        // ───────────── 数据处理 ─────────────

                        ParameterGroup {
                            visible: win.currentPage === 1

                            title: "数据处理"
                            expanded: false

                            ParameterCheck {
                                visible: win.p.mode !== "B"

                                text: "忽略负荷负值"

                                checked: !!win.p.ignore_negative

                                enabled: win.editable

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: "负值通常表示光伏返送。启用后，空间计算将忽略负荷负值。"

                                onClicked: win.setParam(
                                    "ignore_negative",
                                    checked
                                )
                            }

                            Description {
                                text: win.p.mode === "B"
                                      ? "纯光伏模式保留光伏返送电量。"
                                      : "负值通常表示光伏返送，请根据数据来源选择处理方式。"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "重新计算"

                                enabled: win.editable

                                onClicked: win.bridge.recalculate()
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "重新加载数据"

                                enabled: !win.busy

                                onClicked: win.bridge.reload()
                            }
                        }

                        // ───────────── 高级参数与核心分析 ─────────────

                        ParameterGroup {
                            id: corePanel

                            visible: win.currentPage === 1

                            title: "高级参数"
                            panelName: "core"

                            expanded: false

                            Caption {
                                text: "核心分析"
                            }

                            ToolAction {
                                text: "负荷模拟"
                                actionName: "simulation"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "负荷模拟配置…"

                                enabled: win.editable

                                onClicked: win.bridge.auxiliary.openSimulation()
                            }

                            ToolAction {
                                text: "调度仿真"
                                actionName: "dispatch"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "场景对比"
                                actionName: "scenarioCompare"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "综合诊断"
                                actionName: "diagnose"
                            }

                            ToolAction {
                                text: "储能优化"
                                actionName: "optimization"
                            }

                            Description {
                                visible: !win.professional

                                text: "部分高级工具需要切换到专业引擎。"
                            }
                        }

                        ParameterGroup {
                            id: aiPanel

                            visible: win.currentPage === 2

                            title: "AI增强"
                            panelName: "ai"

                            expanded: false

                            ToolAction {
                                text: "MILP精准"
                                actionName: "milp"
                            }

                            ToolAction {
                                text: "智能负荷预测"
                                actionName: "forecast"
                            }

                            ToolAction {
                                text: "MPC控制"
                                actionName: "mpc"
                            }

                            ToolAction {
                                text: "Monte Carlo"
                                actionName: "monteCarlo"
                                needsProfessional: true
                            }
                        }

                        ParameterGroup {
                            id: toolsPanel

                            visible: win.currentPage === 1
                                     || win.currentPage === 2

                            title: "工具"
                            panelName: "tools"

                            expanded: false

                            ToolAction {
                                text: "敏感性分析"
                                actionName: "sensitivity"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "边际收益"
                                actionName: "margin"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "压力测试"
                                actionName: "stress"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "电池选型"
                                actionName: "battery"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "设备比选"
                                actionName: "deviceCompare"
                            }

                            ToolAction {
                                text: "削峰对比"
                                actionName: "peakCompare"
                                needsProfessional: true
                            }

                            ToolAction {
                                text: "空间热力图"
                                actionName: "heatmap"
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "导出报告"

                                enabled: win.editable

                                onClicked: win.showExport("report")
                            }
                        }

                        // ───────────── 报告：范围与输出 ─────────────

                        ParameterGroup {
                            visible: win.currentPage === 4

                            title: "报告范围"

                            summaryText: win.selectedChapters.length
                                         + " 个章节"

                            Description {
                                text: "选择方案建议书包含的章节。"
                            }

                            Repeater {
                                model: win.chapterDefinitions

                                delegate: ParameterCheck {
                                    required property var modelData

                                    Layout.fillWidth: true

                                    text: modelData.title

                                    checked: win.selectedChapters
                                             .indexOf(modelData.key) >= 0

                                    enabled: !win.busy

                                    onClicked: {
                                        win.selectedChapters =
                                            win.updateChapter(
                                                win.selectedChapters,
                                                modelData.key,
                                                checked
                                            )
                                    }
                                }
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: "全选"
                                subtle: true

                                enabled: !win.busy

                                onClicked: {
                                    let keys = []

                                    for (let i = 0;
                                         i < win.chapterDefinitions.length;
                                         ++i)
                                        keys.push(
                                            win.chapterDefinitions[i].key
                                        )

                                    win.selectedChapters = keys
                                }
                            }
                        }

                        ParameterGroup {
                            visible: win.currentPage === 4

                            title: "输出配置"

                            Caption {
                                text: "输出内容"
                            }

                            ChoiceBox {
                                id: reportOutput

                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                model: [
                                    "专业分析报告",
                                    "月度充放电空间",
                                    "方案建议书"
                                ]

                                enabled: !win.busy
                            }

                            Description {
                                text: [
                                    "在保存对话框中选择 CSV 或 Excel 格式。",
                                    "导出月度充放电空间 CSV 文件。",
                                    "选择章节生成建议书，可在结果窗口中导出 HTML。"
                                ][reportOutput.currentIndex] || ""
                            }

                            ActionButton {
                                Layout.fillWidth: true

                                text: reportOutput.currentIndex === 2
                                      ? "方案建议书"
                                      : reportOutput.currentIndex === 1
                                        ? "导出CSV"
                                        : "导出报告"

                                primary: true

                                enabled: win.editable

                                onClicked: {
                                    if (reportOutput.currentIndex === 2)
                                        chapterDialog.open()
                                    else if (reportOutput.currentIndex === 1)
                                        win.showExport("space")
                                    else
                                        win.showExport("report")
                                }
                            }
                        }

                        ParameterGroup {
                            id: reportPanel

                            visible: win.currentPage === 4

                            title: "报告诊断"
                            panelName: "report"

                            expanded: false

                            ActionButton {
                                Layout.fillWidth: true

                                text: "方案建议书"

                                enabled: win.editable

                                onClicked: chapterDialog.open()
                            }

                            ToolAction {
                                text: "HTML专业报告"
                                actionName: "htmlReport"
                            }

                            ToolAction {
                                text: "结算明细"
                                actionName: "settlement"
                            }

                            ToolAction {
                                text: "算法对比"
                                actionName: "algorithmCompare"
                            }

                            ToolAction {
                                text: "循环分析"
                                actionName: "cycle"
                            }

                            ToolAction {
                                text: "四目标对比"
                                actionName: "pareto"
                            }
                        }
                    }
                }
            }

            Rectangle {
                Layout.preferredWidth: 1
                Layout.fillHeight: true

                visible: inspector.visible

                color: theme.border
            }

            // ─────────────────────── 主结果画布 ───────────────────────

            Rectangle {
                id: resultCanvas

                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                color: theme.bg

                StackLayout {
                    id: pageStack
                    anchors.fill: parent

                    currentIndex: win.currentPage

                    opacity: 1

                    // 页面切换只做一次 140ms 淡入，避免硬切；不移动整页造成布局抖动。
                    onCurrentIndexChanged: {
                        if (!theme.motionOn) {
                            opacity = 1
                            return
                        }
                        pageReveal.restart()
                    }

                    NumberAnimation {
                        id: pageReveal
                        target: pageStack
                        property: "opacity"
                        from: 0.35
                        to: 1
                        duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                        easing.type: Easing.OutCubic
                    }

                    // ═══════════════════════════════════════════════════
                    // 业务视图 1：导入数据
                    // ═══════════════════════════════════════════════════

                    WorkspaceSheet {
                        inset: win.compactCanvas ? 16 : 24

                        RowLayout {
                            Layout.fillWidth: true

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                spacing: 5

                                Heading {
                                    text: "数据来源"
                                }

                                Description {
                                    text: "检查当前工作区数据覆盖、月份选择和分析准备状态。"
                                }
                            }

                            ActionButton {
                                text: "重新加载数据"

                                enabled: !win.busy

                                onClicked: win.bridge.reload()
                            }

                            ActionButton {
                                text: "进入负荷分析"
                                primary: true

                                enabled: win.ready

                                onClicked: win.goToPage(1)
                            }
                        }

                        SurfacePanel {
                            Layout.fillWidth: true

                            implicitHeight: sourceDetails.implicitHeight + 36

                            ColumnLayout {
                                id: sourceDetails

                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 13

                                RowLayout {
                                    Layout.fillWidth: true

                                    Heading {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: win.s.asset || "尚未加载数据"

                                        elide: Text.ElideMiddle
                                    }

                                    StatusPill {
                                        text: win.ready ? "已加载" : "待导入"
                                        tone: win.ready ? "ok" : "normal"
                                    }
                                }

                                Rule {}

                                ValueRow {
                                    label: "当前场景"
                                    value: win.s.scenario || "原始数据"
                                }

                                ValueRow {
                                    label: "所属地区"
                                    value: win.s.province || "未选择"
                                }

                                ValueRow {
                                    label: "分析引擎"

                                    value: win.professional
                                           ? "专业"
                                           : "基础"
                                }

                                ValueRow {
                                    label: "业务模式"

                                    value: win.p.mode
                                           ? "模式 " + win.p.mode
                                           : "—"
                                }
                            }
                        }

                        SectionLabel {
                            title: "数据覆盖"
                        }

                        SurfacePanel {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 100

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 18

                                Metric {
                                    label: "实际数据"

                                    value: win.quantity(
                                        win.s.availableDays,
                                        0,
                                        " 天"
                                    )

                                    emphasized: true
                                }

                                MetricDivider {}

                                Metric {
                                    label: "等效分析"

                                    value: win.quantity(
                                        win.s.effectiveDays,
                                        0,
                                        " 天"
                                    )
                                }

                                MetricDivider {}

                                Metric {
                                    label: "可用月份"

                                    value: (win.s.availableMonths || []).length
                                           + " 个月"
                                }

                                MetricDivider {}

                                Metric {
                                    label: "已选月份"

                                    value: (win.s.selectedMonths || []).length
                                           + " 个月"
                                }
                            }
                        }

                        SectionLabel {
                            title: "结构检查"
                        }

                        SurfacePanel {
                            Layout.fillWidth: true

                            implicitHeight: structureDetails.implicitHeight + 36

                            ColumnLayout {
                                id: structureDetails

                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 14

                                ValueRow {
                                    label: "工作区数据"

                                    value: win.ready
                                           ? "已加载分析参数"
                                           : "等待加载"
                                }

                                Rule {}

                                ValueRow {
                                    label: "可用月份"

                                    value: win.monthText(
                                        win.s.availableMonths || []
                                    )
                                }

                                Rule {}

                                ValueRow {
                                    label: "测算月份"

                                    value: win.monthText(
                                        win.s.selectedMonths || []
                                    )
                                }

                                Rule {}

                                ValueRow {
                                    label: "每日详情索引"

                                    value: (win.s.monthKeys || []).length
                                           + " 个可选月份"
                                }

                                Rule {}

                                ValueRow {
                                    label: "光伏数据"

                                    value: win.pv.months
                                           ? "已应用 "
                                             + win.pv.months
                                             + " 个月"
                                           : "未应用"
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    ActionButton {
                                        text: "选择测算月份"

                                        enabled: win.ready

                                        onClicked: win.revealGroup(
                                            0,
                                            monthsGroup
                                        )
                                    }

                                    ActionButton {
                                        text: "导入光伏数据"

                                        enabled: win.actionAvailable(
                                            "importPv",
                                            false
                                        )

                                        onClicked: pvDialog.open()
                                    }

                                    Spacer {}
                                }
                            }
                        }

                        InlineNotice {
                            visible: win.notices.coverage.length > 0

                            warning: true
                            message: win.notices.coverage.join("\n")
                        }
                    }

                    // ═══════════════════════════════════════════════════
                    // 业务视图 2：负荷分析
                    // ═══════════════════════════════════════════════════

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        spacing: 0

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: theme.tabHeight

                            color: theme.surface

                            RowLayout {
                                anchors.fill: parent

                                anchors.leftMargin: 10
                                anchors.rightMargin: 16

                                spacing: 8

                                TabBar {
                                    id: mainTabs

                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.minimumWidth: 0

                                    spacing: 2
                                    padding: 0

                                    background: Rectangle {
                                        color: theme.transparent
                                    }

                                    WorkspaceTab {
                                        width: implicitWidth
                                        height: theme.tabHeight

                                        text: "月度汇总"
                                        secondary: true
                                    }

                                    WorkspaceTab {
                                        width: implicitWidth
                                        height: theme.tabHeight

                                        text: "每日详情"
                                        secondary: true
                                    }

                                    WorkspaceTab {
                                        width: implicitWidth
                                        height: theme.tabHeight

                                        text: "月度评估"
                                        secondary: true
                                    }
                                }

                                ActionButton {
                                    text: "重新计算"
                                    subtle: true

                                    enabled: win.editable

                                    hint: "重新计算负荷分析 · Ctrl+2"

                                    onClicked: win.bridge.recalculate()
                                }
                            }
                        }

                        Rule {}

                        ColumnLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            Layout.minimumWidth: 0
                            Layout.minimumHeight: 0

                            Layout.leftMargin: win.compactCanvas ? 12 : 20
                            Layout.rightMargin: win.compactCanvas ? 12 : 20

                            Layout.topMargin: win.compactCanvas ? 10 : 16
                            Layout.bottomMargin: win.compactCanvas ? 10 : 16

                            spacing: win.compactCanvas ? 8 : 12

                            StrategyNotice {}

                            SurfacePanel {
                                Layout.fillWidth: true
                                Layout.fillHeight: true

                                Layout.minimumWidth: 0
                                Layout.minimumHeight: 100

                                ColumnLayout {
                                    anchors.fill: parent

                                    anchors.margins: win.compactCanvas
                                                     ? 10 : 16

                                    spacing: 10

                                    StackLayout {
                                        id: mainTabStack
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true

                                        Layout.minimumWidth: 0
                                        Layout.minimumHeight: 0

                                        currentIndex: mainTabs.currentIndex

                                        opacity: 1

                                        onCurrentIndexChanged: {
                                            if (!theme.motionOn) {
                                                opacity = 1
                                                return
                                            }
                                            mainTabReveal.restart()
                                        }

                                        NumberAnimation {
                                            id: mainTabReveal
                                            target: mainTabStack
                                            property: "opacity"
                                            from: 0.35
                                            to: 1
                                            duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                            easing.type: Easing.OutCubic
                                        }

                                        // ───────── 月度汇总 ─────────

                                        ColumnLayout {
                                            Layout.minimumWidth: 0
                                            Layout.minimumHeight: 0

                                            spacing: 10

                                            RowLayout {
                                                Layout.fillWidth: true

                                                Heading {
                                                    Layout.fillWidth: true
                                                    Layout.minimumWidth: 0

                                                    text: "月度充放电空间（kWh）"

                                                    elide: Text.ElideRight
                                                }

                                                Caption {
                                                    visible: !win.compactCanvas

                                                    text: "额定功率 "
                                                          + win.quantity(
                                                              win.s.effectiveRatedPower,
                                                              1,
                                                              " kW"
                                                          )
                                                }

                                                Caption {
                                                    text: "容量线 "
                                                          + win.quantity(
                                                              win.s.capacityLine,
                                                              2,
                                                              " kW"
                                                          )
                                                }
                                            }

                                            ProfessionalTable {
                                                Layout.fillWidth: true
                                                Layout.fillHeight: true

                                                Layout.minimumWidth: 0
                                                Layout.minimumHeight: 0

                                                skin: win.skin

                                                table: win.s.monthly || ({})
                                            }

                                            Description {
                                                visible: win.notices.minimum.length > 0

                                                text: "月最小值：—　"
                                                      + win.notices.minimum.join("；")

                                                maximumLineCount: 2
                                                elide: Text.ElideRight
                                            }

                                            Description {
                                                visible: !win.compactCanvas

                                                text: "充电空间：各充电时段可存入的电量。"
                                                      + "放电空间：各放电时段负荷可消纳的电量。"
                                                      + "恒零占位段不显示，月最小值按可见段汇总计算。"

                                                maximumLineCount: 2
                                                elide: Text.ElideRight
                                            }
                                        }

                                        // ───────── 每日详情 ─────────

                                        ColumnLayout {
                                            Layout.minimumWidth: 0
                                            Layout.minimumHeight: 0

                                            spacing: 10

                                            RowLayout {
                                                Layout.fillWidth: true

                                                Caption {
                                                    text: "选择月份"
                                                }

                                                ChoiceBox {
                                                    Layout.preferredWidth:
                                                        win.compactCanvas
                                                        ? 160 : 240

                                                    model: win.s.monthKeys || []

                                                    currentIndex: win.listIndex(
                                                        win.s.monthKeys || [],
                                                        win.s.selectedKey
                                                    )

                                                    enabled: win.editable

                                                    onActivated: {
                                                        win.bridge.selectMonth(
                                                            currentText
                                                        )
                                                    }
                                                }

                                                Spacer {}

                                                Caption {
                                                    text: "容量线 "
                                                          + win.quantity(
                                                              win.s.capacityLine,
                                                              2,
                                                              " kW"
                                                          )
                                                }
                                            }

                                            ProfessionalTable {
                                                Layout.fillWidth: true
                                                Layout.fillHeight: true

                                                Layout.minimumWidth: 0
                                                Layout.minimumHeight: 0

                                                skin: win.skin

                                                table: win.s.daily || ({})
                                            }
                                        }

                                        // ───────── 月度评估 ─────────

                                        ColumnLayout {
                                            Layout.minimumWidth: 0
                                            Layout.minimumHeight: 0

                                            spacing: 10

                                            Heading {
                                                text: "按电价政策分组评估"
                                            }

                                            ReadOnlyText {
                                                Layout.fillWidth: true

                                                Layout.preferredHeight:
                                                    win.compactCanvas ? 72 : 125

                                                Layout.minimumHeight: 40
                                                Layout.minimumWidth: 0

                                                text: win.assessment.text
                                                      || "暂无评估结果"
                                            }

                                            ProfessionalTable {
                                                Layout.fillWidth: true
                                                Layout.fillHeight: true

                                                Layout.minimumWidth: 0
                                                Layout.minimumHeight: 0

                                                skin: win.skin

                                                table: win.assessment.table || ({})
                                            }
                                        }
                                    }
                                }
                            }

                            // ───────── 紧凑容量规划摘要 ─────────

                            SurfacePanel {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                implicitHeight: loadSummary.implicitHeight + 24

                                ColumnLayout {
                                    id: loadSummary

                                    anchors.fill: parent

                                    anchors.leftMargin: 16
                                    anchors.rightMargin: 16
                                    anchors.topMargin: 12
                                    anchors.bottomMargin: 12

                                    spacing: 10

                                    RowLayout {
                                        Layout.fillWidth: true

                                        spacing: 12

                                        Heading {
                                            text: "容量规划"
                                        }

                                        Caption {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0

                                            visible: !win.compactCanvas

                                            text: win.planningModeText
                                                  + "  ·  "
                                                  + win.estimateText
                                                  + "  ·  目标 "
                                                  + win.quantity(
                                                      win.p.target_days,
                                                      0,
                                                      " 天"
                                                  )

                                            elide: Text.ElideRight
                                        }

                                        Spacer {
                                            visible: win.compactCanvas
                                        }

                                        ActionButton {
                                            text: "容量配置"

                                            subtle: true

                                            onClicked: win.goToPage(2)
                                        }

                                        ActionButton {
                                            text: "计算配置容量"
                                            primary: true

                                            enabled: win.editable

                                            onClicked: {
                                                win.bridge.calculateCapacity()
                                            }
                                        }
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true

                                        visible: !win.compactCanvas

                                        spacing: 16

                                        Caption {
                                            text: "实际数据 "
                                                  + win.quantity(
                                                      win.s.availableDays,
                                                      0,
                                                      " 天"
                                                  )
                                        }

                                        Caption {
                                            text: "等效分析 "
                                                  + win.quantity(
                                                      win.s.effectiveDays,
                                                      0,
                                                      " 天"
                                                  )
                                        }

                                        Caption {
                                            text: "满足天数 "
                                                  + win.quantity(
                                                      win.s.satisfiedDays,
                                                      0,
                                                      " 天"
                                                  )
                                        }

                                        Spacer {}

                                        Caption {
                                            text: "日均充电 "
                                                  + win.quantity(
                                                      win.summary.average_charge,
                                                      0,
                                                      " kWh"
                                                  )
                                        }

                                        Caption {
                                            text: "日均放电 "
                                                  + win.quantity(
                                                      win.summary.average_discharge,
                                                      0,
                                                      " kWh"
                                                  )
                                        }
                                    }

                                    Rule {
                                        visible: win.height >= 700
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true

                                        visible: win.height >= 700

                                        spacing: 16

                                        BodyLabel {
                                            text: "推荐配置"

                                            font.weight: Font.DemiBold
                                        }

                                        Spacer {}

                                        BodyLabel {
                                            text: win.quantity(
                                                win.scale.units,
                                                0,
                                                " 台"
                                            )

                                            color: theme.accent
                                            font.weight: Font.DemiBold
                                        }

                                        Caption {
                                            text: "系统功率"
                                        }

                                        BodyLabel {
                                            text: win.quantity(
                                                win.scale.total_power,
                                                1,
                                                " kW"
                                            )

                                            color: theme.accent
                                            font.weight: Font.DemiBold
                                        }

                                        Caption {
                                            text: "系统容量"
                                        }

                                        BodyLabel {
                                            text: win.quantity(
                                                win.scale.total_capacity,
                                                3,
                                                " kWh"
                                            )

                                            color: theme.accent
                                            font.weight: Font.DemiBold
                                        }
                                    }
                                }
                            }
                        }
                    }

                    // ═══════════════════════════════════════════════════
                    // 业务视图 3：容量配置
                    // ═══════════════════════════════════════════════════

                    WorkspaceSheet {
                        inset: win.compactCanvas ? 16 : 24

                        RowLayout {
                            Layout.fillWidth: true

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                spacing: 5

                                Heading {
                                    text: "储能容量规划"
                                }

                                Description {
                                    text: win.planningModeText
                                          + "  ·  "
                                          + win.estimateText
                                          + "  ·  "
                                          + win.modeDescription
                                }
                            }

                            ActionButton {
                                text: "专业模式选择…"

                                enabled: win.editable

                                onClicked: win.bridge.auxiliary.openMode()
                            }

                            ActionButton {
                                text: "配置"

                                enabled: win.editable

                                hint: "计算配置容量 · Ctrl+3"

                                onClicked: win.bridge.calculateCapacity()
                            }
                        }

                        StrategyNotice {}

                        SurfacePanel {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 100

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: win.compactCanvas ? 12 : 18

                                Metric {
                                    label: "目标天数"

                                    value: win.quantity(
                                        win.p.target_days,
                                        0,
                                        " 天"
                                    )

                                    emphasized: true
                                }

                                MetricDivider {}

                                Metric {
                                    label: "实际数据"

                                    value: win.quantity(
                                        win.s.availableDays,
                                        0,
                                        " 天"
                                    )
                                }

                                MetricDivider {}

                                Metric {
                                    label: "等效分析"

                                    value: win.quantity(
                                        win.s.effectiveDays,
                                        0,
                                        " 天"
                                    )
                                }

                                MetricDivider {}

                                Metric {
                                    label: "满足天数"

                                    value: win.quantity(
                                        win.s.satisfiedDays,
                                        0,
                                        " 天"
                                    )
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            Heading {
                                Layout.fillWidth: true

                                text: "计算方法"
                            }

                            ActionButton {
                                text: "规划参数"
                                subtle: true

                                onClicked: win.revealGroup(
                                    2,
                                    planningGroup
                                )
                            }
                        }

                        GridLayout {
                            Layout.fillWidth: true

                            columns: resultCanvas.width >= 970 ? 4 : 2

                            rowSpacing: 12
                            columnSpacing: 12

                            MethodPanel {
                                methodTitle: "标准计算"

                                description: "依据当前规划模式、评估策略和目标天数计算配置容量。"

                                buttonText: "计算配置容量"
                                standard: true
                            }

                            MethodPanel {
                                methodTitle: "MILP 精准"

                                description: "使用混合整数线性规划服务进行精准优化。"

                                buttonText: "MILP精准"
                                actionName: "milp"
                            }

                            MethodPanel {
                                methodTitle: "智能负荷预测"

                                description: "调用已有预测服务，分析负荷变化趋势。"

                                buttonText: "预测"
                                actionName: "forecast"
                            }

                            MethodPanel {
                                methodTitle: "MPC 控制"

                                description: "使用模型预测控制服务进行滚动控制分析。"

                                buttonText: "MPC"
                                actionName: "mpc"
                            }
                        }

                        InlineNotice {
                            visible: !win.socAvailable
                                     || win.notices.soc.length > 0

                            message: {
                                if (win.notices.soc.length > 0)
                                    return win.notices.soc.join("\n")
                                           + "\n静态容量评估仍可使用。"

                                if (!win.professional)
                                    return "SOC仿真需要专业引擎。当前仍可使用最小可行容量和满载利用率评估。"

                                return "SOC容量评估服务未接入，静态容量评估仍可使用。"
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            Heading {
                                Layout.fillWidth: true

                                text: "满足天数与设备配置"
                            }

                            ActionButton {
                                text: "设备参数"
                                subtle: true

                                onClicked: win.revealGroup(
                                    2,
                                    deviceGroup
                                )
                            }
                        }

                        SurfacePanel {
                            Layout.fillWidth: true

                            implicitHeight: equipmentBody.implicitHeight + 36

                            ColumnLayout {
                                id: equipmentBody

                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 16

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 12

                                    Caption {
                                        text: "配置容量 kWh"
                                    }

                                    NumericField {
                                        Layout.preferredWidth: 155

                                        param: "config_capacity"

                                        currentValue: win.valueOr(
                                            win.p.config_capacity,
                                            0
                                        )

                                        lower: 0
                                        upper: 1000000000
                                        decimals: 3

                                        enabled: win.editable
                                    }

                                    ActionButton {
                                        text: "计算满足天数"

                                        enabled: win.editable

                                        onClicked: win.bridge.calculateDays()
                                    }

                                    Spacer {}
                                }

                                Rule {}

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 18

                                    Metric {
                                        label: "实际满足天数"

                                        value: win.quantity(
                                            win.s.satisfiedDays,
                                            0,
                                            " 天"
                                        )
                                    }

                                    MetricDivider {}

                                    Metric {
                                        label: "等效满足天数"

                                        value: win.quantity(
                                            win.s.effectiveSatisfiedDays,
                                            0,
                                            " 天"
                                        )
                                    }

                                    MetricDivider {}

                                    Metric {
                                        label: "配置可用容量"

                                        value: win.quantity(
                                            win.scale.usable_capacity,
                                            1,
                                            " kWh"
                                        )

                                        emphasized: true
                                    }
                                }
                            }
                        }

                        SectionLabel {
                            title: "推荐配置"
                        }

                        SurfacePanel {
                            Layout.fillWidth: true

                            implicitHeight: scaleBody.implicitHeight + 36

                            ColumnLayout {
                                id: scaleBody

                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 18

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 18

                                    Metric {
                                        label: "单柜数量"

                                        value: win.quantity(
                                            win.scale.units,
                                            0,
                                            " 台"
                                        )

                                        emphasized: true
                                    }

                                    MetricDivider {}

                                    Metric {
                                        label: "系统功率"

                                        value: win.quantity(
                                            win.scale.total_power,
                                            1,
                                            " kW"
                                        )

                                        emphasized: true
                                    }

                                    MetricDivider {}

                                    Metric {
                                        label: "系统容量"

                                        value: win.quantity(
                                            win.scale.total_capacity,
                                            3,
                                            " kWh"
                                        )

                                        emphasized: true
                                    }
                                }

                                Rule {}

                                GridLayout {
                                    Layout.fillWidth: true

                                    columns: win.compactCanvas ? 1 : 2

                                    rowSpacing: 12
                                    columnSpacing: 32

                                    ValueRow {
                                        label: "单柜功率"

                                        value: win.quantity(
                                            win.p.unit_power,
                                            3,
                                            " kW"
                                        )
                                    }

                                    ValueRow {
                                        label: "单柜容量"

                                        value: win.quantity(
                                            win.p.unit_capacity,
                                            3,
                                            " kWh"
                                        )
                                    }

                                    ValueRow {
                                        label: "放电深度 DOD"

                                        value: win.quantity(
                                            win.valueOr(
                                                win.scale.dod,
                                                win.p.dod
                                            ),
                                            0,
                                            "%"
                                        )
                                    }

                                    ValueRow {
                                        label: "配置可用"

                                        value: win.quantity(
                                            win.scale.usable_capacity,
                                            1,
                                            " kWh"
                                        )
                                    }
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    ActionButton {
                                        text: "设备比选"

                                        enabled: win.actionAvailable(
                                            "deviceCompare",
                                            false
                                        )

                                        onClicked: win.run("deviceCompare")
                                    }

                                    ActionButton {
                                        text: "电池选型"

                                        enabled: win.actionAvailable(
                                            "battery",
                                            true
                                        )

                                        onClicked: win.run("battery")
                                    }

                                    Spacer {}

                                    ActionButton {
                                        text: "进入经济测算"
                                        primary: true

                                        onClicked: win.goToPage(3)
                                    }
                                }
                            }
                        }
                    }

                    // ═══════════════════════════════════════════════════
                    // 业务视图 4：经济测算
                    // ═══════════════════════════════════════════════════

                    WorkspaceSheet {
                        inset: win.compactCanvas ? 16 : 24

                        RowLayout {
                            Layout.fillWidth: true

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                spacing: 5

                                Heading {
                                    text: "经济测算"
                                }

                                Description {
                                    text: "基于当前场景、设备配置与电价政策更新经济结果。"
                                }
                            }

                            ActionButton {
                                text: "导入电价"

                                enabled: win.actionAvailable(
                                    "importPrice",
                                    false
                                )

                                onClicked: priceDialog.open()
                            }

                            ActionButton {
                                text: "经济"
                                primary: true

                                enabled: win.editable
                                         && win.economicsAvailable

                                hint: "更新经济测算 · Ctrl+4"

                                onClicked: win.bridge.updateEconomics()
                            }
                        }

                        InlineNotice {
                            visible: !win.economicsAvailable

                            message: "经济测算服务尚未接入。负荷分析、容量配置以及已有结果查看仍可使用。"
                        }

                        SurfacePanel {
                            Layout.fillWidth: true

                            implicitHeight: economicsBody.implicitHeight + 40

                            ColumnLayout {
                                id: economicsBody

                                anchors.fill: parent
                                anchors.margins: 20

                                spacing: 16

                                RowLayout {
                                    Layout.fillWidth: true

                                    Heading {
                                        Layout.fillWidth: true

                                        text: "经济概览"
                                    }

                                    StatusPill {
                                        text: win.economicPending
                                              ? "待计算"
                                              : "已有结果"

                                        tone: win.economicPending
                                              ? "normal"
                                              : "ok"
                                    }
                                }

                                Rule {}

                                Label {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: win.economicPending
                                          ? "待计算"
                                          : win.s.economicText || "—"

                                    color: win.economicPending
                                           ? theme.textSecondary
                                           : theme.textPrimary

                                    font.pixelSize: win.economicPending
                                                    ? theme.fSectionTitle
                                                    : theme.fBody

                                    font.weight: win.economicPending
                                                 ? Font.Normal
                                                 : Font.DemiBold

                                    textFormat: Text.PlainText

                                    wrapMode: Text.Wrap
                                    lineHeight: 1.3
                                }

                                Description {
                                    visible: win.economicPending

                                    text: "请确认设备配置与电价政策，然后执行经济测算。"
                                }

                                RowLayout {
                                    Layout.fillWidth: true

                                    ActionButton {
                                        text: "更新经济测算"
                                        primary: true

                                        enabled: win.editable
                                                 && win.economicsAvailable

                                        onClicked: {
                                            win.bridge.updateEconomics()
                                        }
                                    }

                                    ActionButton {
                                        text: "查看容量配置"

                                        onClicked: win.goToPage(2)
                                    }

                                    Spacer {}
                                }
                            }
                        }

                        SectionLabel {
                            title: "项目配置"
                        }

                        SurfacePanel {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 100

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 18

                                Metric {
                                    label: "系统功率"

                                    value: win.quantity(
                                        win.scale.total_power,
                                        1,
                                        " kW"
                                    )
                                }

                                MetricDivider {}

                                Metric {
                                    label: "系统容量"

                                    value: win.quantity(
                                        win.scale.total_capacity,
                                        3,
                                        " kWh"
                                    )
                                }

                                MetricDivider {}

                                Metric {
                                    label: "可用容量"

                                    value: win.quantity(
                                        win.scale.usable_capacity,
                                        1,
                                        " kWh"
                                    )
                                }

                                MetricDivider {}

                                Metric {
                                    label: "单柜数量"

                                    value: win.quantity(
                                        win.scale.units,
                                        0,
                                        " 台"
                                    )
                                }
                            }
                        }

                        SectionLabel {
                            title: "成本收益与结算"
                        }

                        SurfacePanel {
                            Layout.fillWidth: true

                            implicitHeight: revenueBody.implicitHeight + 36

                            ColumnLayout {
                                id: revenueBody

                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 15

                                Description {
                                    text: "查看结算明细，或使用已有分析服务评估边际收益、敏感性与项目压力情景。"
                                }

                                GridLayout {
                                    Layout.fillWidth: true

                                    columns: win.compactCanvas ? 2 : 4

                                    rowSpacing: 10
                                    columnSpacing: 10

                                    ToolAction {
                                        Layout.preferredWidth: 1

                                        text: "结算明细"
                                        actionName: "settlement"
                                    }

                                    ToolAction {
                                        Layout.preferredWidth: 1

                                        text: "敏感性分析"
                                        actionName: "sensitivity"
                                        needsProfessional: true
                                    }

                                    ToolAction {
                                        Layout.preferredWidth: 1

                                        text: "边际收益"
                                        actionName: "margin"
                                        needsProfessional: true
                                    }

                                    ToolAction {
                                        Layout.preferredWidth: 1

                                        text: "压力测试"
                                        actionName: "stress"
                                        needsProfessional: true
                                    }
                                }

                                ToolAction {
                                    visible: !!win.p.demand_reduce

                                    text: "计算降需收益"
                                    actionName: "demandReduction"
                                }

                                Description {
                                    visible: !win.professional

                                    text: "敏感性分析、边际收益和压力测试需要切换到专业引擎。"
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            Spacer {}

                            ActionButton {
                                text: "进入报告"
                                primary: true

                                onClicked: win.goToPage(4)
                            }
                        }
                    }

                    // ═══════════════════════════════════════════════════
                    // 业务视图 5：报告
                    // ═══════════════════════════════════════════════════

                    WorkspaceSheet {
                        inset: win.compactCanvas ? 16 : 24

                        RowLayout {
                            Layout.fillWidth: true

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                spacing: 5

                                Heading {
                                    text: "分析结果汇总"
                                }

                                Description {
                                    text: (win.s.asset || "当前项目")
                                          + "  ·  "
                                          + (win.s.scenario || "原始数据")
                                          + "  ·  模式 "
                                          + (win.p.mode || "—")
                                }
                            }

                            ActionButton {
                                text: "导出CSV"

                                enabled: win.editable

                                onClicked: win.showExport("space")
                            }

                            ActionButton {
                                text: "导出报告"
                                primary: true

                                enabled: win.editable

                                onClicked: win.showExport("report")
                            }
                        }

                        SurfacePanel {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 100

                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 18

                                Metric {
                                    label: "实际数据"

                                    value: win.quantity(
                                        win.s.availableDays,
                                        0,
                                        " 天"
                                    )
                                }

                                MetricDivider {}

                                Metric {
                                    label: "系统功率"

                                    value: win.quantity(
                                        win.scale.total_power,
                                        1,
                                        " kW"
                                    )
                                }

                                MetricDivider {}

                                Metric {
                                    label: "系统容量"

                                    value: win.quantity(
                                        win.scale.total_capacity,
                                        3,
                                        " kWh"
                                    )

                                    emphasized: true
                                }

                                MetricDivider {}

                                Metric {
                                    label: "满足天数"

                                    value: win.quantity(
                                        win.s.satisfiedDays,
                                        0,
                                        " 天"
                                    )
                                }
                            }
                        }

                        SectionLabel {
                            title: "报告内容"
                        }

                        SurfacePanel {
                            Layout.fillWidth: true

                            implicitHeight: reportSections.implicitHeight + 36

                            ColumnLayout {
                                id: reportSections

                                anchors.fill: parent
                                anchors.margins: 18

                                spacing: 14

                                Repeater {
                                    model: win.chapterDefinitions

                                    delegate: RowLayout {
                                        id: reportChapter

                                        required property var modelData
                                        required property int index

                                        Layout.fillWidth: true

                                        spacing: 14

                                        Caption {
                                            Layout.preferredWidth: 26

                                            text: String(
                                                reportChapter.index + 1
                                            ).padStart(2, "0")

                                            color: theme.textTertiary
                                        }

                                        BodyLabel {
                                            Layout.preferredWidth: 112

                                            text: reportChapter.modelData.title
                                            font.weight: Font.DemiBold
                                        }

                                        Caption {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0

                                            text: {
                                                let key =
                                                    reportChapter.modelData.key

                                                if (key === "overview")
                                                    return (win.s.asset || "—")
                                                           + " / "
                                                           + (win.s.province
                                                              || "未选择省份")

                                                if (key === "load")
                                                    return "实际数据 "
                                                           + win.quantity(
                                                               win.s.availableDays,
                                                               0,
                                                               " 天"
                                                           )

                                                if (key === "space")
                                                    return "日均充电 "
                                                           + win.quantity(
                                                               win.summary.average_charge,
                                                               0,
                                                               " kWh"
                                                           )
                                                           + " / 日均放电 "
                                                           + win.quantity(
                                                               win.summary.average_discharge,
                                                               0,
                                                               " kWh"
                                                           )

                                                if (key === "config")
                                                    return win.quantity(
                                                               win.scale.units,
                                                               0,
                                                               " 台"
                                                           )
                                                           + " / "
                                                           + win.quantity(
                                                               win.scale.total_capacity,
                                                               3,
                                                               " kWh"
                                                           )

                                                if (key === "econ")
                                                    return win.economicPending
                                                           ? "待计算"
                                                           : win.s.economicText
                                                             || "—"

                                                return "生成建议书时汇总"
                                            }

                                            elide: Text.ElideRight
                                        }

                                        StatusPill {
                                            readonly property bool included:
                                                win.selectedChapters.indexOf(
                                                    reportChapter.modelData.key
                                                ) >= 0

                                            text: included
                                                  ? "已选择"
                                                  : "未选择"

                                            tone: included
                                                  ? "info"
                                                  : "normal"
                                        }
                                    }
                                }

                                Rule {}

                                RowLayout {
                                    Layout.fillWidth: true

                                    Caption {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: "建议书已选择 "
                                              + win.selectedChapters.length
                                              + " 个章节"

                                        elide: Text.ElideRight
                                    }

                                    ActionButton {
                                        text: "方案建议书"

                                        enabled: win.editable

                                        onClicked: chapterDialog.open()
                                    }

                                    ActionButton {
                                        text: "HTML专业报告"

                                        enabled: win.actionAvailable(
                                            "htmlReport",
                                            false
                                        )

                                        onClicked: win.run("htmlReport")
                                    }
                                }
                            }
                        }

                        SectionLabel {
                            title: "经济结果"
                        }

                        SurfacePanel {
                            Layout.fillWidth: true

                            implicitHeight: reportEconomics.implicitHeight + 32

                            RowLayout {
                                id: reportEconomics

                                anchors.fill: parent
                                anchors.margins: 16

                                spacing: 16

                                BodyLabel {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: win.economicPending
                                          ? "待计算"
                                          : win.s.economicText || "—"

                                    color: win.economicPending
                                           ? theme.textSecondary
                                           : theme.textPrimary

                                    wrapMode: Text.Wrap
                                }

                                ActionButton {
                                    text: "经济测算"
                                    subtle: true

                                    onClicked: win.goToPage(3)
                                }
                            }
                        }

                        SectionLabel {
                            title: "报告诊断"
                        }

                        GridLayout {
                            Layout.fillWidth: true

                            columns: win.compactCanvas ? 2 : 4

                            rowSpacing: 10
                            columnSpacing: 10

                            ToolAction {
                                Layout.preferredWidth: 1

                                text: "结算明细"
                                actionName: "settlement"
                            }

                            ToolAction {
                                Layout.preferredWidth: 1

                                text: "算法对比"
                                actionName: "algorithmCompare"
                            }

                            ToolAction {
                                Layout.preferredWidth: 1

                                text: "循环分析"
                                actionName: "cycle"
                            }

                            ToolAction {
                                Layout.preferredWidth: 1

                                text: "四目标对比"
                                actionName: "pareto"
                            }
                        }

                        InlineNotice {
                            visible: win.noticeCount > 0

                            message: "当前分析包含 "
                                     + win.noticeCount
                                     + " 项数据或功能提示，导出前请确认适用范围。"
                        }

                        ActionButton {
                            visible: win.noticeCount > 0

                            text: "查看详情"
                            subtle: true

                            onClicked: noticeDialog.open()
                        }
                    }
                }
            }
        }

        Rule {}

        // ─────────────────────── 底部命令栏 52 ───────────────────────

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 52

            color: theme.surface

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: 18
                anchors.rightMargin: 18

                spacing: 10

                BusyIndicator {
                    visible: running
                    running: win.busy

                    implicitWidth: 24
                    implicitHeight: 24
                }

                Label {
                    id: statusText

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: {
                        if (win.transientMessage.length > 0)
                            return win.transientMessage

                        if (win.busy)
                            return win.bridge.status || "正在计算…"

                        if (win.strategyPending
                                && (win.currentPage === 1
                                    || win.currentPage === 2))
                            return "待配置充放时段"

                        if (win.currentPage === 3
                                && win.economicPending)
                            return "经济测算待计算"

                        return win.bridge.status
                               || (win.ready ? "就绪" : "等待加载数据")
                    }

                    color: {
                        if (win.transientMessage.length > 0) {
                            if (win.transientKind === "error")
                                return theme.danger

                            if (win.transientKind === "warning")
                                return theme.warn
                        }

                        if (!win.busy
                                && win.strategyPending
                                && (win.currentPage === 1
                                    || win.currentPage === 2))
                            return theme.warn

                        return theme.textSecondary
                    }

                    font.pixelSize: theme.fStatus

                    textFormat: Text.PlainText
                    elide: Text.ElideRight

                    verticalAlignment: Text.AlignVCenter

                    HoverHandler {
                        id: statusHover
                    }

                    ToolTip.visible: statusHover.hovered
                                     && statusText.truncated

                    ToolTip.delay: 450
                    ToolTip.text: statusText.text
                }

                ProgressBar {
                    visible: win.busy && win.bridge.progress >= 0

                    Layout.preferredWidth: win.width >= 1200 ? 130 : 90

                    from: 0
                    to: 100

                    value: win.bridge.progress
                }

                Caption {
                    visible: win.busy
                             && win.bridge.progress >= 0
                             && win.width >= 1200

                    text: win.number(win.bridge.progress, 0) + "%"
                }

                ActionButton {
                    visible: !!win.bridge.canCancel

                    text: "取消计算"

                    onClicked: win.bridge.cancel()
                }

                ActionButton {
                    visible: win.noticeCount > 0
                             && !reliabilityBanner.visible
                             && win.width >= 1150

                    text: "查看提示"
                    subtle: true

                    onClicked: noticeDialog.open()
                }

                Rectangle {
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 24

                    color: theme.borderSubtle
                }

                ActionButton {
                    id: moreToolsButton

                    text: "更多工具"

                    onClicked: {
                        if (toolsPopup.opened)
                            toolsPopup.close()
                        else
                            toolsPopup.open()
                    }
                }

                ActionButton {
                    text: "导出CSV"

                    enabled: win.editable

                    onClicked: win.showExport("space")
                }

                ActionButton {
                    text: "导出报告"
                    primary: true

                    enabled: win.editable

                    onClicked: win.showExport("report")
                }

                ActionButton {
                    text: "关闭"

                    onClicked: win.close()
                }
            }
        }
    }

    // ───────────────────────── 更多工具 ─────────────────────────

    Popup {
        id: toolsPopup

        parent: Overlay.overlay

        width: Math.min(620, win.width - 40)
        height: Math.min(620, win.height - 86)

        x: Math.max(12, win.width - width - 18)
        y: Math.max(12, win.height - height - 60)

        padding: 0

        modal: true
        focus: true

        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

        background: Rectangle {
            radius: theme.radiusMenu
            color: theme.surfaceRaised

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: 0

            RowLayout {
                Layout.fillWidth: true
                Layout.preferredHeight: 48

                Layout.leftMargin: 18
                Layout.rightMargin: 12

                Heading {
                    Layout.fillWidth: true

                    text: "更多工具"
                }

                ActionButton {
                    text: "关闭"
                    subtle: true

                    onClicked: toolsPopup.close()
                }
            }

            Rule {}

            WorkspaceSheet {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0

                inset: 16
                sectionSpacing: 14

                Caption {
                    text: "快捷操作"
                }

                RowLayout {
                    Layout.fillWidth: true

                    spacing: 8

                    Repeater {
                        model: win.workflow

                        delegate: ActionButton {
                            required property var modelData

                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            Layout.minimumWidth: 0

                            text: modelData.shortTitle

                            enabled: !win.busy
                                     && (modelData.key === "import"
                                         || win.ready)
                                     && (modelData.key !== "econ"
                                         || win.economicsAvailable)

                            onClicked: {
                                toolsPopup.close()
                                win.doStep(modelData.key)
                            }
                        }
                    }
                }

                Rule {}

                Caption {
                    text: "核心分析"
                }

                GridLayout {
                    Layout.fillWidth: true

                    columns: 3

                    rowSpacing: 8
                    columnSpacing: 8

                    Repeater {
                        model: [
                            {
                                label: "负荷模拟",
                                action: "simulation",
                                pro: false
                            },
                            {
                                label: "调度仿真",
                                action: "dispatch",
                                pro: true
                            },
                            {
                                label: "场景对比",
                                action: "scenarioCompare",
                                pro: true
                            },
                            {
                                label: "综合诊断",
                                action: "diagnose",
                                pro: false
                            },
                            {
                                label: "储能优化",
                                action: "optimization",
                                pro: false
                            },
                            {
                                label: "空间热力图",
                                action: "heatmap",
                                pro: false
                            },
                            {
                                label: "削峰对比",
                                action: "peakCompare",
                                pro: true
                            },
                            {
                                label: "Monte Carlo",
                                action: "monteCarlo",
                                pro: true
                            },
                            {
                                label: "算法对比",
                                action: "algorithmCompare",
                                pro: false
                            },
                            {
                                label: "循环分析",
                                action: "cycle",
                                pro: false
                            },
                            {
                                label: "四目标对比",
                                action: "pareto",
                                pro: false
                            },
                            {
                                label: "设备比选",
                                action: "deviceCompare",
                                pro: false
                            }
                        ]

                        delegate: ActionButton {
                            required property var modelData

                            Layout.fillWidth: true
                            Layout.preferredWidth: 1
                            Layout.minimumWidth: 0

                            text: modelData.label

                            enabled: win.actionAvailable(
                                modelData.action,
                                modelData.pro
                            )

                            hint: win.actionReason(
                                modelData.action,
                                modelData.pro
                            )

                            onClicked: {
                                toolsPopup.close()
                                win.run(modelData.action)
                            }
                        }
                    }
                }

                Rule {}

                Caption {
                    text: "光伏与辅助工具"
                }

                GridLayout {
                    Layout.fillWidth: true

                    columns: 2

                    rowSpacing: 8
                    columnSpacing: 8

                    ActionButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: "光伏返送详情"

                        enabled: win.actionAvailable(
                            "pvFeedback",
                            false
                        )

                        onClicked: {
                            toolsPopup.close()
                            win.run("pvFeedback")
                        }
                    }

                    ActionButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: "光伏返送（对话框）"

                        enabled: win.editable

                        onClicked: {
                            toolsPopup.close()
                            win.bridge.auxiliary.openFeedback()
                        }
                    }

                    ActionButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: "负荷模拟配置…"

                        enabled: win.editable

                        onClicked: {
                            toolsPopup.close()
                            win.bridge.auxiliary.openSimulation()
                        }
                    }

                    ActionButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: "专业模式选择…"

                        enabled: win.editable

                        onClicked: {
                            toolsPopup.close()
                            win.bridge.auxiliary.openMode()
                        }
                    }

                    ActionButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: "导入电价"

                        enabled: win.actionAvailable(
                            "importPrice",
                            false
                        )

                        onClicked: {
                            toolsPopup.close()
                            priceDialog.open()
                        }
                    }

                    ActionButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: "导入光伏数据"

                        enabled: win.actionAvailable(
                            "importPv",
                            false
                        )

                        onClicked: {
                            toolsPopup.close()
                            pvDialog.open()
                        }
                    }
                }

                Description {
                    visible: !win.professional

                    text: "部分高级工具需要切换到专业引擎。"
                }

                ActionButton {
                    Layout.fillWidth: true

                    visible: win.noticeCount > 0

                    text: "查看详情"
                    subtle: true

                    onClicked: {
                        toolsPopup.close()
                        noticeDialog.open()
                    }
                }
            }
        }
    }

    // ───────────────────────── 提示详情 ─────────────────────────

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: noticeDialog

        title: "分析提示"

        anchors.centerIn: parent

        width: Math.min(660, win.width - 80)
        height: Math.min(500, win.height - 100)

        modal: true
        focus: true

        padding: 18

        background: Rectangle {
            color: theme.surfaceRaised

            border.color: theme.border
            radius: theme.radiusPanel
        }

        contentItem: ColumnLayout {
            spacing: 14

            ReadOnlyText {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumHeight: 0

                text: win.noticeDetails()
            }

            RowLayout {
                Layout.fillWidth: true

                ActionButton {
                    visible: win.strategyPending

                    text: "查看充放时段"

                    onClicked: {
                        noticeDialog.close()
                        win.revealGroup(1, scheduleGroup)
                    }
                }

                ActionButton {
                    visible: win.notices.soc.length > 0

                    text: "查看评估策略"

                    onClicked: {
                        noticeDialog.close()
                        win.revealGroup(2, planningGroup)
                    }
                }

                Spacer {}

                ActionButton {
                    text: "关闭"
                    primary: true

                    onClicked: noticeDialog.close()
                }
            }
        }
    }

    // ───────────────────────── 充放时段配置说明 ─────────────────────────
    // 现有 ProfessionalBridge 没有项目时段策略编辑接口。
    // 此处只提供真实的状态说明、重新加载和原有负荷模拟配置入口。

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: strategyDialog

        title: "充放时段配置"

        anchors.centerIn: parent

        width: Math.min(560, win.width - 80)

        modal: true
        focus: true

        padding: 20

        background: Rectangle {
            color: theme.surfaceRaised

            border.color: theme.border
            radius: theme.radiusPanel
        }

        contentItem: ColumnLayout {
            spacing: 14

            InlineNotice {
                visible: win.strategyPending

                warning: true

                message: win.notices.strategy.join("\n")
            }

            ValueRow {
                label: "当前地区"
                value: win.s.province || "未选择"
            }

            ValueRow {
                label: "当前月份"
                value: win.s.selectedKey || "—"
            }

            Rule {}

            Description {
                text: "专业分析沿用当前工作区的项目时段策略。请先在项目配置中完成地区及充放时段设置，再返回此处重新加载数据。"
            }

            Description {
                text: "如需调整负荷模拟使用的月份与策略，可打开原有负荷模拟配置。该操作不替代项目时段策略设置。"
            }

            RowLayout {
                Layout.fillWidth: true

                ActionButton {
                    text: "负荷模拟配置…"

                    enabled: win.editable

                    onClicked: {
                        strategyDialog.close()
                        win.bridge.auxiliary.openSimulation()
                    }
                }

                Spacer {}

                ActionButton {
                    text: "重新加载数据"
                    primary: true

                    enabled: !win.busy

                    onClicked: {
                        strategyDialog.close()
                        win.bridge.reload()
                    }
                }

                ActionButton {
                    text: "关闭"

                    onClicked: strategyDialog.close()
                }
            }
        }
    }

    // ───────────────────────── 文件对话框 ─────────────────────────

    FileDialog {
        id: saveDialog

        fileMode: FileDialog.SaveFile

        defaultSuffix: {
            if (win.exportKind === "proposal")
                return "html"

            if (win.exportKind === "report"
                    && selectedNameFilter
                    && selectedNameFilter.index === 1)
                return "xlsx"

            return "csv"
        }

        onAccepted: win.bridge.exportFile(
            win.exportKind,
            selectedFile
        )
    }

    FileDialog {
        id: priceDialog

        title: "导入市场化电价"

        fileMode: FileDialog.OpenFile

        nameFilters: [
            "电价文件 (*.csv *.json)",
            "CSV 文件 (*.csv)",
            "JSON 文件 (*.json)"
        ]

        onAccepted: win.bridge.runAction(
            "importPrice",
            { url: selectedFile.toString() }
        )
    }

    FileDialog {
        id: pvDialog

        title: "导入光伏数据"

        fileMode: FileDialog.OpenFile

        nameFilters: [
            "光伏数据 (*.xlsx *.xls *.csv)",
            "所有文件 (*)"
        ]

        onAccepted: win.bridge.importPvMatch(selectedFile)
    }

    // ───────────────────────── 建议书章节 ─────────────────────────

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: chapterDialog

        property var draftChapters: []

        title: "选择报告章节"

        anchors.centerIn: parent

        width: Math.min(420, win.width - 80)

        modal: true
        focus: true

        padding: 18

        standardButtons: Dialog.Ok | Dialog.Cancel

        background: Rectangle {
            color: theme.surfaceRaised

            border.color: theme.border
            radius: theme.radiusPanel
        }

        onAboutToShow: {
            draftChapters = win.selectedChapters.slice()
        }

        onOpened: {
            let confirmButton = standardButton(Dialog.Ok)

            if (confirmButton)
                confirmButton.enabled = draftChapters.length > 0
        }

        onDraftChaptersChanged: {
            if (opened) {
                let confirmButton = standardButton(Dialog.Ok)

                if (confirmButton)
                    confirmButton.enabled = draftChapters.length > 0
            }
        }

        contentItem: ColumnLayout {
            spacing: 8

            Description {
                text: "选择本次方案建议书需要包含的章节。"
            }

            Repeater {
                id: chapters

                model: win.chapterDefinitions

                delegate: ParameterCheck {
                    required property var modelData

                    readonly property string chapterKey: modelData.key

                    Layout.fillWidth: true

                    text: modelData.title

                    checked: chapterDialog.draftChapters
                             .indexOf(chapterKey) >= 0

                    onClicked: {
                        chapterDialog.draftChapters = win.updateChapter(
                            chapterDialog.draftChapters,
                            chapterKey,
                            checked
                        )
                    }
                }
            }

            Description {
                visible: chapterDialog.draftChapters.length === 0

                text: "请至少选择一个章节。"
                color: theme.warn
            }
        }

        onAccepted: {
            if (draftChapters.length === 0 || !win.editable)
                return

            win.selectedChapters = draftChapters.slice()

            win.bridge.generateProposal(
                win.selectedChapters.slice()
            )
        }
    }

    // ───────────────────────── 通用结果对话框 ─────────────────────────

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: resultDialog

        title: win.lastResult.title || "分析结果"

        anchors.centerIn: parent

        width: Math.min(900, win.width - 80)
        height: Math.min(660, win.height - 90)

        modal: true
        focus: true

        padding: 18

        background: Rectangle {
            color: theme.surfaceRaised

            border.color: theme.border
            radius: theme.radiusPanel
        }

        contentItem: ColumnLayout {
            spacing: 12

            ReadOnlyText {
                id: resultText

                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.minimumWidth: 0
                Layout.minimumHeight: 50

                Layout.preferredHeight:
                    win.lastResult.table ? 145 : 420

                text: win.lastResult.text || ""
            }

            ProfessionalTable {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.minimumWidth: 0
                Layout.minimumHeight: 0
                Layout.preferredHeight: 280

                visible: !!win.lastResult.table

                skin: win.skin
                table: win.lastResult.table || ({})
            }

            Rule {}

            RowLayout {
                Layout.fillWidth: true

                spacing: 10

                ActionButton {
                    text: "复制"

                    enabled: resultText.text.length > 0

                    onClicked: {
                        resultText.editor.selectAll()
                        resultText.editor.copy()
                        resultText.editor.deselect()
                    }
                }

                Spacer {}

                ActionButton {
                    visible: win.lastResult.kind === "proposal"

                    text: "导出HTML"

                    enabled: win.editable

                    onClicked: win.showExport("proposal")
                }

                ActionButton {
                    text: "关闭"
                    primary: true

                    onClicked: resultDialog.close()
                }
            }
        }
    }

    // ───────────────────────── G-13 辅助窗口宿主 ─────────────────────────

    Aux.AuxiliaryHost {
        api: win.bridge.auxiliary
        skin: win.skin
        ownerWindow: win
    }
}
