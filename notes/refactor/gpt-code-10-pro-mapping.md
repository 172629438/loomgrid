### 文件: pro/qml/MappingDialog.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
    id: dlg

    // -----------------------------------------------------------------
    // 后端接口与只读数据源
    // -----------------------------------------------------------------

    property var api: app.mapping

    readonly property var ui: api.ui
    readonly property var form: api.form
    readonly property var page: api.page

    readonly property var cols: page.columns || []
    readonly property var rows: page.rows || []
    readonly property var options: ui.options || ({})
    readonly property var marks: form.marks || ({})
    readonly property var loads: form.load_list || []

    readonly property string fmt: form.format_type || "long"

    readonly property bool multi: fmt !== "long"
    readonly property bool reading: !!ui.busy
    readonly property bool readFailed: !!ui.error

    readonly property bool editable:
        !!ui.ready && !reading && !readFailed

    readonly property bool hasColumns:
        editable && cols.length > 0

    readonly property bool accumulated:
        fmt === "accumulated"
        || (fmt === "long" && !!form.long_acc)

    readonly property int headerRow:
        Number(options.header_row || 0) + 1

    readonly property int sampleCount:
        Number(page.sample_count || 0)

    readonly property var encodings: [
        "auto",
        "utf-8",
        "utf-8-sig",
        "gb18030",
        "gbk",
        "gb2312",
        "latin1"
    ]

    readonly property var delimiters: [
        ",",
        ";",
        "\t",
        "|",
        " "
    ]

    readonly property var delimiterLabels: [
        "逗号 ,",
        "分号 ;",
        "制表符 Tab",
        "竖线 |",
        "空格"
    ]

    readonly property var optionalCols: {
        var result = ["不使用"]

        for (var i = 0; i < cols.length; ++i)
            result.push(String(cols[i]))

        return result
    }

    // 使用独立查找表，避免字段表的每个委托反复扫描负荷列数组。
    readonly property var loadLookup: {
        var result = Object.create(null)

        for (var i = 0; i < loads.length; ++i)
            result[String(loads[i])] = true

        return result
    }

    // 样例按字段名称建立索引，字段表仍以 page.columns 的顺序为准。
    readonly property var rowLookup: {
        var result = Object.create(null)

        for (var i = 0; i < rows.length; ++i) {
            var row = rows[i]

            if (row && row.name !== undefined && row.name !== null)
                result[String(row.name)] = row
        }

        return result
    }

    readonly property int mappedCount: {
        var count = 0

        for (var i = 0; i < cols.length; ++i) {
            if (isMapped(String(cols[i])))
                ++count
        }

        return count
    }

    readonly property int unmappedCount:
        Math.max(0, cols.length - mappedCount)

    readonly property int selectedLoadCount: {
        var count = 0

        for (var i = 0; i < cols.length; ++i) {
            if (isLoad(String(cols[i])))
                ++count
        }

        return count
    }

    // -----------------------------------------------------------------
    // 对话框状态与尺寸
    // -----------------------------------------------------------------

    property int preferredWidth: 980
    property int preferredHeight: 790

    property bool pickingLoads: false

    readonly property int fieldRowHeight: 32
    readonly property int fieldHeaderHeight: 32
    readonly property int leftDefaultWidth: 320

    readonly property bool subDialogVisible:
        noticeDlg.visible || rawDlg.visible

    readonly property string searchKeyword:
        columnSearch.text.trim().toLowerCase()

    // 使用源字段索引而不是复制 QVariantMap，避免编辑时丢失字段身份。
    readonly property var filteredIndices: {
        var result = []
        var keyword = searchKeyword
        var onlyMissing = !pickingLoads && unmappedOnly.checked
        var onlyPicked = pickingLoads && selectedOnly.checked

        for (var i = 0; i < cols.length; ++i) {
            var name = String(cols[i])

            if (keyword.length > 0
                    && name.toLowerCase().indexOf(keyword) < 0) {
                continue
            }

            if (onlyMissing && isMapped(name))
                continue

            if (onlyPicked && !isLoad(name))
                continue

            result.push(i)
        }

        return result
    }

    readonly property string missingField: {
        if (!hasColumns)
            return ""

        if (!containsColumn(form.date_col))
            return "date_col"

        if (!multi && !containsColumn(form.load_col))
            return "load_col"

        if (multi && selectedLoadCount === 0)
            return "load_list"

        return ""
    }

    readonly property string validationText: {
        if (reading)
            return "正在读取列名与样例…"

        if (readFailed)
            return "列名读取失败，请检查读取参数或重试。"

        if (!hasColumns)
            return "请选择工作表"

        if (missingField === "date_col")
            return "未指定日期列。请选择一个包含日期的字段。"

        if (missingField === "load_col") {
            return accumulated
                ? "未指定示数列。请选择一个包含累计电度的字段。"
                : "未指定负荷列。请选择一个包含负荷数据的字段。"
        }

        if (missingField === "load_list") {
            return fmt === "accumulated"
                ? "尚未选择示数列。请至少选择一个累计电度字段。"
                : "尚未选择负荷列。请至少选择一个负荷字段。"
        }

        if (fmt === "wide") {
            return "已指定日期列「"
                + String(form.date_col)
                + "」，已选择 "
                + selectedLoadCount
                + " 个负荷时间点。"
        }

        if (fmt === "wide_transposed") {
            return "已指定日期列「"
                + String(form.date_col)
                + "」，已选择 "
                + selectedLoadCount
                + " 个负荷数据列。"
        }

        if (fmt === "accumulated") {
            return "已指定日期列「"
                + String(form.date_col)
                + "」，已选择 "
                + selectedLoadCount
                + " 个正向有功示数列。"
        }

        return "日期列「"
            + String(form.date_col)
            + "」"
            + (containsColumn(form.time_col)
                ? "、时间列「" + String(form.time_col) + "」"
                : "")
            + (accumulated ? "、示数列「" : "、负荷列「")
            + String(form.load_col)
            + "」。"
    }

    readonly property bool validationWarning:
        missingField.length > 0 || !!ui.format_failed

    readonly property color validationInk:
        readFailed
        ? theme.danger
        : !hasColumns || reading
          ? theme.textSecondary
          : validationWarning
            ? theme.warn
            : theme.ok

    readonly property color validationBackground:
        readFailed
        ? theme.dangerBg
        : !hasColumns || reading
          ? theme.surfaceSubtle
          : validationWarning
            ? theme.warnBg
            : theme.okBg

    // 保留后端的读取状态、推荐结果及样例警告，不在前端替代业务校验。
    readonly property string backendNotes: {
        var notes = []
        var values = [
            ui.status || "",
            ui.message || "",
            page.sample_warning || ""
        ]

        for (var i = 0; i < values.length; ++i) {
            var value = String(values[i]).trim()

            if (value.length > 0 && notes.indexOf(value) < 0)
                notes.push(value)
        }

        return notes.join("\n")
    }

    parent: Overlay.overlay
    anchors.centerIn: parent

    width: Math.min(
        preferredWidth,
        Math.max(320, parent.width - 36)
    )

    height: Math.min(
        preferredHeight,
        Math.max(300, parent.height - 36)
    )

    title: "配置字段映射"

    modal: true
    focus: true
    padding: 0

    closePolicy: Popup.NoAutoClose

    header: null
    footer: null

    palette.windowText: theme.textPrimary
    palette.text: theme.textPrimary
    palette.buttonText: theme.textPrimary
    palette.window: theme.surface
    palette.base: theme.surfaceInput
    palette.button: theme.surfaceRaised
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary

    background: Rectangle {
        color: theme.surface
        radius: theme.radiusPanel

        border.width: 1
        border.color: theme.borderStrong
    }

    // -----------------------------------------------------------------
    // 对外入口与原有业务调用
    // -----------------------------------------------------------------

    function openFor(token, payload) {
        var size = api.savedSize()

        preferredWidth = Math.max(820, size.width)
        preferredHeight = Math.max(600, size.height)

        saveConfig.checked = true
        applySheets.checked = false
        applyFiles.checked = false

        resetFieldView()

        if (noticeDlg.visible)
            noticeDlg.close()

        if (rawDlg.visible)
            rawDlg.close()

        api.begin(token, payload)

        open()
    }

    function finish() {
        if (api.confirm(
                saveConfig.checked,
                applySheets.visible && applySheets.checked,
                applyFiles.visible && applyFiles.checked
            )) {
            close()
        }
    }

    function cancelAll() {
        api.cancel()
        close()
    }

    function skipFile() {
        api.skip()
        close()
    }

    function refreshColumns() {
        resetFieldView()
        api.refresh()
    }

    function changeSheet(index) {
        resetFieldView()
        api.selectSheet(index)
    }

    function changeFormat(value) {
        if (fmt === value)
            return

        pickingLoads = false
        selectedOnly.checked = false
        unmappedOnly.checked = false

        api.setField("format_type", value)

        fieldList.currentIndex = -1
        fieldList.positionViewAtBeginning()
    }

    function showNotice(titleText, messageText) {
        noticeDlg.noticeTitle = titleText
        noticeDlg.noticeText = messageText
        noticeDlg.open()
    }

    // -----------------------------------------------------------------
    // 字段与样例辅助函数
    // -----------------------------------------------------------------

    function plainValue(value) {
        if (value === undefined || value === null)
            return ""

        return String(value)
    }

    function containsColumn(value) {
        if (value === undefined || value === null || value === "")
            return false

        return cols.indexOf(value) >= 0
    }

    function marked(key, name) {
        var values = marks[key] || []

        return name.length > 0 && values.indexOf(name) >= 0
    }

    function markedColumn(name) {
        return marked("date_col", name)
            || marked("time_col", name)
            || marked("asset_col", name)
            || marked("load_col", name)
            || marked("load_list", name)
    }

    function isLoad(name) {
        if (!multi)
            return form.load_col === name

        return loadLookup[name] === true
    }

    function isMapped(name) {
        return form.date_col === name
            || (!multi && form.time_col === name)
            || form.asset_col === name
            || isLoad(name)
    }

    function roleText(name) {
        var roles = []

        if (form.date_col === name)
            roles.push("日期")

        if (!multi && form.time_col === name)
            roles.push("时间")

        if (form.asset_col === name)
            roles.push("资产")

        if (isLoad(name)) {
            roles.push(
                accumulated ? "正向有功示数" : "负荷"
            )
        }

        return roles.length > 0 ? roles.join(" / ") : "忽略"
    }

    function automaticRole(name) {
        if (!markedColumn(name))
            return false

        if (form.date_col === name && marked("date_col", name))
            return true

        if (!multi
                && form.time_col === name
                && marked("time_col", name)) {
            return true
        }

        if (form.asset_col === name && marked("asset_col", name))
            return true

        if (isLoad(name)) {
            return marked(
                multi ? "load_list" : "load_col",
                name
            )
        }

        return false
    }

    function rowForColumn(sourceIndex) {
        if (sourceIndex < 0 || sourceIndex >= cols.length)
            return ({})

        var name = String(cols[sourceIndex])
        var sourceRow = rows[sourceIndex]

        if (sourceRow && String(sourceRow.name) === name)
            return sourceRow

        return rowLookup[name] || ({})
    }

    function sampleValue(row, sampleIndex) {
        if (!row)
            return ""

        if (sampleIndex === 0)
            return plainValue(row.sample1)

        if (sampleIndex === 1)
            return plainValue(row.sample2)

        if (sampleIndex === 2)
            return plainValue(row.sample3)

        return ""
    }

    function sampleTip(name, row) {
        var lines = [name]

        if (row.dtype)
            lines.push("推断类型：" + plainValue(row.dtype))

        for (var i = 0; i < 3; ++i) {
            var value = sampleValue(row, i)

            lines.push(
                "第 "
                + (headerRow + i + 1)
                + " 行："
                + (value.length > 0 ? value : "—")
            )
        }

        return lines.join("\n")
    }

    function formatExampleTip() {
        if (fmt === "wide") {
            return "生成并打开宽表示例。一行一天，"
                + "列名为 00:00、00:15 … 23:45 等时间点。"
        }

        if (fmt === "wide_transposed") {
            return "生成并打开转置宽表示例。列名为日期，"
                + "第一列为 00:00、00:15 … 23:45 等时间点。"
        }

        if (fmt === "accumulated") {
            return "生成并打开正向有功示数表示例。"
                + "日期与时间分列，负荷列为累计电度。"
        }

        return "生成并打开长表示例。一行一个时刻，"
            + "采集时间与负荷数据分别放在不同列中。"
    }

    // -----------------------------------------------------------------
    // 字段表交互
    // -----------------------------------------------------------------

    function resetFieldView() {
        pickingLoads = false

        columnSearch.clear()
        unmappedOnly.checked = false
        selectedOnly.checked = false

        fieldList.currentIndex = -1
        fieldList.positionViewAtBeginning()

        tableFlick.contentX = 0
        sideScroll.contentItem.contentY = 0
    }

    function resetFilters() {
        columnSearch.clear()
        unmappedOnly.checked = false
        selectedOnly.checked = false

        fieldList.currentIndex = -1
        fieldList.positionViewAtBeginning()
    }

    function beginLoadSelection() {
        if (!editable || !multi)
            return

        pickingLoads = true

        resetFilters()

        tableFlick.contentX = 0
        columnSearch.forceActiveFocus()
    }

    function endLoadSelection() {
        pickingLoads = false

        resetFilters()

        tableFlick.contentX = 0
        fieldList.forceActiveFocus()
    }

    function toggleFieldLoad(sourceIndex) {
        if (!editable || !multi)
            return

        if (sourceIndex < 0 || sourceIndex >= cols.length)
            return

        var name = String(cols[sourceIndex])

        api.toggleLoad(name, !isLoad(name))
    }

    function locateField() {
        if (missingField === "load_list") {
            beginLoadSelection()
            return
        }

        var target = null

        if (missingField === "date_col")
            target = dateField
        else if (missingField === "load_col")
            target = loadField

        if (!target)
            return

        var flick = sideScroll.contentItem
        var position = target.mapToItem(sideContent, 0, 0)
        var maximumY = Math.max(
            0,
            flick.contentHeight - flick.height
        )

        flick.contentY = Math.min(
            maximumY,
            Math.max(0, position.y - 20)
        )

        target.focusEditor()
    }

    function openRawData() {
        if (!hasColumns)
            return

        rawDlg.open()
        rawColumns.positionViewAtBeginning()
    }

    onClosed: {
        if (noticeDlg.visible)
            noticeDlg.close()

        if (rawDlg.visible)
            rawDlg.close()

        api.saveSize(
            Math.round(width),
            Math.round(height)
        )
    }

    onMultiChanged: {
        if (!multi)
            pickingLoads = false
    }

    onReadingChanged: {
        if (reading) {
            pickingLoads = false

            if (rawDlg.visible)
                rawDlg.close()
        }
    }

    Connections {
        target: dlg.api

        function onNotice(title, message) {
            dlg.showNotice(title, message)
        }
    }

    Connections {
        target: app

        function onBusyChanged() {
            if (!app.busy && dlg.visible) {
                dlg.api.invalidate()
                dlg.close()
            }
        }
    }

    // -----------------------------------------------------------------
    // 文件内复用控件
    // -----------------------------------------------------------------

    component BodyText: Text {
        color: theme.textPrimary
        font.pixelSize: theme.fBody
        textFormat: Text.PlainText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component CaptionText: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fCaption
        textFormat: Text.PlainText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component SectionText: Text {
        color: theme.textPrimary
        font.pixelSize: theme.fSectionTitle
        font.weight: Font.DemiBold
        textFormat: Text.PlainText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }

    component HorizontalRule: Rectangle {
        Layout.fillWidth: true
        Layout.preferredHeight: 1

        implicitHeight: 1
        color: theme.borderSubtle
    }

    component ChoiceBox: ComboBox {
        id: choiceBox

        implicitHeight: theme.inputHeight

        font.pixelSize: theme.fControl

        hoverEnabled: true

        palette.text: theme.textPrimary
        palette.buttonText: theme.textPrimary
        palette.windowText: theme.textPrimary
        palette.base: theme.surfaceInput
        palette.button: theme.surfaceInput
        palette.highlight: theme.accent
        palette.highlightedText: theme.onAccent

        background: Rectangle {
            radius: theme.radiusCtl

            color: !choiceBox.enabled
                   ? theme.disabledBg
                   : choiceBox.down
                     ? theme.surfacePressed
                     : choiceBox.hovered
                       ? theme.surfaceHover
                       : theme.surfaceInput

            border.width: choiceBox.visualFocus ? 2 : 1

            border.color: choiceBox.visualFocus
                          ? theme.focus
                          : choiceBox.hovered && choiceBox.enabled
                            ? theme.borderStrong
                            : theme.border
        }

        contentItem: Text {
            leftPadding: 6
            rightPadding: 4

            text: choiceBox.displayText
            textFormat: Text.PlainText

            font: choiceBox.font

            color: choiceBox.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
    }

    component CompactCheck: CheckBox {
        id: compactCheck

        font.pixelSize: theme.fControl

        hoverEnabled: true

        padding: 3
        spacing: 7

        palette.windowText: theme.textPrimary
        palette.text: theme.textPrimary
        palette.highlight: theme.accent
        palette.highlightedText: theme.onAccent

        contentItem: Text {
            leftPadding: compactCheck.indicator.width
                         + compactCheck.spacing

            text: compactCheck.text
            textFormat: Text.PlainText

            font: compactCheck.font

            color: compactCheck.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }
    }

    component FormatRadio: RadioButton {
        id: formatRadio

        property string formatValue: ""

        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredHeight: 31

        ButtonGroup.group: formatGroup

        checked: dlg.fmt === formatValue

        font.pixelSize: theme.fControl

        padding: 4
        spacing: 8

        hoverEnabled: true

        palette.windowText: theme.textPrimary
        palette.text: theme.textPrimary
        palette.highlight: theme.accent

        background: Rectangle {
            radius: theme.radiusCtl

            color: formatRadio.down
                   ? theme.surfacePressed
                   : formatRadio.hovered && formatRadio.enabled
                     ? theme.surfaceHover
                     : theme.transparent

            border.width: formatRadio.visualFocus ? 2 : 0
            border.color: theme.focus
        }

        contentItem: Text {
            leftPadding: formatRadio.indicator.width
                         + formatRadio.spacing

            text: formatRadio.text
            textFormat: Text.PlainText

            font.pixelSize: theme.fControl

            font.weight: formatRadio.checked
                         ? Font.DemiBold
                         : Font.Normal

            color: formatRadio.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }

        onClicked: dlg.changeFormat(formatValue)

        ToolTip.visible: hovered
        ToolTip.delay: 650
        ToolTip.text: text
    }

    component FieldEditor: RowLayout {
        id: fieldEditor

        property string caption: ""
        property string fieldKey: ""
        property bool optional: false
        property string tip: ""

        readonly property string selectedValue:
            dlg.plainValue(dlg.form[fieldKey])

        readonly property bool recommended:
            dlg.marked(fieldKey, selectedValue)

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        spacing: 10

        function focusEditor() {
            editor.forceActiveFocus()

            if (editor.enabled && editor.count > 0)
                editor.popup.open()
        }

        BodyText {
            Layout.preferredWidth: 55
            Layout.maximumWidth: 55

            text: fieldEditor.caption

            color: fieldEditor.enabled
                   ? theme.textSecondary
                   : theme.textDisabled
        }

        ChoiceBox {
            id: editor

            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.preferredWidth: 160
            Layout.preferredHeight: theme.inputHeight

            model: fieldEditor.optional
                   ? dlg.optionalCols
                   : dlg.cols

            currentIndex: {
                var index = dlg.cols.indexOf(
                    fieldEditor.selectedValue
                )

                if (fieldEditor.optional)
                    return index < 0 ? 0 : index + 1

                return index
            }

            displayText: {
                if (!fieldEditor.enabled
                        && fieldEditor.fieldKey === "time_col") {
                    return "不使用"
                }

                if (currentIndex < 0)
                    return fieldEditor.optional ? "不使用" : "请选择"

                if (fieldEditor.optional && currentIndex === 0)
                    return "不使用"

                return currentText
            }

            onActivated: function(index) {
                if (fieldEditor.optional) {
                    dlg.api.setField(
                        fieldEditor.fieldKey,
                        index === 0
                        ? ""
                        : dlg.cols[index - 1]
                    )
                } else if (index >= 0 && index < dlg.cols.length) {
                    dlg.api.setField(
                        fieldEditor.fieldKey,
                        dlg.cols[index]
                    )
                }
            }

            ToolTip.visible: hovered
                             && (fieldEditor.tip.length > 0
                                 || fieldEditor.recommended
                                 || fieldEditor.selectedValue.length > 0)

            ToolTip.delay: 550

            ToolTip.text: {
                var lines = []

                if (fieldEditor.selectedValue.length > 0
                        && fieldEditor.enabled) {
                    lines.push(fieldEditor.selectedValue)
                }

                if (fieldEditor.recommended && fieldEditor.enabled)
                    lines.push("自动识别")

                if (fieldEditor.tip.length > 0)
                    lines.push(fieldEditor.tip)

                return lines.join("\n")
            }
        }
    }

    // -----------------------------------------------------------------
    // 字段核对表：表头与正文使用相同的列宽计算规则
    // -----------------------------------------------------------------

    component FieldLine: Rectangle {
        id: fieldLine

        property bool heading: false
        property int sourceIndex: -1
        property int viewIndex: -1

        readonly property bool valid:
            !heading
            && sourceIndex >= 0
            && sourceIndex < dlg.cols.length

        readonly property string columnName:
            valid ? String(dlg.cols[sourceIndex]) : ""

        readonly property var sourceRow:
            valid ? dlg.rowForColumn(sourceIndex) : ({})

        readonly property bool assigned:
            valid && dlg.isMapped(columnName)

        readonly property bool autoAssigned:
            valid && dlg.automaticRole(columnName)

        readonly property bool selected:
            !heading
            && viewIndex >= 0
            && fieldList.currentIndex === viewIndex

        readonly property int nameWidth:
            Math.max(
                105,
                Math.min(235, Math.round(width * 0.18))
            )

        readonly property int usageWidth:
            dlg.accumulated ? 156 : 132

        readonly property int typeWidth:
            Math.max(
                68,
                Math.min(105, Math.round(width * 0.11))
            )

        height: heading
                ? dlg.fieldHeaderHeight
                : dlg.fieldRowHeight

        color: heading
               ? theme.surfaceSubtle
               : selected
                 ? rowHover.hovered
                   ? theme.selectionHover
                   : theme.selection
                 : rowHover.hovered
                   ? theme.surfaceHover
                   : theme.surface

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 12
            anchors.rightMargin: 16

            spacing: 8

            // 序号
            Text {
                Layout.preferredWidth: 36
                Layout.minimumWidth: 36
                Layout.maximumWidth: 36

                text: fieldLine.heading
                      ? "序号"
                      : dlg.plainValue(
                            fieldLine.sourceRow.number !== undefined
                            && fieldLine.sourceRow.number !== null
                            ? fieldLine.sourceRow.number
                            : fieldLine.sourceIndex + 1
                        )

                color: fieldLine.heading
                       ? theme.textSecondary
                       : theme.textTertiary

                font.pixelSize: fieldLine.heading
                                ? theme.fTableHeader
                                : theme.fTable

                font.weight: fieldLine.heading
                             ? Font.DemiBold
                             : Font.Normal

                textFormat: Text.PlainText
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
            }

            // 负荷列选择模式：每个字段都可独立勾选。
            Item {
                Layout.preferredWidth: 38
                Layout.minimumWidth: 38
                Layout.maximumWidth: 38
                Layout.fillHeight: true

                visible: dlg.multi && dlg.pickingLoads

                Text {
                    anchors.centerIn: parent

                    visible: fieldLine.heading

                    text: "选择"
                    color: theme.textSecondary

                    font.pixelSize: theme.fTableHeader
                    font.weight: Font.DemiBold
                }

                CheckBox {
                    id: rowLoadCheck

                    anchors.centerIn: parent

                    visible: !fieldLine.heading
                    enabled: dlg.editable && fieldLine.valid

                    padding: 2

                    checked: fieldLine.valid
                             && dlg.isLoad(fieldLine.columnName)

                    palette.highlight: theme.accent
                    palette.highlightedText: theme.onAccent

                    Accessible.name:
                        "选择负荷列 " + fieldLine.columnName

                    onToggled: {
                        if (!fieldLine.valid || !dlg.editable)
                            return

                        fieldList.currentIndex = fieldLine.viewIndex

                        dlg.api.toggleLoad(
                            fieldLine.columnName,
                            checked
                        )
                    }
                }
            }

            // 字段名称
            Text {
                Layout.preferredWidth: fieldLine.nameWidth
                Layout.minimumWidth: fieldLine.nameWidth
                Layout.maximumWidth: fieldLine.nameWidth

                text: fieldLine.heading
                      ? "列名"
                      : fieldLine.columnName

                color: fieldLine.heading
                       ? theme.textSecondary
                       : theme.textPrimary

                font.pixelSize: fieldLine.heading
                                ? theme.fTableHeader
                                : theme.fTable

                font.weight: fieldLine.heading
                             ? Font.DemiBold
                             : Font.Normal

                textFormat: Text.PlainText
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
            }

            // 实际映射用途及自动识别标记
            RowLayout {
                Layout.preferredWidth: fieldLine.usageWidth
                Layout.minimumWidth: fieldLine.usageWidth
                Layout.maximumWidth: fieldLine.usageWidth

                spacing: 6

                Text {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: 70

                    text: fieldLine.heading
                          ? "用途"
                          : dlg.roleText(fieldLine.columnName)

                    color: fieldLine.heading
                           ? theme.textSecondary
                           : fieldLine.assigned
                             ? theme.textPrimary
                             : theme.textTertiary

                    font.pixelSize: fieldLine.heading
                                    ? theme.fTableHeader
                                    : theme.fTable

                    font.weight: fieldLine.heading
                                 ? Font.DemiBold
                                 : Font.Normal

                    textFormat: Text.PlainText
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }

                Text {
                    Layout.preferredWidth: 52
                    Layout.minimumWidth: 52
                    Layout.maximumWidth: 52

                    visible: !fieldLine.heading
                             && fieldLine.autoAssigned

                    text: "自动识别"
                    color: theme.textTertiary

                    font.pixelSize: theme.fCaption

                    textFormat: Text.PlainText
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
            }

            // 后端推断类型
            Text {
                Layout.preferredWidth: fieldLine.typeWidth
                Layout.minimumWidth: fieldLine.typeWidth
                Layout.maximumWidth: fieldLine.typeWidth

                text: fieldLine.heading
                      ? "推断类型"
                      : dlg.plainValue(fieldLine.sourceRow.dtype)

                color: theme.textSecondary

                font.pixelSize: fieldLine.heading
                                ? theme.fTableHeader
                                : theme.fTable

                font.weight: fieldLine.heading
                             ? Font.DemiBold
                             : Font.Normal

                textFormat: Text.PlainText
                verticalAlignment: Text.AlignVCenter
                elide: Text.ElideRight
            }

            // 三列数据样例
            Repeater {
                model: 3

                delegate: Text {
                    required property int index

                    Layout.fillWidth: true
                    Layout.minimumWidth: 0
                    Layout.preferredWidth: 90

                    text: fieldLine.heading
                          ? "样例 " + (index + 1)
                          : dlg.sampleValue(
                                fieldLine.sourceRow,
                                index
                            )

                    color: fieldLine.heading
                           ? theme.textSecondary
                           : theme.textPrimary

                    font.pixelSize: fieldLine.heading
                                    ? theme.fTableHeader
                                    : theme.fTable

                    font.weight: fieldLine.heading
                                 ? Font.DemiBold
                                 : Font.Normal

                    textFormat: Text.PlainText
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight

                    HoverHandler {
                        id: sampleHover
                    }

                    ToolTip.visible: fieldLine.heading
                                     && sampleHover.hovered

                    ToolTip.delay: 500

                    ToolTip.text:
                        "工作表第 "
                        + (dlg.headerRow + index + 1)
                        + " 行"
                }
            }
        }

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom

            height: 1

            color: fieldLine.heading
                   ? theme.border
                   : theme.borderSubtle
        }

        Rectangle {
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter

            width: 3
            height: parent.height - 12

            radius: 1.5
            color: theme.accent

            visible: fieldLine.selected
        }

        HoverHandler {
            id: rowHover

            enabled: !fieldLine.heading
        }

        TapHandler {
            enabled: !fieldLine.heading
                     && fieldLine.valid
                     && dlg.editable

            onTapped: {
                fieldList.currentIndex = fieldLine.viewIndex
                fieldList.forceActiveFocus()
            }

            onDoubleTapped: {
                if (dlg.pickingLoads && dlg.multi)
                    dlg.toggleFieldLoad(fieldLine.sourceIndex)
            }
        }

        ToolTip.visible: !heading
                         && rowHover.hovered
                         && !rowLoadCheck.hovered

        ToolTip.delay: 750

        ToolTip.text:
            dlg.sampleTip(columnName, sourceRow)
            + "\n用途："
            + dlg.roleText(columnName)
            + (autoAssigned ? "（自动识别）" : "")
    }

    // -----------------------------------------------------------------
    // 整体布局
    //
    // 正常桌面尺寸下无外层滚动；较小宿主窗口通过外层滚动保留功能。
    // 左侧设置与右侧核对表分别滚动，底部操作区不参与正文滚动。
    // -----------------------------------------------------------------

    contentItem: Flickable {
        id: shell

        clip: true

        boundsBehavior: Flickable.StopAtBounds

        contentWidth: Math.max(width, 820)

        contentHeight: Math.max(
            height,
            dlg.ui.is_csv ? 560 : 510
        )

        interactive: contentWidth > width || contentHeight > height

        ScrollBar.horizontal: ScrollBar {
            policy: shell.contentWidth > shell.width
                    ? ScrollBar.AsNeeded
                    : ScrollBar.AlwaysOff
        }

        ScrollBar.vertical: ScrollBar {
            policy: shell.contentHeight > shell.height
                    ? ScrollBar.AsNeeded
                    : ScrollBar.AlwaysOff
        }

        ColumnLayout {
            id: workspace

            width: shell.contentWidth
            height: shell.contentHeight

            spacing: 0

            // ---------------------------------------------------------
            // 1. 流程步骤栏
            // ---------------------------------------------------------

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                Layout.minimumHeight: 44
                Layout.maximumHeight: 44

                color: theme.surface

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 20
                    anchors.rightMargin: 20

                    spacing: 18

                    Text {
                        text: "配置字段映射"

                        color: theme.textPrimary

                        font.pixelSize: theme.fDialogTitle
                        font.weight: Font.DemiBold

                        verticalAlignment: Text.AlignVCenter
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: 20

                        color: theme.borderSubtle
                    }

                    RowLayout {
                        Layout.fillWidth: true

                        spacing: 10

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

                                Layout.fillWidth: true
                                Layout.minimumWidth: 0

                                spacing: 8

                                Rectangle {
                                    Layout.preferredWidth: 22
                                    Layout.preferredHeight: 22

                                    radius: 11

                                    color: step.index === 0
                                           ? theme.accent
                                           : theme.surfaceSubtle

                                    border.width: step.index === 0 ? 0 : 1
                                    border.color: theme.border

                                    Text {
                                        anchors.centerIn: parent

                                        text: String(step.index + 1)

                                        color: step.index === 0
                                               ? theme.onAccent
                                               : theme.textSecondary

                                        font.pixelSize: theme.fCaption
                                        font.weight: Font.DemiBold
                                    }
                                }

                                BodyText {
                                    text: String(step.modelData)

                                    color: step.index === 0
                                           ? theme.textPrimary
                                           : theme.textTertiary

                                    font.weight: step.index === 0
                                                 ? Font.DemiBold
                                                 : Font.Normal
                                }

                                Rectangle {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 8
                                    Layout.preferredHeight: 1

                                    visible: step.index < 3

                                    color: theme.borderSubtle
                                }

                                Item {
                                    Layout.fillWidth: true
                                    visible: step.index === 3
                                }
                            }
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

            // ---------------------------------------------------------
            // 2. 文件上下文栏
            // ---------------------------------------------------------

            Rectangle {
                id: contextBar

                Layout.fillWidth: true
                Layout.preferredHeight: 48
                Layout.minimumHeight: 48
                Layout.maximumHeight: 48

                color: theme.surfaceSubtle

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 18

                    spacing: 10

                    BodyText {
                        id: fileNameText

                        Layout.fillWidth: true
                        Layout.minimumWidth: 90
                        Layout.preferredWidth: 240

                        text: dlg.ui.file_name || ""

                        font.weight: Font.DemiBold
                        elide: Text.ElideMiddle

                        HoverHandler {
                            id: fileNameHover
                        }

                        ToolTip.visible: fileNameHover.hovered
                                         && text.length > 0

                        ToolTip.delay: 500
                        ToolTip.text: text
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: 20

                        color: theme.border
                    }

                    BodyText {
                        text: "工作表"
                        color: theme.textSecondary
                    }

                    ChoiceBox {
                        id: sheetCombo

                        Layout.preferredWidth: Math.min(
                            220,
                            Math.max(135, contextBar.width * 0.19)
                        )

                        Layout.minimumWidth: 130
                        Layout.preferredHeight: theme.inputHeight

                        model: dlg.ui.sheets || []

                        currentIndex: count > 0
                                      ? (dlg.ui.sheet_index || 0)
                                      : -1

                        displayText: count > 0
                                     ? currentText
                                     : "请选择工作表"

                        enabled: !!dlg.ui.multi_sheet
                                 && !dlg.reading

                        onActivated: function(index) {
                            dlg.changeSheet(index)
                        }

                        ToolTip.visible: hovered && currentText.length > 0
                        ToolTip.delay: 500
                        ToolTip.text: currentText
                    }

                    BodyText {
                        text: "标题行"
                        color: theme.textSecondary
                    }

                    SpinBox {
                        id: headerSpin

                        Layout.preferredWidth: 108
                        Layout.minimumWidth: 108
                        Layout.preferredHeight: theme.inputHeight

                        from: 1
                        to: 20

                        editable: true
                        hoverEnabled: true

                        value: dlg.headerRow

                        enabled: !dlg.reading

                        font.pixelSize: theme.fControl

                        palette.text: theme.textPrimary
                        palette.buttonText: theme.textPrimary
                        palette.base: theme.surfaceInput
                        palette.button: theme.surfaceRaised

                        background: Rectangle {
                            radius: theme.radiusCtl

                            color: headerSpin.enabled
                                   ? theme.surfaceInput
                                   : theme.disabledBg

                            border.width: headerSpin.activeFocus ? 2 : 1

                            border.color: headerSpin.activeFocus
                                          ? theme.focus
                                          : theme.border
                        }

                        onValueModified: {
                            dlg.api.setOption(
                                "header_row",
                                value - 1
                            )
                        }

                        ToolTip.visible: hovered
                        ToolTip.delay: 600
                        ToolTip.text: "标题行从 1 开始计数"
                    }

                    HelpIcon {
                        helpKey: "header_row"
                    }

                    BusyIndicator {
                        Layout.preferredWidth: 24
                        Layout.preferredHeight: 24

                        visible: dlg.reading
                        running: visible
                    }

                    LgBtn {
                        text: dlg.readFailed ? "重试" : "刷新列名"

                        variant: "secondary"

                        enabled: !dlg.reading

                        onClicked: dlg.refreshColumns()
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: 20

                        visible: !!dlg.ui.multi_file

                        color: theme.border
                    }

                    CaptionText {
                        visible: !!dlg.ui.multi_file

                        text: "多文件"
                        color: theme.textSecondary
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

            // CSV 专属参数不挤占普通工作簿的可用高度。
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                Layout.minimumHeight: 44
                Layout.maximumHeight: 44

                visible: !!dlg.ui.is_csv

                color: theme.surfaceSubtle

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 18

                    spacing: 10

                    CaptionText {
                        text: "CSV 读取参数"
                        font.weight: Font.DemiBold
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: 18

                        color: theme.border
                    }

                    BodyText {
                        text: "编码"
                        color: theme.textSecondary
                    }

                    ChoiceBox {
                        Layout.preferredWidth: 144
                        Layout.preferredHeight: theme.inputHeight

                        enabled: !dlg.reading

                        model: dlg.encodings

                        currentIndex: Math.max(
                            0,
                            dlg.encodings.indexOf(
                                dlg.options.encoding
                            )
                        )

                        onActivated: function(index) {
                            dlg.api.setOption(
                                "encoding",
                                dlg.encodings[index]
                            )
                        }
                    }

                    BodyText {
                        text: "分隔符"
                        color: theme.textSecondary
                    }

                    ChoiceBox {
                        Layout.preferredWidth: 140
                        Layout.preferredHeight: theme.inputHeight

                        enabled: !dlg.reading

                        model: dlg.delimiterLabels

                        currentIndex: Math.max(
                            0,
                            dlg.delimiters.indexOf(
                                dlg.options.delimiter
                            )
                        )

                        onActivated: function(index) {
                            dlg.api.setOption(
                                "delimiter",
                                dlg.delimiters[index]
                            )
                        }
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    CaptionText {
                        text: "修改读取参数后可刷新列名"
                        color: theme.textTertiary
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

            // ---------------------------------------------------------
            // 3. 主工作区：左侧设置 / 右侧字段核对表
            // ---------------------------------------------------------

            SplitView {
                id: mainSplit

                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.minimumHeight: 145

                orientation: Qt.Horizontal

                handle: Rectangle {
                    id: splitHandle

                    implicitWidth: 6

                    color: SplitHandle.pressed
                           ? theme.selection
                           : SplitHandle.hovered
                             ? theme.surfaceHover
                             : theme.surface

                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom

                        width: splitHandle.SplitHandle.pressed
                               || splitHandle.SplitHandle.hovered
                               ? 2
                               : 1

                        color: splitHandle.SplitHandle.pressed
                               ? theme.accent
                               : splitHandle.SplitHandle.hovered
                                 ? theme.borderStrong
                                 : theme.borderSubtle
                    }
                }

                // -----------------------------------------------------
                // 左侧：映射设置
                // -----------------------------------------------------

                Rectangle {
                    id: settingsPane

                    SplitView.minimumWidth: 300
                    SplitView.preferredWidth: dlg.leftDefaultWidth
                    SplitView.maximumWidth: 336

                    color: theme.surfaceSubtle

                    ScrollView {
                        id: sideScroll

                        anchors.fill: parent

                        clip: true

                        contentWidth: availableWidth
                        contentHeight: sideContent.implicitHeight + 30

                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded

                        ColumnLayout {
                            id: sideContent

                            x: 16
                            y: 14

                            width: Math.max(
                                0,
                                sideScroll.availableWidth - 32
                            )

                            spacing: 8

                            // 数据格式
                            RowLayout {
                                Layout.fillWidth: true

                                spacing: 8

                                SectionText {
                                    Layout.fillWidth: true

                                    text: "数据格式"
                                }

                                BusyIndicator {
                                    Layout.preferredWidth: 20
                                    Layout.preferredHeight: 20

                                    visible: !!dlg.ui.sample_busy
                                    running: visible
                                }
                            }

                            Rectangle {
                                Layout.fillWidth: true

                                implicitHeight:
                                    formatWarning.implicitHeight + 16

                                visible: !!dlg.ui.format_failed
                                         && !dlg.reading

                                color: theme.warnBg
                                radius: theme.radiusCtl

                                Text {
                                    id: formatWarning

                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.verticalCenter:
                                        parent.verticalCenter

                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 10

                                    text: "自动检测失败，请手动确认数据格式"

                                    color: theme.warn

                                    font.pixelSize: theme.fCaption

                                    textFormat: Text.PlainText
                                    wrapMode: Text.Wrap
                                }
                            }

                            ButtonGroup {
                                id: formatGroup
                            }

                            ColumnLayout {
                                Layout.fillWidth: true

                                enabled: dlg.editable

                                spacing: 1

                                FormatRadio {
                                    text: "宽表（多列时间点负荷）"
                                    formatValue: "wide"
                                }

                                FormatRadio {
                                    text: "长表（单列负荷）"
                                    formatValue: "long"
                                }

                                CompactCheck {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0
                                    Layout.leftMargin: 20
                                    Layout.preferredHeight: 38

                                    visible: dlg.fmt === "long"

                                    text: "该负荷列是累计示数（自动差分为功率）"

                                    checked: !!dlg.form.long_acc

                                    onToggled: dlg.api.setField(
                                        "long_acc",
                                        checked
                                    )

                                    contentItem: Text {
                                        leftPadding:
                                            parent.indicator.width
                                            + parent.spacing

                                        text: parent.text
                                        textFormat: Text.PlainText

                                        color: parent.enabled
                                               ? theme.textSecondary
                                               : theme.textDisabled

                                        font.pixelSize: theme.fCaption

                                        verticalAlignment: Text.AlignVCenter
                                        wrapMode: Text.Wrap
                                    }

                                    ToolTip.visible: hovered
                                    ToolTip.delay: 500

                                    ToolTip.text:
                                        "长表形态：一行一个时刻，负荷列为累计电度。"
                                        + "\n日重置表会自动差分为功率；"
                                        + "跳天不回落的月度累计表会报错，"
                                        + "而不是静默出图。"
                                }

                                FormatRadio {
                                    text: "转置宽表（日期作为负荷数据列）"
                                    formatValue: "wide_transposed"
                                }

                                FormatRadio {
                                    text: "正向有功示数表"
                                    formatValue: "accumulated"
                                }
                            }

                            Text {
                                Layout.fillWidth: true

                                visible: dlg.fmt === "accumulated"

                                text:
                                    "按日期分组、按时间顺序差分，"
                                    + "自动计算平均功率。请勾选所有累积电度列。"

                                color: theme.textSecondary
                                font.pixelSize: theme.fCaption

                                textFormat: Text.PlainText
                                wrapMode: Text.Wrap
                            }

                            LgBtn {
                                Layout.alignment: Qt.AlignLeft

                                text: "查看示例"

                                variant: "ghost"
                                size: "sm"

                                enabled: dlg.editable
                                         && !dlg.ui.sample_busy

                                onClicked: dlg.api.openSample(dlg.fmt)

                                ToolTip.visible: hovered
                                ToolTip.delay: 500
                                ToolTip.text: dlg.formatExampleTip()
                            }

                            HorizontalRule {
                                Layout.topMargin: 3
                                Layout.bottomMargin: 5
                            }

                            // 字段映射
                            SectionText {
                                Layout.fillWidth: true

                                text: "字段映射"
                            }

                            ColumnLayout {
                                Layout.fillWidth: true

                                enabled: dlg.editable

                                spacing: 9

                                FieldEditor {
                                    id: dateField

                                    caption: "日期列"
                                    fieldKey: "date_col"

                                    tip: "选择包含日期或完整采集时间的字段。"
                                }

                                FieldEditor {
                                    id: timeField

                                    caption: "时间列"
                                    fieldKey: "time_col"

                                    optional: true

                                    enabled: !dlg.multi

                                    tip: dlg.multi
                                         ? "宽表或示数表时无需选择时间列，"
                                           + "时间点由已有读取逻辑处理。"
                                         : "可选。日期与时间分别存储时选择时间列。"
                                }

                                FieldEditor {
                                    id: assetField

                                    caption: "资产列"
                                    fieldKey: "asset_col"

                                    optional: true

                                    tip: "可选。用于区分不同资产或计量对象。"
                                }

                                FieldEditor {
                                    id: loadField

                                    visible: !dlg.multi

                                    caption: dlg.accumulated
                                             ? "示数列"
                                             : "负荷列"

                                    fieldKey: "load_col"

                                    tip: dlg.accumulated
                                         ? "选择包含累计电度的字段。"
                                         : "选择包含负荷数据的字段。"
                                }
                            }

                            Text {
                                Layout.fillWidth: true

                                visible: !dlg.multi

                                text: "时间列与资产列为可选字段。"

                                color: theme.textTertiary
                                font.pixelSize: theme.fCaption

                                textFormat: Text.PlainText
                                wrapMode: Text.Wrap
                            }

                            // 多列负荷设置
                            HorizontalRule {
                                Layout.topMargin: 5
                                Layout.bottomMargin: 4

                                visible: dlg.multi
                            }

                            ColumnLayout {
                                Layout.fillWidth: true

                                visible: dlg.multi
                                enabled: dlg.editable

                                spacing: 8

                                RowLayout {
                                    Layout.fillWidth: true

                                    spacing: 8

                                    SectionText {
                                        Layout.fillWidth: true

                                        text: dlg.fmt === "accumulated"
                                              ? "正向有功示数列"
                                              : "负荷列"
                                    }

                                    CaptionText {
                                        text: "已选择 "
                                              + dlg.selectedLoadCount
                                              + " 列"

                                        color: dlg.selectedLoadCount > 0
                                               ? theme.textSecondary
                                               : theme.textTertiary
                                    }
                                }

                                LgBtn {
                                    Layout.fillWidth: true

                                    text: dlg.pickingLoads
                                          ? "完成选择"
                                          : "选择负荷列…"

                                    variant: dlg.pickingLoads
                                             ? "primary"
                                             : "secondary"

                                    onClicked: {
                                        if (dlg.pickingLoads)
                                            dlg.endLoadSelection()
                                        else
                                            dlg.beginLoadSelection()
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true

                                    text: dlg.pickingLoads
                                          ? "在右侧字段表中勾选负荷列，"
                                            + "可结合列名搜索核对样例。"
                                          : "在右侧字段表核对用途和样例，"
                                            + "选择需要参与计算的字段。"

                                    color: theme.textTertiary
                                    font.pixelSize: theme.fCaption

                                    textFormat: Text.PlainText
                                    wrapMode: Text.Wrap
                                }
                            }

                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 4
                            }
                        }
                    }
                }

                // -----------------------------------------------------
                // 右侧：字段核对表
                // -----------------------------------------------------

                Rectangle {
                    id: tablePane

                    SplitView.fillWidth: true

                    SplitView.minimumWidth:
                        Math.min(
                            560,
                            Math.max(460, mainSplit.width - 342)
                        )

                    color: theme.surface

                    ColumnLayout {
                        anchors.fill: parent

                        spacing: 0

                        // 标题与映射统计
                        RowLayout {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 43
                            Layout.minimumHeight: 43

                            Layout.leftMargin: 16
                            Layout.rightMargin: 16

                            spacing: 10

                            SectionText {
                                text: dlg.pickingLoads
                                      ? "选择负荷列"
                                      : "工作表字段"
                            }

                            CaptionText {
                                visible: dlg.hasColumns

                                text: dlg.cols.length + " 列"

                                color: theme.textSecondary
                            }

                            CaptionText {
                                visible: dlg.hasColumns
                                         && tablePane.width >= 620

                                text: "已采样 "
                                      + dlg.sampleCount
                                      + " 行"

                                color: theme.textTertiary
                            }

                            Item {
                                Layout.fillWidth: true
                            }

                            CaptionText {
                                visible: dlg.hasColumns

                                text: dlg.pickingLoads
                                      ? "已选择 "
                                        + dlg.selectedLoadCount
                                        + " 列"
                                      : "已映射 "
                                        + dlg.mappedCount
                                        + " 列"

                                color: theme.textSecondary

                                font.weight: Font.DemiBold
                            }

                            CaptionText {
                                visible: dlg.hasColumns
                                         && !dlg.pickingLoads
                                         && dlg.unmappedCount > 0
                                         && tablePane.width >= 560

                                text: "未映射 "
                                      + dlg.unmappedCount
                                      + " 列"

                                color: theme.textTertiary
                            }
                        }

                        // 工具栏：搜索、筛选、原始数据
                        RowLayout {
                            Layout.fillWidth: true

                            Layout.preferredHeight: 42
                            Layout.minimumHeight: 42

                            Layout.leftMargin: 14
                            Layout.rightMargin: 14
                            Layout.bottomMargin: 6

                            spacing: 10

                            TextField {
                                id: columnSearch

                                Layout.fillWidth: true
                                Layout.minimumWidth: 105
                                Layout.preferredWidth: 220
                                Layout.maximumWidth: 320
                                Layout.preferredHeight: theme.inputHeight

                                enabled: dlg.hasColumns

                                placeholderText: "搜索列名…"

                                selectByMouse: true
                                hoverEnabled: true

                                leftPadding: 10
                                rightPadding: text.length > 0 ? 34 : 10

                                color: theme.textPrimary
                                placeholderTextColor: theme.textTertiary

                                selectionColor: theme.accent
                                selectedTextColor: theme.onAccent

                                font.pixelSize: theme.fControl

                                background: Rectangle {
                                    radius: theme.radiusCtl

                                    color: columnSearch.enabled
                                           ? theme.surfaceInput
                                           : theme.disabledBg

                                    border.width:
                                        columnSearch.activeFocus ? 2 : 1

                                    border.color:
                                        columnSearch.activeFocus
                                        ? theme.focus
                                        : columnSearch.hovered
                                          ? theme.borderStrong
                                          : theme.border
                                }

                                ToolButton {
                                    id: clearSearch

                                    anchors.right: parent.right
                                    anchors.rightMargin: 3
                                    anchors.verticalCenter:
                                        parent.verticalCenter

                                    width: 26
                                    height: 26

                                    visible: columnSearch.text.length > 0

                                    text: "×"

                                    font.pixelSize: theme.fBodyStrong

                                    Accessible.name: "清除搜索"

                                    background: Rectangle {
                                        radius: theme.radiusCtl

                                        color: clearSearch.down
                                               ? theme.surfacePressed
                                               : clearSearch.hovered
                                                 ? theme.surfaceHover
                                                 : theme.transparent
                                    }

                                    contentItem: Text {
                                        text: clearSearch.text
                                        color: theme.textSecondary

                                        font: clearSearch.font

                                        horizontalAlignment:
                                            Text.AlignHCenter

                                        verticalAlignment:
                                            Text.AlignVCenter
                                    }

                                    onClicked: {
                                        columnSearch.clear()
                                        columnSearch.forceActiveFocus()
                                    }
                                }

                                onTextChanged: {
                                    fieldList.currentIndex = -1
                                    fieldList.positionViewAtBeginning()
                                }
                            }

                            CompactCheck {
                                id: unmappedOnly

                                visible: !dlg.pickingLoads
                                enabled: dlg.hasColumns

                                text: "仅看未映射"

                                onToggled: {
                                    fieldList.currentIndex = -1
                                    fieldList.positionViewAtBeginning()
                                }
                            }

                            CompactCheck {
                                id: selectedOnly

                                visible: dlg.pickingLoads
                                enabled: dlg.hasColumns

                                text: "仅看已选"

                                onToggled: {
                                    fieldList.currentIndex = -1
                                    fieldList.positionViewAtBeginning()
                                }
                            }

                            Item {
                                Layout.fillWidth: true
                                Layout.minimumWidth: 0
                                Layout.preferredWidth: 1
                            }

                            LgBtn {
                                visible: !dlg.pickingLoads

                                text: "查看原始数据"

                                variant: "ghost"
                                size: "sm"

                                enabled: dlg.hasColumns

                                onClicked: dlg.openRawData()

                                ToolTip.visible: hovered
                                ToolTip.delay: 500

                                ToolTip.text:
                                    "按工作表原始列顺序查看已读取的样例数据。"
                            }

                            LgBtn {
                                visible: dlg.pickingLoads

                                text: "完成选择"

                                variant: "secondary"
                                size: "sm"

                                enabled: dlg.editable

                                onClicked: dlg.endLoadSelection()
                            }
                        }

                        HorizontalRule {}

                        // 不同状态共享同一块可用区域，避免加载时布局跳动。
                        Item {
                            id: fieldArea

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumHeight: 0

                            clip: true

                            // -----------------------------------------
                            // 正常字段表
                            // -----------------------------------------

                            Item {
                                id: tableViewport

                                anchors.fill: parent

                                visible: dlg.hasColumns

                                clip: true

                                Flickable {
                                    id: tableFlick

                                    anchors.fill: parent

                                    clip: true

                                    boundsBehavior:
                                        Flickable.StopAtBounds

                                    flickableDirection:
                                        Flickable.HorizontalFlick

                                    // 保证用途、类型及三个样例列有可读宽度。
                                    contentWidth: Math.max(
                                        width,
                                        630
                                        + (dlg.accumulated ? 24 : 0)
                                        + (dlg.pickingLoads ? 46 : 0)
                                    )

                                    contentHeight: height

                                    interactive: contentWidth > width

                                    ScrollBar.horizontal: ScrollBar {
                                        id: tableHorizontalBar

                                        policy: tableFlick.contentWidth
                                                > tableFlick.width
                                                ? ScrollBar.AsNeeded
                                                : ScrollBar.AlwaysOff
                                    }

                                    Item {
                                        width: tableFlick.contentWidth
                                        height: tableFlick.height

                                        FieldLine {
                                            id: fieldHeader

                                            anchors.left: parent.left
                                            anchors.right: parent.right
                                            anchors.top: parent.top

                                            heading: true

                                            z: 2
                                        }

                                        ListView {
                                            id: fieldList

                                            anchors.left: parent.left
                                            anchors.right: parent.right
                                            anchors.top: fieldHeader.bottom
                                            anchors.bottom: parent.bottom

                                            anchors.bottomMargin:
                                                tableFlick.contentWidth
                                                > tableFlick.width
                                                ? 12
                                                : 0

                                            clip: true

                                            boundsBehavior:
                                                Flickable.StopAtBounds

                                            reuseItems: true

                                            cacheBuffer: 160

                                            currentIndex: -1

                                            keyNavigationEnabled: true

                                            // 数量相同时不重置模型，
                                            // 勾选负荷列时保留当前位置。
                                            model: dlg.filteredIndices.length

                                            delegate: FieldLine {
                                                required property int index

                                                width: fieldList.width

                                                viewIndex: index

                                                sourceIndex: {
                                                    var indices =
                                                        dlg.filteredIndices

                                                    return index >= 0
                                                            && index
                                                               < indices.length
                                                           ? indices[index]
                                                           : -1
                                                }
                                            }

                                            ScrollBar.vertical: ScrollBar {
                                                parent: tableViewport

                                                anchors.top: parent.top
                                                anchors.topMargin:
                                                    dlg.fieldHeaderHeight

                                                anchors.bottom: parent.bottom
                                                anchors.bottomMargin:
                                                    tableFlick.contentWidth
                                                    > tableFlick.width
                                                    ? 12
                                                    : 0

                                                anchors.right: parent.right

                                                policy: ScrollBar.AsNeeded

                                                z: 5
                                            }

                                            Keys.onSpacePressed:
                                                function(event) {
                                                    if (!dlg.pickingLoads
                                                            || !dlg.multi
                                                            || currentIndex < 0
                                                            || currentIndex
                                                               >= count) {
                                                        event.accepted = false
                                                        return
                                                    }

                                                    dlg.toggleFieldLoad(
                                                        dlg.filteredIndices[
                                                            currentIndex
                                                        ]
                                                    )

                                                    event.accepted = true
                                                }
                                        }
                                    }
                                }

                                // 无搜索结果或筛选结果
                                ColumnLayout {
                                    anchors.centerIn: parent

                                    width: Math.max(
                                        0,
                                        Math.min(
                                            400,
                                            parent.width - 40
                                        )
                                    )

                                    visible: dlg.filteredIndices.length === 0

                                    spacing: 10

                                    BodyText {
                                        Layout.fillWidth: true

                                        text: {
                                            if (dlg.searchKeyword.length > 0)
                                                return "没有匹配的字段"

                                            if (dlg.pickingLoads
                                                    && selectedOnly.checked) {
                                                return "尚未选择负荷列"
                                            }

                                            if (unmappedOnly.checked)
                                                return "所有字段均已映射"

                                            return "没有可显示的字段"
                                        }

                                        horizontalAlignment:
                                            Text.AlignHCenter

                                        color: theme.textSecondary
                                    }

                                    LgBtn {
                                        Layout.alignment: Qt.AlignHCenter

                                        text: "清除筛选"

                                        variant: "ghost"
                                        size: "sm"

                                        onClicked: dlg.resetFilters()
                                    }
                                }
                            }

                            // -----------------------------------------
                            // 加载状态
                            // -----------------------------------------

                            ColumnLayout {
                                anchors.centerIn: parent

                                visible: dlg.reading

                                spacing: 12

                                BusyIndicator {
                                    Layout.alignment: Qt.AlignHCenter

                                    Layout.preferredWidth: 40
                                    Layout.preferredHeight: 40

                                    running: dlg.reading
                                }

                                BodyText {
                                    Layout.alignment: Qt.AlignHCenter

                                    text: "正在读取列名与样例…"
                                    color: theme.textSecondary
                                }
                            }

                            // -----------------------------------------
                            // 空状态
                            // -----------------------------------------

                            ColumnLayout {
                                anchors.centerIn: parent

                                visible: !dlg.reading
                                         && !dlg.readFailed
                                         && !dlg.hasColumns

                                spacing: 10

                                SectionText {
                                    Layout.alignment: Qt.AlignHCenter

                                    text: "请选择工作表"
                                }

                                CaptionText {
                                    Layout.alignment: Qt.AlignHCenter

                                    text: "读取工作表后，可在这里核对字段与数据样例。"

                                    color: theme.textTertiary
                                }
                            }

                            // -----------------------------------------
                            // 列名读取失败
                            // -----------------------------------------

                            ScrollView {
                                id: errorScroll

                                anchors.fill: parent
                                anchors.margins: 18

                                visible: dlg.readFailed && !dlg.reading

                                clip: true

                                contentWidth: availableWidth

                                ScrollBar.horizontal.policy:
                                    ScrollBar.AlwaysOff

                                ColumnLayout {
                                    width: errorScroll.availableWidth

                                    spacing: 12

                                    Rectangle {
                                        Layout.fillWidth: true

                                        implicitHeight:
                                            errorDetails.implicitHeight + 28

                                        color: theme.dangerBg

                                        radius: theme.radiusWork

                                        ColumnLayout {
                                            id: errorDetails

                                            anchors.left: parent.left
                                            anchors.right: parent.right
                                            anchors.top: parent.top

                                            anchors.margins: 14

                                            spacing: 8

                                            SectionText {
                                                Layout.fillWidth: true

                                                text: "列名读取失败"

                                                color: theme.danger
                                            }

                                            Text {
                                                Layout.fillWidth: true

                                                text: dlg.ui.error || ""

                                                color: theme.textPrimary

                                                font.pixelSize: theme.fBody

                                                textFormat: Text.PlainText
                                                wrapMode: Text.WrapAnywhere
                                            }
                                        }
                                    }

                                    Text {
                                        Layout.fillWidth: true

                                        text: dlg.ui.is_csv
                                              ? "请检查标题行、文件编码和分隔符，"
                                                + "修改后重试。"
                                              : "请检查工作表和标题行设置，"
                                                + "修改后重试。"

                                        color: theme.textSecondary
                                        font.pixelSize: theme.fBody

                                        textFormat: Text.PlainText
                                        wrapMode: Text.Wrap
                                    }

                                    RowLayout {
                                        Layout.fillWidth: true

                                        spacing: 8

                                        LgBtn {
                                            text: "重试"

                                            variant: "primary"

                                            enabled: !dlg.reading

                                            onClicked: dlg.refreshColumns()
                                        }

                                        LgBtn {
                                            text: "跳过此文件"

                                            variant: "secondary"

                                            onClicked: dlg.skipFile()

                                            ToolTip.visible: hovered
                                            ToolTip.delay: 500

                                            ToolTip.text:
                                                "跳过此文件中的所有工作表，"
                                                + "继续处理下一个文件。"
                                        }

                                        LgBtn {
                                            text: "取消全部"

                                            variant: "ghost"

                                            onClicked: dlg.cancelAll()
                                        }
                                    }
                                }
                            }
                        }

                        // 表格状态：样例来源、过滤结果、样例警告
                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 29
                            Layout.minimumHeight: 29

                            visible: dlg.hasColumns

                            color: theme.surface

                            Rectangle {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.top: parent.top

                                height: 1
                                color: theme.borderSubtle
                            }

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 14

                                spacing: 12

                                CaptionText {
                                    text: dlg.filteredIndices.length
                                          === dlg.cols.length
                                          ? "共 " + dlg.cols.length + " 列"
                                          : "显示 "
                                            + dlg.filteredIndices.length
                                            + " / "
                                            + dlg.cols.length
                                            + " 列"

                                    color: theme.textTertiary
                                }

                                CaptionText {
                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    text: dlg.page.sample_warning || ""

                                    color: theme.warn

                                    HoverHandler {
                                        id: sampleWarningHover
                                    }

                                    ToolTip.visible:
                                        sampleWarningHover.hovered
                                        && text.length > 0

                                    ToolTip.delay: 400
                                    ToolTip.text: text
                                }

                                CaptionText {
                                    visible: dlg.sampleCount > 0

                                    text: "样例来源：第 "
                                          + (dlg.headerRow + 1)
                                          + "–"
                                          + (dlg.headerRow
                                             + Math.min(
                                                 3,
                                                 dlg.sampleCount
                                             ))
                                          + " 行"

                                    color: theme.textTertiary
                                }
                            }
                        }
                    }
                }
            }

            // ---------------------------------------------------------
            // 4. 固定校验与后端提示
            // ---------------------------------------------------------

            HorizontalRule {}

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 40
                Layout.minimumHeight: 40
                Layout.maximumHeight: 40

                color: dlg.validationBackground

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 18
                    anchors.rightMargin: 14

                    spacing: 10

                    Rectangle {
                        Layout.preferredWidth: 7
                        Layout.preferredHeight: 7

                        radius: 3.5

                        color: dlg.validationInk
                    }

                    BodyText {
                        id: validationLabel

                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: dlg.validationText

                        color: dlg.validationInk

                        HoverHandler {
                            id: validationHover
                        }

                        ToolTip.visible: validationHover.hovered
                                         && truncated

                        ToolTip.delay: 400
                        ToolTip.text: text
                    }

                    LgBtn {
                        visible: dlg.missingField.length > 0
                                 && dlg.hasColumns

                        text: "定位字段"

                        variant: "ghost"
                        size: "sm"

                        onClicked: dlg.locateField()
                    }

                    Rectangle {
                        Layout.preferredWidth: 1
                        Layout.preferredHeight: 17

                        visible: dlg.backendNotes.length > 0
                                 && workspace.width >= 940

                        color: theme.borderSubtle
                    }

                    CaptionText {
                        Layout.preferredWidth: Math.min(
                            290,
                            workspace.width * 0.25
                        )

                        Layout.minimumWidth: 0

                        visible: dlg.backendNotes.length > 0
                                 && workspace.width >= 940

                        text: dlg.backendNotes.replace(/\n/g, " · ")

                        color: theme.textSecondary

                        HoverHandler {
                            id: backendNoteHover
                        }

                        ToolTip.visible: backendNoteHover.hovered

                        ToolTip.delay: 450
                        ToolTip.text: dlg.backendNotes
                    }

                    LgBtn {
                        visible: dlg.backendNotes.length > 0

                        text: "查看提示"

                        variant: "ghost"
                        size: "sm"

                        onClicked: dlg.showNotice(
                            "映射与读取提示",
                            dlg.backendNotes
                        )
                    }
                }
            }

            // ---------------------------------------------------------
            // 5. 配置保存与批量应用
            // ---------------------------------------------------------

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 42
                Layout.minimumHeight: 42
                Layout.maximumHeight: 42

                color: theme.surface

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 15
                    anchors.rightMargin: 15

                    spacing: 20

                    CompactCheck {
                        id: saveConfig

                        text: "保存此配置以便下次自动推荐"

                        checked: true
                    }

                    CompactCheck {
                        id: applySheets

                        visible: !!dlg.ui.multi_sheet

                        text: "应用到所有工作表"
                    }

                    CompactCheck {
                        id: applyFiles

                        visible: !!dlg.ui.multi_file

                        text: "应用到本次所有文件"

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text:
                            "将此映射应用于之后所有相同结构的文件，"
                            + "跳过手动确认。"
                    }

                    Item {
                        Layout.fillWidth: true
                    }
                }
            }

            HorizontalRule {}

            // ---------------------------------------------------------
            // 6. 固定操作栏
            // ---------------------------------------------------------

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 56
                Layout.minimumHeight: 56
                Layout.maximumHeight: 56

                color: theme.surfaceSubtle

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16

                    spacing: 8

                    LgBtn {
                        text: "智能识别"

                        variant: "secondary"

                        enabled: dlg.editable

                        onClicked: dlg.api.recognize()
                    }

                    LgBtn {
                        text: "上次配置"

                        variant: "secondary"

                        enabled: dlg.editable

                        onClicked: dlg.api.useLast()
                    }

                    LgBtn {
                        text: "撤销上次映射"

                        variant: "ghost"

                        enabled: dlg.editable
                                 && !!dlg.ui.can_undo

                        onClicked: dlg.api.undo()

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text:
                            "恢复到上次自动识别、应用上次配置"
                            + "或可视化选列之前的状态。"
                    }

                    Item {
                        Layout.fillWidth: true
                    }

                    LgBtn {
                        text: "跳过此文件"

                        variant: "ghost"

                        onClicked: dlg.skipFile()

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text:
                            "跳过此文件中的所有工作表，"
                            + "继续处理下一个文件。"
                    }

                    LgBtn {
                        text: "取消全部"

                        variant: "secondary"

                        onClicked: dlg.cancelAll()
                    }

                    LgBtn {
                        Layout.preferredWidth: 104

                        text: "确认"

                        variant: "primary"
                        size: "lg"

                        enabled: dlg.editable

                        onClicked: dlg.finish()

                        ToolTip.visible: hovered
                        ToolTip.delay: 500

                        ToolTip.text: "确认当前映射并继续（Ctrl+Enter）"
                    }
                }
            }
        }
    }

    // -----------------------------------------------------------------
    // 快捷键
    // -----------------------------------------------------------------

    Shortcut {
        sequence: "Escape"

        enabled: dlg.visible && !dlg.subDialogVisible

        onActivated: dlg.cancelAll()
    }

    Shortcut {
        sequence: "Ctrl+Return"

        enabled: dlg.visible
                 && dlg.editable
                 && !dlg.subDialogVisible

        onActivated: dlg.finish()
    }

    Shortcut {
        sequence: "Ctrl+F"

        enabled: dlg.visible
                 && dlg.hasColumns
                 && !dlg.subDialogVisible

        onActivated: {
            columnSearch.forceActiveFocus()
            columnSearch.selectAll()
        }
    }

    // -----------------------------------------------------------------
    // 原始数据样例
    //
    // 不新增任何后端接口。按 page.rows 已提供的三个样例重新排列，
    // 还原成工作表的横向列结构，不宣称已读取整份原始数据。
    // -----------------------------------------------------------------

    Dialog {
        id: rawDlg

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true
        focus: true

        padding: 18

        width: Math.min(
            1050,
            Math.max(280, parent.width - 56)
        )

        height: Math.min(
            390,
            Math.max(230, parent.height - 56)
        )

        closePolicy: Popup.CloseOnEscape

        header: null
        footer: null

        palette.windowText: theme.textPrimary
        palette.text: theme.textPrimary
        palette.buttonText: theme.textPrimary
        palette.window: theme.surface
        palette.base: theme.surfaceInput
        palette.button: theme.surfaceRaised
        palette.highlight: theme.accent
        palette.highlightedText: theme.onAccent

        background: Rectangle {
            color: theme.surface

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.borderStrong
        }

        contentItem: ColumnLayout {
            spacing: 12

            RowLayout {
                Layout.fillWidth: true

                spacing: 12

                Text {
                    text: "原始数据样例"

                    color: theme.textPrimary

                    font.pixelSize: theme.fDialogTitle
                    font.weight: Font.DemiBold
                }

                CaptionText {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: dlg.ui.file_name || ""

                    color: theme.textSecondary

                    elide: Text.ElideMiddle
                }

                CaptionText {
                    text: dlg.cols.length + " 列"
                }
            }

            CaptionText {
                Layout.fillWidth: true

                text: "按工作表原始列顺序显示已读取的样例，"
                      + "最多展示 3 行。可横向滚动核对全部字段。"

                color: theme.textSecondary
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.minimumHeight: 0

                color: theme.surfaceInput

                radius: theme.radiusWork

                border.width: 1
                border.color: theme.border

                clip: true

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 1

                    spacing: 0

                    // 左边固定工作表行号。
                    Column {
                        Layout.preferredWidth: 72
                        Layout.fillHeight: true
                        Layout.alignment: Qt.AlignTop

                        clip: true

                        Rectangle {
                            width: 72
                            height: 36

                            color: theme.surfaceSubtle

                            Text {
                                anchors.centerIn: parent

                                text: "行号"

                                color: theme.textSecondary

                                font.pixelSize: theme.fTableHeader
                                font.weight: Font.DemiBold
                            }

                            Rectangle {
                                anchors.right: parent.right

                                width: 1
                                height: parent.height

                                color: theme.borderSubtle
                            }

                            Rectangle {
                                anchors.bottom: parent.bottom

                                width: parent.width
                                height: 1

                                color: theme.border
                            }
                        }

                        Repeater {
                            model: Math.min(3, dlg.sampleCount)

                            delegate: Rectangle {
                                required property int index

                                width: 72
                                height: 36

                                color: theme.surfaceSubtle

                                Text {
                                    anchors.centerIn: parent

                                    text: String(
                                        dlg.headerRow + index + 1
                                    )

                                    color: theme.textSecondary

                                    font.pixelSize: theme.fTable
                                }

                                Rectangle {
                                    anchors.right: parent.right

                                    width: 1
                                    height: parent.height

                                    color: theme.borderSubtle
                                }

                                Rectangle {
                                    anchors.bottom: parent.bottom

                                    width: parent.width
                                    height: 1

                                    color: theme.borderSubtle
                                }
                            }
                        }
                    }

                    ListView {
                        id: rawColumns

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        clip: true

                        orientation: ListView.Horizontal

                        boundsBehavior: Flickable.StopAtBounds

                        reuseItems: true

                        model: dlg.cols.length

                        ScrollBar.horizontal: ScrollBar {
                            policy: ScrollBar.AsNeeded
                        }

                        delegate: Item {
                            id: rawColumn

                            required property int index

                            readonly property string columnName:
                                index >= 0 && index < dlg.cols.length
                                ? String(dlg.cols[index])
                                : ""

                            readonly property var sourceRow:
                                dlg.rowForColumn(index)

                            width: 158
                            height: rawColumns.height

                            Column {
                                width: parent.width

                                Rectangle {
                                    width: rawColumn.width
                                    height: 36

                                    color: theme.surfaceSubtle

                                    Text {
                                        anchors.fill: parent
                                        anchors.leftMargin: 10
                                        anchors.rightMargin: 10

                                        text: rawColumn.columnName

                                        color: theme.textPrimary

                                        font.pixelSize: theme.fTableHeader
                                        font.weight: Font.DemiBold

                                        verticalAlignment: Text.AlignVCenter
                                        textFormat: Text.PlainText
                                        elide: Text.ElideRight
                                    }

                                    Rectangle {
                                        anchors.right: parent.right

                                        width: 1
                                        height: parent.height

                                        color: theme.borderSubtle
                                    }

                                    Rectangle {
                                        anchors.bottom: parent.bottom

                                        width: parent.width
                                        height: 1

                                        color: theme.border
                                    }

                                    HoverHandler {
                                        id: rawHeadingHover
                                    }

                                    ToolTip.visible: rawHeadingHover.hovered
                                    ToolTip.delay: 500
                                    ToolTip.text: rawColumn.columnName
                                }

                                Repeater {
                                    model: Math.min(3, dlg.sampleCount)

                                    delegate: Rectangle {
                                        id: rawCell

                                        required property int index

                                        readonly property string value:
                                            dlg.sampleValue(
                                                rawColumn.sourceRow,
                                                index
                                            )

                                        width: rawColumn.width
                                        height: 36

                                        color: rawCellHover.hovered
                                               ? theme.surfaceHover
                                               : theme.surface

                                        Text {
                                            anchors.fill: parent
                                            anchors.leftMargin: 10
                                            anchors.rightMargin: 10

                                            text: rawCell.value

                                            color: theme.textPrimary

                                            font.pixelSize: theme.fTable

                                            verticalAlignment:
                                                Text.AlignVCenter

                                            textFormat: Text.PlainText
                                            elide: Text.ElideRight
                                        }

                                        Rectangle {
                                            anchors.right: parent.right

                                            width: 1
                                            height: parent.height

                                            color: theme.borderSubtle
                                        }

                                        Rectangle {
                                            anchors.bottom: parent.bottom

                                            width: parent.width
                                            height: 1

                                            color: theme.borderSubtle
                                        }

                                        HoverHandler {
                                            id: rawCellHover
                                        }

                                        ToolTip.visible:
                                            rawCellHover.hovered
                                            && rawCell.value.length > 0

                                        ToolTip.delay: 500
                                        ToolTip.text: rawCell.value
                                    }
                                }
                            }
                        }
                    }
                }

                CaptionText {
                    anchors.centerIn: parent

                    visible: dlg.sampleCount === 0

                    text: "暂无可显示的样例数据"
                    color: theme.textTertiary
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Item {
                    Layout.fillWidth: true
                }

                LgBtn {
                    text: "关闭"

                    variant: "primary"

                    onClicked: rawDlg.close()
                }
            }
        }
    }

    // -----------------------------------------------------------------
    // 后端 notice 与读取提示
    // -----------------------------------------------------------------

    Dialog {
        id: noticeDlg

        property string noticeTitle: ""
        property string noticeText: ""

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true
        focus: true

        width: Math.min(
            520,
            Math.max(260, parent.width - 40)
        )

        height: Math.min(
            Math.max(190, parent.height - 40),
            Math.max(
                182,
                noticeMessage.implicitHeight + 132
            )
        )

        padding: 18

        closePolicy: Popup.CloseOnEscape

        header: null
        footer: null

        palette.windowText: theme.textPrimary
        palette.text: theme.textPrimary
        palette.buttonText: theme.textPrimary
        palette.window: theme.surface
        palette.base: theme.surfaceInput
        palette.button: theme.surfaceRaised
        palette.highlight: theme.accent
        palette.highlightedText: theme.onAccent

        background: Rectangle {
            color: theme.surface

            radius: theme.radiusPanel

            border.width: 1
            border.color: theme.borderStrong
        }

        onOpened: {
            noticeScroll.contentItem.contentY = 0
        }

        contentItem: ColumnLayout {
            spacing: 14

            Text {
                Layout.fillWidth: true

                text: noticeDlg.noticeTitle

                color: theme.textPrimary

                font.pixelSize: theme.fDialogTitle
                font.weight: Font.DemiBold

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            ScrollView {
                id: noticeScroll

                Layout.fillWidth: true
                Layout.fillHeight: true

                Layout.minimumHeight: 0

                clip: true

                contentWidth: availableWidth
                contentHeight: noticeMessage.implicitHeight

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                Text {
                    id: noticeMessage

                    width: Math.max(
                        0,
                        noticeScroll.availableWidth - 8
                    )

                    text: noticeDlg.noticeText

                    color: theme.textSecondary

                    font.pixelSize: theme.fBody

                    textFormat: Text.PlainText
                    wrapMode: Text.WrapAnywhere
                }
            }

            LgBtn {
                Layout.alignment: Qt.AlignRight

                text: "知道了"

                variant: "primary"

                onClicked: noticeDlg.close()
            }
        }
    }
}
```

### 改了什么 / 接口保持

- **整体布局**：44 px 步骤栏、48 px 文件上下文栏、320 px 左侧设置、6 px 可拖动分隔条、右侧自适应核对表、固定底部操作栏。
- **字段核对**：32 px 表头及字段行，保留序号、列名、推断类型、三个样例，新增用途、自动识别标记、搜索及未映射筛选。
- **负荷选列**：将原有小列表改为右侧字段表勾选模式，仍通过 `api.toggleLoad()` 逐列更新。
- **视觉规范**：去除黄色推荐背景及硬编码颜色，使用已列出的 Fluent token，当前选中行才使用 `selection`。
- **状态与校验**：覆盖加载、空态、读取失败、重试、缺少必填字段及定位；不根据时间点数量阻止确认。
- **兼容性**：保留 `Dialog`、`openFor()`、尺寸恢复与保存、全部既有 API 调用、按钮文案、四种格式及批量应用选项。
- **接口边界**：现有源码没有文件序号、总文件数及快速模式字段，因此仅显示多文件标识；原始数据仅展示后端已有样例，不虚构接口。
- **验证说明**：当前未实际运行 PySide6 6.11、`qmllint` 或项目 e2e，需在项目环境中验证。