import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "strategy"

ApplicationWindow {
    id: win
    width: 1120
    height: 760
    minimumWidth: 960
    minimumHeight: 620
    visible: true
    title: "LoomGrid Pro"
    color: theme.bgBase

    palette.window: theme.bgPanel
    palette.windowText: theme.textPrimary
    palette.base: theme.bgRaised
    palette.text: theme.textPrimary
    palette.button: theme.bgRaised
    palette.buttonText: theme.textPrimary
    palette.highlight: theme.accent
    palette.highlightedText: theme.accentInk
    palette.placeholderText: theme.textTertiary
    palette.mid: theme.lineSubtle

    property string logBuffer: ""

    Component.onCompleted: app.enableUiDialogs()

    component LgBtn: Button {
        id: b
        property string variant: "secondary"
        height: 32
        leftPadding: 14
        rightPadding: 14
        font.pixelSize: theme.fs3
        font.weight: Font.DemiBold
        background: Rectangle {
            radius: theme.rad2
            color: b.variant === "primary" ? theme.accent
                 : b.variant === "danger" ? theme.danger
                 : theme.bgRaised
            border.width: 1
            border.color: b.variant === "primary" ? theme.accent
                        : b.variant === "danger" ? theme.danger
                        : (b.hovered ? theme.accent : theme.lineSubtle)
            opacity: b.enabled ? 1.0 : 0.45
        }
        contentItem: Text {
            text: b.text
            font: b.font
            color: b.variant === "primary" ? theme.accentInk
                 : b.variant === "danger" ? "#FFFFFF"
                 : theme.textPrimary
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
    }

    StrategyManager {
        id: strategyManager
        transientParent: win
    }

    Connections {
        target: app.strategy

        function onStrategySelected(province) {
            win.logBuffer += "已选择时段策略：" + province + "\n"
        }

        function onStrategySaved(province) {
            win.logBuffer += "已保存时段策略：" + province + "\n"
        }
    }

    FileDialog {
        id: fileDialog
        title: "选择负荷数据文件"
        fileMode: FileDialog.OpenFiles
        nameFilters: ["Excel / CSV (*.xlsx *.xls *.csv)", "所有文件 (*)"]
        onAccepted: app.addFiles(selectedFiles)
    }

    Connections {
        target: app
        function onLogLine(line) { win.logBuffer += line + "\n" }
        function onDialogRequested(token, kind, payload) {
            if (kind === "preview") previewDlg.openFor(token, payload)
            else if (kind === "export_confirm") exportDlg.openFor(token, payload)
            else if (kind === "mapping") mappingDlg.openFor(token, payload)
        }
    }

    header: Rectangle {
        height: 56
        color: theme.bgPanel

        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: 1
            color: theme.lineSubtle
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 20
            anchors.rightMargin: 20
            spacing: 12

            Rectangle { width: 6; height: 22; radius: 3; color: theme.accent }
            Text { text: "LoomGrid"; color: theme.textPrimary; font.pixelSize: theme.fs5; font.bold: true }
            Text { text: "Pro"; color: theme.accent; font.pixelSize: theme.fs5; font.bold: true }
            Text { text: "负荷曲线批量生成 · refactor of Fusion v2.3.40"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
            Item { Layout.fillWidth: true }
            LgBtn {
                text: app.strategy.selected
                      ? "时段策略 · " + app.strategy.selected
                      : "时段策略"
                variant: "secondary"
                onClicked: strategyManager.openManager()
            }
            LgBtn { text: "切换主题"; variant: "ghost"; onClicked: app.toggleTheme() }
        }
    }

    RowLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 16

        // 左：文件
        Rectangle {
            Layout.preferredWidth: 380
            Layout.fillHeight: true
            color: theme.bgPanel
            radius: theme.rad2
            border.width: 1
            border.color: theme.lineSubtle

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 16
                spacing: 12

                Text { text: "文件"; color: theme.textSecondary; font.pixelSize: theme.fs2 }

                RowLayout {
                    spacing: 8
                    LgBtn { text: "添加文件"; variant: "primary"; onClicked: fileDialog.open() }
                    LgBtn { text: "清空"; onClicked: app.clearFiles() }
                    Item { Layout.fillWidth: true }
                }

                ListView {
                    id: fileList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: app.files
                    spacing: 4
                    delegate: Rectangle {
                        width: fileList.width
                        height: 30
                        color: theme.bgRaised
                        radius: theme.rad1
                        Text {
                            anchors.fill: parent
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideMiddle
                            text: modelData
                            color: theme.textPrimary
                            font.pixelSize: theme.fs2
                        }
                    }
                }

                Text {
                    text: app.files.length + " 个文件"
                    color: theme.textTertiary
                    font.pixelSize: theme.fs2
                }
            }
        }

        // 右：状态 + 日志
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 96
                color: theme.bgPanel
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 16
                    spacing: 8

                    RowLayout {
                        spacing: 10
                        Text { text: "状态"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
                        Rectangle {
                            width: statusText.implicitWidth + 16
                            height: 22
                            radius: theme.rad1
                            color: theme.bgRaised
                            border.width: 1
                            border.color: app.busy ? theme.accent : theme.lineStrong
                            Text {
                                id: statusText
                                anchors.centerIn: parent
                                text: app.status
                                color: app.busy ? theme.accent : theme.textPrimary
                                font.pixelSize: theme.fs2
                            }
                        }
                        Item { Layout.fillWidth: true }
                        Text {
                            text: app.progressMax > 0 ? app.progress + " / " + app.progressMax : ""
                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }
                    }

                    ProgressBar {
                        Layout.fillWidth: true
                        from: 0
                        to: Math.max(1, app.progressMax)
                        value: app.progress
                        visible: app.progressMax > 0
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: theme.bgPanel
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 12
                    clip: true

                    TextArea {
                        id: logArea
                        readOnly: true
                        text: win.logBuffer
                        color: theme.textSecondary
                        font.pixelSize: theme.fs2
                        selectByMouse: true
                        wrapMode: TextArea.Wrap
                        background: null
                    }
                }
            }

            RowLayout {
                spacing: 10
                LgBtn {
                    text: "开始生成"
                    variant: "primary"
                    enabled: !app.busy && app.files.length > 0
                    onClicked: app.start()
                }
                LgBtn {
                    text: "取消"
                    variant: "danger"
                    enabled: app.busy
                    onClicked: app.cancel()
                }
                Item { Layout.fillWidth: true }
                Text { text: "v0.2 · ADR-0001"; color: theme.textTertiary; font.pixelSize: theme.fs2 }
            }
        }
    }

    Dialog {
        id: previewDlg
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width - 60, 1000)
        height: Math.min(win.height - 60, 700)
        modal: true
        padding: 0
        closePolicy: Popup.NoAutoClose

        background: Rectangle {
            color: theme.bgPanel
            radius: theme.rad3
            border.width: 1
            border.color: theme.lineStrong
        }

        property int token: -1
        property var payload: ({})
        property var items: []
        property int previewIdx: 0
        property string previewSrc: ""

        function refreshPreview() {
            var opts = {
                "multiplier": parseFloat(multField.text) || 1.0,
                "show_daily": showDailyBox.checked,
                "show_avg": showAvgBox.checked,
                "show_max_demand": maxDemandBox.checked,
                "highlight_mode": hlCombo.currentText,
                "dark_theme": darkBox.checked
            }
            app.requestPreview(previewIdx, opts)
        }

        Connections {
            target: app
            function onPreviewReady(url) {
                previewDlg.previewSrc = url + "?t=" + Date.now()
            }
        }

        function openFor(tok, pl) {
            token = tok
            payload = pl
            var sm = (pl && pl.summaries) ? pl.summaries : []
            var arr = []
            for (var i = 0; i < sm.length; i++) {
                arr.push({
                    idx: i,
                    title: (sm[i].asset_value || "未命名") + " · " + sm[i].month_str,
                    sub: sm[i].date_count + " 天 × " + sm[i].time_points + " 点",
                    checked: true
                })
            }
            items = arr
            previewIdx = 0
            previewSrc = ""
            open()
            refreshPreview()
        }

        header: Rectangle {
            height: 44
            color: theme.bgPanel
            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right
                anchors.bottom: parent.bottom; height: 1; color: theme.lineSubtle
            }
            Text {
                anchors.left: parent.left; anchors.leftMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                text: "预览与参数 · 阶段 4/4"
                color: theme.textPrimary; font.pixelSize: theme.fs4; font.bold: true
            }
            Text {
                anchors.right: parent.right; anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                text: previewDlg.items.length + " 个分组"
                color: theme.textTertiary; font.pixelSize: theme.fs2
            }
        }

        contentItem: ColumnLayout {
            spacing: 12

            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: 16
                spacing: 16

                Rectangle {
                    Layout.preferredWidth: 340
                    Layout.fillHeight: true
                    color: theme.bgRaised
                    radius: theme.rad2
                    border.width: 1
                    border.color: theme.lineSubtle

                    ListView {
                        id: previewList
                        anchors.fill: parent
                        anchors.margins: 6
                        clip: true
                        spacing: 2
                        model: previewDlg.items
                        delegate: Rectangle {
                            width: previewList.width
                            height: 40
                            color: previewDlg.previewIdx === modelData.idx ? theme.bgPanel : "transparent"
                            MouseArea {
                                anchors.fill: parent
                                onClicked: {
                                    previewDlg.previewIdx = modelData.idx
                                    previewDlg.refreshPreview()
                                }
                            }
                            CheckBox {
                                id: pvCb
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter
                                checked: modelData.checked
                                onToggled: modelData.checked = checked
                            }
                            Column {
                                anchors.left: pvCb.right
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 1
                                Text {
                                    text: modelData.title
                                    color: theme.textPrimary
                                    font.pixelSize: theme.fs3
                                    elide: Text.ElideRight
                                    width: parent.width
                                }
                                Text {
                                    text: modelData.sub
                                    color: theme.textTertiary
                                    font.pixelSize: theme.fs1
                                }
                            }
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    spacing: 8

                    Text { text: "参数"; color: theme.textSecondary; font.pixelSize: theme.fs2 }

                    RowLayout {
                        spacing: 8
                        Text { text: "全局倍率"; color: theme.textSecondary; font.pixelSize: theme.fs3 }
                        TextField {
                            id: multField
                            text: "1"
                            Layout.preferredWidth: 110
                            font.pixelSize: theme.fs3
                            validator: DoubleValidator { bottom: 0.01; top: 10000 }
                        }
                    }

                    CheckBox { id: showDailyBox; text: "显示每日曲线"; checked: true }
                    CheckBox { id: showAvgBox; text: "显示日均线"; checked: true }
                    CheckBox { id: maxDemandBox; text: "显示最大需量"; checked: false }
                    CheckBox { id: darkBox; text: "暗色图表"; checked: false }

                    RowLayout {
                        spacing: 8
                        Text { text: "高亮模式"; color: theme.textSecondary; font.pixelSize: theme.fs3 }
                        ComboBox {
                            id: hlCombo
                            model: ["none", "weekend", "holiday", "grouped"]
                            font.pixelSize: theme.fs3
                        }
                    }

                    RowLayout {
                        spacing: 8
                        LgBtn { text: "刷新预览"; onClicked: previewDlg.refreshPreview() }
                        Item { Layout.fillWidth: true }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        color: theme.bgRaised
                        radius: theme.rad2
                        border.width: 1
                        border.color: theme.lineSubtle

                        Image {
                            anchors.fill: parent
                            anchors.margins: 4
                            fillMode: Image.PreserveAspectFit
                            cache: false
                            source: previewDlg.previewSrc
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: previewDlg.previewSrc.length === 0
                            text: "预览图载入中…"
                            color: theme.textTertiary
                            font.pixelSize: theme.fs2
                        }
                    }
                }
            }

            RowLayout {
                Layout.leftMargin: 16; Layout.rightMargin: 16; Layout.bottomMargin: 12
                spacing: 10
                Item { Layout.fillWidth: true }
                LgBtn {
                    text: "取消"
                    onClicked: {
                        app.cancelDialog(previewDlg.token)
                        previewDlg.close()
                    }
                }
                LgBtn {
                    text: "确定并继续"
                    variant: "primary"
                    onClicked: {
                        var sel = []
                        for (var i = 0; i < previewDlg.items.length; i++) {
                            if (previewDlg.items[i].checked) sel.push(previewDlg.items[i].idx)
                        }
                        if (sel.length === 0) return
                        var m = parseFloat(multField.text)
                        if (isNaN(m) || m <= 0) m = 1.0
                        app.answer(previewDlg.token, {
                            "selected_indices": sel,
                            "global_multiplier": m,
                            "per_group_multiplier": {},
                            "per_group_billing": {},
                            "billing_dict": {},
                            "title_template": "{table_no}_{year_month}_负荷曲线",
                            "filename_template": "{table_no}_{year_month}_负荷曲线",
                            "output_dir": previewDlg.payload.output_dir || "",
                            "classify_by_asset": false,
                            "highlight_flags": {},
                            "show_daily": showDailyBox.checked,
                            "show_avg": showAvgBox.checked,
                            "show_max_demand": maxDemandBox.checked,
                            "highlight_mode": hlCombo.currentText,
                            "show_weekend_bg": false,
                            "legend_position": "right",
                            "mark_anomalies": false,
                            "dark_theme": darkBox.checked,
                            "price_periods": {}
                        })
                        previewDlg.close()
                    }
                }
            }
        }
    }

    Dialog {
        id: exportDlg
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width - 80, 760)
        height: Math.min(win.height - 80, 560)
        modal: true
        padding: 0
        closePolicy: Popup.NoAutoClose

        background: Rectangle {
            color: theme.bgPanel
            radius: theme.rad3
            border.width: 1
            border.color: theme.lineStrong
        }

        property int token: -1
        property var payload: ({})
        property var items: []

        function openFor(tok, pl) {
            token = tok
            payload = pl
            var sm = (pl && pl.summaries) ? pl.summaries : []
            var sel = (pl && pl.selected_indices) ? pl.selected_indices : []
            var arr = []
            for (var k = 0; k < sel.length; k++) {
                var i = sel[k]
                if (!sm[i]) continue
                arr.push({
                    idx: i,
                    title: (sm[i].asset_value || "未命名") + " · " + sm[i].month_str,
                    sub: sm[i].date_count + " 天 × " + sm[i].time_points + " 点",
                    checked: true
                })
            }
            items = arr
            open()
        }

        header: Rectangle {
            height: 44
            color: theme.bgPanel
            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right
                anchors.bottom: parent.bottom; height: 1; color: theme.lineSubtle
            }
            Text {
                anchors.left: parent.left; anchors.leftMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                text: "导出确认 · 生成前的清单"
                color: theme.textPrimary; font.pixelSize: theme.fs4; font.bold: true
            }
            Text {
                anchors.right: parent.right; anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                text: exportDlg.items.length + " 张图表"
                color: theme.textTertiary; font.pixelSize: theme.fs2
            }
        }

        contentItem: ColumnLayout {
            spacing: 12

            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: 16
                color: theme.bgRaised
                radius: theme.rad2
                border.width: 1
                border.color: theme.lineSubtle

                ListView {
                    id: exportList
                    anchors.fill: parent
                    anchors.margins: 6
                    clip: true
                    spacing: 2
                    model: exportDlg.items
                    delegate: Rectangle {
                        width: exportList.width
                        height: 40
                        color: "transparent"
                        CheckBox {
                            id: exCb
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            checked: modelData.checked
                            onToggled: modelData.checked = checked
                        }
                        Column {
                            anchors.left: exCb.right
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 1
                            Text {
                                text: modelData.title
                                color: theme.textPrimary
                                font.pixelSize: theme.fs3
                                elide: Text.ElideRight
                                width: parent.width
                            }
                            Text {
                                text: modelData.sub
                                color: theme.textTertiary
                                font.pixelSize: theme.fs1
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.leftMargin: 16; Layout.rightMargin: 16; Layout.bottomMargin: 12
                spacing: 10
                Item { Layout.fillWidth: true }
                LgBtn {
                    text: "取消"
                    onClicked: {
                        app.cancelDialog(exportDlg.token)
                        exportDlg.close()
                    }
                }
                LgBtn {
                    text: "确认生成"
                    variant: "primary"
                    onClicked: {
                        var sel = []
                        for (var j = 0; j < exportDlg.items.length; j++) {
                            if (exportDlg.items[j].checked) sel.push(exportDlg.items[j].idx)
                        }
                        app.answer(exportDlg.token, {
                            "indices": sel,
                            "multipliers": {},
                            "billings": {},
                            "highlight_flags": {}
                        })
                        exportDlg.close()
                    }
                }
            }
        }
    }

    Dialog {
        id: mappingDlg
        anchors.centerIn: Overlay.overlay
        width: Math.min(win.width - 60, 920)
        height: Math.min(win.height - 60, 660)
        modal: true
        padding: 0
        closePolicy: Popup.NoAutoClose

        background: Rectangle {
            color: theme.bgPanel
            radius: theme.rad3
            border.width: 1
            border.color: theme.lineStrong
        }

        property int token: -1
        property var payload: ({})
        property var sheets: []
        property var colsBySheet: ({})
        property var sugBySheet: ({})
        property var cols: []
        property int sheetIndex: 0
        property var loadItems: []
        property var timeChoices: [""]
        property var assetChoices: [""]

        function idxOf(list, v) {
            for (var i = 0; i < list.length; i++) if (list[i] === v) return i
            return 0
        }

        function loadSheet(k) {
            sheetIndex = k
            var sname = sheets[k]
            cols = colsBySheet[sname] || []
            var sug = sugBySheet[sname] || ({})
            timeChoices = [""].concat(cols)
            assetChoices = [""].concat(cols)

            dateCombo.currentIndex = Math.max(0, idxOf(cols, sug.date_col || (cols[0] || "")))
            timeCombo.currentIndex = Math.max(0, idxOf(timeChoices, sug.time_col || ""))
            assetCombo.currentIndex = Math.max(0, idxOf(assetChoices, sug.asset_col || ""))
            var lc = sug.load_col || []
            if (!Array.isArray(lc)) lc = [lc]
            loadCombo.currentIndex = Math.max(0, idxOf(cols, lc[0] || ""))

            var fmt = sug.format_type || "long"
            fmtLong.checked = (fmt === "long")
            fmtWide.checked = (fmt === "wide" || fmt === "wide_transposed")
            fmtAcc.checked = (fmt === "accumulated")

            var items = []
            for (var i = 0; i < cols.length; i++) {
                items.push({ name: cols[i], checked: lc.indexOf(cols[i]) >= 0 })
            }
            loadItems = items
        }

        function openFor(tok, pl) {
            token = tok
            payload = pl
            sheets = pl.sheets || []
            colsBySheet = pl.columns || ({})
            sugBySheet = pl.suggested || ({})
            loadSheet(0)
            open()
        }

        header: Rectangle {
            height: 44
            color: theme.bgPanel
            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right
                anchors.bottom: parent.bottom; height: 1; color: theme.lineSubtle
            }
            Text {
                anchors.left: parent.left; anchors.leftMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                text: "配置字段映射 · 阶段 1/4"
                color: theme.textPrimary; font.pixelSize: theme.fs4; font.bold: true
            }
            Text {
                anchors.right: parent.right; anchors.rightMargin: 16
                anchors.verticalCenter: parent.verticalCenter
                text: mappingDlg.payload.file_name || ""
                color: theme.textTertiary; font.pixelSize: theme.fs2
            }
        }

        contentItem: ColumnLayout {
            spacing: 8

            ColumnLayout {
                Layout.margins: 16
                Layout.fillWidth: true
                spacing: 10

                RowLayout {
                    spacing: 12
                    Text { text: "工作表"; color: theme.textSecondary; font.pixelSize: theme.fs3 }
                    ComboBox {
                        id: sheetCombo
                        model: mappingDlg.sheets
                        font.pixelSize: theme.fs3
                        enabled: mappingDlg.sheets.length > 1
                        onActivated: mappingDlg.loadSheet(currentIndex)
                    }
                    Item { Layout.fillWidth: true }
                    Text {
                        text: mappingDlg.cols.length + " 列"
                        color: theme.textTertiary; font.pixelSize: theme.fs2
                    }
                }

                RowLayout {
                    spacing: 16
                    Text { text: "数据格式"; color: theme.textSecondary; font.pixelSize: theme.fs3 }
                    RadioButton { id: fmtLong; text: "长表"; checked: true }
                    RadioButton { id: fmtWide; text: "宽表（多列时刻）" }
                    RadioButton { id: fmtAcc; text: "示数表（自动差分）" }
                    Item { Layout.fillWidth: true }
                }

                RowLayout {
                    spacing: 12
                    Text { text: "日期列"; color: theme.textSecondary; font.pixelSize: theme.fs3 }
                    ComboBox {
                        id: dateCombo
                        model: mappingDlg.cols
                        Layout.preferredWidth: 200
                        font.pixelSize: theme.fs3
                    }
                    Text { text: "时间列"; color: theme.textSecondary; font.pixelSize: theme.fs3 }
                    ComboBox {
                        id: timeCombo
                        model: mappingDlg.timeChoices
                        Layout.preferredWidth: 200
                        font.pixelSize: theme.fs3
                    }
                }

                RowLayout {
                    spacing: 12
                    Text { text: "资产列"; color: theme.textSecondary; font.pixelSize: theme.fs3 }
                    ComboBox {
                        id: assetCombo
                        model: mappingDlg.assetChoices
                        Layout.preferredWidth: 200
                        font.pixelSize: theme.fs3
                    }
                    Text {
                        text: "负荷列"; color: theme.textSecondary; font.pixelSize: theme.fs3
                        visible: fmtLong.checked
                    }
                    ComboBox {
                        id: loadCombo
                        model: mappingDlg.cols
                        Layout.preferredWidth: 200
                        font.pixelSize: theme.fs3
                        visible: fmtLong.checked
                    }
                }

                Rectangle {
                    visible: !fmtLong.checked
                    Layout.fillWidth: true
                    Layout.preferredHeight: 140
                    color: theme.bgRaised
                    radius: theme.rad2
                    border.width: 1
                    border.color: theme.lineSubtle

                    ListView {
                        id: loadList
                        anchors.fill: parent
                        anchors.margins: 6
                        clip: true
                        model: mappingDlg.loadItems
                        delegate: CheckBox {
                            width: loadList.width
                            text: modelData.name
                            checked: modelData.checked
                            onToggled: modelData.checked = checked
                        }
                    }
                }

                RowLayout {
                    spacing: 12
                    CheckBox { id: applyAllSheets; text: "应用到所有工作表" }
                    CheckBox { id: applyAllFiles; text: "应用到所有文件" }
                    Item { Layout.fillWidth: true }
                    LgBtn {
                        text: "智能识别"
                        onClicked: mappingDlg.loadSheet(mappingDlg.sheetIndex)
                    }
                }

                Item { Layout.fillHeight: true }
            }

            RowLayout {
                Layout.leftMargin: 16; Layout.rightMargin: 16; Layout.bottomMargin: 12
                spacing: 10
                LgBtn {
                    text: "跳过此文件"
                    onClicked: {
                        app.answer(mappingDlg.token, { "skip": true })
                        mappingDlg.close()
                    }
                }
                Item { Layout.fillWidth: true }
                LgBtn {
                    text: "取消"
                    onClicked: {
                        app.cancelDialog(mappingDlg.token)
                        mappingDlg.close()
                    }
                }
                LgBtn {
                    text: "确定"
                    variant: "primary"
                    onClicked: {
                        var fmt = fmtAcc.checked ? "accumulated" : (fmtWide.checked ? "wide" : "long")
                        var loads
                        if (fmt === "long") {
                            loads = [loadCombo.currentText]
                        } else {
                            loads = []
                            for (var i = 0; i < mappingDlg.loadItems.length; i++) {
                                if (mappingDlg.loadItems[i].checked) loads.push(mappingDlg.loadItems[i].name)
                            }
                        }
                        if (loads.length === 0 || loads[0] === "") return
                        var m = {
                            "date_col": dateCombo.currentText,
                            "time_col": timeCombo.currentText || null,
                            "asset_col": assetCombo.currentText || null,
                            "load_col": loads,
                            "format_type": fmt,
                            "header_row": 0,
                            "delimiter": ",",
                            "convert_accumulated": fmt === "accumulated"
                        }
                        app.answer(mappingDlg.token, {
                            "mapping": m,
                            "sheet": mappingDlg.sheets[mappingDlg.sheetIndex],
                            "apply_all_sheets": applyAllSheets.checked,
                            "apply_all_files": applyAllFiles.checked
                        })
                        mappingDlg.close()
                    }
                }
            }
        }
    }
}
