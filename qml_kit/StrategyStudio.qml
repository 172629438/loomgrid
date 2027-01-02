pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "studio_parts"

// 充放策略生成器：把桌面「储能充放电配置工具 2.4」的能力接进 LoomGrid。
// 与策略管理器共用同一份 Config（price_strategies）：省份 → 策略组（适用月份）→ 时段。
// 时段以分钟制编辑，附加 price_type（尖峰/峰/平/谷/深谷）用于逐分钟 SOC 与经济估算。
// 两端共用同一份 QML：作为 StrategyManager 窗口内的「充放策略生成器」面板嵌入，
// 桥接挂在既有策略桥上（Pro: app.strategy.studio；Pro Max: strategyApi.studio）。
Rectangle {
    id: studio
    objectName: "strategyStudioPanel"

    property var bridge: null
    property int fieldRev: 0
    property string pendingDelete: ""
    property var newMonths: []
    // 图表 ↔ 表格联动：悬停行 / 选中行 / 多选批量 / 对比数据
    property int hoverIndex: -1
    property int selectedIndex: -1
    property var selectedRows: []
    property var compareData: []
    property var forecastData: ({})
    property string exportTarget: "chart"
    property string exportPath: ""
    property bool autoSave: false
    property bool allowClose: false
    readonly property var hostWindow: Window.window
    property string copyProvince: ""
    property var copyFreeMonths: []
    property var copyMonths: []
    property string renameOld: ""
    readonly property var exportBackgrounds: ["theme", "white", "lightgray", "transparent"]

    readonly property var st: bridge ? bridge.state : ({})
    readonly property var an: bridge ? bridge.analysis : ({})
    readonly property var bat: bridge ? bridge.battery : ({})
    readonly property var prc: bridge ? bridge.prices : ({})
    readonly property var style: bridge ? bridge.boundaryStyle : ({})
    readonly property var priceKeys: ["spike", "peak", "flat", "valley", "deep_valley"]
    readonly property var priceNames: [qsTr("尖峰"), qsTr("峰"), qsTr("平"), qsTr("谷"), qsTr("深谷")]

    color: theme.bg

    // ------------------------------------------------------------------
    // 通用小组件
    // ------------------------------------------------------------------




    // ------------------------------------------------------------------
    // 辅助函数
    // ------------------------------------------------------------------

    function notify(text, isError) {
        toast.text = String(text || "")
        toast.error = !!isError
        toast.visible = true
        toastTimer.restart()
    }

    function applyResult(result, okText) {
        if (result && result.ok) {
            if (okText)
                notify(okText, false)
            return true
        }
        notify(result && result.error ? result.error : qsTr("操作失败"), true)
        return false
    }

    function timeText(minutes) {
        var v = Math.max(0, Math.min(1440, Math.round(minutes)))
        var h = Math.floor(v / 60)
        var m = v % 60
        return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m
    }

    function nudgeRow(row, which, delta) {
        if (!bridge)
            return
        var start = which === "start" ? row.start + delta : row.start
        var end = which === "end" ? row.end + delta : row.end
        if (start < 0 || start > 1440 || end < 0 || end > 1440) {
            notify(qsTr("时间已到边界"), true)
            return
        }
        if (start === end) {
            notify(qsTr("开始时间与结束时间不能相同"), true)
            return
        }
        var result = bridge.updatePeriod(row.index, studio.timeText(start), studio.timeText(end), row.type, row.priceType)
        if (!result.ok)
            applyResult(result)
        fieldRev++
    }

    function fmt(value) {
        if (value === undefined || value === null || value === "")
            return ""
        var n = Number(value)
        if (!isFinite(n))
            return ""
        return String(Math.round(n * 1000) / 1000)
    }

    function fmtMoney(value) {
        var n = Number(value)
        if (!isFinite(n))
            return "-"
        return n.toFixed(2)
    }

    function tint(hex, alpha) {
        var s = String(hex || "#000000")
        if (s.charAt(0) === "#")
            s = s.substring(1)
        if (s.length === 8)
            s = s.substring(2)
        if (s.length !== 6)
            return Qt.rgba(0.5, 0.5, 0.5, alpha)
        return Qt.rgba(parseInt(s.substring(0, 2), 16) / 255,
                        parseInt(s.substring(2, 4), 16) / 255,
                        parseInt(s.substring(4, 6), 16) / 255, alpha)
    }

    function priceColor(key) {
        if (key === "spike")
            return theme.danger
        if (key === "peak")
            return theme.warn
        if (key === "valley")
            return theme.ok
        if (key === "deep_valley")
            return theme.info
        return theme.accent
    }

    function freeMonths() {
        var used = []
        var groups = bridge ? bridge.groups : []
        for (var i = 0; i < groups.length; ++i) {
            var ms = groups[i].months || []
            for (var j = 0; j < ms.length; ++j) {
                if (used.indexOf(ms[j]) < 0)
                    used.push(ms[j])
            }
        }
        var free = []
        for (var m = 1; m <= 12; ++m) {
            if (used.indexOf(m) < 0)
                free.push(m)
        }
        return free
    }

    function openFor(province) {
        if (!bridge)
            return
        bridge.reload()
        if (!province && !bridge.state.province) {
            var restored = bridge.restoreLast()
            if (restored && restored.ok && !bridge.state.name) {
                var restoredGroups = bridge.groups
                if (restoredGroups && restoredGroups.length)
                    bridge.selectStrategy(restoredGroups[0].name)
            }
        }
        var current = bridge.state.province
        var target = province || current
        if ((!target || bridge.provinces.indexOf(target) < 0) && bridge.provinces.length > 0)
            target = bridge.provinces[0]
        if (target && target !== current) {
            bridge.selectProvince(target)
            var groups = bridge.groups
            if (groups && groups.length)
                bridge.selectStrategy(groups[0].name)
        } else if (target && !bridge.state.name) {
            var groups2 = bridge.groups
            if (groups2 && groups2.length)
                bridge.selectStrategy(groups2[0].name)
        }
        fieldRev++
    }

    function presetNames() {
        var rows = bridge ? bridge.allBatteryPresets : []
        var out = []
        for (var i = 0; i < rows.length; ++i)
            out.push(rows[i].name)
        return out
    }

    function toggleRowSelection(index) {
        var list = studio.selectedRows.slice()
        var pos = list.indexOf(index)
        if (pos >= 0)
            list.splice(pos, 1)
        else
            list.push(index)
        list.sort(function(a, b) { return a - b })
        studio.selectedRows = list
    }

    function clearSelection() {
        studio.selectedRows = []
        studio.selectedIndex = -1
    }

    function batchSelected(field, value) {
        if (!bridge)
            return
        var rows = st.rows || []
        var indices = studio.selectedRows.length
            ? studio.selectedRows.slice()
            : rows.map(function(item) { return item.index })
        if (!indices.length)
            return
        var label = field === "type" ? qsTr("充放类型") : qsTr("电价时段")
        var scope = studio.selectedRows.length ? (qsTr("选中的 ") + indices.length + qsTr(" 个时段")) : qsTr("全部时段")
        applyResult(bridge.batchUpdate(indices, field, value), qsTr("已将") + scope + qsTr("改为 ") + label)
        fieldRev++
    }

    function moveSelected(direction) {
        if (!bridge)
            return
        if (!studio.selectedRows.length) {
            studio.notify(qsTr("请先勾选要移动的时段"), true)
            return
        }
        var moved = bridge.movePeriods(studio.selectedRows, direction)
        if (studio.applyResult(moved) && moved && moved.moved)
            studio.clearSelection()
        studio.fieldRev++
    }

    function maybeAutoSave() {
        if (!bridge || !studio.autoSave || !studio.st.dirty)
            return
        if (!studio.st.name || !(studio.st.months || []).length || !studio.st.valid)
            return
        var result = bridge.saveStrategy()
        if (result && result.ok)
            studio.notify(qsTr("已自动保存策略「") + result.name + "」", false)
    }

    function dayIndex(days) {
        var options = [1, 2, 3, 5, 7, 14, 30]
        var found = options.indexOf(Number(days))
        return found >= 0 ? found : 0
    }

    function pickCompareStrategy(name) {
        if (!bridge || !name)
            return
        if (name === st.original) {
            comparePopup.close()
            return
        }
        if (st.dirty) {
            studio.notify(qsTr("当前策略有未保存的修改，请先保存后再切换"), true)
            return
        }
        if (studio.applyResult(bridge.selectStrategy(name))) {
            studio.clearSelection()
            studio.fieldRev++
            comparePopup.close()
        }
    }

    function discardAndClose() {
        studio.allowClose = true
        if (bridge && st.province) {
            if (st.original)
                bridge.selectStrategy(st.original)
            else
                bridge.selectProvince(st.province)
        }
        closeConfirmPopup.close()
        if (studio.hostWindow)
            studio.hostWindow.close()
    }

    function applyStructureChange(result, okText) {
        var ok = applyResult(result, okText)
        if (ok)
            studio.clearSelection()
        fieldRev++
        return ok
    }

    function compareColor(index) {
        var palette = (theme.series && theme.series.length)
            ? theme.series
            : ["#e8c87a", "#4a9e8f", "#c86b4a", "#5b8fd6", "#9b7fd4", "#c0504d", "#9bbb59"]
        return palette[index % palette.length]
    }

    function beginExport(target) {
        if (!bridge)
            return
        studio.exportTarget = target
        exportFileDialog.open()
    }

    function runExport() {
        if (!bridge || !studio.exportPath)
            return
        var opts = {
            background: studio.exportBackgrounds[exportBgCombo.currentIndex],
            dpi: Number(exportDpiCombo.currentText),
            theme: String(theme.name || "deep"),
            palette: String(theme.palette || "obsidian"),
        }
        var result = studio.exportTarget === "compare"
            ? bridge.exportCompareChart(studio.exportPath, opts)
            : bridge.exportChart(studio.exportPath, opts)
        if (studio.applyResult(result)) {
            studio.notify(qsTr("已导出 ") + String(result.format || "").toUpperCase() + "：" + result.path, false)
            exportPopup.close()
        }
    }

    function optimizeDraft() {
        if (!bridge)
            return
        var result = bridge.optimizeDraft()
        if (!result || !result.ok) {
            applyResult(result)
            return
        }
        studio.clearSelection()
        studio.notify(qsTr("已生成最优充放：") + result.count + qsTr(" 段 · 预计净收益 ¥") + studio.fmtMoney(result.profit) + qsTr("/日（日循环闭环回初始 SOC）"), false)
        fieldRev++
    }

    function openForecast() {
        if (!bridge)
            return
        forecastFlat.text = "0.7"
        recalcForecast()
        forecastPopup.open()
    }

    function recalcForecast() {
        if (!bridge)
            return
        var data = bridge.forecastYear(Number(forecastFlat.text))
        if (!data || !data.ok) {
            applyResult(data)
            return
        }
        studio.forecastData = data
    }

    function openCompare() {
        if (!bridge)
            return
        compareData = bridge.compareProvince()
        comparePopup.open()
        compareChart.requestPaint()
    }

    function chartPeriodEdited(index, start, end, type, priceType) {
        var result = bridge.updatePeriod(index, studio.timeText(start), studio.timeText(end), type, priceType)
        if (!result.ok)
            applyResult(result)
        else
            studio.selectedIndex = index
        fieldRev++
    }

    function metricRows() {
        var data = studio.an || ({})
        var econ = data.economics || ({})
        var totals = data.totals || ({})
        var days = Number(data.daysRequested || 1)
        return [
            { label: qsTr("充 / 放电量"), value: studio.fmt(totals.chargeKwh) + " / " + studio.fmt(totals.dischargeKwh) + " kWh", strong: false },
            { label: qsTr("充电成本"), value: "¥" + studio.fmtMoney(econ.chargeCost), strong: false },
            { label: qsTr("放电收益"), value: "¥" + studio.fmtMoney(econ.dischargeIncome), strong: false },
            { label: days > 1 ? (qsTr("净收益 / ") + days + qsTr(" 天")) : qsTr("净收益 / 日"), value: "¥" + studio.fmtMoney(econ.netProfit), strong: true },
            { label: qsTr("度电利润"), value: "¥" + Number(econ.profitPerKwh || 0).toFixed(3) + " /kWh", strong: false },
            { label: qsTr("等效循环"), value: studio.fmt(totals.cycles), strong: false },
            { label: qsTr("SOC 截断"), value: studio.fmt(totals.curtailedKwh) + " kWh", strong: false }
        ]
    }

    function switchProvince(name) {
        if (!bridge || name === st.province)
            return
        if (st.dirty) {
            notify(qsTr("当前策略有未保存的修改，请先保存后再切换省份"), true)
            provinceCombo.currentIndex = Math.max(0, bridge.provinces.indexOf(st.province))
            return
        }
        bridge.selectProvince(name)
        var groups = bridge.groups
        if (groups && groups.length)
            bridge.selectStrategy(groups[0].name)
        fieldRev++
    }

    function switchStrategy(name) {
        if (!bridge || name === st.original)
            return
        if (st.dirty) {
            notify(qsTr("当前策略有未保存的修改，请先保存后再切换策略"), true)
            return
        }
        bridge.selectStrategy(name)
        fieldRev++
    }

    function toggleMonth(month) {
        if (!bridge)
            return
        var months = (st.months || []).slice()
        var pos = months.indexOf(month)
        if (pos >= 0)
            months.splice(pos, 1)
        else
            months.push(month)
        months.sort(function(a, b) { return a - b })
        if (months.length === 0) {
            notify(qsTr("请至少保留一个适用月份"), true)
            fieldRev++
            return
        }
        applyResult(bridge.setMonths(months))
        fieldRev++
    }

    function updateRowText(row, which, text) {
        if (!bridge)
            return
        var startText = which === "start" ? text : row.startText
        var endText = which === "end" ? text : row.endText
        var result = bridge.updatePeriod(row.index, startText, endText, row.type, row.priceType)
        if (!result.ok)
            applyResult(result)
        fieldRev++
    }

    function updateRowType(row, index) {
        if (!bridge)
            return
        var typeValue = index === 0 ? "charge" : "discharge"
        applyResult(bridge.updatePeriod(row.index, row.startText, row.endText, typeValue, row.priceType))
        fieldRev++
    }

    function updateRowPrice(row, index) {
        if (!bridge || index < 0)
            return
        var priceValue = priceKeys[index]
        applyResult(bridge.updatePeriod(row.index, row.startText, row.endText, row.type, priceValue))
        fieldRev++
    }

    function setBatteryField(key, text) {
        if (!bridge)
            return
        var values = {}
        values[key] = text
        var result = bridge.setBattery(values)
        if (!result.ok)
            applyResult(result)
        fieldRev++
    }

    function setPriceField(key, text) {
        if (!bridge)
            return
        var values = {}
        values[key] = text
        var result = bridge.setPrices(values)
        if (!result.ok)
            applyResult(result)
        fieldRev++
    }

    function setBoundary(key, value) {
        if (!bridge)
            return
        var values = {}
        values[key] = value
        applyResult(bridge.setBoundaryStyle(values))
        fieldRev++
    }

    function otherProvinces() {
        var all = bridge ? bridge.provinces : []
        var out = []
        for (var i = 0; i < all.length; ++i) {
            if (all[i] !== studio.st.province)
                out.push(all[i])
        }
        return out
    }

    function refreshCopyMonths(province) {
        studio.copyFreeMonths = bridge ? bridge.freeMonthsFor(province) : []
        studio.copyMonths = studio.copyFreeMonths.slice()
    }

    function openCopyPopup() {
        if (!bridge)
            return
        var others = studio.otherProvinces()
        if (!others.length) {
            studio.notify(qsTr("没有其他省份可复制；请先新建省份"), true)
            return
        }
        studio.copyProvince = others[0]
        copyName.text = (studio.st.name || qsTr("策略")) + qsTr(" 副本")
        studio.refreshCopyMonths(studio.copyProvince)
        copyPopup.open()
    }

    function toggleCopyMonth(month) {
        var list = studio.copyMonths.slice()
        var pos = list.indexOf(month)
        if (pos >= 0)
            list.splice(pos, 1)
        else
            list.push(month)
        list.sort(function(a, b) { return a - b })
        studio.copyMonths = list
    }

    function confirmCopyStrategy() {
        if (!bridge)
            return
        var result = bridge.copyStrategyTo(studio.copyProvince, copyName.text, studio.copyMonths)
        if (studio.applyResult(result)) {
            studio.notify(qsTr("已复制为「") + studio.copyProvince + " / " + result.name + "」", false)
            copyPopup.close()
        }
    }

    function openRename(name) {
        if (!bridge || !name)
            return
        studio.renameOld = name
        renameName.text = name
        renamePopup.open()
    }

    function confirmRename() {
        if (!bridge)
            return
        var result = bridge.renameStrategy(studio.renameOld, renameName.text)
        if (studio.applyResult(result, qsTr("已重命名为「") + (result && result.name) + "」"))
            renamePopup.close()
        studio.fieldRev++
    }

    function copySelected() {
        if (!bridge)
            return
        studio.applyResult(bridge.copyPeriods(studio.selectedRows))
        studio.fieldRev++
    }

    function pasteClipboard() {
        if (!bridge)
            return
        var result = bridge.pastePeriods()
        if (studio.applyResult(result, qsTr("已粘贴 ") + ((result && result.count) || 0) + qsTr(" 个时段（重叠处已标红）")))
            studio.clearSelection()
        studio.fieldRev++
    }

    function openNewPopup() {
        if (!bridge)
            return
        if (studio.st.dirty) {
            studio.notify(qsTr("当前策略有未保存的修改，请先保存后再新建策略"), true)
            return
        }
        newName.text = ""
        var free = freeMonths()
        newMonths = free.slice()
        newStrategyPopup.open()
    }

    function confirmNewStrategy() {
        var result = bridge.newStrategy(newName.text, newMonths)
        if (!applyResult(result))
            return
        newStrategyPopup.close()
        notify(qsTr("已创建策略草稿：编辑时段后点击「保存」写入"), false)
    }

    function toggleNewMonth(month) {
        var months = newMonths.slice()
        var pos = months.indexOf(month)
        if (pos >= 0)
            months.splice(pos, 1)
        else
            months.push(month)
        months.sort(function(a, b) { return a - b })
        newMonths = months
    }

    function doSave() {
        if (!bridge)
            return
        var result = bridge.saveStrategy()
        if (applyResult(result))
            notify(qsTr("已保存策略「") + (result.name || st.name) + qsTr("」到省份「") + st.province + "」", false)
    }

    function askDelete() {
        if (!st.original)
            return
        pendingDelete = st.original
        deletePopup.open()
    }

    function confirmDelete() {
        var result = bridge.deleteStrategy(pendingDelete)
        deletePopup.close()
        if (applyResult(result))
            notify(qsTr("已删除策略组「") + pendingDelete + "」", false)
        pendingDelete = ""
    }

    Shortcut {
        sequence: "Ctrl+S"
        enabled: studio.visible
        onActivated: studio.doSave()
    }

    // 宿主窗口关闭拦截：生成器有未保存草稿时先确认（面板嵌在 StrategyManager 窗口内）。
    Connections {
        target: studio.hostWindow
        ignoreUnknownSignals: true

        function onClosing(closeEvent) {
            if (studio.st.dirty && !studio.allowClose) {
                closeEvent.accepted = false
                closeConfirmPopup.open()
                return
            }
            if (studio.allowClose)
                studio.allowClose = false
        }
    }

    // 自动保存（5 分钟，仅当草稿合法且已命名/选月份）——对齐桌面工具的定时自动保存。
    Timer {
        id: autoSaveTimer
        interval: 300000
        repeat: true
        running: studio.visible && studio.autoSave
        onTriggered: studio.maybeAutoSave()
    }

    // ------------------------------------------------------------------
    // 顶部栏
    // ------------------------------------------------------------------

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2

                Text {
                    text: qsTr("充放策略生成器")
                    color: theme.textPrimary
                    font.pixelSize: theme.fDialogTitle
                    font.weight: Font.DemiBold
                }

                Text {
                    text: qsTr("与「充放时段策略管理」共用同一份策略数据 · 分钟制时段 · 逐分钟 SOC 与现金流估算")
                    color: theme.textSecondary
                    font.pixelSize: theme.fCaption
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
            }

            SButton {
                text: qsTr("导入桌面配置...")
                onClicked: importDialog.open()
            }

            SButton {
                text: qsTr("导出配置...")
                enabled: !!st.province
                onClicked: exportDialog.open()
            }

            SButton {
                text: qsTr("保存")
                primary: true
                enabled: !!bridge && !!st.province && st.name !== ""
                onClicked: studio.doSave()
            }

            LgCheck {
                text: qsTr("自动保存")
                font.pixelSize: theme.fCaption
                checked: studio.autoSave
                onClicked: studio.autoSave = checked
            }
        }

        // --------------------------------------------------------------
        // 主区：左（省份 + 策略列表）/ 中（时段表）/ 右（电池与收益）
        // --------------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // ----------------------------------------------------------
            // 左栏
            // ----------------------------------------------------------

            Card {
                Layout.preferredWidth: 268
                Layout.minimumWidth: 240
                Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 8

                    FieldLabel { text: qsTr("省份") }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        LgCombo {
                            Accessible.name: qsTr("省份")
                            id: provinceCombo

                            Layout.fillWidth: true
                            model: bridge ? bridge.provinces : []
                            currentIndex: bridge ? Math.max(0, bridge.provinces.indexOf(st.province)) : -1
                            onActivated: function(index) { studio.switchProvince(provinceCombo.textAt(index)) }
                        }

                        SButton {
                            Layout.preferredWidth: 36
                            text: "＋"
                            onClicked: { provinceName.text = ""; provincePopup.open() }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        SButton {
                            Layout.fillWidth: true
                            text: qsTr("新建策略")
                            enabled: !!st.province
                            onClicked: studio.openNewPopup()
                        }

                        SButton {
                            Layout.preferredWidth: 56
                            text: qsTr("删除")
                            enabled: !!st.original
                            onClicked: studio.askDelete()
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        color: theme.borderSubtle
                    }

                    Text {
                        text: qsTr("策略组（适用月份）")
                        color: theme.textTertiary
                        font.pixelSize: theme.fCaption
                    }

                    ListView {
                        id: groupList

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 4
                        model: bridge ? bridge.groups : []
                        boundsBehavior: Flickable.StopAtBounds
                        keyNavigationEnabled: true

                        delegate: Rectangle {
                            id: groupRow
                            required property var modelData
                            required property int index

                            width: groupList.width
                            height: 52
                            radius: theme.radiusCtl
                            activeFocusOnTab: true

                            Accessible.role: Accessible.ListItem
                            Accessible.name: modelData.name
                            Accessible.description: (modelData.monthText || qsTr("未排月"))
                                                  + " · " + modelData.count + qsTr(" 段")
                            Accessible.selected: modelData.name === studio.st.original

                            color: modelData.name === studio.st.original
                                   ? theme.selection
                                   : (rowMouse.containsMouse || groupRow.activeFocus)
                                     ? theme.surfaceHover : "transparent"

                            Keys.onReturnPressed: studio.switchStrategy(modelData.name)
                            Keys.onEnterPressed: studio.switchStrategy(modelData.name)
                            Keys.onSpacePressed: studio.switchStrategy(modelData.name)
                            Keys.onPressed: function(event) {
                                if (event.key === Qt.Key_F2) {
                                    studio.openRename(modelData.name)
                                    event.accepted = true
                                }
                            }

                            Rectangle {
                                visible: modelData.name === studio.st.original
                                width: 3
                                height: parent.height - 12
                                radius: 1.5
                                x: 0
                                y: 6
                                color: theme.selectionRail
                            }

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 10
                                anchors.rightMargin: 8
                                anchors.topMargin: 5
                                anchors.bottomMargin: 5
                                spacing: 1

                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.name + (modelData.valid === false ? qsTr("（无效）") : "")
                                    color: modelData.valid === false ? theme.danger : theme.textPrimary
                                    font.pixelSize: theme.fBody
                                    elide: Text.ElideRight
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: (modelData.monthText || qsTr("未排月")) + " · " + modelData.count + qsTr(" 段")
                                    color: modelData.valid ? theme.textSecondary : theme.danger
                                    font.pixelSize: theme.fCaption
                                    elide: Text.ElideRight
                                }
                            }

                            MouseArea {
                                id: rowMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                onClicked: studio.switchStrategy(modelData.name)
                                onDoubleClicked: studio.openRename(modelData.name)
                            }
                        }
                    }

                    Text {
                        visible: !bridge || bridge.groups.length === 0
                        Layout.fillWidth: true
                        text: qsTr("该省份还没有策略组\n点击「新建策略」开始")
                        color: theme.textTertiary
                        font.pixelSize: theme.fCaption
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }

                    SButton {
                        Layout.fillWidth: true
                        text: qsTr("策略对比…")
                        enabled: !!bridge && bridge.groups.length > 0
                        onClicked: studio.openCompare()
                    }

                    SButton {
                        Layout.fillWidth: true
                        text: qsTr("复制到省份…")
                        enabled: !!bridge && !!studio.st.name
                        onClicked: studio.openCopyPopup()
                    }
                }
            }

            // ----------------------------------------------------------
            // 中栏：时段编辑
            // ----------------------------------------------------------

            Card {
                Layout.fillWidth: true
                Layout.fillHeight: true

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 12
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        Text {
                            text: st.name ? st.name : qsTr("未选择策略")
                            color: theme.textPrimary
                            font.pixelSize: theme.fSectionTitle
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                            Layout.maximumWidth: 260
                        }

                        Rectangle {
                            visible: st.dirty === true
                            radius: 3
                            color: theme.warnBg
                            implicitWidth: dirtyText.implicitWidth + 12
                            implicitHeight: 20

                            Text {
                                id: dirtyText
                                anchors.centerIn: parent
                                text: qsTr("未保存")
                                color: theme.warn
                                font.pixelSize: theme.fCaption
                            }
                        }

                        Item { Layout.fillWidth: true }

                        SButton {
                            text: qsTr("＋ 时段")
                            enabled: !!bridge && st.name !== ""
                            onClicked: studio.applyStructureChange(bridge.addPeriod())
                        }

                        SButton {
                            text: qsTr("按时间排序")
                            enabled: !!bridge && (st.rows || []).length > 1
                            onClicked: studio.applyStructureChange(bridge.sortPeriods())
                        }

                        SButton {
                            text: qsTr("撤销")
                            enabled: !!bridge && st.canUndo === true
                            onClicked: { bridge.undo(); studio.clearSelection(); studio.fieldRev++ }
                        }

                        SButton {
                            text: qsTr("重做")
                            enabled: !!bridge && st.canRedo === true
                            onClicked: { bridge.redo(); studio.clearSelection(); studio.fieldRev++ }
                        }
                    }

                    Flow {
                        Layout.fillWidth: true
                        spacing: 6

                        SButton {
                            text: qsTr("模板…")
                            enabled: !!bridge
                            onClicked: templateMenu.open()

                            LgMenu {
                                id: templateMenu
                                y: parent.height + 4
                                implicitWidth: 190

                                Repeater {
                                    model: bridge ? bridge.templates : []

                                    delegate: LgMenuItem {
                                        required property var modelData
                                        text: modelData.name
                                        implicitHeight: theme.rowHeight
                                        onTriggered: {
                                            studio.applyStructureChange(bridge.applyTemplate(modelData.name),
                                                                        qsTr("已应用模板：") + modelData.name)
                                        }
                                    }
                                }
                            }
                        }

                        SButton {
                            text: qsTr("批量…")
                            enabled: !!bridge && (st.rows || []).length > 0
                            onClicked: batchMenu.open()

                            LgMenu {
                                id: batchMenu
                                y: parent.height + 4
                                implicitWidth: 180

                                LgMenuItem {
                                    text: qsTr("选中行上移")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.moveSelected(-1)
                                }
                                LgMenuItem {
                                    text: qsTr("选中行下移")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.moveSelected(1)
                                }
                                LgMenuItem {
                                    text: qsTr("复制选中行")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.copySelected()
                                }
                                LgMenuItem {
                                    text: qsTr("粘贴到末尾")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.pasteClipboard()
                                }
                                LgMenuItem {
                                    text: studio.selectedRows.length ? qsTr("选中改为充电") : qsTr("全部改为充电")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.batchSelected("type", "charge")
                                }
                                LgMenuItem {
                                    text: studio.selectedRows.length ? qsTr("选中改为放电") : qsTr("全部改为放电")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.batchSelected("type", "discharge")
                                }
                                LgMenuItem {
                                    text: studio.selectedRows.length ? qsTr("选中改为尖峰") : qsTr("全部改为尖峰")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.batchSelected("price_type", "spike")
                                }
                                LgMenuItem {
                                    text: studio.selectedRows.length ? qsTr("选中改为峰") : qsTr("全部改为峰")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.batchSelected("price_type", "peak")
                                }
                                LgMenuItem {
                                    text: studio.selectedRows.length ? qsTr("选中改为平") : qsTr("全部改为平")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.batchSelected("price_type", "flat")
                                }
                                LgMenuItem {
                                    text: studio.selectedRows.length ? qsTr("选中改为谷") : qsTr("全部改为谷")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.batchSelected("price_type", "valley")
                                }
                                LgMenuItem {
                                    text: studio.selectedRows.length ? qsTr("选中改为深谷") : qsTr("全部改为深谷")
                                    implicitHeight: theme.rowHeight
                                    onTriggered: studio.batchSelected("price_type", "deep_valley")
                                }
                            }
                        }

                        SButton {
                            text: qsTr("按省电价推导")
                            enabled: !!bridge && !!st.province
                            onClicked: {
                                studio.applyStructureChange(bridge.applyDerived(), qsTr("已按本省分时电价推导一份策略"))
                            }
                        }

                        SButton {
                            text: qsTr("最优求解…")
                            enabled: !!bridge && (st.rows || []).length > 0
                            onClicked: studio.optimizeDraft()
                        }
                    }

                    // 适用月份
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        FieldLabel {
                            text: qsTr("适用月份")
                            Layout.preferredWidth: 60
                        }

                        Repeater {
                            model: 12

                            delegate: LgCheck {
                                id: monthCheck
                                required property int index

                                text: String(index + 1)
                                font.pixelSize: theme.fCaption
                                spacing: 3
                                enabled: !!bridge && st.name !== ""
                                onClicked: studio.toggleMonth(index + 1)

                                Binding on checked {
                                    value: (studio.st.months || []).indexOf(index + 1) >= 0
                                    when: true
                                }
                            }
                        }

                        Item { Layout.fillWidth: true }
                    }

                    // 错误提示
                    Rectangle {
                        visible: (st.errors || []).length > 0
                        Layout.fillWidth: true
                        Layout.preferredHeight: errorText.implicitHeight + 12
                        radius: theme.radiusCtl
                        color: theme.dangerBg
                        border.width: 1
                        border.color: theme.danger

                        Text {
                            id: errorText
                            anchors.fill: parent
                            anchors.margins: 6
                            text: (st.errors || []).join("；")
                            color: theme.danger
                            font.pixelSize: theme.fCaption
                            wrapMode: Text.Wrap
                        }
                    }

                    // 表头
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 28
                        radius: theme.radiusCtl
                        color: theme.surfaceSubtle

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            spacing: 6

                            Text { Layout.preferredWidth: 20; text: ""; color: theme.textTertiary; font.pixelSize: theme.fCaption }
                            Text { Layout.preferredWidth: 18; text: "#"; color: theme.textTertiary; font.pixelSize: theme.fCaption }
                            Text { Layout.preferredWidth: 82; text: qsTr("开始"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                            Text { Layout.preferredWidth: 82; text: qsTr("结束"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                            Text { Layout.preferredWidth: 92; text: qsTr("充放"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                            Text { Layout.preferredWidth: 108; text: qsTr("电价时段"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                            Text { Layout.fillWidth: true; text: qsTr("时长"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                            Text { Layout.preferredWidth: 44; text: ""; color: theme.textTertiary; font.pixelSize: theme.fCaption }
                        }
                    }

                    // 时段表
                    ScrollView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                        Column {
                            width: parent.width
                            spacing: 4

                            Repeater {
                                model: studio.st.rows || []

                                delegate: Rectangle {
                                    id: periodRow
                                    required property var modelData

                                    HoverHandler {
                                        id: rowHover
                                        onHoveredChanged: {
                                            if (hovered)
                                                studio.hoverIndex = modelData.index
                                            else if (studio.hoverIndex === modelData.index)
                                                studio.hoverIndex = -1
                                        }
                                    }

                                    width: parent.width
                                    height: 40
                                    radius: theme.radiusCtl
                                    color: modelData.conflict || modelData.invalid
                                           ? theme.dangerBg
                                           : modelData.index === studio.selectedIndex
                                             ? theme.selection
                                             : studio.selectedRows.indexOf(modelData.index) >= 0
                                               ? theme.selection
                                               : modelData.index === studio.hoverIndex
                                                 ? theme.selectionHover
                                                 : studio.tint(studio.priceColor(modelData.priceType), modelData.index % 2 === 0 ? 0.10 : 0.05)
                                    border.width: modelData.conflict || modelData.index === studio.selectedIndex ? 1 : 0
                                    border.color: modelData.conflict ? theme.danger : theme.selectionRail

                                    // 左侧电价类型色条（同电价时段背景色系）
                                    Rectangle {
                                        width: 3
                                        height: parent.height - 10
                                        radius: 1.5
                                        x: 2
                                        y: 5
                                        color: studio.priceColor(modelData.priceType)
                                        opacity: modelData.conflict ? 0.4 : 0.85
                                    }

                                    RowLayout {
                                        anchors.fill: parent
                                        anchors.leftMargin: 8
                                        anchors.rightMargin: 8
                                        spacing: 6

                                        LgCheck {
                                            Accessible.name: qsTr("选择该时段")
                                            Layout.preferredWidth: 20
                                            checked: false
                                            Binding on checked { value: studio.selectedRows.indexOf(modelData.index) >= 0; when: true }
                                            onClicked: studio.toggleRowSelection(modelData.index)
                                        }

                                        Text {
                                            Layout.preferredWidth: 18
                                            text: String(modelData.index + 1)
                                            color: theme.textTertiary
                                            font.pixelSize: theme.fCaption
                                        }

                                        LgTextField {
                                            Accessible.name: qsTr("时段开始时间")
                                            objectName: "rowStartField"
                                            Layout.preferredWidth: 82
                                            text: { studio.fieldRev; return modelData.startText }
                                            horizontalAlignment: TextInput.AlignHCenter
                                            onEditingFinished: studio.updateRowText(modelData, "start", text)
                                            Keys.onUpPressed: function(event) {
                                                studio.nudgeRow(modelData, "start", event.modifiers & Qt.ShiftModifier ? 60 : (event.modifiers & Qt.ControlModifier ? 5 : 30))
                                                event.accepted = true
                                            }
                                            Keys.onDownPressed: function(event) {
                                                studio.nudgeRow(modelData, "start", -(event.modifiers & Qt.ShiftModifier ? 60 : (event.modifiers & Qt.ControlModifier ? 5 : 30)))
                                                event.accepted = true
                                            }
                                        }

                                        LgTextField {
                                            Accessible.name: qsTr("时段结束时间")
                                            objectName: "rowEndField"
                                            Layout.preferredWidth: 82
                                            text: { studio.fieldRev; return modelData.endText + (modelData.endSuffix || "") }
                                            horizontalAlignment: TextInput.AlignHCenter
                                            onEditingFinished: studio.updateRowText(modelData, "end", text)
                                            Keys.onUpPressed: function(event) {
                                                studio.nudgeRow(modelData, "end", event.modifiers & Qt.ShiftModifier ? 60 : (event.modifiers & Qt.ControlModifier ? 5 : 30))
                                                event.accepted = true
                                            }
                                            Keys.onDownPressed: function(event) {
                                                studio.nudgeRow(modelData, "end", -(event.modifiers & Qt.ShiftModifier ? 60 : (event.modifiers & Qt.ControlModifier ? 5 : 30)))
                                                event.accepted = true
                                            }
                                        }

                                        LgCombo {
                                            Accessible.name: qsTr("充放电类型")
                                            Layout.preferredWidth: 92
                                            model: [qsTr("充电"), qsTr("放电")]
                                            currentIndex: { studio.fieldRev; return modelData.type === "charge" ? 0 : 1 }
                                            onActivated: function(index) { studio.updateRowType(modelData, index) }
                                        }

                                        LgCombo {
                                            Accessible.name: qsTr("电价时段")
                                            Layout.preferredWidth: 108
                                            model: studio.priceNames
                                            currentIndex: { studio.fieldRev; return studio.priceKeys.indexOf(modelData.priceType) }
                                            onActivated: function(index) { studio.updateRowPrice(modelData, index) }
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.durationText + (modelData.overnight ? "" : "")
                                            color: modelData.conflict || modelData.invalid ? theme.danger : theme.textSecondary
                                            font.pixelSize: theme.fCaption
                                            elide: Text.ElideRight
                                        }

                                        SButton {
                                            Layout.preferredWidth: 44
                                            text: qsTr("删")
                                            onClicked: studio.applyStructureChange(bridge.removePeriod(modelData.index))
                                        }
                                    }
                                }
                            }

                            Text {
                                visible: (studio.st.rows || []).length === 0
                                width: parent.width
                                topPadding: 32
                                horizontalAlignment: Text.AlignHCenter
                                text: qsTr("当前策略还没有时段\n点「＋ 时段」，或用「模板…」「按省电价推导」快速生成")
                                color: theme.textTertiary
                                font.pixelSize: theme.fBody
                                wrapMode: Text.Wrap
                            }
                        }
                    }
                }
            }

            // ----------------------------------------------------------
            // 右栏：电池与收益
            // ----------------------------------------------------------

            Card {
                id: rightCard
                Layout.preferredWidth: 300
                Layout.minimumWidth: 280
                Layout.fillHeight: true

                ScrollView {
                    id: rightScroll
                    anchors.fill: parent
                    anchors.margins: 10
                    clip: true
                    contentWidth: availableWidth
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                    ColumnLayout {
                        width: rightScroll.availableWidth
                        spacing: 8

                    Text {
                        text: qsTr("电池参数")
                        color: theme.textPrimary
                        font.pixelSize: theme.fSectionTitle
                        font.weight: Font.DemiBold
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        LgCombo {
                            Accessible.name: qsTr("电池预设")
                            id: presetCombo
                            Layout.fillWidth: true
                            model: [qsTr("电池预设…")].concat(studio.presetNames())
                            currentIndex: 0
                            onActivated: function(index) {
                                if (index <= 0)
                                    return
                                studio.applyResult(bridge.applyBatteryPreset(presetCombo.textAt(index)))
                                presetCombo.currentIndex = 0
                                studio.fieldRev++
                            }
                        }

                        SButton {
                            Layout.preferredWidth: 64
                            text: qsTr("预设…")
                            onClicked: presetPopup.open()
                        }

                        SButton {
                            Layout.preferredWidth: 48
                            text: qsTr("重置")
                            onClicked: {
                                studio.applyResult(bridge.resetBattery(), qsTr("已恢复默认电池参数"))
                                studio.fieldRev++
                            }
                        }
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        columns: 4
                        columnSpacing: 4
                        rowSpacing: 6

                        FieldLabel { text: qsTr("容量 kWh") }
                        LgTextField {
                            Accessible.name: qsTr("容量 kWh")
                            Layout.fillWidth: true
                            text: { studio.fieldRev; return studio.fmt(studio.bat.capacity) }
                            onEditingFinished: studio.setBatteryField("capacity", text)
                        }

                        FieldLabel { text: qsTr("初始 SOC") }
                        LgTextField {
                            Accessible.name: qsTr("初始 SOC")
                            Layout.fillWidth: true
                            text: { studio.fieldRev; return studio.fmt(studio.bat.initial_soc) }
                            onEditingFinished: studio.setBatteryField("initial_soc", text)
                        }

                        FieldLabel { text: qsTr("充电 kW") }
                        LgTextField {
                            Accessible.name: qsTr("充电 kW")
                            Layout.fillWidth: true
                            text: { studio.fieldRev; return studio.fmt(studio.bat.charge_power) }
                            onEditingFinished: studio.setBatteryField("charge_power", text)
                        }

                        FieldLabel { text: qsTr("放电 kW") }
                        LgTextField {
                            Accessible.name: qsTr("放电 kW")
                            Layout.fillWidth: true
                            text: { studio.fieldRev; return studio.fmt(studio.bat.discharge_power) }
                            onEditingFinished: studio.setBatteryField("discharge_power", text)
                        }

                        FieldLabel { text: qsTr("效率") }
                        LgTextField {
                            Accessible.name: qsTr("效率")
                            Layout.fillWidth: true
                            text: { studio.fieldRev; return studio.fmt(studio.bat.efficiency) }
                            onEditingFinished: studio.setBatteryField("efficiency", text)
                        }

                        FieldLabel { text: qsTr("SOC 下限") }
                        LgTextField {
                            Accessible.name: qsTr("SOC 下限")
                            Layout.fillWidth: true
                            text: { studio.fieldRev; return studio.fmt(studio.bat.soc_min) }
                            onEditingFinished: studio.setBatteryField("soc_min", text)
                        }

                        FieldLabel { text: qsTr("SOC 上限") }
                        LgTextField {
                            Accessible.name: qsTr("SOC 上限")
                            Layout.fillWidth: true
                            text: { studio.fieldRev; return studio.fmt(studio.bat.soc_max) }
                            onEditingFinished: studio.setBatteryField("soc_max", text)
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        FieldLabel { text: qsTr("仿真天数"); Layout.preferredWidth: 60 }

                        LgCombo {
                            Accessible.name: qsTr("仿真天数")
                            id: simDaysCombo
                            Layout.fillWidth: true
                            model: [1, 2, 3, 5, 7, 14, 30]
                            currentIndex: { studio.fieldRev; return studio.dayIndex(bridge ? bridge.simulationDays : 1) }
                            onActivated: function(index) {
                                studio.applyResult(bridge.setSimulationDays(Number(simDaysCombo.textAt(index))))
                                studio.fieldRev++
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 6

                        SButton {
                            Layout.fillWidth: true
                            text: qsTr("电价设置…")
                            onClicked: pricePopup.open()
                        }

                        SButton {
                            Layout.fillWidth: true
                            text: qsTr("边界样式…")
                            onClicked: boundaryPopup.open()
                        }
                    }

                    SButton {
                        Layout.fillWidth: true
                        text: qsTr("年度收益预测…")
                        enabled: !!bridge && !!st.province
                        onClicked: studio.openForecast()
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 1
                        color: theme.borderSubtle
                    }

                    Text {
                        text: qsTr("收益估算（") + (Number(studio.an.daysRequested || 1) > 1 ? (studio.an.daysRequested + qsTr(" 天")) : qsTr("单日")) + qsTr(" · 含 SOC 截断）")
                        color: theme.textPrimary
                        font.pixelSize: theme.fSectionTitle
                        font.weight: Font.DemiBold
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4

                        Repeater {
                            model: studio.metricRows()

                            delegate: RowLayout {
                                required property var modelData
                                Layout.fillWidth: true
                                spacing: 8

                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.label
                                    color: theme.textSecondary
                                    font.pixelSize: theme.fCaption
                                }

                                Text {
                                    text: modelData.value
                                    color: modelData.strong ? theme.accent : theme.textPrimary
                                    font.pixelSize: theme.fBody
                                    font.weight: modelData.strong ? Font.DemiBold : Font.Normal
                                }
                            }
                        }
                    }

                    Rectangle {
                        visible: (studio.an.warnings || []).length > 0
                        Layout.fillWidth: true
                        Layout.preferredHeight: warnText.implicitHeight + 12
                        radius: theme.radiusCtl
                        color: theme.warnBg

                        Text {
                            id: warnText
                            anchors.fill: parent
                            anchors.margins: 6
                            text: qsTr("SOC 截断告警：") + (studio.an.warnings || []).length + qsTr(" 段（见下方图表橙/红区间）")
                            color: theme.warn
                            font.pixelSize: theme.fCaption
                            wrapMode: Text.Wrap
                        }
                    }

                    }
                }
            }
        }

        // --------------------------------------------------------------
        // 底部：图例 + 24h 状态/SOC 图
        // --------------------------------------------------------------

        Card {
            Layout.fillWidth: true
            Layout.preferredHeight: 250
            Layout.minimumHeight: 210

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 4

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Text {
                        text: qsTr("24 小时状态与 SOC")
                        color: theme.textPrimary
                        font.pixelSize: theme.fSectionTitle
                        font.weight: Font.DemiBold
                    }

                    Item { Layout.fillWidth: true }

                    Repeater {
                        model: studio.priceKeys

                        delegate: RowLayout {
                            required property var modelData
                            required property int index
                            spacing: 4

                            Rectangle {
                                width: 10
                                height: 10
                                radius: 2
                                color: studio.priceColor(modelData)
                                opacity: 0.75
                            }

                            Text {
                                text: studio.priceNames[index]
                                color: theme.textSecondary
                                font.pixelSize: theme.fCaption
                            }
                        }
                    }

                    Rectangle { width: 14; height: 2; color: theme.accent }
                    Text { text: "SOC"; color: theme.textSecondary; font.pixelSize: theme.fCaption }
                    Rectangle { width: 14; height: 2; color: theme.textSecondary }
                    Text { text: qsTr("充放状态"); color: theme.textSecondary; font.pixelSize: theme.fCaption }

                    SButton {
                        text: qsTr("导出图表...")
                        enabled: !!bridge && (studio.an.soc || []).length > 1
                        onClicked: studio.beginExport("chart")
                    }
                }

                StrategyStudioChart {
                    id: chart

                    objectName: "strategyChart"
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    analysis: studio.an
                    rows: studio.st.rows || []
                    style: studio.style
                    battery: studio.bat
                    selectedIndex: studio.selectedIndex
                    hoverIndex: studio.hoverIndex

                    onRowSelected: function(index) { studio.selectedIndex = index }
                    onRowHovered: function(index) { studio.hoverIndex = index }
                    onPeriodEdited: function(index, start, end, type, priceType) {
                        studio.chartPeriodEdited(index, start, end, type, priceType)
                    }
                    onEditHint: function(text) { studio.notify(text, true) }
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // Toast
    // ------------------------------------------------------------------

    Rectangle {
        id: toast

        property bool error: false
        property string text: ""

        visible: false
        z: 50
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: 24
        width: Math.min(parent.width - 80, toastLabel.implicitWidth + 32)
        height: 38
        radius: theme.radiusMenu
        color: error ? theme.dangerBg : theme.glassPaneTop
        border.width: 1
        border.color: error ? theme.danger : theme.glassBorder

        Text {
            id: toastLabel
            anchors.centerIn: parent
            width: Math.min(implicitWidth, toast.width - 24)
            text: toast.error ? ("⚠ " + toast.text) : toast.text
            color: toast.error ? theme.danger : theme.textPrimary
            font.pixelSize: theme.fControl
            elide: Text.ElideRight
        }
    }

    Timer {
        id: toastTimer
        interval: 3200
        onTriggered: toast.visible = false
    }

    // ------------------------------------------------------------------
    // 弹层：电价设置
    // ------------------------------------------------------------------

    Popup {
        id: pricePopup
        objectName: "pricePopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 380
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text { text: qsTr("电价设置（元/kWh）"); color: theme.textPrimary; font.pixelSize: theme.fSectionTitle; font.weight: Font.DemiBold }

            Repeater {
                model: studio.priceKeys

                delegate: RowLayout {
                    required property var modelData
                    required property int index
                    Layout.fillWidth: true
                    spacing: 10

                    Text {
                        Layout.preferredWidth: 60
                        text: studio.priceNames[index]
                        color: studio.priceColor(modelData)
                        font.pixelSize: theme.fBody
                        font.weight: Font.DemiBold
                    }

                    LgTextField {
                        Accessible.name: studio.priceNames[index]
                        Layout.fillWidth: true
                        text: { studio.fieldRev; return studio.fmt(studio.prc[modelData]) }
                        onEditingFinished: studio.setPriceField(modelData, text)
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                SButton {
                    text: qsTr("按本省政策推导")
                    enabled: !!st.province
                    onClicked: { studio.applyResult(bridge.suggestPrices(), qsTr("已按本省分时电价比例更新电价")); studio.fieldRev++ }
                }

                SButton {
                    text: qsTr("恢复默认")
                    onClicked: { studio.applyResult(bridge.resetPrices()); studio.fieldRev++ }
                }

                Item { Layout.fillWidth: true }

                SButton {
                    text: qsTr("完成")
                    primary: true
                    onClicked: pricePopup.close()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：边界样式
    // ------------------------------------------------------------------

    Popup {
        id: boundaryPopup
        objectName: "boundaryPopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 360
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text { text: qsTr("边界样式（状态变化处）"); color: theme.textPrimary; font.pixelSize: theme.fSectionTitle; font.weight: Font.DemiBold }

            LgCheck {
                text: qsTr("显示状态变化处的填充区域")
                Binding on checked { value: studio.style.show_fill === true; when: true }
                onClicked: studio.setBoundary("show_fill", checked)
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                FieldLabel { text: qsTr("线宽"); Layout.preferredWidth: 70 }
                LgTextField {
                    Accessible.name: qsTr("线宽")
                    Layout.fillWidth: true
                    text: { studio.fieldRev; return studio.fmt(studio.style.linewidth) }
                    onEditingFinished: studio.setBoundary("linewidth", Number(text))
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                FieldLabel { text: qsTr("透明度"); Layout.preferredWidth: 70 }
                LgTextField {
                    Accessible.name: qsTr("透明度")
                    Layout.fillWidth: true
                    text: { studio.fieldRev; return studio.fmt(studio.style.alpha) }
                    onEditingFinished: studio.setBoundary("alpha", Number(text))
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                FieldLabel { text: qsTr("填充透明度"); Layout.preferredWidth: 70 }
                LgTextField {
                    Accessible.name: qsTr("填充透明度")
                    Layout.fillWidth: true
                    text: { studio.fieldRev; return studio.fmt(studio.style.fill_alpha) }
                    onEditingFinished: studio.setBoundary("fill_alpha", Number(text))
                }
            }

            Text {
                Layout.fillWidth: true
                text: qsTr("边界样式用于状态变化处的虚线 / 填充区，本窗口图表与导出图共用（线宽 0.5~12、透明度 0~1，越界自动收敛）。")
                color: theme.textTertiary
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton {
                    text: qsTr("完成")
                    primary: true
                    onClicked: boundaryPopup.close()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：新建策略
    // ------------------------------------------------------------------

    Popup {
        id: newStrategyPopup
        objectName: "newStrategyPopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 420
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text { text: qsTr("新建策略（") + st.province + "）"; color: theme.textPrimary; font.pixelSize: theme.fSectionTitle; font.weight: Font.DemiBold }

            FieldLabel { text: qsTr("策略名称") }
            LgTextField {
                Accessible.name: qsTr("策略名称")
                id: newName
                Layout.fillWidth: true
                placeholderText: qsTr("例如：夏峰谷策略")
                maximumLength: 50
            }

            FieldLabel { text: qsTr("适用月份（只列出未被其他策略占用的月份）") }

            Flow {
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: studio.freeMonths()

                    delegate: LgCheck {
                        id: newMonthCheck
                        required property var modelData
                        text: String(modelData) + qsTr("月")
                        Binding on checked { value: studio.newMonths.indexOf(modelData) >= 0; when: true }
                        onClicked: studio.toggleNewMonth(modelData)
                    }
                }
            }

            Text {
                visible: studio.freeMonths().length === 0
                Layout.fillWidth: true
                text: qsTr("该省份 12 个月份已全部被现有策略覆盖；请先在策略管理器中调整，或编辑已有策略。")
                color: theme.warn
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("取消"); onClicked: newStrategyPopup.close() }

                SButton {
                    text: qsTr("创建草稿")
                    primary: true
                    enabled: newName.text.trim().length > 0 && studio.newMonths.length > 0
                    onClicked: studio.confirmNewStrategy()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：删除确认
    // ------------------------------------------------------------------

    Popup {
        id: deletePopup
        objectName: "deletePopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 360
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 12

            Text {
                text: qsTr("确认删除策略组「") + studio.pendingDelete + "」？"
                color: theme.textPrimary
                font.pixelSize: theme.fBody
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }

            Text {
                text: qsTr("删除后该策略的时段与月份分配会立即从配置中移除。")
                color: theme.textSecondary
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
                Layout.fillWidth: true
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("取消"); onClicked: deletePopup.close() }
                SButton {
                    text: qsTr("删除")
                    primary: true
                    onClicked: studio.confirmDelete()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：电池预设管理
    // ------------------------------------------------------------------

    Popup {
        id: presetPopup
        objectName: "presetPopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 460
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text { text: qsTr("电池预设"); color: theme.textPrimary; font.pixelSize: theme.fSectionTitle; font.weight: Font.DemiBold }

            Text {
                Layout.fillWidth: true
                text: qsTr("把当前电池参数保存为命名预设（保存在本机配置）；内置预设不可删除。")
                color: theme.textSecondary
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                LgTextField {
                    Accessible.name: qsTr("预设名称")
                    id: presetName
                    Layout.fillWidth: true
                    placeholderText: qsTr("预设名称")
                    maximumLength: 40
                }

                SButton {
                    text: qsTr("保存当前参数")
                    enabled: presetName.text.trim().length > 0
                    onClicked: {
                        var result = bridge.saveBatteryPreset(presetName.text)
                        if (studio.applyResult(result)) {
                            studio.notify(qsTr("已保存预设：") + result.name, false)
                            presetName.text = ""
                            studio.fieldRev++
                        }
                    }
                }
            }

            Text {
                visible: (bridge ? bridge.userBatteryPresets.length : 0) === 0
                Layout.fillWidth: true
                text: qsTr("还没有自定义预设")
                color: theme.textTertiary
                font.pixelSize: theme.fCaption
            }

            Repeater {
                model: bridge ? bridge.userBatteryPresets : []

                delegate: RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        text: modelData.name
                        color: theme.textPrimary
                        font.pixelSize: theme.fBody
                        elide: Text.ElideRight
                    }

                    Text {
                        text: studio.fmt(modelData.capacity) + "kWh · " + studio.fmt(modelData.charge_power) + "kW"
                        color: theme.textSecondary
                        font.pixelSize: theme.fCaption
                    }

                    SButton {
                        Layout.preferredWidth: 40
                        text: qsTr("删")
                        onClicked: {
                            var result = bridge.deleteBatteryPreset(modelData.name)
                            if (studio.applyResult(result))
                                studio.notify(qsTr("已删除预设「") + modelData.name + "」", false)
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton {
                    text: qsTr("完成")
                    primary: true
                    onClicked: presetPopup.close()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：策略对比（同省各策略组同电池假设）
    // ------------------------------------------------------------------

    Popup {
        id: comparePopup
        objectName: "comparePopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 780
        height: 580
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Text {
                    text: qsTr("策略对比 · ") + (st.province || "")
                    color: theme.textPrimary
                    font.pixelSize: theme.fSectionTitle
                    font.weight: Font.DemiBold
                }

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("导出对比图…"); onClicked: studio.beginExport("compare") }

                SButton { text: qsTr("关闭"); primary: true; onClicked: comparePopup.close() }
            }

            Text {
                Layout.fillWidth: true
                text: qsTr("同一电池 / 电价假设下各策略组的 SOC 曲线（15 分钟采样）与收益摘要（按当前仿真天数）。点击某行可切换到该策略。")
                color: theme.textSecondary
                font.pixelSize: theme.fCaption
            }

            Canvas {
                id: compareChart

                Layout.fillWidth: true
                Layout.preferredHeight: 240
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onVisibleChanged: { if (visible) requestPaint() }

                onPaint: {
                    var ctx = getContext("2d")
                    var w = width
                    var h = height
                    if (w <= 0 || h <= 0)
                        return
                    var list = studio.compareData || []
                    ctx.clearRect(0, 0, w, h)
                    ctx.fillStyle = theme.surfaceInput
                    ctx.fillRect(0, 0, w, h)
                    var padL = 40
                    var padR = 12
                    var padT = 10
                    var padB = 22
                    var cw = w - padL - padR
                    var ch = h - padT - padB
                    if (cw <= 10 || ch <= 10)
                        return

                    ctx.font = "11px 'Microsoft YaHei UI'"
                    ctx.textBaseline = "middle"
                    var ticks = [0, 25, 50, 75, 100]
                    for (var t = 0; t < ticks.length; ++t) {
                        var gy = padT + (1 - ticks[t] / 100) * ch
                        ctx.strokeStyle = theme.borderSubtle
                        ctx.lineWidth = 1
                        ctx.beginPath()
                        ctx.moveTo(padL, gy)
                        ctx.lineTo(padL + cw, gy)
                        ctx.stroke()
                        ctx.fillStyle = theme.textTertiary
                        ctx.textAlign = "right"
                        ctx.fillText(String(ticks[t]), padL - 6, gy)
                    }

                    for (var i = 0; i < list.length; ++i) {
                        var soc = list[i].soc || []
                        if (soc.length < 2)
                            continue
                        ctx.strokeStyle = studio.compareColor(i)
                        ctx.lineWidth = 1.8
                        ctx.beginPath()
                        for (var k = 0; k < soc.length; ++k) {
                            var minute = Math.min(1440, k * 15)
                            var x = padL + minute / 1440 * cw
                            var y = padT + (1 - Math.max(0, Math.min(100, soc[k])) / 100) * ch
                            if (k === 0)
                                ctx.moveTo(x, y)
                            else
                                ctx.lineTo(x, y)
                        }
                        ctx.stroke()
                    }

                    ctx.fillStyle = theme.textTertiary
                    ctx.textBaseline = "top"
                    var hours = [0, 6, 12, 18, 24]
                    for (var hr = 0; hr < hours.length; ++hr) {
                        var tx = padL + hours[hr] / 24 * cw
                        if (hr === hours.length - 1)
                            ctx.textAlign = "right"
                        else if (hr === 0)
                            ctx.textAlign = "left"
                        else
                            ctx.textAlign = "center"
                        ctx.fillText(hours[hr] + ":00", tx, h - padB + 6)
                    }
                }
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                ColumnLayout {
                    width: compareChart.width
                    spacing: 6

                    Repeater {
                        model: studio.compareData

                        delegate: Rectangle {
                            id: cmpRow
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            implicitHeight: 30
                            radius: theme.radiusCtl
                            activeFocusOnTab: true

                            Accessible.role: Accessible.ListItem
                            Accessible.name: modelData.name
                            Accessible.description: qsTr("净收益 ¥")
                                                  + studio.fmtMoney((modelData.economics || {}).netProfit)

                            color: (cmpMouse.containsMouse || cmpRow.activeFocus)
                                   ? theme.surfaceHover : "transparent"

                            Keys.onReturnPressed: studio.pickCompareStrategy(modelData.name)
                            Keys.onEnterPressed: studio.pickCompareStrategy(modelData.name)
                            Keys.onSpacePressed: studio.pickCompareStrategy(modelData.name)

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 6
                                anchors.rightMargin: 6
                                spacing: 8

                                Rectangle {
                                    Layout.preferredWidth: 10
                                    Layout.preferredHeight: 10
                                    radius: 2
                                    color: studio.compareColor(index)
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.name
                                    color: theme.textPrimary
                                    font.pixelSize: theme.fBody
                                    elide: Text.ElideRight
                                }

                                Text {
                                    text: qsTr("净收益 ¥") + studio.fmtMoney((modelData.economics || {}).netProfit)
                                    color: theme.accent
                                    font.pixelSize: theme.fCaption
                                }

                                Text {
                                    text: qsTr("充 ") + studio.fmt((modelData.totals || {}).chargeKwh) + qsTr(" / 放 ") + studio.fmt((modelData.totals || {}).dischargeKwh) + " kWh"
                                    color: theme.textSecondary
                                    font.pixelSize: theme.fCaption
                                }
                            }

                            MouseArea {
                                id: cmpMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: studio.pickCompareStrategy(modelData.name)
                            }
                        }
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：重命名策略
    // ------------------------------------------------------------------

    Popup {
        id: renamePopup
        objectName: "renamePopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 400
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text { text: qsTr("重命名策略组"); color: theme.textPrimary; font.pixelSize: theme.fSectionTitle; font.weight: Font.DemiBold }

            FieldLabel { text: qsTr("新名称（也可双击左侧策略组修改）") }
            LgTextField {
                Accessible.name: qsTr("新名称")
                id: renameName
                Layout.fillWidth: true
                maximumLength: 50
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("取消"); onClicked: renamePopup.close() }
                SButton {
                    text: qsTr("重命名")
                    primary: true
                    enabled: renameName.text.trim().length > 0
                    onClicked: studio.confirmRename()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：年度收益预测（按省 12 个月分时电价浮比）
    // ------------------------------------------------------------------

    Popup {
        id: forecastPopup
        objectName: "forecastPopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 760
        height: 620
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 8

            RowLayout {
                Layout.fillWidth: true

                Text {
                    text: qsTr("年度收益预测 · ") + (studio.forecastData.province || "")
                    color: theme.textPrimary
                    font.pixelSize: theme.fSectionTitle
                    font.weight: Font.DemiBold
                }

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("关闭"); primary: true; onClicked: forecastPopup.close() }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                FieldLabel { text: qsTr("平段电价"); Layout.preferredWidth: 60 }

                LgTextField {
                    Accessible.name: qsTr("平段电价")
                    id: forecastFlat
                    Layout.preferredWidth: 84
                    text: "0.7"
                    horizontalAlignment: TextInput.AlignHCenter
                    onEditingFinished: studio.recalcForecast()
                }

                SButton { text: qsTr("重新计算"); onClicked: studio.recalcForecast() }

                Item { Layout.fillWidth: true }

                Text {
                    text: qsTr("含政策月份 ") + String((studio.forecastData.totals || {}).monthsWithPolicy || 0) + " / 12"
                    color: theme.textTertiary
                    font.pixelSize: theme.fCaption
                }
            }

            Text {
                Layout.fillWidth: true
                text: qsTr("按本省分时电价 12 个月浮比（平段价 ") + studio.fmt(studio.forecastData.flatPrice) + qsTr(" 元/kWh）× 当前策略与电池，逐月按自然日数估算（日循环口径）。")
                color: theme.textSecondary
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Text { Layout.preferredWidth: 48; text: qsTr("月份"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                Text { Layout.preferredWidth: 70; text: qsTr("峰谷差"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                Text { Layout.fillWidth: true; text: qsTr("充 / 放 kWh"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                Text { Layout.preferredWidth: 90; text: qsTr("净收益 / 日"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
                Text { Layout.preferredWidth: 110; text: qsTr("月度收益"); color: theme.textTertiary; font.pixelSize: theme.fCaption }
            }

            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                ColumnLayout {
                    width: forecastPopup.availableWidth
                    spacing: 3

                    Repeater {
                        model: studio.forecastData.months || []

                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: 28
                            radius: theme.radiusCtl
                            color: modelData.month % 2 === 0 ? theme.surfaceSubtle : "transparent"

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 6
                                anchors.rightMargin: 6
                                spacing: 6

                                Text { Layout.preferredWidth: 48; text: modelData.month + qsTr(" 月") + (modelData.hasPolicy === false ? " *" : ""); color: theme.textPrimary; font.pixelSize: theme.fCaption }
                                Text { Layout.preferredWidth: 70; text: "¥" + Number(modelData.spread).toFixed(2); color: theme.textSecondary; font.pixelSize: theme.fCaption }
                                Text { Layout.fillWidth: true; text: studio.fmt(modelData.chargeKwh) + " / " + studio.fmt(modelData.dischargeKwh); color: theme.textSecondary; font.pixelSize: theme.fCaption }
                                Text { Layout.preferredWidth: 90; text: "¥" + studio.fmtMoney(modelData.netProfit); color: theme.textPrimary; font.pixelSize: theme.fCaption }
                                Text { Layout.preferredWidth: 110; text: "¥" + studio.fmtMoney(modelData.monthProfit); color: theme.accent; font.pixelSize: theme.fCaption; font.weight: Font.DemiBold }
                            }
                        }
                    }
                }
            }

            Text {
                visible: Number((studio.forecastData.totals || {}).monthsWithPolicy || 0) < 12
                Layout.fillWidth: true
                text: qsTr("带 * 的月份没有该省分时电价政策数据，按默认五段电价估算；本预测不含需量/容量电费与电池衰减，仅用于策略相对比较。")
                color: theme.textTertiary
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                color: theme.borderSubtle
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                Text {
                    text: qsTr("全年合计 ¥") + studio.fmtMoney((studio.forecastData.totals || {}).yearProfit)
                    color: theme.accent
                    font.pixelSize: theme.fSectionTitle
                    font.weight: Font.DemiBold
                }

                Text {
                    text: qsTr("日均 ¥") + studio.fmtMoney((studio.forecastData.totals || {}).avgDaily)
                    color: theme.textSecondary
                    font.pixelSize: theme.fCaption
                }

                Item { Layout.fillWidth: true }

                Text {
                    text: qsTr("最佳 ") + ((studio.forecastData.totals || {}).bestMonth || "-") + qsTr(" 月 · 最差 ") + ((studio.forecastData.totals || {}).worstMonth || "-") + qsTr(" 月")
                    color: theme.textTertiary
                    font.pixelSize: theme.fCaption
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：新建省份 / 复制策略到其他省份
    // ------------------------------------------------------------------

    Popup {
        id: provincePopup
        objectName: "provincePopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 400
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text { text: qsTr("新建省份"); color: theme.textPrimary; font.pixelSize: theme.fSectionTitle; font.weight: Font.DemiBold }

            FieldLabel { text: qsTr("省份名称") }
            LgTextField {
                Accessible.name: qsTr("省份名称")
                id: provinceName
                Layout.fillWidth: true
                placeholderText: qsTr("例如：江苏")
                maximumLength: 50
            }

            Text {
                Layout.fillWidth: true
                text: qsTr("与「充放时段策略管理」共用同一份数据；新建后即可在生成器中新建策略。")
                color: theme.textTertiary
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("取消"); onClicked: provincePopup.close() }
                SButton {
                    text: qsTr("创建")
                    primary: true
                    enabled: provinceName.text.trim().length > 0
                    onClicked: {
                        var result = bridge.createProvince(provinceName.text)
                        if (studio.applyResult(result, qsTr("已新建省份：") + (result && result.province))) {
                            provincePopup.close()
                            studio.fieldRev++
                            // 与桌面工具一致：新建省份后自动弹出「新建策略」
                            studio.openNewPopup()
                        }
                    }
                }
            }
        }
    }

    Popup {
        id: copyPopup
        objectName: "copyPopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 460
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text { text: qsTr("复制到其他省份"); color: theme.textPrimary; font.pixelSize: theme.fSectionTitle; font.weight: Font.DemiBold }

            FieldLabel { text: qsTr("目标省份") }
            LgCombo {
                Accessible.name: qsTr("目标省份")
                id: copyProvinceCombo
                Layout.fillWidth: true
                model: studio.otherProvinces()
                currentIndex: { studio.fieldRev; var idx = studio.otherProvinces().indexOf(studio.copyProvince); return idx >= 0 ? idx : 0 }
                onActivated: function(index) {
                    studio.copyProvince = copyProvinceCombo.textAt(index)
                    studio.refreshCopyMonths(studio.copyProvince)
                    studio.fieldRev++
                }
            }

            FieldLabel { text: qsTr("新策略名称") }
            LgTextField {
                Accessible.name: qsTr("新策略名称")
                id: copyName
                Layout.fillWidth: true
                maximumLength: 50
            }

            FieldLabel { text: qsTr("目标省份空闲月份（可多选）") }
            Flow {
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: studio.copyFreeMonths

                    delegate: LgCheck {
                        id: copyMonthCheck
                        required property var modelData
                        text: String(modelData) + qsTr("月")
                        Binding on checked { value: studio.copyMonths.indexOf(modelData) >= 0; when: true }
                        onClicked: studio.toggleCopyMonth(modelData)
                    }
                }
            }

            Text {
                visible: studio.copyFreeMonths.length === 0
                Layout.fillWidth: true
                text: qsTr("目标省份 12 个月份已全部被占用，请先在策略管理器中调整，或换一个省份。")
                color: theme.warn
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("取消"); onClicked: copyPopup.close() }
                SButton {
                    text: qsTr("复制")
                    primary: true
                    enabled: copyName.text.trim().length > 0 && studio.copyMonths.length > 0
                    onClicked: studio.confirmCopyStrategy()
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // 弹层：关闭宿主窗口前未保存确认
    // ------------------------------------------------------------------

    Popup {
        id: closeConfirmPopup
        objectName: "closeConfirmPopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 380
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 12

            Text {
                text: qsTr("有未保存的修改")
                color: theme.textPrimary
                font.pixelSize: theme.fSectionTitle
                font.weight: Font.DemiBold
            }

            Text {
                Layout.fillWidth: true
                text: qsTr("关闭策略管理器会丢弃生成器草稿里尚未保存的修改。")
                color: theme.textSecondary
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("取消"); onClicked: closeConfirmPopup.close() }
                SButton { text: qsTr("放弃并关闭"); primary: true; onClicked: studio.discardAndClose() }
            }
        }
    }

    // ------------------------------------------------------------------
    // 文件对话框
    // ------------------------------------------------------------------

    FileDialog {
        id: importDialog
        title: qsTr("导入桌面配置（province_config.json）")
        nameFilters: [qsTr("JSON 配置 (*.json)")]
        fileMode: FileDialog.OpenFile
        onAccepted: {
            var result = bridge ? bridge.importDesktopFile(selectedFile.toString()) : null
            if (result && result.ok) {
                var skipped = result.skipped || 0
                var text = qsTr("已导入 ") + result.added + qsTr(" 个策略") + (skipped ? qsTr("，跳过 ") + skipped + qsTr(" 个") : "")
                if (result.warnings && result.warnings.length)
                    text += "（" + result.warnings[0] + "）"
                studio.notify(text, skipped > 0)
                studio.fieldRev++
            } else {
                studio.applyResult(result)
            }
        }
    }

    FileDialog {
        id: exportFileDialog
        title: studio.exportTarget === "compare" ? qsTr("导出策略对比图") : qsTr("导出 24 小时状态与 SOC 图")
        nameFilters: [qsTr("PNG 图片 (*.png)"), qsTr("JPEG 图片 (*.jpg *.jpeg)"), qsTr("SVG 矢量图 (*.svg)"), qsTr("PDF 文档 (*.pdf)")]
        fileMode: FileDialog.SaveFile
        defaultSuffix: "png"
        onAccepted: {
            var suffix = ".png"
            var filter = String(selectedNameFilter || "")
            if (filter.indexOf("SVG") >= 0)
                suffix = ".svg"
            else if (filter.indexOf("PDF") >= 0)
                suffix = ".pdf"
            else if (filter.indexOf("JPEG") >= 0)
                suffix = ".jpg"
            var path = bridge ? bridge.toLocalPath(selectedFile.toString()) : ""
            var lower = path.toLowerCase()
            var known = lower.endsWith(".png") || lower.endsWith(".jpg") || lower.endsWith(".jpeg")
                        || lower.endsWith(".svg") || lower.endsWith(".pdf")
            if (!known)
                path += suffix
            studio.exportPath = path
            exportPopup.open()
        }
    }

    // ------------------------------------------------------------------
    // 弹层：导出选项（背景 / DPI / 格式由后缀决定）
    // ------------------------------------------------------------------

    Popup {
        id: exportPopup
        objectName: "exportPopup"

        parent: Overlay.overlay
        anchors.centerIn: parent
        width: 500
        padding: 16
        modal: true
        closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
        enter: LgPopupIn {}
        exit: LgPopupOut {}

        background: Rectangle {
            radius: theme.radiusPanel
            color: theme.glassPaneTop
            border.width: 1
            border.color: theme.glassBorder
        }

        contentItem: ColumnLayout {
            spacing: 10

            Text {
                text: studio.exportTarget === "compare" ? qsTr("导出策略对比图") : qsTr("导出 24 小时状态与 SOC 图")
                color: theme.textPrimary
                font.pixelSize: theme.fSectionTitle
                font.weight: Font.DemiBold
            }

            Text {
                Layout.fillWidth: true
                text: studio.exportPath
                color: theme.textSecondary
                font.pixelSize: theme.fCaption
                elide: Text.ElideMiddle
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                FieldLabel { text: qsTr("背景"); Layout.preferredWidth: 64 }
                LgCombo {
                    Accessible.name: qsTr("背景")
                    id: exportBgCombo
                    Layout.fillWidth: true
                    model: [qsTr("跟随主题"), qsTr("白色"), qsTr("浅灰"), qsTr("透明")]
                    currentIndex: 0
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                FieldLabel { text: qsTr("分辨率 DPI"); Layout.preferredWidth: 64 }
                LgCombo {
                    Accessible.name: qsTr("分辨率 DPI")
                    id: exportDpiCombo
                    Layout.fillWidth: true
                    model: ["150", "200", "300", "600"]
                    currentIndex: 0
                }
            }

            Text {
                Layout.fillWidth: true
                text: qsTr("格式由文件后缀决定：PNG / JPEG / SVG / PDF；DPI 对位图与 PDF 生效，SVG 为矢量。")
                color: theme.textTertiary
                font.pixelSize: theme.fCaption
                wrapMode: Text.Wrap
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                SButton { text: qsTr("取消"); onClicked: exportPopup.close() }
                SButton { text: qsTr("导出"); primary: true; onClicked: studio.runExport() }
            }
        }
    }

    FileDialog {
        id: exportDialog
        title: qsTr("导出为桌面配置（province_config.json）")
        nameFilters: [qsTr("JSON 配置 (*.json)")]
        fileMode: FileDialog.SaveFile
        defaultSuffix: "json"
        onAccepted: {
            var result = bridge ? bridge.exportDesktopFile(selectedFile.toString()) : null
            if (result && result.ok)
                studio.notify(qsTr("已导出 ") + result.count + qsTr(" 个策略到 ") + result.path, false)
            else
                studio.applyResult(result)
        }
    }
}