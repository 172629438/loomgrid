import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"
import "mapping_dialog_parts"

RunPanelWindow {
    id: root

    readonly property var v: api.state

    title: qsTr("配置字段映射 - ")
           + (v.filename || "") + " [" + (v.sheet || "") + "]"

    minimumWidth: 950
    minimumHeight: 560
    defaultWidth: 1200
    defaultHeight: 800

    // ---------------------------------------------------------------------
    // 布局与数据
    // ---------------------------------------------------------------------

    readonly property int settingsWidth: 320
    readonly property int tableMinimumWidth: 520
    readonly property int tabHeight: 38
    readonly property int controlHeight: 32
    readonly property int foldHeight: 36
    readonly property int tableRowHeight: 38

    readonly property var encodings: [
        "auto", "utf-8", "utf-8-sig",
        "gb18030", "gbk", "gb2312", "latin1"
    ]

    readonly property var delimiterValues: [",", ";", "\t", "|", " "]
    readonly property var delimiterNames: [",", ";", qsTr("制表符"), "|", qsTr("空格")]

    readonly property var columnNames: v.columns || []
    readonly property var optionalColumnNames: v.optionalColumns || []
    readonly property var selectedLoads: v.loads || []
    readonly property var fieldErrors: v.errors || ({})
    readonly property var mappingWarnings: v.warnings || []

    readonly property bool busy: !!v.busy
    readonly property bool ready: !!v.ready && !busy
    readonly property bool multiLoad: !!v.multi

    readonly property bool wideFormat:
        v.format === "wide" || v.format === "wide_transposed"

    readonly property bool transposedFormat:
        wideFormat
        && (v.format === "wide_transposed" || !!v.transposed)

    readonly property bool accumulatedFormat:
        v.format === "accumulated"

    readonly property string loadFieldName:
        accumulatedFormat ? qsTr("累积电度列") : qsTr("负荷列")

    readonly property int selectedLoadCount:
        multiLoad
        ? selectedLoads.length
        : (v.load && columnNames.indexOf(v.load) >= 0 ? 1 : 0)

    readonly property var loadSummary: buildLoadSummary()
    readonly property var conflictColumns: buildConflictColumns()
    readonly property var validationMessages: buildValidationMessages()

    readonly property bool hasValidationError:
        validationMessages.some(function(message) {
            return message.level === "error"
        })

    readonly property bool hasValidationWarning:
        validationMessages.some(function(message) {
            return message.level === "warning"
        })

    readonly property var visibleColumnIndexes:
        buildVisibleColumnIndexes()

    property bool advancedExpanded: false
    property bool selectedLoadsOnly: false
    property string columnFilter: ""

    // ---------------------------------------------------------------------
    // 状态与显示辅助函数
    // ---------------------------------------------------------------------

    function indexOfValue(values, value) {
        return values ? values.indexOf(value) : -1
    }

    function asText(value) {
        if (value === undefined || value === null)
            return ""

        return String(value)
    }

    function hasColumn(value) {
        return value !== undefined
                && value !== null
                && value !== ""
                && columnNames.indexOf(value) >= 0
    }

    function isLoadColumn(name) {
        if (name === undefined || name === null || name === "")
            return false

        return multiLoad
                ? selectedLoads.indexOf(name) >= 0
                : v.load === name
    }

    function fieldLabel(field) {
        switch (field) {
        case "date":
            return qsTr("日期列")
        case "time":
            return qsTr("时间列")
        case "asset":
            return qsTr("资产列")
        case "load":
            return loadFieldName
        default:
            return field
        }
    }

    function selectedFieldText(field) {
        if (field === "load" && multiLoad)
            return loadSummary.text

        return asText(v[field])
    }

    function fieldPreview(field) {
        switch (field) {
        case "date":
            return asText(v.datePreview)
        case "time":
            return asText(v.timePreview)
        case "asset":
            return asText(v.assetPreview)
        case "load":
            return asText(v.loadPreview)
        default:
            return ""
        }
    }

    function fieldErrorText(field) {
        const value = fieldErrors[field]

        if (!value)
            return ""

        if (typeof value === "string" && value.length > 0)
            return value

        const selected = selectedFieldText(field)

        if (selected.length > 0)
            return qsTr("请检查“") + selected + qsTr("”的映射。")

        return qsTr("请检查此字段的映射。")
    }

    function columnRoles(name) {
        const roles = []

        if (!name)
            return roles

        if (v.date === name)
            roles.push(qsTr("日期列"))

        if (v.timeEnabled && v.time === name)
            roles.push(qsTr("时间列"))

        if (v.asset === name)
            roles.push(qsTr("资产列"))

        if (isLoadColumn(name))
            roles.push(loadFieldName)

        return roles
    }

    function buildConflictColumns() {
        const result = []
        const candidates = [
            v.date || "",
            v.timeEnabled ? (v.time || "") : "",
            v.asset || ""
        ]

        for (let i = 0; i < candidates.length; ++i) {
            const name = candidates[i]

            if (!hasColumn(name))
                continue

            if (candidates.indexOf(name) !== i)
                continue

            const roles = columnRoles(name)

            if (roles.length > 1) {
                result.push({
                    "name": name,
                    "roles": roles
                })
            }
        }

        return result
    }

    function isConflictColumn(name) {
        for (let i = 0; i < conflictColumns.length; ++i) {
            if (conflictColumns[i].name === name)
                return true
        }

        return false
    }

    function buildVisibleColumnIndexes() {
        const result = []
        const query = columnFilter.trim().toLowerCase()

        for (let i = 0; i < columnNames.length; ++i) {
            const name = columnNames[i]

            if (selectedLoadsOnly && !isLoadColumn(name))
                continue

            if (query.length > 0
                    && asText(name).toLowerCase().indexOf(query) < 0)
                continue

            result.push(i)
        }

        return result
    }

    // 仅用于展示严格符合 HH:mm 或 HH:mm:00 的列名。
    // 不参与导入、时间解析或后端格式判断。
    function timeLabelMinutes(name) {
        const match = /^([01]\d|2[0-3]):([0-5]\d)(?::00)?$/
                      .exec(asText(name).trim())

        if (!match)
            return -1

        return Number(match[1]) * 60 + Number(match[2])
    }

    function buildLoadSummary() {
        const result = {
            "text": "",
            "intervalText": "",
            "continuous": false,
            "count": 0
        }

        if (!multiLoad) {
            if (hasColumn(v.load)) {
                result.text = asText(v.load)
                result.count = 1
                result.continuous = true
            }

            return result
        }

        const count = selectedLoads.length
        result.count = count

        if (count === 0)
            return result

        const positions = []

        for (let i = 0; i < columnNames.length; ++i) {
            if (selectedLoads.indexOf(columnNames[i]) >= 0)
                positions.push(i)
        }

        // 选中值与当前列名不完全一致时，不推断范围。
        if (positions.length !== count) {
            result.text = qsTr("已选择 ") + count + qsTr(" 列，请核对当前列名")
            return result
        }

        if (count === 1) {
            result.text = asText(columnNames[positions[0]]) + qsTr("，共 1 列")
            result.continuous = true
            return result
        }

        let continuous = true

        for (let j = 1; j < positions.length; ++j) {
            if (positions[j] !== positions[j - 1] + 1) {
                continuous = false
                break
            }
        }

        result.continuous = continuous

        if (!continuous) {
            result.text = qsTr("已选择 ") + count + qsTr(" 列（非连续）")
            return result
        }

        const first = columnNames[positions[0]]
        const last = columnNames[positions[positions.length - 1]]

        result.text = asText(first) + "–" + asText(last)
                      + qsTr("，共 ") + count + qsTr(" 列")

        // 仅在普通宽表、连续范围、至少三个时间点且间距完全一致时，
        // 展示从列名核对得到的间隔，不写回后端。
        if (!wideFormat || transposedFormat || count < 3)
            return result

        let previous = timeLabelMinutes(first)
        let interval = -1

        if (previous < 0)
            return result

        for (let k = 1; k < positions.length; ++k) {
            const current = timeLabelMinutes(columnNames[positions[k]])

            if (current < 0 || current <= previous)
                return result

            const delta = current - previous

            if (interval < 0)
                interval = delta
            else if (interval !== delta)
                return result

            previous = current
        }

        if (interval > 0)
            result.intervalText = qsTr("采样间隔：") + interval + qsTr(" 分钟（按列名）")

        return result
    }

    function buildValidationMessages() {
        const result = []
        const fields = ["date", "time", "asset", "load"]

        for (let i = 0; i < fields.length; ++i) {
            const field = fields[i]

            if (!fieldErrors[field])
                continue

            result.push({
                "level": "error",
                "text": fieldLabel(field) + "：" + fieldErrorText(field)
            })
        }

        for (let j = 0; j < conflictColumns.length; ++j) {
            const conflict = conflictColumns[j]

            let message = qsTr("列“") + conflict.name + qsTr("”同时用于")
                          + conflict.roles.join("、") + qsTr("，请核对映射。")

            if (isLoadColumn(conflict.name)
                    && multiLoad
                    && loadSummary.text.length > 0) {
                message += qsTr(" 当前") + loadFieldName + "："
                           + loadSummary.text + "。"
            }

            // 本地交叉检查仅作提示，不替代后端校验。
            result.push({
                "level": "warning",
                "text": message
            })
        }

        if (v.sampleError) {
            result.push({
                "level": "warning",
                "text": qsTr("样本读取失败，智能识别已降级。")
                        + qsTr("仍可手动配置字段，或在高级设置中刷新列名。")
            })
        }

        for (let k = 0; k < mappingWarnings.length; ++k) {
            const warningText = asText(mappingWarnings[k])

            if (warningText.length > 0) {
                result.push({
                    "level": "warning",
                    "text": warningText
                })
            }
        }

        if (v.confidence) {
            result.push({
                "level": mappingWarnings.length > 0 ? "warning" : "info",
                "text": asText(v.confidence)
            })
        }

        if (v.status) {
            result.push({
                "level": "normal",
                "text": asText(v.status)
            })
        }

        if (result.length === 0) {
            let message = ""

            if (busy) {
                message = qsTr("正在读取数据，请稍候。")
            } else if (columnNames.length === 0) {
                message = qsTr("尚未读取到列名。请检查标题行及文件设置，")
                          + qsTr("然后刷新列名。")
            } else {
                message = qsTr("请核对字段映射和数据样例，确认时将执行校验。")
            }

            result.push({
                "level": "normal",
                "text": message
            })
        }

        return result
    }

    // ---------------------------------------------------------------------
    // 用户操作
    // ---------------------------------------------------------------------

    function selectWideFormat(transpose) {
        if (busy)
            return

        // 保持原有的宽表 + 转置标志接口，不向后端传入新格式值。
        if (!wideFormat)
            api.setFormat("wide")

        if (transpose) {
            if (!transposedFormat)
                api.setTranspose(true)
        } else {
            if (transposedFormat || !!v.transposed)
                api.setTranspose(false)
        }
    }

    function openSample(visual) {
        if (!v.hasSample) {
            inform(qsTr("提示"), qsTr("请先加载数据后再使用数据预览或可视化选列。"))
            return
        }

        sampleDialog.begin(visual)
    }

    function openRangeSelection() {
        mappingTabs.currentIndex = 0
        selectedLoadsOnly = false
        columnFilter = ""
        openSample(true)
    }

    function showSelectedLoads() {
        mappingTabs.currentIndex = 0
        columnFilter = ""
        selectedLoadsOnly = true
        fieldsTable.positionViewAtBeginning()
    }

    function resetTableFilter() {
        columnFilter = ""
        selectedLoadsOnly = false
        fieldsTable.positionViewAtBeginning()
    }

    // ---------------------------------------------------------------------
    // RunPanelWindow 生命周期
    // ---------------------------------------------------------------------

    onStarting: {
        advancedExpanded = false
        selectedLoadsOnly = false
        columnFilter = ""

        mappingTabs.currentIndex = 0

        settingsScroll.contentItem.contentY = 0
        previewScroll.contentItem.contentY = 0
        validationScroll.contentItem.contentY = 0

        fieldsTable.positionViewAtBeginning()
    }

    onStopping: {
        readError.close()
        sampleDialog.close()
    }

    onNoticeAcknowledged: api.acknowledge()

    Connections {
        target: root.api

        function onReadFailed(message) {
            readErrorLabel.text = message
            readError.open()
        }

        function onMappingWarning(message) {
            root.inform(qsTr("列名不匹配"), message)
        }
    }

    // ---------------------------------------------------------------------
    // 本页基础控件
    // ---------------------------------------------------------------------











    // ---------------------------------------------------------------------
    // 字段映射矩阵
    //
    // 每一行对应一个原始列，日期 / 时间 / 资产为单列映射；
    // 负荷列依据后端 multi 状态切换单选或多选。
    // 不维护独立映射副本，所有选中状态均从 api.state 读取。
    // ---------------------------------------------------------------------



    // ---------------------------------------------------------------------
    // 数据预览页：使用现有字段样例。
    // 完整原始数据仍交给 MappingSampleDialog 展示。
    // ---------------------------------------------------------------------


    // ---------------------------------------------------------------------
    // 主布局
    // ---------------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16

        spacing: 10

        // 文件上下文
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: 38

            spacing: 12

            Label {
                text: qsTr("配置字段映射")

                color: root.ink
                font.bold: true
                font.pixelSize: root.bodySize + 5
                textFormat: Text.PlainText
            }

            Rectangle {
                Layout.preferredWidth: 1
                Layout.preferredHeight: 20

                color: root.line
            }

            ValueLabel {
                host: root
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: qsTr("文件：") + (root.v.filename || "")
                      + qsTr("    工作表：") + (root.v.sheet || "")

                color: root.muted
                elide: Text.ElideMiddle
            }

            Rectangle {
                implicitWidth: structureLabel.implicitWidth + 20
                implicitHeight: 26

                radius: 6
                color: root.raised
                border.color: root.line

                Label {
                    id: structureLabel

                    anchors.centerIn: parent

                    text: root.v.multiSheet
                          ? qsTr("多工作表")
                          : qsTr("单工作表")

                    color: root.muted
                    font.pixelSize: root.smallSize
                    textFormat: Text.PlainText
                }
            }

            BusyIndicator {
                implicitWidth: 26
                implicitHeight: 26

                running: root.busy
                visible: running
            }
        }

        // 左侧设置 + 右侧工作区
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 0

            spacing: 12

            // =============================================================
            // 左侧设置区：固定 320，独立滚动
            // =============================================================

            PanelCard {
                host: root
                Layout.preferredWidth: root.settingsWidth
                Layout.minimumWidth: root.settingsWidth
                Layout.maximumWidth: root.settingsWidth

                Layout.fillHeight: true
                Layout.minimumHeight: 0

                ScrollView {
                    id: settingsScroll

                    anchors.fill: parent
                    anchors.margins: 1

                    clip: true

                    contentWidth: availableWidth
                    contentHeight: settingsContent.implicitHeight + 28

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ScrollBar.vertical.policy: ScrollBar.AsNeeded

                    ColumnLayout {
                        id: settingsContent

                        x: 14
                        y: 14

                        width: Math.max(
                            0,
                            settingsScroll.availableWidth - 30
                        )

                        spacing: 12

                        // -------------------------------------------------
                        // 数据格式
                        // -------------------------------------------------

                        ColumnLayout {
                            Layout.fillWidth: true

                            spacing: 4
                            enabled: !root.busy

                            SectionHeading {
                                host: root
                                text: qsTr("数据格式")
                                Layout.bottomMargin: 2
                            }

                            ButtonGroup {
                                id: formatGroup
                                exclusive: true
                            }

                            FormatChoice {
                                host: root
                                text: qsTr("长表（单列负荷）")

                                ButtonGroup.group: formatGroup

                                checked: root.v.format === "long"

                                onClicked: root.api.setFormat("long")
                            }

                            FormatChoice {
                                host: root
                                text: qsTr("宽表（多列时间点负荷）")

                                ButtonGroup.group: formatGroup

                                checked: root.wideFormat
                                         && !root.transposedFormat

                                onClicked: root.selectWideFormat(false)
                            }

                            FormatChoice {
                                host: root
                                text: qsTr("转置（日期列为列头、时间列为行头）")

                                ButtonGroup.group: formatGroup

                                checked: root.transposedFormat

                                onClicked: root.selectWideFormat(true)
                            }

                            FormatChoice {
                                host: root
                                text: qsTr("正向有功示数表（自动差分计算功率）")

                                ButtonGroup.group: formatGroup

                                checked: root.accumulatedFormat

                                onClicked: {
                                    root.api.setFormat("accumulated")
                                }
                            }

                            Rectangle {
                                visible: root.transposedFormat
                                         || root.accumulatedFormat

                                Layout.fillWidth: true
                                Layout.topMargin: 4

                                implicitHeight: formatHint.implicitHeight + 16

                                radius: Math.max(4, root.radius - 2)
                                color: root.accentWash

                                Label {
                                    id: formatHint

                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.top: parent.top
                                    anchors.margins: 8

                                    color: root.ink
                                    font.pixelSize: root.smallSize

                                    textFormat: Text.PlainText
                                    wrapMode: Text.WrapAnywhere

                                    text: {
                                        if (root.transposedFormat) {
                                            const direction =
                                                qsTr("转置宽表：第一行为日期列头，")
                                                + qsTr("时间点按行排列。请选择时间列。")

                                            return root.v.transposePreview
                                                    ? direction + "\n"
                                                      + root.v.transposePreview
                                                    : direction
                                        }

                                        if (root.accumulatedFormat) {
                                            return qsTr("程序将对每个选中的列按日期分组、")
                                                    + qsTr("按时间顺序差分，自动计算平均功率。")
                                                    + qsTr("请勾选所有累积电度列，并核对数据样例。")
                                        }

                                        return ""
                                    }
                                }
                            }
                        }

                        Divider { host: root }

                        // -------------------------------------------------
                        // 字段映射
                        // -------------------------------------------------

                        ColumnLayout {
                            Layout.fillWidth: true

                            spacing: 8

                            SectionHeading {
                                host: root
                                text: qsTr("字段映射")
                            }

                            FieldRow {
                                host: root
                                labelText: qsTr("日期列")
                                field: "date"

                                selectedValue: root.v.date || ""
                            }

                            FieldRow {
                                host: root
                                labelText: root.transposedFormat
                                           ? qsTr("时间列（必填）")
                                           : qsTr("时间列（可选）")

                                field: "time"
                                optional: true

                                available: !!root.v.timeEnabled
                                selectedValue: root.v.time || ""

                                helpText: root.transposedFormat
                                          ? qsTr("转置宽表：请选择包含时间点的列。")
                                          : qsTr("宽表或示数表时无需选择时间列，")
                                            + qsTr("时间点将从列名自动识别。")
                            }

                            FieldRow {
                                host: root
                                labelText: qsTr("资产列（可选）")
                                field: "asset"
                                optional: true

                                selectedValue: root.v.asset || ""
                            }

                            FieldRow {
                                host: root
                                visible: !root.multiLoad

                                labelText: qsTr("负荷列")
                                field: "load"

                                selectedValue: root.v.load || ""
                            }

                            RowLayout {
                                visible: root.multiLoad

                                Layout.fillWidth: true
                                spacing: 8

                                Label {
                                    Layout.preferredWidth: 94
                                    Layout.minimumWidth: 94

                                    text: root.loadFieldName

                                    color: root.fieldErrors.load
                                           ? root.danger
                                           : root.ink

                                    textFormat: Text.PlainText
                                }

                                ActionButton {
                                    host: root
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: qsTr("已选择 ")
                                          + root.selectedLoadCount
                                          + qsTr(" 列")

                                    enabled: !root.busy
                                             && root.selectedLoadCount > 0

                                    onClicked: root.showSelectedLoads()

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 400
                                    ToolTip.text: qsTr("在右侧字段映射表中仅查看已选择的列。")
                                }
                            }

                            HintLabel {
                                host: root
                                visible: root.multiLoad
                                         && !!root.fieldErrors.load

                                color: root.danger
                                text: root.fieldErrorText("load")
                            }

                            HintLabel {
                                host: root
                                visible: root.multiLoad
                                         && !root.fieldErrors.load

                                text: qsTr("可在右侧字段映射表中逐列勾选，")
                                      + qsTr("也可通过下方入口划定范围。")
                            }
                        }

                        Divider { host: root }

                        // -------------------------------------------------
                        // 负荷范围
                        // -------------------------------------------------

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            SectionHeading {
                                host: root
                                text: qsTr("负荷范围")
                            }

                            HintLabel {
                                host: root
                                visible: root.loadSummary.text.length > 0

                                text: root.loadFieldName + "："
                                      + root.loadSummary.text

                                color: root.fieldErrors.load
                                       ? root.danger
                                       : root.ink
                            }

                            HintLabel {
                                host: root
                                visible: root.loadSummary.intervalText.length > 0

                                text: root.loadSummary.intervalText
                            }

                            ActionButton {
                                host: root
                                Layout.fillWidth: true
                                Layout.preferredHeight: 32

                                text: root.v.wideDetected
                                      ? qsTr("划定负荷范围")
                                      : qsTr("可视化选列")

                                enabled: root.ready

                                onClicked: root.openRangeSelection()

                                ToolTip.visible: hovered
                                ToolTip.delay: 450
                                ToolTip.text: qsTr("从原始数据样例中选择字段或负荷范围。")
                            }
                        }

                        Divider { host: root }

                        // -------------------------------------------------
                        // 高级设置：36 高折叠头，不单独占用卡片
                        // -------------------------------------------------

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Button {
                                Accessible.name: String(text || "").replace(/&/g, "")
                                id: advancedHeader

                                Layout.fillWidth: true
                                Layout.preferredHeight: root.foldHeight

                                implicitHeight: root.foldHeight

                                leftPadding: 8
                                rightPadding: 8
                                topPadding: 0
                                bottomPadding: 0

                                hoverEnabled: true

                                text: qsTr("高级设置")

                                onClicked: {
                                    root.advancedExpanded =
                                            !root.advancedExpanded
                                }

                                contentItem: RowLayout {
                                    spacing: 8

                                    Label {
                                        Layout.fillWidth: true

                                        text: advancedHeader.text

                                        color: root.ink
                                        font.bold: true
                                        font.pixelSize: root.bodySize + 1
                                        textFormat: Text.PlainText

                                        verticalAlignment: Text.AlignVCenter
                                    }

                                    Label {
                                        text: root.advancedExpanded
                                              ? qsTr("收起")
                                              : qsTr("展开")

                                        color: root.muted
                                        font.pixelSize: root.smallSize
                                        textFormat: Text.PlainText

                                        verticalAlignment: Text.AlignVCenter
                                    }

                                    Item {
                                        Layout.preferredWidth: 14
                                        Layout.preferredHeight: 14

                                        Rectangle {
                                            anchors.centerIn: parent

                                            width: 10
                                            height: 1

                                            color: root.muted
                                        }

                                        Rectangle {
                                            anchors.centerIn: parent

                                            visible: !root.advancedExpanded

                                            width: 1
                                            height: 10

                                            color: root.muted
                                        }
                                    }
                                }

                                background: Rectangle {
                                    radius: Math.max(4, root.radius - 2)

                                    color: advancedHeader.down
                                           ? root.accentWash
                                           : advancedHeader.hovered
                                             ? root.raised
                                             : "transparent"

                                    border.width: advancedHeader.visualFocus
                                                  ? 1 : 0
                                    border.color: root.accent
                                }
                            }

                            ColumnLayout {
                                visible: root.advancedExpanded

                                Layout.fillWidth: true
                                spacing: 8

                                enabled: !root.busy

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 8

                                    Label {
                                        Layout.preferredWidth: 76

                                        text: qsTr("标题行")
                                        color: root.ink
                                    }

                                    LgSpin {
                                        Accessible.name: qsTr("标题行")
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        implicitHeight: root.controlHeight

                                        from: 1
                                        to: 20

                                        editable: true
                                        value: (root.v.header || 0) + 1

                                        onValueModified: {
                                            root.api.setOption(
                                                "header",
                                                value - 1
                                            )
                                        }
                                    }
                                }

                                RowLayout {
                                    visible: !!root.v.isCsv

                                    Layout.fillWidth: true
                                    spacing: 8

                                    Label {
                                        Layout.preferredWidth: 76

                                        text: qsTr("编码")
                                        color: root.ink
                                    }

                                    FieldCombo {
                                        host: root
                                        model: root.encodings

                                        currentIndex: root.encodings.indexOf(
                                            root.v.encoding
                                        )

                                        onActivated: function(index) {
                                            root.api.setOption(
                                                "encoding",
                                                root.encodings[index]
                                            )
                                        }
                                    }
                                }

                                RowLayout {
                                    visible: !!root.v.isCsv

                                    Layout.fillWidth: true
                                    spacing: 8

                                    Label {
                                        Layout.preferredWidth: 76

                                        text: qsTr("分隔符")
                                        color: root.ink
                                    }

                                    FieldCombo {
                                        host: root
                                        model: root.delimiterNames

                                        currentIndex:
                                            root.delimiterValues.indexOf(
                                                root.v.delimiter
                                            )

                                        onActivated: function(index) {
                                            root.api.setOption(
                                                "delimiter",
                                                root.delimiterValues[index]
                                            )
                                        }
                                    }
                                }

                                ActionButton {
                                    host: root
                                    Layout.fillWidth: true

                                    text: qsTr("刷新列名")

                                    onClicked: {
                                        root.resetTableFilter()
                                        mappingTabs.currentIndex = 0
                                        root.api.refresh()
                                    }
                                }

                                HintLabel {
                                    host: root
                                    visible: !!root.v.status

                                    text: root.v.status || ""
                                    color: root.accent
                                }
                            }
                        }
                    }
                }
            }

            // =============================================================
            // 右侧工作区：字段映射表 / 数据预览 / 校验结果
            // =============================================================

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: root.tableMinimumWidth

                Layout.fillHeight: true
                Layout.minimumHeight: 0

                spacing: 10

                PanelCard {
                    host: root
                    id: workspaceCard

                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Layout.minimumHeight: 180

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 1

                        spacing: 0

                        // -------------------------------------------------
                        // 页签栏
                        // -------------------------------------------------

                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: root.tabHeight

                            Layout.leftMargin: 8
                            Layout.rightMargin: 14

                            spacing: 10

                            TabBar {
                                id: mappingTabs

                                Layout.preferredWidth: 236
                                Layout.preferredHeight: root.tabHeight

                                implicitHeight: root.tabHeight

                                padding: 0
                                spacing: 2

                                currentIndex: 0

                                background: Rectangle {
                                    color: "transparent"
                                }

                                MappingTab {
                                    host: root
                                    text: qsTr("字段映射表")

                                    width: 118
                                    height: root.tabHeight
                                }

                                MappingTab {
                                    host: root
                                    text: qsTr("数据预览")

                                    width: 116
                                    height: root.tabHeight

                                    enabled: root.ready

                                    // 保留原有“数据预览”一键打开完整样例的行为。
                                    // 关闭样例弹窗后，当前页仍可核对字段样例。
                                    onClicked: root.openSample(false)
                                }
                            }

                            Item {
                                Layout.fillWidth: true
                            }

                            Label {
                                visible: root.columnNames.length > 0

                                text: qsTr("已识别 ")
                                      + root.columnNames.length
                                      + qsTr(" 列")

                                color: root.accent
                                font.bold: true
                                textFormat: Text.PlainText
                            }

                            Label {
                                visible: root.columnNames.length === 0

                                text: root.busy
                                      ? qsTr("正在读取列名")
                                      : qsTr("尚未读取列名")

                                color: root.muted
                                font.pixelSize: root.smallSize
                                textFormat: Text.PlainText
                            }
                        }

                        Divider { host: root }

                        // -------------------------------------------------
                        // 当前映射摘要：只展示已有信息
                        // -------------------------------------------------

                        Rectangle {
                            visible: root.hasColumn(root.v.date)
                                     || root.loadSummary.text.length > 0
                                     || root.loadSummary.intervalText.length > 0

                            Layout.fillWidth: true
                            Layout.preferredHeight: 40

                            color: root.raised

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 14

                                spacing: 14

                                ValueLabel {
                                    host: root
                                    visible: root.hasColumn(root.v.date)

                                    Layout.maximumWidth:
                                        Math.max(100, workspaceCard.width * 0.28)

                                    Layout.minimumWidth: 0

                                    text: qsTr("日期列：") + (root.v.date || "")

                                    font.pixelSize: root.smallSize
                                    color: root.fieldErrors.date
                                           ? root.danger
                                           : root.ink
                                }

                                ValueLabel {
                                    host: root
                                    visible: root.loadSummary.text.length > 0

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: root.loadFieldName + "："
                                          + root.loadSummary.text

                                    font.pixelSize: root.smallSize

                                    color: root.fieldErrors.load
                                           ? root.danger
                                           : root.ink
                                }

                                Item {
                                    visible: root.loadSummary.text.length === 0
                                    Layout.fillWidth: true
                                }

                                ValueLabel {
                                    host: root
                                    visible:
                                        root.loadSummary.intervalText.length > 0

                                    Layout.maximumWidth:
                                        Math.max(145, workspaceCard.width * 0.30)

                                    Layout.minimumWidth: 0

                                    text: root.loadSummary.intervalText

                                    font.pixelSize: root.smallSize
                                    color: root.muted
                                }
                            }
                        }

                        // -------------------------------------------------
                        // 工作区内容
                        // -------------------------------------------------

                        StackLayout {
                            id: workspaceStack

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumWidth: 0
                            Layout.minimumHeight: 0

                            currentIndex: mappingTabs.currentIndex
                            opacity: 1

                            onCurrentIndexChanged: {
                                if (!theme.motionOn) {
                                    opacity = 1
                                    return
                                }
                                workspaceReveal.restart()
                            }

                            NumberAnimation {
                                id: workspaceReveal
                                target: workspaceStack
                                property: "opacity"
                                from: 0.35
                                to: 1
                                duration: theme.motionOn ? (theme.motionState || theme.dur2) : 0
                                easing.type: Easing.OutCubic
                            }

                            // =============================================
                            // 页签 1：可操作字段映射表
                            // =============================================

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumWidth: 0
                                Layout.minimumHeight: 0

                                spacing: 0

                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 48

                                    Layout.leftMargin: 12
                                    Layout.rightMargin: 12

                                    spacing: 10

                                    LgTextField {
                                        id: columnSearch

                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 100
                                        Layout.maximumWidth: 310

                                        implicitHeight: root.controlHeight

                                        placeholderText: qsTr("搜索原始列名")

                                        text: root.columnFilter

                                        selectByMouse: true
                                        enabled: !root.busy

                                        leftPadding: 10
                                        rightPadding: 30

                                        onTextEdited: {
                                            root.columnFilter = text
                                            fieldsTable.positionViewAtBeginning()
                                        }

                                        background: Rectangle {
                                            radius: Math.max(
                                                4,
                                                root.radius - 2
                                            )

                                            color: root.card

                                            border.width:
                                                columnSearch.activeFocus ? 2 : 1

                                            border.color:
                                                columnSearch.activeFocus
                                                ? root.accent
                                                : root.line
                                        }

                                        ToolButton {
                                            anchors.right: parent.right
                                            anchors.rightMargin: 2
                                            anchors.verticalCenter:
                                                parent.verticalCenter

                                            visible: columnSearch.text.length > 0

                                            width: 26
                                            height: 26
                                            padding: 0

                                            text: "×"

                                            Accessible.name: qsTr("清空搜索")

                                            onClicked: {
                                                root.columnFilter = ""
                                                columnSearch.forceActiveFocus()
                                                fieldsTable.positionViewAtBeginning()
                                            }

                                            contentItem: Label {
                                                text: "×"

                                                color: root.muted
                                                font.pixelSize:
                                                    root.bodySize + 2

                                                horizontalAlignment:
                                                    Text.AlignHCenter

                                                verticalAlignment:
                                                    Text.AlignVCenter
                                            }

                                            background: Rectangle {
                                                radius: 4

                                                color: parent.hovered
                                                       ? root.raised
                                                       : "transparent"
                                            }
                                        }
                                    }

                                    LgCheck {
                                        id: selectedFilter

                                        implicitHeight: root.controlHeight

                                        text: qsTr("仅看已选负荷")

                                        checked: root.selectedLoadsOnly
                                        enabled: !root.busy

                                        onClicked: {
                                            root.selectedLoadsOnly = checked
                                            fieldsTable.positionViewAtBeginning()
                                        }
                                    }

                                    Item {
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0
                                    }

                                    Label {
                                        text: qsTr("显示 ")
                                              + root.visibleColumnIndexes.length
                                              + " / "
                                              + root.columnNames.length
                                              + qsTr(" 列")

                                        color: root.muted
                                        font.pixelSize: root.smallSize
                                        textFormat: Text.PlainText
                                    }
                                }

                                Divider { host: root }

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 36

                                    color: root.raised

                                    MatrixLine {
                                        fieldsTableRef: fieldsTable


                                        host: root
                                        anchors.fill: parent
                                        anchors.leftMargin: 4
                                        anchors.rightMargin: 16

                                        headerLine: true
                                    }
                                }

                                Divider { host: root }

                                Item {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.minimumHeight: 0

                                    ListView {
                                        id: fieldsTable

                                        anchors.fill: parent

                                        clip: true

                                        model: root.visibleColumnIndexes.length

                                        boundsBehavior: Flickable.StopAtBounds
                                        flickableDirection:
                                            Flickable.VerticalFlick

                                        reuseItems: true

                                        ScrollBar.vertical: ScrollBar {
                                            policy: ScrollBar.AsNeeded
                                        }

                                        delegate: Rectangle {
                                            id: tableRow

                                            required property int index

                                            readonly property int sourceIndex:
                                                index >= 0
                                                && index
                                                   < root.visibleColumnIndexes.length
                                                ? root.visibleColumnIndexes[index]
                                                : -1

                                            readonly property string columnName:
                                                sourceIndex >= 0
                                                && sourceIndex
                                                   < root.columnNames.length
                                                ? root.asText(
                                                      root.columnNames[sourceIndex]
                                                  )
                                                : ""

                                            readonly property bool selected:
                                                root.isLoadColumn(columnName)

                                            readonly property bool conflict:
                                                root.isConflictColumn(columnName)

                                            width: ListView.view.width
                                            height: root.tableRowHeight

                                            color: {
                                                if (conflict)
                                                    return root.warningWash

                                                if (rowHover.hovered)
                                                    return root.accentWash

                                                if (selected) {
                                                    return Qt.rgba(
                                                        root.accent.r,
                                                        root.accent.g,
                                                        root.accent.b,
                                                        0.055
                                                    )
                                                }

                                                return root.card
                                            }

                                            HoverHandler {
                                                id: rowHover
                                            }

                                            MatrixLine {
                                                fieldsTableRef: fieldsTable


                                                host: root
                                                anchors.fill: parent
                                                anchors.leftMargin: 4
                                                anchors.rightMargin: 16

                                                sourceIndex:
                                                    tableRow.sourceIndex
                                            }

                                            Rectangle {
                                                anchors.left: parent.left
                                                anchors.right: parent.right
                                                anchors.bottom: parent.bottom

                                                anchors.leftMargin: 8
                                                anchors.rightMargin: 12

                                                height: 1
                                                color: root.line
                                                opacity: 0.65
                                            }
                                        }
                                    }

                                    ColumnLayout {
                                        anchors.centerIn: parent

                                        width: Math.max(
                                            0,
                                            Math.min(380, parent.width - 40)
                                        )

                                        visible: !root.busy
                                                 && fieldsTable.count === 0

                                        spacing: 10

                                        Label {
                                            Layout.fillWidth: true

                                            text: {
                                                if (root.columnNames.length === 0)
                                                    return qsTr("暂无可映射的列")

                                                if (root.selectedLoadsOnly
                                                        && root.selectedLoadCount
                                                           === 0)
                                                    return qsTr("尚未选择负荷列")

                                                return qsTr("没有符合筛选条件的列")
                                            }

                                            color: root.ink
                                            font.bold: true
                                            font.pixelSize: root.bodySize + 1

                                            horizontalAlignment:
                                                Text.AlignHCenter
                                            textFormat: Text.PlainText
                                        }

                                        HintLabel {
                                            host: root
                                            text: root.columnNames.length === 0
                                                  ? qsTr("可展开高级设置，检查标题行、")
                                                    + qsTr("编码或分隔符后刷新列名。")
                                                  : qsTr("请修改搜索内容或清除筛选条件。")

                                            horizontalAlignment:
                                                Text.AlignHCenter
                                        }

                                        ActionButton {
                                            host: root
                                            visible: root.columnNames.length > 0

                                            Layout.alignment: Qt.AlignHCenter

                                            text: qsTr("清除筛选")

                                            onClicked: root.resetTableFilter()
                                        }

                                        ActionButton {
                                            host: root
                                            visible:
                                                root.columnNames.length === 0

                                            Layout.alignment: Qt.AlignHCenter

                                            text: qsTr("检查高级设置")

                                            onClicked: {
                                                root.advancedExpanded = true

                                                Qt.callLater(function() {
                                                    const flick =
                                                        settingsScroll.contentItem

                                                    flick.contentY = Math.max(
                                                        0,
                                                        flick.contentHeight
                                                        - flick.height
                                                    )
                                                })
                                            }
                                        }
                                    }
                                }

                                Divider { host: root }

                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 34

                                    Layout.leftMargin: 14
                                    Layout.rightMargin: 14

                                    spacing: 12

                                    ValueLabel {
                                        host: root
                                        Layout.fillWidth: true
                                        Layout.minimumWidth: 0

                                        text: root.multiLoad
                                              ? qsTr("单选指定日期、时间和资产列；")
                                                + qsTr("勾选多个") + root.loadFieldName
                                                + "。"
                                              : qsTr("单选指定各字段对应的原始列。")

                                        color: root.muted
                                        font.pixelSize: root.smallSize
                                    }

                                    Label {
                                        text: qsTr("已选择 ")
                                              + root.selectedLoadCount
                                              + qsTr(" 列")

                                        color: root.fieldErrors.load
                                               ? root.danger
                                               : root.accent

                                        font.pixelSize: root.smallSize
                                        font.bold: true

                                        textFormat: Text.PlainText
                                    }
                                }
                            }

                            // =============================================
                            // 页签 2：数据预览与字段样例
                            // =============================================

                            ColumnLayout {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                Layout.minimumWidth: 0
                                Layout.minimumHeight: 0

                                spacing: 0

                                RowLayout {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: 52

                                    Layout.leftMargin: 14
                                    Layout.rightMargin: 14

                                    spacing: 12

                                    SectionHeading {
                                        host: root
                                        text: qsTr("原始数据预览")
                                    }

                                    ActionButton {
                                        host: root
                                        text: qsTr("查看原始数据")

                                        enabled: root.ready

                                        onClicked: root.openSample(false)
                                    }
                                }

                                Divider { host: root }

                                ScrollView {
                                    id: previewScroll

                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    Layout.minimumHeight: 0

                                    clip: true

                                    contentWidth: availableWidth
                                    contentHeight:
                                        previewContent.implicitHeight + 28

                                    ScrollBar.horizontal.policy:
                                        ScrollBar.AlwaysOff

                                    ScrollBar.vertical.policy:
                                        ScrollBar.AsNeeded

                                    ColumnLayout {
                                        id: previewContent

                                        x: 14
                                        y: 14

                                        width: Math.max(
                                            0,
                                            previewScroll.availableWidth - 30
                                        )

                                        spacing: 10

                                        Rectangle {
                                            visible: !!root.v.sampleError
                                                     || !root.v.hasSample

                                            Layout.fillWidth: true

                                            implicitHeight:
                                                sampleWarning.implicitHeight
                                                + 20

                                            radius: Math.max(
                                                4,
                                                root.radius - 2
                                            )

                                            color: root.warningWash

                                            Label {
                                                id: sampleWarning

                                                anchors.left: parent.left
                                                anchors.right: parent.right
                                                anchors.top: parent.top
                                                anchors.margins: 10

                                                text: root.v.sampleError
                                                      ? qsTr("样本读取失败，智能识别已降级。")
                                                        + qsTr("仍可手动配置字段。")
                                                      : qsTr("当前没有可用的原始数据样例。")

                                                color: root.warning
                                                font.pixelSize: root.smallSize

                                                wrapMode: Text.WrapAnywhere
                                                textFormat: Text.PlainText
                                            }
                                        }

                                        HintLabel {
                                            host: root
                                            visible: root.transposedFormat
                                                     || root.accumulatedFormat

                                            text: root.transposedFormat
                                                  ? qsTr("转置解释：日期位于列头，")
                                                    + qsTr("时间点按行排列。")
                                                  : qsTr("示数表将按已有差分算法计算平均功率。")
                                                    + qsTr("请核对原始累积电度值。")

                                            color: root.accent
                                        }

                                        SectionHeading {
                                            host: root
                                            text: qsTr("当前字段样例")
                                        }

                                        PreviewField {
                                            host: root
                                            fieldName: qsTr("日期列")

                                            columnText: root.v.date || ""
                                            sampleText: root.v.datePreview || ""

                                            invalid: !!root.fieldErrors.date
                                        }

                                        PreviewField {
                                            host: root
                                            visible: !!root.v.timeEnabled
                                                     || !!root.v.timePreview

                                            fieldName: qsTr("时间列")

                                            columnText: root.v.time || ""
                                            sampleText: root.v.timePreview || ""

                                            invalid: !!root.fieldErrors.time
                                        }

                                        PreviewField {
                                            host: root
                                            fieldName: qsTr("资产列")

                                            columnText: root.hasColumn(
                                                root.v.asset
                                            ) ? root.v.asset : ""

                                            sampleText: root.v.assetPreview || ""

                                            invalid: !!root.fieldErrors.asset
                                        }

                                        PreviewField {
                                            host: root
                                            fieldName: root.loadFieldName

                                            columnText: root.multiLoad
                                                        ? root.loadSummary.text
                                                        : (root.v.load || "")

                                            sampleText: root.v.loadPreview || ""

                                            invalid: !!root.fieldErrors.load
                                        }

                                        HintLabel {
                                            host: root
                                            visible: root.multiLoad
                                                     && root.selectedLoadCount > 0

                                            text: qsTr("完整选列可在字段映射表中通过")
                                                  + qsTr("“仅看已选负荷”核对。")
                                                  + qsTr("原始样例请使用“查看原始数据”。")
                                        }

                                        ActionButton {
                                            host: root
                                            visible: root.multiLoad
                                                     && root.selectedLoadCount > 0

                                            Layout.alignment: Qt.AlignLeft

                                            text: qsTr("查看已选列")

                                            enabled: !root.busy

                                            onClicked: root.showSelectedLoads()
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // ---------------------------------------------------------
                // 独立校验结果区：限制高度，不挤占字段表
                // ---------------------------------------------------------

                PanelCard {
                    host: root
                    id: validationCard

                    Layout.fillWidth: true

                    Layout.minimumHeight: 78

                    Layout.preferredHeight: Math.max(
                        78,
                        Math.min(
                            root.height < 680 ? 102 : 148,
                            validationContent.implicitHeight + 48
                        )
                    )

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 12
                        anchors.topMargin: 10
                        anchors.bottomMargin: 8

                        spacing: 6

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10

                            Rectangle {
                                Layout.preferredWidth: 3
                                Layout.preferredHeight: 15

                                radius: 1

                                color: root.hasValidationError
                                       ? root.danger
                                       : root.hasValidationWarning
                                         ? root.warning
                                         : root.accent
                            }

                            SectionHeading {
                                host: root
                                text: qsTr("校验结果")
                            }

                            Label {
                                visible: root.hasValidationError
                                         || root.hasValidationWarning

                                text: root.hasValidationError
                                      ? qsTr("存在待修正字段")
                                      : qsTr("请核对提示")

                                color: root.hasValidationError
                                       ? root.danger
                                       : root.warning

                                font.pixelSize: root.smallSize
                                textFormat: Text.PlainText
                            }
                        }

                        ScrollView {
                            id: validationScroll

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 0

                            clip: true

                            contentWidth: availableWidth
                            contentHeight: validationContent.implicitHeight

                            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                            ScrollBar.vertical.policy: ScrollBar.AsNeeded

                            ColumnLayout {
                                id: validationContent

                                width: Math.max(
                                    0,
                                    validationScroll.availableWidth - 10
                                )

                                spacing: 5

                                Repeater {
                                    model: root.validationMessages

                                    delegate: Label {
                                        required property var modelData

                                        Layout.fillWidth: true

                                        text: modelData.text

                                        color: {
                                            switch (modelData.level) {
                                            case "error":
                                                return root.danger
                                            case "warning":
                                                return root.warning
                                            case "info":
                                                return root.accent
                                            default:
                                                return root.muted
                                            }
                                        }

                                        font.pixelSize: root.smallSize
                                        font.bold:
                                            modelData.level === "error"

                                        wrapMode: Text.WrapAnywhere
                                        textFormat: Text.PlainText
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        // =============================================================
        // 固定底部：配置范围与主操作
        // =============================================================

        PanelCard {
            host: root
            Layout.fillWidth: true

            implicitHeight: footerContent.implicitHeight + 20

            ColumnLayout {
                id: footerContent

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                anchors.leftMargin: 14
                anchors.rightMargin: 14
                anchors.topMargin: 10

                spacing: 8

                // 保留既有测试定位文案。
                RowLayout {
                    Layout.fillWidth: true

                    enabled: !root.busy
                    spacing: 18

                    LgCheck {
                        implicitHeight: 28

                        text: qsTr("保存此配置以便下次自动推荐")
                        checked: !!root.v.save

                        onClicked: {
                            root.api.setOption("save", checked)
                        }

                        ToolTip.visible: hovered
                        ToolTip.delay: 450
                        ToolTip.text: qsTr("保存本次映射，用于以后自动推荐。")
                    }

                    LgCheck {
                        visible: !!root.v.multiSheet

                        implicitHeight: 28

                        text: qsTr("应用到所有工作表")
                        checked: !!root.v.allSheets

                        onClicked: {
                            root.api.setOption("allSheets", checked)
                        }
                    }

                    LgCheck {
                        visible: !!root.v.batchMultiFile

                        implicitHeight: 28

                        text: qsTr("应用到本次所有文件")
                        checked: !!root.v.allFiles

                        onClicked: {
                            root.api.setOption("allFiles", checked)
                        }

                        ToolTip.visible: hovered
                        ToolTip.delay: 450
                        ToolTip.text: qsTr("应用于之后所有相同结构的文件，跳过手动确认")
                    }

                    Item {
                        Layout.fillWidth: true
                    }
                }

                Divider { host: root }

                RowLayout {
                    Layout.fillWidth: true

                    spacing: 8

                    ActionButton {
                        host: root
                        text: qsTr("智能识别")

                        enabled: root.ready

                        onClicked: {
                            root.resetTableFilter()
                            mappingTabs.currentIndex = 0
                            root.api.autoRecognize()
                        }
                    }

                    ActionButton {
                        host: root
                        text: qsTr("上次配置")

                        enabled: root.ready

                        onClicked: {
                            root.resetTableFilter()
                            mappingTabs.currentIndex = 0
                            root.api.lastMapping()
                        }
                    }

                    ActionButton {
                        host: root
                        text: qsTr("撤销上次映射")

                        enabled: root.ready && !!root.v.canUndo

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text: qsTr("恢复到上次自动识别、应用上次配置")
                                      + qsTr("或可视化选列之前的状态。")

                        onClicked: {
                            root.resetTableFilter()
                            mappingTabs.currentIndex = 0
                            root.api.undoAuto()
                        }
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    ActionButton {
                        host: root
                        text: qsTr("跳过此文件")

                        ToolTip.visible: hovered
                        ToolTip.delay: 500
                        ToolTip.text: qsTr("跳过此文件中的所有工作表，继续处理下一个文件。")

                        onClicked: root.api.skip()
                    }

                    ActionButton {
                        host: root
                        text: qsTr("取消全部")

                        destructive: true

                        onClicked: root.api.cancel()
                    }

                    ActionButton {
                        host: root
                        Layout.preferredWidth: 96

                        text: qsTr("确认")

                        highlighted: true
                        enabled: root.ready

                        onClicked: root.api.confirm()
                    }
                }
            }
        }
    }

    // ---------------------------------------------------------------------
    // 既有样例弹窗：继续承担完整原始数据预览及可视化选列
    // ---------------------------------------------------------------------

    MappingSampleDialog {
        id: sampleDialog

        panel: root
        api: root.api
    }

    // ---------------------------------------------------------------------
    // 列名读取失败：保留 retry / skip / cancel 完整路径
    // ---------------------------------------------------------------------

    Dialog {
        enter: LgPopupIn {}
        exit: LgPopupOut {}
        id: readError

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: qsTr("列名读取失败")

        width: Math.min(600, root.width - 80)

        modal: true
        closePolicy: Popup.NoAutoClose

        padding: 18

        background: Rectangle {
            radius: root.radius
            color: root.card
            border.color: root.line
        }

        header: Label {
            text: readError.title

            leftPadding: 18
            rightPadding: 18
            topPadding: 18
            bottomPadding: 4

            color: root.ink
            font.pixelSize: root.bodySize + 3
            font.bold: true

            textFormat: Text.PlainText
        }

        contentItem: ColumnLayout {
            spacing: 16

            Rectangle {
                Layout.fillWidth: true

                implicitHeight: Math.min(
                    Math.max(66, readErrorLabel.implicitHeight + 24),
                    Math.max(100, root.height - 240)
                )

                radius: Math.max(4, root.radius - 2)
                color: root.dangerWash

                ScrollView {
                    id: readErrorScroll

                    anchors.fill: parent
                    anchors.margins: 12

                    clip: true
                    contentWidth: availableWidth

                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ScrollBar.vertical.policy: ScrollBar.AsNeeded

                    Label {
                        id: readErrorLabel

                        width: Math.max(
                            0,
                            readErrorScroll.availableWidth - 8
                        )

                        color: root.ink

                        wrapMode: Text.WrapAnywhere
                        textFormat: Text.PlainText
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Item {
                    Layout.fillWidth: true
                }

                ActionButton {
                    host: root
                    text: qsTr("重试")

                    highlighted: true

                    onClicked: {
                        readError.close()
                        root.api.retry()
                    }
                }

                ActionButton {
                    host: root
                    text: qsTr("跳过此文件")

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: qsTr("跳过此文件中的所有工作表，继续处理下一个文件。")

                    onClicked: {
                        readError.close()
                        root.api.skip()
                    }
                }

                ActionButton {
                    host: root
                    text: qsTr("取消全部")

                    destructive: true

                    onClicked: {
                        readError.close()
                        root.api.cancel()
                    }
                }
            }
        }

        onOpened: {
            readErrorScroll.contentItem.contentY = 0
        }
    }
}
