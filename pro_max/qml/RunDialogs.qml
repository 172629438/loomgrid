import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Effects
import "../../qml_kit"

Dialog {
    enter: LgPopupIn {}
    exit: LgPopupOut {}
    id: root

    parent: Overlay.overlay
    anchors.centerIn: parent

    width: Math.min(parent.width - 60, 980)
    height: Math.min(parent.height - 60, 700)

    modal: true
    focus: true
    padding: 16
    closePolicy: Popup.NoAutoClose

    property int token: -1
    property string kind: ""
    property var payload: ({})
    property var initial: ({})
    property var sheets: []
    property var columns: []
    property var optionalColumns: [""]
    property int sheetIndex: 0
    property int previewIndex: 0
    property string previewSource: ""
    property string validationError: ""
    // 主工作区取景源：由 Main.qml 注入；空时退化为纯玻璃渐变。
    property Item backdropSource: null

    title: kind === "mapping" ? qsTr("配置字段映射 · 阶段 1/4")
         : kind === "preview" ? qsTr("预览与参数 · 阶段 4/4")
         : qsTr("导出确认 · 生成前的清单")

    background: Item {
        id: glassBack

        function refreshBackdrop() {
            if (!root.backdropSource)
                return
            var p = glassBack.mapToItem(root.backdropSource, 0, 0)
            backdropShot.sourceRect = Qt.rect(p.x, p.y, glassBack.width, glassBack.height)
            backdropShot.scheduleUpdate()
        }

        onVisibleChanged: { if (visible) Qt.callLater(refreshBackdrop) }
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
            sourceRect: Qt.rect(0, 0, glassBack.width, glassBack.height)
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
            radius: theme.radiusPanel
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

    ListModel { id: groups }
    ListModel { id: loads }

    function indexOfValue(list, value) {
        for (var i = 0; i < list.length; ++i) {
            if (list[i] === value)
                return i
        }
        return 0
    }

    function loadSheet(index, useMemory) {
        sheetIndex = index
        var sheet = sheets[index]

        columns = (payload.columns || {})[sheet] || []
        optionalColumns = [""].concat(columns)

        var suggested = (payload.suggested || {})[sheet] || {}
        var saved = payload.saved_mapping || {}

        if (useMemory && saved.date_col)
            suggested = saved

        dateCombo.currentIndex = indexOfValue(
                    columns, suggested.date_col || columns[0] || "")

        timeCombo.currentIndex = indexOfValue(
                    optionalColumns, suggested.time_col || "")

        assetCombo.currentIndex = indexOfValue(
                    optionalColumns, suggested.asset_col || "")

        var lc = suggested.load_col || []
        if (!Array.isArray(lc))
            lc = [lc]

        loadCombo.currentIndex = indexOfValue(columns, lc[0] || "")

        var format = suggested.format_type || "long"

        fmtLong.checked = format === "long"
        fmtWide.checked = format === "wide"
                || format === "wide_transposed"
        fmtAcc.checked = format === "accumulated"

        loads.clear()

        for (var i = 0; i < columns.length; ++i) {
            loads.append({
                "columnName": String(columns[i]),
                "included": lc.indexOf(columns[i]) >= 0
            })
        }
    }

    function addGroup(index, summary) {
        groups.append({
            "originalIndex": index,
            "titleText": (summary.asset_value || qsTr("未命名"))
                         + " · " + (summary.month_str || ""),
            "detailText": (summary.date_count || 0) + qsTr(" 天 × ")
                          + (summary.time_points || 0) + qsTr(" 点"),
            "included": true
        })
    }

    function openFor(tok, type, data) {
        token = tok
        kind = type
        payload = data || {}
        initial = payload.defaults || {}
        validationError = ""
        previewSource = ""
        previewIndex = 0

        groups.clear()

        if (kind === "mapping") {
            sheets = payload.sheets || []

            sheetCombo.currentIndex = 0
            allSheets.checked = false
            allFiles.checked = false

            loadSheet(0, true)
        } else {
            var summaries = payload.summaries || []
            var i

            if (kind === "preview") {
                for (i = 0; i < summaries.length; ++i)
                    addGroup(i, summaries[i])

                multField.text = String(
                            initial.global_multiplier || 1)

                dailyBox.checked = initial.show_daily !== false
                avgBox.checked = initial.show_avg !== false
                maxBox.checked = initial.show_max_demand === true
                darkBox.checked = initial.dark_theme === true

                highlightCombo.currentIndex = Math.max(
                            0, highlightCombo.find(
                                initial.highlight_mode || "none"))
            } else {
                var selected = payload.selected_indices || []

                for (i = 0; i < selected.length; ++i) {
                    var idx = selected[i]
                    if (summaries[idx])
                        addGroup(idx, summaries[idx])
                }
            }
        }

        open()

        if (kind === "preview" && groups.count)
            Qt.callLater(refreshPreview)
    }

    function dismiss() {
        token = -1
        previewSource = ""
        close()
    }

    function cancelCurrent() {
        var current = token
        dismiss()

        if (current >= 0)
            app.cancelDialog(current)
    }

    function send(reply) {
        var current = token
        dismiss()

        if (current >= 0)
            app.answer(current, reply)
    }

    function selectedIndices() {
        var result = []

        for (var i = 0; i < groups.count; ++i) {
            var row = groups.get(i)
            if (row.included)
                result.push(row.originalIndex)
        }

        return result
    }

    function refreshPreview() {
        if (!visible || kind !== "preview" || groups.count === 0)
            return

        var mult = Number(multField.text)

        if (!isFinite(mult) || mult <= 0) {
            validationError = qsTr("倍率必须是有效的正数。")
            return
        }

        validationError = ""

        app.requestPreview(previewIndex, {
            "multiplier": mult,
            "show_daily": dailyBox.checked,
            "show_avg": avgBox.checked,
            "show_max_demand": maxBox.checked,
            "highlight_mode": highlightCombo.currentText,
            "dark_theme": darkBox.checked
        })
    }

    function submit() {
        if (kind === "mapping") {
            var format = fmtAcc.checked
                    ? "accumulated"
                    : fmtWide.checked ? "wide" : "long"

            var loadColumns = []

            if (format === "long") {
                if (loadCombo.currentText)
                    loadColumns.push(loadCombo.currentText)
            } else {
                for (var i = 0; i < loads.count; ++i) {
                    var row = loads.get(i)
                    if (row.included)
                        loadColumns.push(row.columnName)
                }
            }

            if (!sheets.length || !dateCombo.currentText
                    || !loadColumns.length) {
                validationError = qsTr("请选择工作表、日期列及有效负荷列。")
                return
            }

            send({
                "mapping": {
                    "date_col": dateCombo.currentText,
                    "time_col": timeCombo.currentText || null,
                    "asset_col": assetCombo.currentText || null,
                    "load_col": loadColumns,
                    "format_type": format,
                    "header_row": 0,
                    "delimiter": ",",
                    "convert_accumulated": format === "accumulated"
                },
                "sheet": sheets[sheetIndex],
                "apply_all_sheets": allSheets.checked,
                "apply_all_files": allFiles.checked
            })

            return
        }

        var indices = selectedIndices()

        if (!indices.length) {
            validationError = qsTr("请至少选择一个分组。")
            return
        }

        if (kind === "preview") {
            var multiplier = Number(multField.text)

            if (!isFinite(multiplier) || multiplier <= 0) {
                validationError = qsTr("倍率必须是有效的正数。")
                return
            }

            send({
                "selected_indices": indices,
                "global_multiplier": multiplier,
                "per_group_multiplier": {},
                "per_group_billing": {},
                "billing_dict": {},
                "output_dir": payload.output_dir
                              || initial.output_dir || app.outputDir,
                "show_daily": dailyBox.checked,
                "show_avg": avgBox.checked,
                "show_max_demand": maxBox.checked,
                "highlight_mode": highlightCombo.currentText,
                "dark_theme": darkBox.checked
            })
        } else {
            send({
                "indices": indices,
                "multipliers": {},
                "billings": {},
                "highlight_flags": payload.highlight_flags || {}
            })
        }
    }

    Connections {
        target: app

        function onPreviewReady(url) {
            if (root.visible && root.kind === "preview")
                root.previewSource = url + "?t=" + Date.now()
        }
    }

    Shortcut {
        sequence: "Escape"
        enabled: root.visible
        onActivated: root.cancelCurrent()
    }

    contentItem: ColumnLayout {
        spacing: 12

        RowLayout {
            Layout.fillWidth: true

            Text {
                Layout.fillWidth: true

                text: root.kind === "mapping"
                      ? root.payload.file_name || ""
                      : groups.count + qsTr(" 个分组")

                textFormat: Text.PlainText
                color: theme.textSecondary
                font.pixelSize: theme.fs3
                elide: Text.ElideMiddle
            }

            Text {
                text: root.kind === "mapping"
                      ? root.columns.length + qsTr(" 列") : ""

                color: theme.textTertiary
                font.pixelSize: theme.fs2
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: root.kind === "mapping"
            spacing: 13

            RowLayout {
                Layout.fillWidth: true

                Label { text: qsTr("工作表") }

                LgCombo {
                    Accessible.name: qsTr("工作表")
                    id: sheetCombo
                    Layout.preferredWidth: 240
                    model: root.sheets
                    enabled: root.sheets.length > 1

                    onActivated: function(index) {
                        root.loadSheet(index, false)
                    }
                }

                Item { Layout.fillWidth: true }

                LgButton {
                    implicitHeight: theme.ctlMd
                    text: qsTr("智能识别")
                    onClicked: root.loadSheet(root.sheetIndex, false)
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Label { text: qsTr("数据格式") }

                LgRadio {
                    implicitHeight: theme.ctlSm
                    id: fmtLong
                    text: qsTr("长表")
                    checked: true
                }

                LgRadio {
                    implicitHeight: theme.ctlSm
                    id: fmtWide
                    text: qsTr("宽表（多列时刻）")
                }

                LgRadio {
                    implicitHeight: theme.ctlSm
                    id: fmtAcc
                    text: qsTr("示数表（自动差分）")
                }
            }

            GridLayout {
                Layout.fillWidth: true
                columns: 4
                rowSpacing: 12
                columnSpacing: 12

                Label { text: qsTr("日期列") }

                LgCombo {
                    Accessible.name: qsTr("日期列")
                    id: dateCombo
                    model: root.columns
                    Layout.fillWidth: true
                }

                Label { text: qsTr("时间列") }

                LgCombo {
                    Accessible.name: qsTr("时间列")
                    id: timeCombo
                    model: root.optionalColumns
                    Layout.fillWidth: true
                }

                Label { text: qsTr("资产列") }

                LgCombo {
                    Accessible.name: qsTr("资产列")
                    id: assetCombo
                    model: root.optionalColumns
                    Layout.fillWidth: true
                }

                Label {
                    text: qsTr("负荷列")
                    visible: fmtLong.checked
                }

                LgCombo {
                    Accessible.name: qsTr("负荷列")
                    id: loadCombo
                    model: root.columns
                    Layout.fillWidth: true
                    visible: fmtLong.checked
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: !fmtLong.checked
                color: theme.bgRaised
                radius: theme.radiusCtl
                border.color: theme.lineSubtle

                ListView {
                    id: loadList

                    anchors.fill: parent
                    anchors.margins: 8
                    clip: true
                    model: loads

                    ScrollBar.vertical: ScrollBar {}

                    delegate: LgCheck {
                        implicitHeight: theme.ctlSm
                        required property int index
                        required property string columnName
                        required property bool included

                        width: loadList.width
                        text: columnName
                        checked: included

                        onToggled: loads.setProperty(
                                       index, "included", checked)
                    }
                }
            }

            Item {
                Layout.fillHeight: true
                visible: fmtLong.checked
            }

            RowLayout {
                LgCheck {
                    implicitHeight: theme.ctlSm
                    id: allSheets
                    text: qsTr("应用到所有工作表")
                    enabled: root.sheets.length > 1
                }

                LgCheck {
                    implicitHeight: theme.ctlSm
                    id: allFiles
                    text: qsTr("应用到所有文件")
                    enabled: app.files.length > 1
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            visible: root.kind !== "mapping"
            spacing: 12

            Rectangle {
                Layout.fillWidth: root.kind === "export_confirm"
                Layout.preferredWidth: root.kind === "preview" ? 315 : 650
                Layout.fillHeight: true

                color: theme.bgRaised
                radius: theme.radiusCtl
                border.color: theme.lineSubtle

                ListView {
                    id: groupList

                    anchors.fill: parent
                    anchors.margins: 7
                    clip: true
                    spacing: 3
                    model: groups

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Rectangle {
                        id: groupRow

                        required property int index
                        required property int originalIndex
                        required property string titleText
                        required property string detailText
                        required property bool included

                        width: groupList.width
                        height: 50
                        radius: theme.radiusCtl

                        color: root.previewIndex === originalIndex
                               && root.kind === "preview"
                               ? theme.bgPanel : "transparent"

                        MouseArea {
                            anchors.fill: parent

                            onClicked: {
                                root.previewIndex = groupRow.originalIndex
                                root.refreshPreview()
                            }
                        }

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 6
                            anchors.rightMargin: 6

                            LgCheck {
                                Accessible.name: qsTr("包含该分组")
                                implicitHeight: theme.ctlSm
                                checked: groupRow.included

                                onToggled: groups.setProperty(
                                               groupRow.index,
                                               "included", checked)
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 3

                                Text {
                                    Layout.fillWidth: true
                                    text: groupRow.titleText
                                    textFormat: Text.PlainText
                                    font.pixelSize: theme.fs3
                                    color: theme.textPrimary
                                    elide: Text.ElideRight
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: groupRow.detailText
                                    font.pixelSize: theme.fs1
                                    color: theme.textTertiary
                                    elide: Text.ElideRight
                                }
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: root.kind === "preview"
                spacing: 7

                RowLayout {
                    Layout.fillWidth: true

                    Label { text: qsTr("全局倍率") }

                    LgTextField {
                        Accessible.name: qsTr("全局倍率")
                        id: multField
                        Layout.preferredWidth: 110
                        text: "1"

                        validator: DoubleValidator {
                            bottom: 0.01
                            top: 10000
                            locale: "C"
                        }

                        onAccepted: root.refreshPreview()
                    }

                    Item { Layout.fillWidth: true }

                    LgButton {
                        implicitHeight: theme.ctlMd
                        text: qsTr("刷新预览")
                        onClicked: root.refreshPreview()
                    }
                }

                GridLayout {
                    columns: 2
                    Layout.fillWidth: true

                    LgCheck {
                        implicitHeight: theme.ctlSm
                        id: dailyBox
                        text: qsTr("显示每日曲线")
                        checked: true
                    }

                    LgCheck {
                        implicitHeight: theme.ctlSm
                        id: avgBox
                        text: qsTr("显示日均线")
                        checked: true
                    }

                    LgCheck {
                        implicitHeight: theme.ctlSm
                        id: maxBox
                        text: qsTr("显示最大需量")
                    }

                    LgCheck {
                        implicitHeight: theme.ctlSm
                        id: darkBox
                        text: qsTr("暗色图表")
                    }
                }

                RowLayout {
                    Label { text: qsTr("高亮模式") }

                    LgCombo {
                        Accessible.name: qsTr("高亮模式")
                        id: highlightCombo
                        model: ["none", "weekend", "holiday", "grouped"]
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    color: theme.bgRaised
                    radius: theme.radiusCtl
                    border.color: theme.lineSubtle

                    Image {
                        anchors.fill: parent
                        anchors.margins: 5
                        fillMode: Image.PreserveAspectFit
                        cache: false
                        source: root.previewSource
                    }

                    Label {
                        anchors.centerIn: parent
                        visible: !root.previewSource.length

                        text: groups.count
                              ? qsTr("预览图载入中…") : qsTr("没有可预览的分组")

                        color: theme.textTertiary
                    }
                }
            }
        }

        Label {
            Layout.fillWidth: true
            visible: root.validationError.length > 0
            text: root.validationError
            color: theme.danger
            wrapMode: Text.Wrap
        }

        RowLayout {
            Layout.fillWidth: true

            LgButton {
                implicitHeight: theme.ctlMd
                text: qsTr("跳过此文件")
                visible: root.kind === "mapping"
                onClicked: root.send({"skip": true})
            }

            LgButton {
                implicitHeight: theme.ctlMd
                text: qsTr("全选")
                visible: root.kind !== "mapping"

                onClicked: {
                    for (var i = 0; i < groups.count; ++i)
                        groups.setProperty(i, "included", true)
                }
            }

            LgButton {
                implicitHeight: theme.ctlMd
                text: qsTr("取消全选")
                visible: root.kind !== "mapping"

                onClicked: {
                    for (var i = 0; i < groups.count; ++i)
                        groups.setProperty(i, "included", false)
                }
            }

            Item { Layout.fillWidth: true }

            LgButton {
                implicitHeight: theme.ctlMd
                text: qsTr("取消")
                onClicked: root.cancelCurrent()
            }

            LgButton {
                implicitHeight: theme.ctlMd
                text: root.kind === "mapping" ? qsTr("确定")
                    : root.kind === "preview" ? qsTr("确定并继续")
                    : qsTr("确认生成")

                highlighted: true
                onClicked: root.submit()
            }
        }
    }
}
