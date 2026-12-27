### 文件: pro/qml/ProfessionalWindow.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: root

    required property var bridge

    readonly property var s: bridge.state
    readonly property var pvImage: bridge.preview

    readonly property var scaleData: s.scale || ({})
    readonly property string scaleText: String(scaleData.text || "")
    readonly property var scaleSummary: parseScale(scaleText)

    readonly property bool hasData:
        (s.months || []).length > 0 || Number(s.availableDays || 0) > 0

    readonly property bool simulated: !!s.simulated

    readonly property bool limitedData:
        hasData
        && Number(s.availableDays || 0) > 0
        && Number(s.availableDays || 0) < 365

    readonly property bool oneOne: s.capacityMode === "one_one"

    readonly property bool missingSegments:
        oneOne
        && s.mode !== "B"
        && ((s.dischargeOptions || []).length === 0
            || (s.mode === "A" && (s.chargeOptions || []).length === 0))

    readonly property string provinceText:
        s.province ? String(s.province) : "未选择"

    readonly property string contextMonth:
        s.dailyMonth || ((s.months || []).length > 0 ? s.months[0] : "")

    readonly property var previewCharge: pvImage.charge || ({})
    readonly property var previewDischarge: pvImage.discharge || ({})

    property string notice: ""
    property string calculationNotice: ""
    property string calculationAction: ""

    property bool calculationFailed: false
    property bool dirty: false

    readonly property bool calculating: calculationAction !== ""

    width: 1360
    height: 880

    minimumWidth: 950
    minimumHeight: 640

    visible: false
    color: theme.bg

    title: "专业分析 - 模式" + s.mode

    // Basic 控件统一继承当前工作区的明暗主题。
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
    palette.dark: theme.borderStrong
    palette.light: theme.surfaceRaised
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.base: theme.disabledBg
    palette.disabled.button: theme.disabledBg

    onClosing: function(close) {
        bridge.windowClosing()
    }

    onSimulatedChanged: {
        if (visible)
            parametersChanged()
    }

    Connections {
        target: root.bridge

        function onMessage(title, text) {
            const message = root.messageText(title, text)

            if (root.calculating) {
                root.calculationNotice = message
                return
            }

            if (!simulationDialog.visible)
                root.notice = message
        }
    }

    function messageText(title, text) {
        const heading = String(title || "").trim()
        const body = String(text || "").trim()

        if (!heading)
            return body

        if (!body || heading === body)
            return heading

        return heading + "：" + body
    }

    function optionIndex(options, value) {
        const values = options || []

        if (values.length === 0)
            return -1

        const index = values.indexOf(value)
        return Math.max(0, index)
    }

    function displayValue(value) {
        if (value === undefined || value === null || value === "")
            return "—"

        return String(value)
    }

    function daysText(value) {
        const text = displayValue(value)

        if (text === "—")
            return text

        if (/^[+-]?\d+(?:\.\d+)?$/.test(text))
            return text + " 天"

        return text
    }

    function percentText(value) {
        const text = displayValue(value)

        if (text === "—" || text.indexOf("%") >= 0)
            return text

        return text + "%"
    }

    // 只在展示层增加千位分隔符，不重新计算、不改变后端精度。
    function groupedNumber(value) {
        const original = String(value || "").replace(/,/g, "").trim()

        if (!/^[+-]?\d+(?:\.\d+)?$/.test(original))
            return original || "—"

        const parts = original.split(".")
        parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ",")

        return parts.join(".")
    }

    // 现有 bridge 公开的是 scale.text 和 scale.rte，
    // 不假设存在 count、totalPower、totalCapacity 等额外字段。
    // 能识别三项指标时拆分展示，否则完整保留原始工程结果。
    function parseScale(raw) {
        const text = String(raw || "").trim()

        const countPattern =
            /单柜数量\s*[:：=＝]?\s*([+-]?[\d,]+(?:\.\d+)?)\s*台/

        const powerPattern =
            /系统(?:总)?功率\s*[:：=＝]?\s*([+-]?[\d,]+(?:\.\d+)?)\s*kW(?!h)/i

        const capacityPattern =
            /系统(?:总)?容量\s*[:：=＝]?\s*([+-]?[\d,]+(?:\.\d+)?)\s*kWh/i

        const count = text.match(countPattern)
        const power = text.match(powerPattern)
        const capacity = text.match(capacityPattern)

        if (!count || !power || !capacity) {
            return {
                valid: false,
                count: "—",
                power: "—",
                capacity: "—",
                extra: text
            }
        }

        // 保留可搬电量等所有剩余字段。
        const extra = text
            .replace(countPattern, "")
            .replace(powerPattern, "")
            .replace(capacityPattern, "")
            .replace(/^[\s,，、;；。·|]+/, "")
            .replace(/[\s,，、;；。·|]+$/, "")
            .replace(/(?:\s*[,，、;；·|]\s*){2,}/g, " · ")
            .trim()

        return {
            valid: true,
            count: groupedNumber(count[1]),
            power: groupedNumber(power[1]),
            capacity: groupedNumber(capacity[1]),
            extra: extra
        }
    }

    function parametersChanged() {
        dirty = true
        calculationFailed = false
        calculationNotice = ""
        notice = ""
    }

    function setParameter(name, value) {
        if (s[name] === value)
            return

        parametersChanged()
        bridge.setParam(name, value)
    }

    function redraw() {
        if (!hasData || previewMonth.currentIndex < 0)
            return

        bridge.drawPreview(
            previewMonth.currentText,
            previewDay.value
        )
    }

    function beginCalculation(action) {
        if (calculating || !hasData)
            return

        calculationNotice = ""
        calculationFailed = false
        notice = ""
        calculationAction = action

        // 先让局部进度状态完成一帧绘制，再调用现有同步接口。
        calculationTimer.restart()
    }

    function performCalculation() {
        if (!calculating)
            return

        try {
            let result

            if (calculationAction === "capacity")
                result = bridge.calculateCapacity()
            else
                result = bridge.calculateDays()

            // 保留原有 void 返回值约定，同时兼容明确返回 false 的实现。
            if (result === false) {
                calculationFailed = true

                if (!calculationNotice)
                    calculationNotice = "计算未完成，请检查参数后重试。"
            } else {
                dirty = false
            }
        } catch (error) {
            calculationFailed = true
            calculationNotice = "计算失败：" + String(error)
        } finally {
            calculationAction = ""
        }
    }

    Timer {
        id: calculationTimer

        interval: 32
        repeat: false

        onTriggered: root.performCalculation()
    }

    // -----------------------------------------------------------------
    // 本窗口内的轻量视觉组件。
    // -----------------------------------------------------------------

    component Caption: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fBody
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component SmallText: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fCaption
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component Heading: Text {
        color: theme.textPrimary
        font.pixelSize: theme.fSectionTitle
        font.weight: Font.DemiBold
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component SectionRule: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        implicitHeight: 1
        color: theme.borderSubtle
    }

    component FieldLabel: Caption {
        Layout.preferredWidth: 88
        Layout.minimumWidth: 88
    }

    component UnitText: Text {
        Layout.preferredWidth: 36
        Layout.minimumWidth: 36

        color: theme.textSecondary
        font.pixelSize: 13
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component Readout: TextInput {
        id: readout

        readOnly: true
        selectByMouse: true
        activeFocusOnTab: true

        clip: true

        color: theme.textPrimary
        selectionColor: theme.selection
        selectedTextColor: theme.textPrimary

        font.pixelSize: theme.fBody

        verticalAlignment: TextInput.AlignVCenter

        Accessible.name: text

        HoverHandler {
            id: readoutHover
        }

        ToolTip.visible:
            readoutHover.hovered && readout.contentWidth > readout.width

        ToolTip.delay: 500
        ToolTip.text: readout.text
    }

    component ResultMetric: ColumnLayout {
        id: metric

        required property string valueText
        required property string unitText
        required property string labelText

        Layout.fillWidth: true
        Layout.preferredWidth: 1
        Layout.minimumWidth: 0

        spacing: 2

        RowLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            spacing: 5

            Readout {
                Layout.preferredWidth: implicitWidth
                Layout.minimumWidth: 0
                Layout.maximumWidth: Math.max(
                    0,
                    metric.width - metricUnit.implicitWidth - 8
                )

                text: metric.valueText

                font.pixelSize: 22
                font.weight: Font.DemiBold

                Accessible.name:
                    metric.labelText + " " + text + " " + metric.unitText
            }

            Text {
                id: metricUnit

                Layout.alignment: Qt.AlignBottom
                Layout.bottomMargin: 2

                text: metric.unitText

                color: theme.textSecondary
                font.pixelSize: 13
            }

            Item {
                Layout.fillWidth: true
                Layout.minimumWidth: 0
            }
        }

        SmallText {
            Layout.fillWidth: true
            text: metric.labelText
        }
    }

    component AnalysisTab: TabButton {
        id: tab

        implicitHeight: theme.tabHeight

        contentItem: Text {
            text: tab.text

            color: tab.checked ? theme.textPrimary : theme.textSecondary

            font.pixelSize: theme.fControl
            font.weight: tab.checked ? Font.DemiBold : Font.Normal

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }

        background: Rectangle {
            color: tab.down
                   ? theme.surfacePressed
                   : tab.hovered
                     ? theme.surfaceHover
                     : theme.transparent

            radius: theme.radiusCtl

            Rectangle {
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.bottom: parent.bottom

                width: Math.min(60, parent.width - 20)
                height: 3

                visible: tab.checked

                radius: 1.5
                color: theme.accent
            }

            Rectangle {
                anchors.fill: parent
                anchors.margins: 2

                visible: tab.visualFocus

                color: theme.transparent
                radius: theme.radiusCtl

                border.width: 1
                border.color: theme.focus
            }
        }
    }

    // -----------------------------------------------------------------
    // 主工作区。
    // -----------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // 上下文标题栏：52 px。
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 52
            Layout.minimumHeight: 52

            color: theme.surface

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20

                spacing: 16

                Text {
                    text: "专业分析"

                    color: theme.textPrimary
                    font.pixelSize: theme.fPageTitle
                    font.weight: Font.DemiBold
                }

                Rectangle {
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 20

                    color: theme.border
                }

                Caption {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: root.s.asset
                          ? String(root.s.asset)
                            + (root.contextMonth
                               ? " · " + root.contextMonth
                               : "")
                          : "未选择资产"

                    color: theme.textPrimary
                    elide: Text.ElideMiddle
                }

                Rectangle {
                    visible: root.simulated

                    implicitWidth: simulationTag.implicitWidth + 20
                    implicitHeight: 24

                    color: theme.infoBg
                    radius: theme.radiusCtl

                    SmallText {
                        id: simulationTag

                        anchors.centerIn: parent

                        text: "已启用模拟"
                        color: theme.info
                    }
                }

                Caption {
                    text: "模式 " + root.s.mode

                    color: theme.textPrimary
                    font.weight: Font.DemiBold
                }

                Caption {
                    Layout.maximumWidth: 180

                    text: "地区：" + root.provinceText
                    elide: Text.ElideRight
                }
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                height: 1
                color: theme.borderSubtle
            }
        }

        // 数据覆盖不足时使用局部信息条，不遮挡参数和结果。
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 40
            Layout.minimumHeight: 40

            visible: root.limitedData || !root.hasData

            color: root.hasData ? theme.infoBg : theme.warnBg

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 20
                anchors.rightMargin: 20

                spacing: 10

                Rectangle {
                    implicitWidth: 16
                    implicitHeight: 16

                    color: theme.transparent
                    radius: 8

                    border.width: 1
                    border.color: root.hasData ? theme.info : theme.warn

                    Text {
                        anchors.centerIn: parent

                        text: "i"

                        color: root.hasData ? theme.info : theme.warn
                        font.pixelSize: 12
                        font.weight: Font.DemiBold
                    }
                }

                Caption {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: !root.hasData
                          ? "未选择可分析的负荷数据"
                          : (root.simulated
                             ? "当前模拟后有 "
                             : "当前仅有 ")
                            + root.s.availableDays
                            + " 天负荷数据，容量分析结果仅供参考。"

                    color: theme.textPrimary
                    elide: Text.ElideRight
                }

                Text {
                    id: dataHelpLink

                    visible: root.hasData

                    text: "查看说明"
                    color: dataHelpHover.hovered
                           ? theme.accentHover
                           : theme.accent

                    font.pixelSize: theme.fBody
                    font.underline: dataHelpHover.hovered || activeFocus

                    activeFocusOnTab: true

                    Accessible.role: Accessible.Link
                    Accessible.name: text

                    Keys.onReturnPressed: dataExplanation.open()
                    Keys.onSpacePressed: dataExplanation.open()

                    HoverHandler {
                        id: dataHelpHover
                        cursorShape: Qt.PointingHandCursor
                    }

                    TapHandler {
                        onTapped: dataExplanation.open()
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            spacing: 0

            // =========================================================
            // 左侧参数区：连续分区，不使用独立参数卡片。
            // =========================================================

            Rectangle {
                Layout.preferredWidth: Math.max(
                    288,
                    Math.min(320, Math.round(root.width * 0.235))
                )

                Layout.minimumWidth: 288
                Layout.maximumWidth: 320
                Layout.fillHeight: true

                color: theme.surfaceSubtle

                ScrollView {
                    id: parameterScroll

                    anchors.fill: parent

                    clip: true

                    contentWidth: availableWidth
                    contentHeight: parameterForm.implicitHeight + 36

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ScrollBar.vertical.policy: ScrollBar.AsNeeded

                    ColumnLayout {
                        id: parameterForm

                        x: 18
                        y: 18

                        width: Math.max(0, parameterScroll.availableWidth - 40)

                        spacing: 12

                        // 分区一：分析参数。
                        RowLayout {
                            Layout.fillWidth: true

                            spacing: 8

                            Heading {
                                text: "分析参数"
                            }

                            ProfessionalHelp {
                                helpText:
                                    "额定充放电功率用于限制光伏消纳及负荷放电功率。\n"
                                    + "负荷负值通常表示光伏返送。启用“忽略负荷负值”后，"
                                    + "空间计算将忽略负荷负值。"
                            }

                            Item {
                                Layout.fillWidth: true
                            }
                        }

                        Caption {
                            Layout.fillWidth: true

                            visible: root.s.mode === "A"

                            text: root.displayValue(root.s.capacityText)
                            color: theme.textPrimary
                            wrapMode: Text.Wrap
                        }

                        ColumnLayout {
                            Layout.fillWidth: true

                            visible: root.s.mode !== "A"

                            spacing: 6

                            Caption {
                                text: "额定充放电功率"
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 8

                                ProfessionalNumber {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    value: root.s.ratedPower

                                    lower: 0.1
                                    upper: 1000000
                                    decimals: 2

                                    onCommitted: function(v) {
                                        root.setParameter("ratedPower", v)
                                    }
                                }

                                UnitText {
                                    text: "kW"
                                }
                            }
                        }

                        CheckBox {
                            Layout.fillWidth: true

                            visible: root.s.mode === "C"

                            text: "启用需量限制"
                            checked: root.s.needCapacity

                            onClicked: {
                                root.setParameter("needCapacity", checked)
                            }
                        }

                        SmallText {
                            Layout.fillWidth: true

                            visible: root.s.mode === "C"
                                     && !!root.s.needCapacity

                            text: root.displayValue(root.s.capacityText)
                            wrapMode: Text.Wrap
                        }

                        CheckBox {
                            Layout.fillWidth: true

                            text: "忽略负荷负值"

                            enabled: root.s.mode !== "B"
                            checked: root.s.ignoreNegative

                            onClicked: {
                                root.setParameter("ignoreNegative", checked)
                            }
                        }

                        SmallText {
                            Layout.fillWidth: true

                            text: root.s.mode === "B"
                                  ? "纯光伏消纳模式使用负荷负值识别光伏返送。"
                                  : "负值通常表示光伏返送。"

                            wrapMode: Text.Wrap
                        }

                        SectionRule {
                            Layout.topMargin: 4
                            Layout.bottomMargin: 4
                        }

                        // 分区二：充放时段。
                        // 当前接口未提供地区、策略组编辑入口，因此只展示真实上下文。
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Heading {
                                text: "充放时段"
                            }

                            ProfessionalHelp {
                                helpText:
                                    "模式 A 使用充放电时段及容量线。\n"
                                    + "模式 B 仅使用光伏返送，无需充放策略和容量线。\n"
                                    + "模式 C 使用光伏充电及策略放电时段。"
                            }

                            Item {
                                Layout.fillWidth: true
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            spacing: 8

                            FieldLabel {
                                text: "地区"
                            }

                            Caption {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                text: root.provinceText

                                horizontalAlignment: Text.AlignRight

                                color: root.s.province
                                       ? theme.textPrimary
                                       : theme.textTertiary

                                elide: Text.ElideRight
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            spacing: 8

                            FieldLabel {
                                text: "策略"
                            }

                            Caption {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                text: root.s.mode === "B"
                                      ? "无需配置"
                                      : root.s.mode === "C"
                                        ? "策略放电时段"
                                        : "充放电时段"

                                horizontalAlignment: Text.AlignRight
                                color: theme.textPrimary
                                elide: Text.ElideRight
                            }
                        }

                        SmallText {
                            Layout.fillWidth: true

                            visible: root.s.mode !== "B"

                            text: root.missingSegments
                                  ? "缺少可选时段，请先检查地区及充放时段策略。"
                                  : "使用当前地区的时段策略。需要调整时，请在时段策略管理中修改。"

                            color: root.missingSegments
                                   ? theme.warn
                                   : theme.textSecondary

                            wrapMode: Text.Wrap
                        }

                        SectionRule {
                            Layout.topMargin: 4
                            Layout.bottomMargin: 4
                        }

                        // 分区三：系统参数。
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Heading {
                                text: "系统参数"
                            }

                            ProfessionalHelp {
                                helpText:
                                    "DOD：放电深度（SOC 窗口），不是系统效率。\n"
                                    + "系统效率：AC-AC 往返效率，含 PCS、线损和辅助能耗。\n"
                                    + "本分析中的综合效率 RTE = DOD × 系统效率，"
                                    + "由后端自动计算。"
                            }

                            Item {
                                Layout.fillWidth: true
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            FieldLabel {
                                text: "DOD"
                            }

                            ProfessionalNumber {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                value: root.s.dod

                                lower: 50
                                upper: 100
                                decimals: 0
                                suffix: "%"

                                onCommitted: function(v) {
                                    root.setParameter("dod", v)
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            FieldLabel {
                                text: "系统效率"
                            }

                            ProfessionalNumber {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                value: root.s.efficiency

                                lower: 80
                                upper: 100
                                decimals: 0
                                suffix: "%"

                                onCommitted: function(v) {
                                    root.setParameter("efficiency", v)
                                }
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Caption {
                                text: "综合效率（RTE）"
                            }

                            Readout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                text: root.displayValue(root.scaleData.rte)

                                horizontalAlignment: TextInput.AlignRight
                                font.weight: Font.DemiBold
                            }
                        }

                        SectionRule {
                            Layout.topMargin: 4
                            Layout.bottomMargin: 4
                        }

                        // 分区四：设备参数。
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Heading {
                                text: "设备参数"
                            }

                            ProfessionalHelp {
                                helpText:
                                    "单柜功率用于折算系统总功率。\n"
                                    + "单柜数量 = 配置容量 ÷ 单柜容量，向上取整。\n"
                                    + "系统总容量及可搬电量以实际计算结果为准。"
                            }

                            Item {
                                Layout.fillWidth: true
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            FieldLabel {
                                text: "单柜功率"
                            }

                            ProfessionalNumber {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                value: root.s.unitPower

                                lower: 0.1
                                upper: 10000
                                decimals: 3

                                onCommitted: function(v) {
                                    root.setParameter("unitPower", v)
                                }
                            }

                            UnitText {
                                text: "kW"
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            FieldLabel {
                                text: "单柜容量"
                            }

                            ProfessionalNumber {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                value: root.s.unitCapacity

                                lower: 0.1
                                upper: 10000
                                decimals: 3

                                onCommitted: function(v) {
                                    root.setParameter("unitCapacity", v)
                                }
                            }

                            UnitText {
                                text: "kWh"
                            }
                        }
                    }
                }
            }

            Rectangle {
                Layout.preferredWidth: 1
                Layout.minimumWidth: 1
                Layout.fillHeight: true

                color: theme.border
            }

            // =========================================================
            // 右侧：源数据 → 计算方式 → 计算结果。
            // =========================================================

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 600
                Layout.minimumHeight: 0

                color: theme.surface

                ColumnLayout {
                    anchors.fill: parent
                    spacing: 0

                    // -------------------------------------------------
                    // 源数据。
                    // -------------------------------------------------

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 150

                        ColumnLayout {
                            anchors.fill: parent
                            spacing: 0

                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: theme.tabHeight
                                Layout.minimumHeight: theme.tabHeight

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom

                                    height: 1
                                    color: theme.borderSubtle
                                }

                                TabBar {
                                    id: tabs

                                    anchors.left: parent.left
                                    anchors.leftMargin: 12
                                    anchors.top: parent.top

                                    width: Math.min(348, parent.width - 24)
                                    height: theme.tabHeight

                                    padding: 0
                                    spacing: 2

                                    background: Item {}

                                    AnalysisTab {
                                        text: "月度汇总"
                                    }

                                    AnalysisTab {
                                        text: "每日详情"
                                    }

                                    AnalysisTab {
                                        text: "空间预览"
                                    }

                                    onCurrentIndexChanged: {
                                        if (currentIndex === 2)
                                            Qt.callLater(root.redraw)
                                    }
                                }
                            }

                            Item {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumHeight: 0

                                clip: true

                                StackLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 20
                                    anchors.rightMargin: 20
                                    anchors.topMargin: 10
                                    anchors.bottomMargin: 12

                                    visible: root.hasData

                                    currentIndex: tabs.currentIndex

                                    // 月度汇总。
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.minimumHeight: 0
                                        Layout.minimumWidth: 0

                                        spacing: 8

                                        RowLayout {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: 28

                                            Heading {
                                                text: "月度充放电空间"
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                            }

                                            SmallText {
                                                text: "单位：kWh"
                                            }
                                        }

                                        ProfessionalTable {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
                                            Layout.minimumWidth: 0
                                            Layout.minimumHeight: 0

                                            table: root.bridge.monthly
                                        }
                                    }

                                    // 每日详情。
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.minimumHeight: 0
                                        Layout.minimumWidth: 0

                                        spacing: 8

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 10

                                            Caption {
                                                text: "选择月份"
                                            }

                                            ComboBox {
                                                Layout.preferredWidth: 148
                                                Layout.preferredHeight: theme.controlHeight

                                                model: root.s.months || []

                                                currentIndex: root.optionIndex(
                                                    root.s.months,
                                                    root.s.dailyMonth
                                                )

                                                onActivated: {
                                                    root.bridge.selectMonth(
                                                        currentText
                                                    )
                                                }
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                            }

                                            SmallText {
                                                text: "单位：kWh"
                                            }
                                        }

                                        ProfessionalTable {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
                                            Layout.minimumWidth: 0
                                            Layout.minimumHeight: 0

                                            table: root.bridge.daily
                                        }
                                    }

                                    // 空间预览。
                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        Layout.minimumHeight: 0
                                        Layout.minimumWidth: 0

                                        spacing: 8

                                        RowLayout {
                                            Layout.fillWidth: true
                                            spacing: 10

                                            Caption {
                                                text: "月份"
                                            }

                                            ComboBox {
                                                id: previewMonth

                                                Layout.preferredWidth: 136
                                                Layout.preferredHeight: theme.controlHeight

                                                model: root.s.months || []

                                                currentIndex: root.optionIndex(
                                                    root.s.months,
                                                    root.pvImage.month
                                                    || root.s.dailyMonth
                                                )

                                                onActivated: root.redraw()
                                            }

                                            Caption {
                                                text: "第几天"
                                            }

                                            SpinBox {
                                                id: previewDay

                                                Layout.preferredWidth: 112
                                                Layout.preferredHeight: theme.controlHeight

                                                from: 1
                                                to: Math.max(
                                                    1,
                                                    root.pvImage.maxDay || 31
                                                )

                                                value: root.pvImage.day || 1

                                                editable: true

                                                onValueModified: root.redraw()
                                            }

                                            LgBtn {
                                                text: "重画"

                                                enabled: previewMonth.currentIndex >= 0

                                                onClicked: root.redraw()
                                            }

                                            ProfessionalHelp {
                                                helpText:
                                                    "绿色：充电空间。\n"
                                                    + "红色：放电空间。\n"
                                                    + "金色：光伏返送。\n"
                                                    + "图示面积回积结果与日表逐项核验。"
                                            }

                                            Item {
                                                Layout.fillWidth: true
                                                Layout.minimumWidth: 0
                                            }
                                        }

                                        Flow {
                                            Layout.fillWidth: true
                                            Layout.preferredHeight: implicitHeight

                                            spacing: 14

                                            Caption {
                                                text: "充电空间："
                                                      + (root.previewCharge.text || "—")

                                                color: root.previewCharge.ok === false
                                                       ? theme.danger
                                                       : theme.textPrimary
                                            }

                                            Caption {
                                                text: "放电空间："
                                                      + (root.previewDischarge.text || "—")

                                                color: root.previewDischarge.ok === false
                                                       ? theme.danger
                                                       : theme.textPrimary
                                            }

                                            Caption {
                                                text: "光伏返送（全天）："
                                                      + Number(
                                                          root.pvImage.pvEnergy || 0
                                                        ).toFixed(1)
                                                      + " kWh"
                                            }
                                        }

                                        Rectangle {
                                            Layout.fillWidth: true
                                            Layout.fillHeight: true
                                            Layout.minimumWidth: 0
                                            Layout.minimumHeight: 0

                                            clip: true

                                            color: theme.surfaceSubtle
                                            radius: theme.radiusCtl

                                            border.width: 1
                                            border.color: theme.borderSubtle

                                            Image {
                                                id: previewImage

                                                anchors.fill: parent
                                                anchors.margins: 4

                                                source: root.pvImage.source || ""

                                                fillMode: Image.PreserveAspectFit

                                                cache: false
                                                smooth: true
                                            }

                                            BusyIndicator {
                                                anchors.centerIn: parent

                                                width: 28
                                                height: 28

                                                running: previewImage.status === Image.Loading
                                                visible: running
                                            }

                                            Caption {
                                                anchors.centerIn: parent

                                                width: Math.max(0, parent.width - 32)

                                                visible:
                                                    !root.pvImage.source
                                                    || previewImage.status === Image.Error

                                                text: root.pvImage.error
                                                      || (previewImage.status === Image.Error
                                                          ? "预览图加载失败，请重画。"
                                                          : "选好月份后自动绘制")

                                                color: root.pvImage.error
                                                       || previewImage.status === Image.Error
                                                       ? theme.danger
                                                       : theme.textTertiary

                                                horizontalAlignment: Text.AlignHCenter
                                                wrapMode: Text.Wrap
                                            }
                                        }
                                    }
                                }

                                ColumnLayout {
                                    anchors.centerIn: parent

                                    width: Math.max(0, parent.width - 48)
                                    visible: !root.hasData

                                    spacing: 8

                                    Heading {
                                        Layout.fillWidth: true

                                        text: "未选择可分析的负荷数据"

                                        horizontalAlignment: Text.AlignHCenter
                                    }

                                    Caption {
                                        Layout.fillWidth: true

                                        text: "请选择包含负荷数据的资产后重新进入专业分析。"

                                        horizontalAlignment: Text.AlignHCenter
                                        wrapMode: Text.Wrap
                                    }
                                }
                            }
                        }
                    }

                    SectionRule {}

                    // -------------------------------------------------
                    // 计算方式：储能容量规划。
                    // -------------------------------------------------

                    Item {
                        Layout.fillWidth: true

                        Layout.preferredHeight: Math.max(
                            200,
                            Math.min(244, Math.round(root.height * 0.28))
                        )

                        Layout.minimumHeight: 200
                        Layout.maximumHeight: 244

                        ScrollView {
                            id: planningScroll

                            anchors.fill: parent

                            clip: true

                            contentWidth: availableWidth
                            contentHeight: planningForm.implicitHeight + 24

                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                            ScrollBar.vertical.policy: ScrollBar.AsNeeded

                            ColumnLayout {
                                id: planningForm

                                x: 20
                                y: 12

                                width: Math.max(
                                    0,
                                    planningScroll.availableWidth - 44
                                )

                                spacing: 8

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8

                                    Heading {
                                        text: "储能容量规划"
                                    }

                                    ProfessionalHelp {
                                        helpText:
                                            "两充两放：所有实际段参与独立评估。\n"
                                            + "一充一放：按所选充电段、放电段评估，"
                                            + "也可合并全部同向段。\n\n"
                                            + "保守：每个参与段的空间均须满足可用容量。\n"
                                            + "宽松：至少一个完整充放循环满足即可。\n\n"
                                            + "目标天数按全年 365 天基准折算："
                                            + "目标天数 × 实际数据天数 ÷ 365，向下取整。\n"
                                            + "可用容量 = 配置容量 × DOD × 系统效率。"
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                    }

                                    BusyIndicator {
                                        Layout.preferredWidth: 20
                                        Layout.preferredHeight: 20

                                        visible: root.calculating
                                        running: visible
                                    }

                                    SmallText {
                                        Layout.maximumWidth: Math.max(
                                            100,
                                            planningForm.width - 200
                                        )

                                        visible: text !== ""

                                        text: root.calculating
                                              ? (root.calculationAction === "capacity"
                                                 ? "正在计算配置容量…"
                                                 : "正在计算满足天数…")
                                              : root.calculationNotice
                                                ? root.calculationNotice
                                                : root.dirty
                                                  ? "参数已修改，结果需重新计算"
                                                  : ""

                                        color: root.calculationFailed
                                               ? theme.danger
                                               : root.dirty && !root.calculating
                                                 ? theme.warn
                                                 : theme.textSecondary

                                        elide: Text.ElideRight

                                        HoverHandler {
                                            id: calculationStatusHover
                                        }

                                        ToolTip.visible:
                                            calculationStatusHover.hovered && truncated

                                        ToolTip.text: text
                                        ToolTip.delay: 350
                                    }
                                }

                                SmallText {
                                    Layout.fillWidth: true

                                    visible: root.missingSegments

                                    text: "当前缺少可选充放时段，请检查时段策略后重新计算。"

                                    color: theme.warn
                                    wrapMode: Text.Wrap
                                }

                                GridLayout {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    columns: 4

                                    columnSpacing: 12
                                    rowSpacing: 6

                                    // 规划模式。
                                    Caption {
                                        Layout.preferredWidth: 72
                                        text: "规划模式"
                                    }

                                    ComboBox {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 210
                                        Layout.minimumWidth: 150
                                        Layout.preferredHeight: theme.controlHeight

                                        model: [
                                            "两充两放（独立评估）",
                                            "一充一放"
                                        ]

                                        currentIndex: root.oneOne ? 1 : 0

                                        onActivated: function(index) {
                                            root.setParameter(
                                                "capacityMode",
                                                index === 1
                                                ? "one_one"
                                                : "two_two"
                                            )
                                        }
                                    }

                                    // 评估策略。
                                    Caption {
                                        Layout.preferredWidth: 72
                                        text: "评估策略"
                                    }

                                    ComboBox {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 210
                                        Layout.minimumWidth: 150
                                        Layout.preferredHeight: theme.controlHeight

                                        model: [
                                            "保守 · 每段都要够",
                                            "宽松 · 任一次够即可"
                                        ]

                                        currentIndex:
                                            root.s.estimate === "full_load" ? 1 : 0

                                        onActivated: function(index) {
                                            root.setParameter(
                                                "estimate",
                                                index === 1
                                                ? "full_load"
                                                : "min_feasible"
                                            )
                                        }
                                    }

                                    // 一充一放的独立选段。
                                    Caption {
                                        visible: root.oneOne
                                        text: "充电段"
                                    }

                                    ComboBox {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 210
                                        Layout.minimumWidth: 150
                                        Layout.preferredHeight: theme.controlHeight

                                        visible: root.oneOne

                                        model: root.s.chargeOptions || []

                                        currentIndex: root.optionIndex(
                                            root.s.chargeOptions,
                                            root.s.chargeOption
                                        )

                                        enabled: count > 0

                                        onActivated: {
                                            root.setParameter(
                                                "chargeOption",
                                                currentText
                                            )
                                        }
                                    }

                                    Caption {
                                        visible: root.oneOne
                                        text: "放电段"
                                    }

                                    ComboBox {
                                        Layout.fillWidth: true
                                        Layout.preferredWidth: 210
                                        Layout.minimumWidth: 150
                                        Layout.preferredHeight: theme.controlHeight

                                        visible: root.oneOne

                                        model: root.s.dischargeOptions || []

                                        currentIndex: root.optionIndex(
                                            root.s.dischargeOptions,
                                            root.s.dischargeOption
                                        )

                                        enabled: count > 0

                                        onActivated: {
                                            root.setParameter(
                                                "dischargeOption",
                                                currentText
                                            )
                                        }
                                    }

                                    // 目标天数。
                                    Caption {
                                        text: "目标天数"
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        spacing: 8

                                        SpinBox {
                                            Layout.preferredWidth: 120
                                            Layout.minimumWidth: 100
                                            Layout.preferredHeight: theme.controlHeight

                                            from: 1
                                            to: 365

                                            editable: true

                                            value: root.s.targetDays

                                            onValueModified: {
                                                root.setParameter(
                                                    "targetDays",
                                                    value
                                                )
                                            }
                                        }

                                        SmallText {
                                            text: "天 / 年"
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                        }
                                    }

                                    Caption {
                                        Layout.columnSpan: 2
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: (root.simulated
                                               ? "模拟后 "
                                               : "实际 ")
                                              + root.daysText(root.s.availableDays)
                                              + "  ·  等效分析 "
                                              + root.daysText(root.s.effectiveDays)

                                        wrapMode: Text.Wrap
                                    }

                                    // 配置容量。
                                    Caption {
                                        text: "配置容量"
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        spacing: 8

                                        ProfessionalNumber {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0

                                            value: root.s.capacity

                                            decimals: 3
                                            lower: 0
                                            upper: 1000000000

                                            onCommitted: function(v) {
                                                root.setParameter(
                                                    "capacity",
                                                    v
                                                )
                                            }
                                        }

                                        UnitText {
                                            text: "kWh"
                                        }
                                    }

                                    RowLayout {
                                        Layout.columnSpan: 2
                                        Layout.fillWidth: true

                                        spacing: 8

                                        LgBtn {
                                            text: "计算配置容量"

                                            enabled: root.hasData
                                                     && !root.calculating

                                            onClicked: {
                                                root.beginCalculation("capacity")
                                            }
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                        }
                                    }

                                    // 满足天数与等效满足天数。
                                    Caption {
                                        text: "满足天数"
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        spacing: 10

                                        Readout {
                                            Layout.preferredWidth: implicitWidth
                                            Layout.minimumWidth: 0

                                            text: root.daysText(
                                                root.s.satisfiedDays
                                            )

                                            font.weight: Font.DemiBold
                                        }

                                        SmallText {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0

                                            text: "等效满足天数 "
                                                  + root.daysText(
                                                      root.s.annualizedDays
                                                    )

                                            wrapMode: Text.Wrap
                                        }
                                    }

                                    RowLayout {
                                        Layout.columnSpan: 2
                                        Layout.fillWidth: true

                                        spacing: 8

                                        LgBtn {
                                            text: "计算满足天数"

                                            enabled: root.hasData
                                                     && !root.calculating

                                            onClicked: {
                                                root.beginCalculation("days")
                                            }
                                        }

                                        Item {
                                            Layout.fillWidth: true
                                            Layout.minimumWidth: 0
                                        }
                                    }
                                }
                            }
                        }
                    }

                    SectionRule {}

                    // -------------------------------------------------
                    // 计算结果：独立摘要，数值可选中复制。
                    // -------------------------------------------------

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 112
                        Layout.minimumHeight: 112
                        Layout.maximumHeight: 112

                        color: theme.surfaceSubtle

                        ColumnLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 20
                            anchors.rightMargin: 20
                            anchors.topMargin: 8
                            anchors.bottomMargin: 8

                            spacing: 4

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                spacing: 12

                                Heading {
                                    text: "推荐配置"
                                }

                                Item {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                }

                                Readout {
                                    Layout.maximumWidth: Math.max(
                                        0,
                                        parent.width - 120
                                    )

                                    text: "DOD "
                                          + root.percentText(root.s.dod)
                                          + "  ·  系统效率 "
                                          + root.percentText(root.s.efficiency)
                                          + "  ·  综合效率 "
                                          + root.displayValue(root.scaleData.rte)

                                    font.pixelSize: theme.fCaption
                                    color: theme.textSecondary
                                }
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumWidth: 0

                                visible: root.scaleSummary.valid && root.hasData

                                spacing: 20

                                ResultMetric {
                                    valueText: root.scaleSummary.count
                                    unitText: "台"
                                    labelText: "单柜数量"
                                }

                                ResultMetric {
                                    valueText: root.scaleSummary.power
                                    unitText: "kW"
                                    labelText: "系统总功率"
                                }

                                ResultMetric {
                                    valueText: root.scaleSummary.capacity
                                    unitText: "kWh"
                                    labelText: "系统总容量"
                                }
                            }

                            Readout {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                visible: root.scaleSummary.valid && root.hasData

                                text: root.scaleSummary.extra
                                      || ("单柜功率 "
                                          + root.displayValue(root.s.unitPower)
                                          + " kW  ·  单柜容量 "
                                          + root.displayValue(root.s.unitCapacity)
                                          + " kWh")

                                color: theme.textSecondary
                                font.pixelSize: theme.fCaption
                            }

                            // 未识别的后端结果格式不能丢字段。
                            // 保留完整文本，并允许选择、复制和滚动。
                            ScrollView {
                                id: summaryFallbackScroll

                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumWidth: 0
                                Layout.minimumHeight: 0

                                visible: !root.scaleSummary.valid
                                         || !root.hasData

                                clip: true

                                contentWidth: availableWidth

                                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                                TextArea {
                                    width: summaryFallbackScroll.availableWidth

                                    padding: 0

                                    readOnly: true
                                    selectByMouse: true

                                    text: !root.hasData
                                          ? "未选择可分析的负荷数据"
                                          : root.scaleText
                                            || "设置规划参数后计算配置容量。"

                                    textFormat: TextEdit.PlainText
                                    wrapMode: TextEdit.Wrap

                                    color: root.scaleText && root.hasData
                                           ? theme.textPrimary
                                           : theme.textSecondary

                                    selectionColor: theme.selection
                                    selectedTextColor: theme.textPrimary

                                    font.pixelSize: theme.fBody

                                    background: Item {}
                                }
                            }
                        }
                    }
                }
            }
        }

        // -------------------------------------------------------------
        // 底部操作栏：辅助工作流和关闭操作。
        // -------------------------------------------------------------

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 54
            Layout.minimumHeight: 54

            color: theme.surface

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1
                color: theme.border
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 18

                spacing: 10

                LgBtn {
                    text: "负荷模拟"

                    enabled: !root.calculating

                    onClicked: {
                        if (root.bridge.openSimulation())
                            simulationDialog.open()
                    }
                }

                LgBtn {
                    text: "光伏返送详情"

                    enabled: !root.calculating

                    onClicked: {
                        if (root.bridge.openPV())
                            pvDialog.open()
                    }
                }

                SmallText {
                    id: statusMessage

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: root.notice

                    horizontalAlignment: Text.AlignLeft
                    elide: Text.ElideRight

                    HoverHandler {
                        id: statusHover
                    }

                    ToolTip.visible: statusHover.hovered && statusMessage.truncated
                    ToolTip.text: statusMessage.text
                    ToolTip.delay: 350
                }

                LgBtn {
                    text: "关闭"

                    onClicked: root.bridge.requestClose()
                }
            }
        }
    }

    // -----------------------------------------------------------------
    // 数据可靠性说明。
    // -----------------------------------------------------------------

    Popup {
        id: dataExplanation

        parent: root.contentItem

        anchors.centerIn: parent

        width: Math.min(460, parent.width - 48)

        modal: true
        focus: true
        padding: 20

        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside

        background: Rectangle {
            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: 12

            Heading {
                text: "数据覆盖与容量分析"
            }

            Caption {
                Layout.fillWidth: true

                text: "当前参与分析的数据为 "
                      + root.daysText(root.s.availableDays)
                      + "。当数据未覆盖完整年度时，部分季节、节假日或异常负荷可能没有被充分体现。"

                wrapMode: Text.Wrap
            }

            Caption {
                Layout.fillWidth: true

                text: "目标天数按全年 365 天基准折算。等效分析天数为目标天数乘以实际数据天数，"
                      + "再除以 365 并向下取整。"

                wrapMode: Text.Wrap
            }

            Caption {
                Layout.fillWidth: true

                text: "容量规划结果仅供参考。可通过负荷模拟补全缺失月份，"
                      + "模拟数据不等同于实际采集数据。"

                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "关闭"
                    onClicked: dataExplanation.close()
                }
            }
        }
    }

    SimulationConfigDialog {
        id: simulationDialog

        bridge: root.bridge
        parent: root.contentItem

        onAccepted: root.parametersChanged()
    }

    PVFeedbackDialog {
        id: pvDialog

        bridge: root.bridge
        parent: root.contentItem
    }
}
```

### 文件: pro/qml/ProfessionalModeDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: root

    required property var bridge

    property string selected: "A"

    readonly property var currentStatus: bridge.status || ({})

    readonly property bool hasStrategy: !!currentStatus.hasStrategy
    readonly property bool hasBilling: !!currentStatus.hasBilling

    readonly property string provinceText:
        currentStatus.province
        ? String(currentStatus.province)
        : "未选择"

    width: 600
    height: 560

    minimumWidth: 500
    minimumHeight: 420

    title: "选择专业分析模式"

    modality: Qt.ApplicationModal

    visible: false
    color: theme.bg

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
    palette.dark: theme.borderStrong
    palette.light: theme.surfaceRaised
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.base: theme.disabledBg
    palette.disabled.button: theme.disabledBg

    onClosing: function(close) {
        bridge.cancel()
    }

    Shortcut {
        sequence: "Escape"

        onActivated: root.bridge.cancel()
    }

    component Caption: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fBody
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component Heading: Text {
        color: theme.textPrimary
        font.pixelSize: theme.fSectionTitle
        font.weight: Font.DemiBold
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        // 标题区。
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 76
            Layout.minimumHeight: 76

            color: theme.surface

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: 24
                anchors.rightMargin: 24
                anchors.topMargin: 14
                anchors.bottomMargin: 12

                spacing: 4

                Text {
                    text: "请选择分析场景："

                    color: theme.textPrimary

                    font.pixelSize: theme.fDialogTitle
                    font.weight: Font.DemiBold
                }

                Caption {
                    Layout.fillWidth: true

                    text: "根据负荷来源和储能用途选择分析模式。"
                }
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom

                height: 1
                color: theme.borderSubtle
            }
        }

        // 中间内容可滚动，缩小窗口时不压缩按钮和警告。
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            color: theme.surface

            ScrollView {
                id: contentScroll

                anchors.fill: parent
                clip: true

                contentWidth: availableWidth
                contentHeight: form.implicitHeight + 32

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                ColumnLayout {
                    id: form

                    x: 24
                    y: 16

                    width: Math.max(0, contentScroll.availableWidth - 52)

                    spacing: 10

                    // 使用完整行 RadioButton。
                    // 整行可点击，保留标准键盘与无障碍语义。
                    Repeater {
                        model: [
                            {
                                code: "A",
                                title: "需量管理 / 峰谷套利",
                                desc: "使用充放电时段和容量线，适用于需量管理及峰谷套利。"
                            },
                            {
                                code: "B",
                                title: "纯光伏消纳",
                                desc: "仅利用光伏返送存电，无需充放策略和容量线，需输入储能额定功率。"
                            },
                            {
                                code: "C",
                                title: "光伏消纳 + 峰谷套利（混合）",
                                desc: "光伏充电、峰谷放电，需配置放电时段，可选启用需量限制。"
                            }
                        ]

                        delegate: RadioButton {
                            id: option

                            required property var modelData

                            Layout.fillWidth: true
                            Layout.minimumWidth: 0

                            implicitHeight: Math.max(
                                72,
                                optionContent.implicitHeight + 20
                            )

                            leftPadding: 44
                            rightPadding: 14
                            topPadding: 10
                            bottomPadding: 10

                            hoverEnabled: true

                            checked: root.selected === modelData.code

                            text: modelData.title

                            Accessible.name: "模式 "
                                             + modelData.code
                                             + "，"
                                             + modelData.title

                            Accessible.description: modelData.desc

                            onClicked: {
                                root.selected = modelData.code
                            }

                            indicator: Rectangle {
                                x: 15

                                y: Math.round(
                                    (option.height - height) / 2
                                )

                                width: 16
                                height: 16

                                radius: 8

                                color: option.checked
                                       ? theme.accent
                                       : theme.surfaceInput

                                border.width: 1

                                border.color: option.checked
                                              ? theme.accent
                                              : option.hovered
                                                ? theme.borderStrong
                                                : theme.border

                                Rectangle {
                                    anchors.centerIn: parent

                                    width: 6
                                    height: 6
                                    radius: 3

                                    visible: option.checked

                                    color: theme.onAccent
                                }
                            }

                            contentItem: ColumnLayout {
                                id: optionContent

                                spacing: 5

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 10

                                    Text {
                                        text: "模式 " + option.modelData.code

                                        color: option.checked
                                               ? theme.accent
                                               : theme.textSecondary

                                        font.pixelSize: theme.fCaption
                                        font.weight: Font.DemiBold
                                    }

                                    Text {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: option.modelData.title

                                        color: theme.textPrimary

                                        font.pixelSize: theme.fBodyStrong
                                        font.weight: Font.DemiBold

                                        wrapMode: Text.Wrap
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: option.modelData.desc

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fBody

                                    wrapMode: Text.Wrap
                                }
                            }

                            background: Rectangle {
                                radius: theme.radiusCtl

                                color: option.down
                                       ? theme.surfacePressed
                                       : option.checked
                                         ? theme.selection
                                         : option.hovered
                                           ? theme.surfaceHover
                                           : theme.surface

                                border.width: 1

                                border.color: option.visualFocus
                                              ? theme.focus
                                              : option.checked
                                                ? theme.accent
                                                : theme.borderSubtle

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.verticalCenter: parent.verticalCenter

                                    width: 3
                                    height: Math.max(0, parent.height - 24)

                                    visible: option.checked

                                    radius: 1.5
                                    color: theme.accent
                                }
                            }
                        }
                    }

                    // 参数状态是只读上下文，不使用高饱和状态卡。
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.topMargin: 4

                        implicitHeight: statusContent.implicitHeight + 24

                        color: theme.surfaceSubtle
                        radius: theme.radiusCtl

                        ColumnLayout {
                            id: statusContent

                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter

                            anchors.leftMargin: 14
                            anchors.rightMargin: 14

                            spacing: 9

                            Heading {
                                text: "当前参数状态"
                            }

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 12

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    Layout.minimumWidth: 0

                                    spacing: 4

                                    Text {
                                        text: "当前省份"

                                        color: theme.textSecondary
                                        font.pixelSize: theme.fCaption
                                    }

                                    Caption {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: root.provinceText

                                        color: theme.textPrimary
                                        elide: Text.ElideRight
                                    }
                                }

                                Rectangle {
                                    Layout.preferredWidth: 1
                                    Layout.preferredHeight: 30

                                    color: theme.border
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    Layout.minimumWidth: 0

                                    spacing: 4

                                    Text {
                                        text: "策略组数量"

                                        color: theme.textSecondary
                                        font.pixelSize: theme.fCaption
                                    }

                                    Caption {
                                        Layout.fillWidth: true

                                        text: root.hasStrategy
                                              ? String(root.currentStatus.groupCount)
                                              : "无"

                                        color: !root.hasStrategy
                                               && root.selected !== "B"
                                               ? theme.warn
                                               : theme.textPrimary
                                    }
                                }

                                Rectangle {
                                    Layout.preferredWidth: 1
                                    Layout.preferredHeight: 30

                                    color: theme.border
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 1
                                    Layout.minimumWidth: 0

                                    spacing: 4

                                    Text {
                                        text: "容量线"

                                        color: theme.textSecondary
                                        font.pixelSize: theme.fCaption
                                    }

                                    Caption {
                                        Layout.fillWidth: true

                                        text: root.hasBilling
                                              ? "已设置"
                                              : "未设置"

                                        color: !root.hasBilling
                                               && root.selected === "A"
                                               ? theme.warn
                                               : theme.textPrimary
                                    }
                                }
                            }
                        }
                    }

                    // 模式依赖提示仅提供说明，不替代 bridge.enter 的校验。
                    Caption {
                        Layout.fillWidth: true

                        visible: !root.bridge.warning
                                 && text !== ""

                        text: root.selected === "B"
                              ? "此模式无需配置充放时段策略和容量线。"
                              : !root.hasStrategy
                                ? "当前未配置时段策略，请先检查时段策略设置。"
                                : root.selected === "A" && !root.hasBilling
                                  ? "当前未设置容量线，请检查需量管理参数。"
                                  : ""

                        color: root.selected === "B"
                               ? theme.textSecondary
                               : theme.warn

                        wrapMode: Text.Wrap
                    }

                    Rectangle {
                        Layout.fillWidth: true

                        visible: warningText.text !== ""

                        implicitHeight: warningText.implicitHeight + 20

                        color: theme.warnBg
                        radius: theme.radiusCtl

                        Text {
                            id: warningText

                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter

                            anchors.leftMargin: 12
                            anchors.rightMargin: 12

                            text: root.bridge.warning || ""

                            color: theme.warn

                            font.pixelSize: theme.fBody
                            textFormat: Text.PlainText

                            wrapMode: Text.Wrap
                        }
                    }
                }
            }
        }

        // 常驻操作栏，保持原有进入和取消流程。
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 64
            Layout.minimumHeight: 64

            color: theme.surfaceSubtle

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1
                color: theme.borderSubtle
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 24
                anchors.rightMargin: 24

                spacing: 10

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    onClicked: root.bridge.cancel()
                }

                LgBtn {
                    text: "进入分析"

                    onClicked: root.bridge.enter(root.selected)
                }
            }
        }
    }
}
```

### 文件: pro/qml/SimulationConfigDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root

    required property var bridge

    readonly property var draft: bridge.simulation || ({})

    readonly property var years: draft.years || []
    readonly property var rows: draft.rows || []

    property string notice: ""

    title: "负荷模拟配置"

    width: Math.min(760, parent.width - 36)
    height: Math.min(704, parent.height - 36)

    anchors.centerIn: parent

    modal: true
    focus: true

    padding: 0
    spacing: 0

    closePolicy: Popup.CloseOnEscape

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
    palette.dark: theme.borderStrong
    palette.light: theme.surfaceRaised
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.base: theme.disabledBg
    palette.disabled.button: theme.disabledBg

    background: Rectangle {
        color: theme.surface

        radius: theme.radiusPanel

        border.width: 1
        border.color: theme.border
    }

    onAboutToShow: {
        notice = ""
    }

    onAboutToHide: {
        if (restoreConfirm.visible)
            restoreConfirm.close()
    }

    Connections {
        target: root.bridge

        enabled: root.visible

        function onMessage(title, text) {
            const heading = String(title || "").trim()
            const body = String(text || "").trim()

            if (!heading) {
                root.notice = body
            } else if (!body || heading === body) {
                root.notice = heading
            } else {
                root.notice = heading + "：" + body
            }
        }
    }

    function yearIndex() {
        if (years.length === 0)
            return -1

        const directIndex = years.indexOf(draft.year)

        if (directIndex >= 0)
            return directIndex

        for (let i = 0; i < years.length; ++i) {
            if (String(years[i]) === String(draft.year))
                return i
        }

        return 0
    }

    component LabelText: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fBody
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    component HeaderText: Text {
        color: theme.textSecondary

        font.pixelSize: theme.fTableHeader
        font.weight: Font.DemiBold

        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    header: Item {
        implicitHeight: 62

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22

            spacing: 12

            Text {
                text: root.title

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold
            }

            Item {
                Layout.fillWidth: true
            }

            LabelText {
                visible: !!root.bridge.state.simulated

                text: "已启用模拟"

                color: theme.info
                font.pixelSize: theme.fCaption
            }
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1
            color: theme.borderSubtle
        }
    }

    contentItem: Item {
        implicitWidth: 720
        implicitHeight: 560

        ColumnLayout {
            anchors.fill: parent

            anchors.leftMargin: 22
            anchors.rightMargin: 22
            anchors.topMargin: 16
            anchors.bottomMargin: 12

            spacing: 12

            // ---------------------------------------------------------
            // 年份与批量操作。
            // ---------------------------------------------------------

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                LabelText {
                    text: "目标年份"
                }

                ComboBox {
                    Layout.preferredWidth: 180
                    Layout.preferredHeight: theme.controlHeight

                    model: root.years

                    currentIndex: root.yearIndex()

                    enabled: count > 0

                    onActivated: {
                        root.notice = ""
                        root.bridge.simulationYear(currentText)
                    }
                }

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "自动推荐"

                    onClicked: {
                        root.notice = ""
                        root.bridge.recommendSimulation()
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                CheckBox {
                    text: "全部缺失月份使用平均曲线"

                    checked: !!root.draft.averageAll

                    onClicked: {
                        root.notice = ""
                        root.bridge.simulationAverage(checked)
                    }
                }

                Item {
                    Layout.fillWidth: true
                }
            }

            // ---------------------------------------------------------
            // 月份配置表。
            // ---------------------------------------------------------

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 120

                color: theme.surface

                radius: theme.radiusCtl

                border.width: 1
                border.color: theme.border

                clip: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 1

                    spacing: 0

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 36
                        Layout.minimumHeight: 36

                        visible: !root.draft.allYears

                        color: theme.surfaceSubtle

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 12
                            anchors.rightMargin: 26

                            spacing: 12

                            HeaderText {
                                Layout.preferredWidth: 64
                                Layout.minimumWidth: 64

                                text: "月份"
                            }

                            HeaderText {
                                Layout.preferredWidth: 90
                                Layout.minimumWidth: 90

                                text: "状态"
                            }

                            HeaderText {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                text: "模拟策略"
                            }

                            HeaderText {
                                Layout.preferredWidth: 148
                                Layout.minimumWidth: 148

                                text: "源月份"
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1
                            color: theme.borderSubtle
                        }
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 0

                        ListView {
                            id: monthList

                            anchors.fill: parent

                            visible: !root.draft.allYears

                            model: root.rows

                            clip: true
                            spacing: 0

                            boundsBehavior: Flickable.StopAtBounds

                            ScrollBar.vertical: ScrollBar {
                                policy: ScrollBar.AsNeeded
                            }

                            delegate: Rectangle {
                                id: monthRow

                                required property var modelData
                                required property int index

                                width: ListView.view.width
                                height: 42

                                color: rowHover.hovered
                                       ? theme.surfaceHover
                                       : theme.surface

                                HoverHandler {
                                    id: rowHover
                                }

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 12
                                    anchors.rightMargin: 26

                                    spacing: 12

                                    LabelText {
                                        Layout.preferredWidth: 64
                                        Layout.minimumWidth: 64

                                        text: monthRow.modelData.month + "月"

                                        color: theme.textPrimary
                                        font.pixelSize: theme.fTable
                                    }

                                    RowLayout {
                                        Layout.preferredWidth: 90
                                        Layout.minimumWidth: 90

                                        spacing: 6

                                        Rectangle {
                                            Layout.preferredWidth: 6
                                            Layout.preferredHeight: 6

                                            radius: 3

                                            color: monthRow.modelData.existing
                                                   ? theme.ok
                                                   : theme.warn
                                        }

                                        LabelText {
                                            Layout.fillWidth: true

                                            text: monthRow.modelData.existing
                                                  ? "已有数据"
                                                  : "缺失"

                                            color: monthRow.modelData.existing
                                                   ? theme.textSecondary
                                                   : theme.warn

                                            font.pixelSize: theme.fTable
                                        }
                                    }

                                    ComboBox {
                                        id: strategy

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                        Layout.preferredHeight: theme.controlHeight

                                        enabled: !monthRow.modelData.existing

                                        model: root.draft.strategies || []

                                        currentIndex:
                                            monthRow.modelData.strategy

                                        Accessible.name:
                                            monthRow.modelData.month + "月模拟策略"

                                        onActivated: function(index) {
                                            root.notice = ""

                                            root.bridge.simulationEdit(
                                                monthRow.modelData.month,
                                                index,
                                                monthRow.modelData.sourceIndex
                                            )
                                        }
                                    }

                                    ComboBox {
                                        Layout.preferredWidth: 148
                                        Layout.minimumWidth: 148
                                        Layout.preferredHeight: theme.controlHeight

                                        enabled:
                                            !monthRow.modelData.existing
                                            && monthRow.modelData.strategy !== 0

                                        model: monthRow.modelData.sources || []

                                        currentIndex:
                                            monthRow.modelData.sourceIndex

                                        Accessible.name:
                                            monthRow.modelData.month + "月源月份"

                                        onActivated: function(index) {
                                            root.notice = ""

                                            root.bridge.simulationEdit(
                                                monthRow.modelData.month,
                                                monthRow.modelData.strategy,
                                                index
                                            )
                                        }
                                    }
                                }

                                Rectangle {
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.bottom: parent.bottom

                                    height: 1

                                    visible:
                                        monthRow.index < monthList.count - 1

                                    color: theme.borderSubtle
                                }
                            }
                        }

                        // 多年份模式不展示不可逐月编辑的空表。
                        ColumnLayout {
                            anchors.centerIn: parent

                            width: Math.max(0, parent.width - 56)

                            visible: !!root.draft.allYears

                            spacing: 10

                            Text {
                                Layout.fillWidth: true

                                text: "请选择一个具体年份"

                                color: theme.textPrimary

                                font.pixelSize: theme.fSectionTitle
                                font.weight: Font.DemiBold

                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.Wrap
                            }

                            LabelText {
                                Layout.fillWidth: true

                                text: "请先选择一个具体年份查看或设置配置。\n"
                                      + "确认时将按各年份的配置补全所有年份。"

                                horizontalAlignment: Text.AlignHCenter
                                wrapMode: Text.Wrap
                            }
                        }

                        LabelText {
                            anchors.centerIn: parent

                            width: Math.max(0, parent.width - 48)

                            visible: !root.draft.allYears
                                     && monthList.count === 0

                            text: "当前年份没有可配置的月份。"

                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.Wrap
                        }
                    }
                }
            }

            // 说明和后端消息共用一条轻量状态区。
            LabelText {
                id: simulationMessage

                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.maximumHeight: 54

                text: root.notice
                      || "已有数据的月份保持不变，仅对缺失月份设置模拟策略。"

                color: root.notice
                       ? theme.textPrimary
                       : theme.textSecondary

                font.pixelSize: theme.fCaption

                wrapMode: Text.Wrap

                maximumLineCount: 3
                elide: Text.ElideRight

                HoverHandler {
                    id: messageHover
                }

                ToolTip.visible: messageHover.hovered
                                 && simulationMessage.truncated

                ToolTip.text: simulationMessage.text
                ToolTip.delay: 350
            }
        }
    }

    // -------------------------------------------------------------
    // 固定底栏。
    // -------------------------------------------------------------

    footer: Item {
        implicitHeight: 62

        Rectangle {
            anchors.fill: parent

            color: theme.surfaceSubtle
            radius: theme.radiusPanel

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: parent.radius

                color: theme.surfaceSubtle
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1

                color: theme.borderSubtle
            }
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22

            spacing: 10

            LgBtn {
                text: "恢复原始数据"

                enabled: !!root.bridge.state.simulated

                onClicked: restoreConfirm.open()
            }

            Item {
                Layout.fillWidth: true
            }

            LgBtn {
                text: "取消"

                onClicked: root.reject()
            }

            LgBtn {
                text: "确定"

                onClicked: {
                    root.notice = ""

                    if (root.bridge.applySimulation())
                        root.accept()
                }
            }
        }
    }

    // 使用 Popup 而不是嵌套 Dialog，避免 Basic 样式中的
    // implicitWidth 相互依赖。显式尺寸也避免依赖外层内容的隐式宽度。
    Popup {
        id: restoreConfirm

        parent: root.contentItem

        anchors.centerIn: parent

        width: Math.min(420, parent.width - 32)
        height: 190

        modal: true
        focus: true

        padding: 20

        closePolicy: Popup.CloseOnEscape

        background: Rectangle {
            color: theme.surfaceRaised

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.border
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                Layout.fillWidth: true

                text: "确认"

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold
            }

            LabelText {
                Layout.fillWidth: true

                text: "确定要恢复为原始数据，清除所有模拟结果吗？"

                color: theme.textPrimary
                wrapMode: Text.Wrap
            }

            Item {
                Layout.fillHeight: true
                Layout.minimumHeight: 0
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "取消"

                    onClicked: restoreConfirm.close()
                }

                LgBtn {
                    text: "确定"

                    onClicked: {
                        root.notice = ""
                        root.bridge.restoreOriginal()
                        restoreConfirm.close()
                    }
                }
            }
        }
    }
}
```

### 文件: pro/qml/PVFeedbackDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: root

    required property var bridge

    readonly property var dataView: bridge.pv || ({})
    readonly property var months: dataView.months || []

    readonly property bool hasMonths: months.length > 0

    title: "光伏返送详情"

    width: Math.min(800, parent.width - 36)
    height: Math.min(620, parent.height - 36)

    anchors.centerIn: parent

    modal: true
    focus: true

    padding: 0
    spacing: 0

    closePolicy: Popup.CloseOnEscape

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
    palette.dark: theme.borderStrong
    palette.light: theme.surfaceRaised
    palette.toolTipBase: theme.surfaceRaised
    palette.toolTipText: theme.textPrimary

    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.base: theme.disabledBg
    palette.disabled.button: theme.disabledBg

    background: Rectangle {
        color: theme.surface

        radius: theme.radiusPanel

        border.width: 1
        border.color: theme.border
    }

    function monthIndex() {
        if (!hasMonths)
            return -1

        const index = months.indexOf(dataView.month)
        return Math.max(0, index)
    }

    component Caption: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fBody
        verticalAlignment: Text.AlignVCenter
        textFormat: Text.PlainText
    }

    header: Item {
        implicitHeight: 62

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22

            spacing: 12

            Text {
                text: root.title

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold
            }

            Item {
                Layout.fillWidth: true
            }

            Caption {
                text: "选择月份"
            }

            ComboBox {
                id: monthSelector

                Layout.preferredWidth: 160
                Layout.preferredHeight: theme.controlHeight

                model: root.months

                currentIndex: root.monthIndex()

                enabled: root.hasMonths

                Accessible.name: "选择月份"

                onActivated: {
                    root.bridge.selectPVMonth(currentText)
                }
            }
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1
            color: theme.borderSubtle
        }
    }

    contentItem: Item {
        implicitWidth: 760
        implicitHeight: 490

        ColumnLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22
            anchors.topMargin: 16
            anchors.bottomMargin: 16

            spacing: 14

            // 后端汇总为完整工程文案，不自行拆字段或重算。
            Rectangle {
                Layout.fillWidth: true

                Layout.preferredHeight: Math.max(
                    64,
                    Math.min(104, summaryText.contentHeight + 44)
                )

                Layout.minimumHeight: 64
                Layout.maximumHeight: 104

                visible: root.hasMonths
                         && String(root.dataView.summary || "").length > 0

                color: theme.surfaceSubtle
                radius: theme.radiusCtl

                ColumnLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 14
                    anchors.rightMargin: 14
                    anchors.topMargin: 10
                    anchors.bottomMargin: 10

                    spacing: 5

                    Text {
                        text: "月度汇总"

                        color: theme.textSecondary

                        font.pixelSize: theme.fCaption
                        font.weight: Font.DemiBold
                    }

                    ScrollView {
                        id: summaryScroll

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumWidth: 0
                        Layout.minimumHeight: 0

                        clip: true

                        contentWidth: availableWidth

                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded

                        TextArea {
                            id: summaryText

                            width: summaryScroll.availableWidth

                            padding: 0

                            text: root.dataView.summary || ""

                            readOnly: true
                            selectByMouse: true

                            textFormat: TextEdit.PlainText
                            wrapMode: TextEdit.Wrap

                            font.pixelSize: theme.fBodyStrong
                            font.weight: Font.DemiBold

                            color: theme.textPrimary

                            selectionColor: theme.selection
                            selectedTextColor: theme.textPrimary

                            background: Item {}
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                visible: root.hasMonths

                spacing: 12

                Text {
                    text: "光伏返送明细"

                    color: theme.textPrimary

                    font.pixelSize: theme.fSectionTitle
                    font.weight: Font.DemiBold
                }

                Item {
                    Layout.fillWidth: true
                }

                Caption {
                    text: monthSelector.currentText

                    color: theme.textSecondary
                    font.pixelSize: theme.fCaption
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                clip: true

                ProfessionalTable {
                    anchors.fill: parent

                    visible: root.hasMonths

                    table: root.dataView

                    dateWidth: 180
                    normalWidth: 220
                    lastWidth: 240
                }

                ColumnLayout {
                    anchors.centerIn: parent

                    width: Math.max(0, parent.width - 48)

                    visible: !root.hasMonths

                    spacing: 8

                    Text {
                        Layout.fillWidth: true

                        text: "暂无可查看的光伏返送数据"

                        color: theme.textPrimary

                        font.pixelSize: theme.fSectionTitle
                        font.weight: Font.DemiBold

                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }

                    Caption {
                        Layout.fillWidth: true

                        text: root.dataView.summary
                              || "当前负荷数据中没有可供查看的月份。"

                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }
                }
            }
        }
    }

    footer: Item {
        implicitHeight: 62

        Rectangle {
            anchors.fill: parent

            color: theme.surfaceSubtle
            radius: theme.radiusPanel

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: parent.radius

                color: theme.surfaceSubtle
            }

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1

                color: theme.borderSubtle
            }
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 22
            anchors.rightMargin: 22

            spacing: 10

            Item {
                Layout.fillWidth: true
            }

            LgBtn {
                text: "确定"

                onClicked: root.accept()
            }
        }
    }
}
```

### 改了什么 / 接口保持

- 主窗调整为 **1360×880**，左侧连续参数分区，右侧按源数据、容量规划、推荐配置排列。
- 保留三个分析页签、全部计算参数、模式 A/B/C、负荷模拟及光伏返送工作流。
- 推荐配置采用 22 px 半粗体可复制指标，保留后端数值精度及可搬电量等附加字段。
- `scale.text` 仅做展示解析，无法识别时完整回退原文，不自行重算工程结果。
- 增加无数据、数据不足、参数已修改、局部计算进度及计算异常提示。
- `bridge.message(title, text)` 改用 `Connections` 接收，不再作为字符串属性读取。
- 四个文件的根类型、`required property var bridge`、`selected`、原有按钮文案及关闭流程保持。
- 地区及策略管理接口未提供，因此采用只读上下文与配置提示，不引入无效下拉框或虚构调用。
- 计算沿用已有同步接口；真正的异步进度和结构化失败状态仍需后端支持。
- 未新增外部 QML 文件、Python 接口或第三方依赖；尚未在实际 PySide6 工程中执行加载及 e2e 测试。