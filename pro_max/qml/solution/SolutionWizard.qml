import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import "../../../qml_kit"

// Pro Max「一键方案」向导：电费单 PDF（或汇总 xlsx）+ 负荷 xlsx → 识别 → 负荷曲线 → 选配置 → 生成售前方案。
ApplicationWindow {
    id: root

    readonly property var b: solution

    property string billPath: ""
    property string loadPath: ""
    property string outDir: ""
    property string projectName: ""
    property string shaveKw: "300"
    property int selUnits: 0
    property string selModel: ""
    property bool hasSelection: false
    // 假设参数（% 以百分数显示：折现率 6 = 6%）
    property string pDiscount: "6"
    property string pOm: "1"
    property string pYears: "10"
    property string pEpc: ""
    property string pDod: ""
    property string pEff: ""
    property string pDays: ""
    property string pDemandFee: ""
    property string pPriceScale: "1"
    // 商务假设（EMC 分成 / 租赁首付 / 年租金 / 租期），百分数或整数年
    property string pEmc: "15"
    property string pLeaseDown: "15"
    property string pLeaseRate: "9"
    property string pLeaseYears: "8"
    // 接入条件
    property string sTransformer: ""
    property string sArea: ""
    property string sFire: ""
    property string sGround: ""
    property bool sExportAllowed: false
    property bool sExportSet: false
    property bool sBreaker: false
    property bool sBreakerSet: false
    // 帮助 / 版本 / 投后 / 台账
    property string glossaryText: ""
    property string tipsText: ""
    property var vRows: []
    property string vFiles: ""
    property var tRows: []
    property var tTotals: ({})
    property string tNote: ""
    property string trackBase: ""
    property var trackBasePath: ""
    property string pfText: ""
    property string notice: ""

    visible: false
    width: 1120
    height: 780
    minimumWidth: 1000
    minimumHeight: 640
    title: qsTr("一键方案 — LoomGrid Pro Max")
    color: theme.bg

    // QML FileDialog 选出的 file:///C:/… 在 Windows 上多一个前导斜杠，统一在这里还原成本地路径。
    function pathFromUrl(u) {
        var s = String(u)
        if (s.indexOf("file:") !== 0) return s
        s = s.replace(/^file:\/\//, "")
        if (/^\/[A-Za-z]:/.test(s)) s = s.slice(1)
        try { s = decodeURIComponent(s) } catch (e) { }
        return s
    }

    function fmtWan(v) { return (Number(v) / 10000).toFixed(1) }
    function fmtPayback(v) { return Number(v) >= 99 ? "—" : Number(v).toFixed(2) }

    // 选中行滚进视野（推荐位可能在第 5 行之后，列表长了看不到）
    function scrollToSelection() {
        for (var i = 0; i < root.b.candidates.length; i++) {
            var c = root.b.candidates[i]
            if (c.units === root.selUnits && c.model === root.selModel) {
                candList.positionViewAtIndex(i, ListView.Center)
                return
            }
        }
    }

    function selInfo() {
        var cs = root.b.candidates
        for (var i = 0; i < cs.length; i++) {
            if (cs[i].units === root.selUnits && cs[i].model === root.selModel)
                return qsTr("回本 ") + root.fmtPayback(cs[i].payback) + qsTr(" 年 · 10 年收益 ") + root.fmtWan(cs[i].total10y) + qsTr(" 万元")
        }
        return ""
    }

    function paramsObject() {
        var p = {}
        var d = String(root.pDiscount).trim()
        if (d.length) p.discount_rate = Number(d) / 100
        var om = String(root.pOm).trim()
        if (om.length) p.om_rate = Number(om) / 100
        var y = String(root.pYears).trim()
        if (y.length) p.years = Number(y)
        var epc = String(root.pEpc).trim()
        if (epc.length) p.epc_per_wh = Number(epc)
        var dod = String(root.pDod).trim()
        if (dod.length) p.dod = Number(dod)
        var eff = String(root.pEff).trim()
        if (eff.length) p.efficiency = Number(eff)
        var days = String(root.pDays).trim()
        if (days.length) p.run_days = Number(days)
        var df = String(root.pDemandFee).trim()
        if (df.length) p.demand_fee = Number(df)
        var ps = String(root.pPriceScale).trim()
        if (ps.length) p.price_scale = Number(ps)
        var emc = String(root.pEmc).trim()
        if (emc.length) p.emc_share_owner = Number(emc) / 100
        var ld = String(root.pLeaseDown).trim()
        if (ld.length) p.lease_down_rate = Number(ld) / 100
        var lr = String(root.pLeaseRate).trim()
        if (lr.length) p.lease_rate = Number(lr) / 100
        var ly = String(root.pLeaseYears).trim()
        if (ly.length) p.lease_years = Number(ly)
        return p
    }

    function siteObject() {
        var s = {}
        var t = String(root.sTransformer).trim()
        if (t.length) s.transformer_capacity_kva = Number(t)
        var a = String(root.sArea).trim()
        if (a.length) s.area_m2 = Number(a)
        var f = String(root.sFire).trim()
        if (f.length) s.fire_distance_m = Number(f)
        var g = String(root.sGround).trim()
        if (g.length) s.ground_resistance = Number(g)
        if (root.sExportSet) s.export_allowed = root.sExportAllowed
        if (root.sBreakerSet) s.breaker_spare = root.sBreaker
        return s
    }

    function numText(v, mul) {
        var n = Number(v)
        if (!isFinite(n)) return ""
        return String(Math.round(n * mul * 100) / 100)
    }

    function fillParams() {
        var p = root.b.params || {}
        if (p.discount_rate !== undefined && p.discount_rate !== null) root.pDiscount = root.numText(p.discount_rate, 100)
        if (p.om_rate !== undefined && p.om_rate !== null) root.pOm = root.numText(p.om_rate, 100)
        if (p.years !== undefined && p.years !== null) root.pYears = String(p.years)
        if (p.epc_per_wh !== undefined && p.epc_per_wh !== null) root.pEpc = root.numText(p.epc_per_wh, 1)
        if (p.dod !== undefined && p.dod !== null) root.pDod = root.numText(p.dod, 1)
        if (p.efficiency !== undefined && p.efficiency !== null) root.pEff = root.numText(p.efficiency, 1)
        if (p.run_days !== undefined && p.run_days !== null) root.pDays = root.numText(p.run_days, 1)
        if (p.demand_fee !== undefined && p.demand_fee !== null) root.pDemandFee = root.numText(p.demand_fee, 1)
        if (p.price_scale !== undefined && p.price_scale !== null) root.pPriceScale = root.numText(p.price_scale, 1)
        if (p.emc_share_owner !== undefined && p.emc_share_owner !== null) root.pEmc = root.numText(p.emc_share_owner, 100)
        if (p.lease_down_rate !== undefined && p.lease_down_rate !== null) root.pLeaseDown = root.numText(p.lease_down_rate, 100)
        if (p.lease_rate !== undefined && p.lease_rate !== null) root.pLeaseRate = root.numText(p.lease_rate, 100)
        if (p.lease_years !== undefined && p.lease_years !== null) root.pLeaseYears = String(p.lease_years)
        var s = root.b.site || {}
        if (s.transformer_capacity_kva !== undefined) root.sTransformer = String(s.transformer_capacity_kva)
        if (s.area_m2 !== undefined) root.sArea = String(s.area_m2)
        if (s.fire_distance_m !== undefined) root.sFire = String(s.fire_distance_m)
        if (s.ground_resistance !== undefined) root.sGround = String(s.ground_resistance)
        if (s.export_allowed !== undefined) { root.sExportSet = true; root.sExportAllowed = !!s.export_allowed }
        if (s.breaker_spare !== undefined) { root.sBreakerSet = true; root.sBreaker = !!s.breaker_spare }
    }

    function roomText(v) { return String(Math.round(Number(v) * 10) / 10) }

    function resetParams() {
        root.pDiscount = "6"; root.pOm = "1"; root.pYears = "10"; root.pPriceScale = "1"
        root.pEpc = ""; root.pDod = ""; root.pEff = ""; root.pDays = ""; root.pDemandFee = ""
        root.pEmc = "15"; root.pLeaseDown = "15"; root.pLeaseRate = "9"; root.pLeaseYears = "8"
        root.sTransformer = ""; root.sArea = ""; root.sFire = ""; root.sGround = ""
        root.sExportSet = false; root.sExportAllowed = false; root.sBreakerSet = false; root.sBreaker = false
    }

    function openHelp() {
        var gs = root.b.glossary() || []
        var lines = []
        for (var i = 0; i < gs.length; ++i) lines.push("· " + gs[i].term + "：" + gs[i].desc)
        root.glossaryText = lines.join("\n")
        root.tipsText = (root.b.tips() || []).join("\n")
        helpPopup.open()
    }

    function loadSamples() {
        var s = root.b.sampleFiles() || {}
        if (s.bill) { root.billPath = s.bill; billField.text = s.bill }
        if (s.load) { root.loadPath = s.load; loadField.text = s.load }
        root.notice = qsTr("已载入示例数据：电费单 bill.pdf + 负荷 load.xlsx")
    }

    function openVersions() {
        var r = root.b.compareLatestVersions(root.outDir)
        if (!r || !r.ok) { root.notice = (r && r.error) ? r.error : qsTr("版本对比失败"); return }
        root.vRows = r.rows || []
        root.vFiles = (r.files || []).join("  →  ")
        versionPopup.open()
    }

    function startTracking() {
        if (!root.b.result || !root.b.result.year1) { root.notice = qsTr("请先生成方案（需要首年收益作为预测基准）"); return }
        trackBaseDialog.open()
    }

    function refreshPortfolio() {
        try {
            var pf = root.b.portfolioAt(root.outDir) || {}
            var sm = pf.summary || {}
            if (sm.count > 0) root.pfText = qsTr("项目台账：") + sm.count + qsTr(" 个项目 · 合计 ") + sm.totalKw + " kW / " + sm.totalKwh + qsTr(" kWh · EPC 合计 ") + (Number(sm.totalEpc) / 10000).toFixed(1) + qsTr(" 万元")
            else root.pfText = ""
        } catch (e) { root.pfText = "" }
    }

    // Esc：弹层打开时交给 Popup 自己关（closePolicy 默认 CloseOnEscape），否则关闭向导；busy 时不打断。
    Shortcut {
        sequence: "Escape"
        enabled: root.visible && !root.b.busy
                 && !assumePopup.opened && !helpPopup.opened && !versionPopup.opened && !trackPopup.opened
        onActivated: root.close()
    }

    function openWizard() {
        if (!outDir || outDir.length === 0) {
            outDir = root.b.defaultOutDir
            outDirField.text = outDir
        }
        if (!provinceField.text.length) provinceField.text = root.b.province
        visible = true
        raise()
        requestActivate()
    }

    function resetAll() {
        if (root.b.busy) return
        root.b.reset()
        root.billPath = ""
        root.loadPath = ""
        root.projectName = ""
        root.selUnits = 0
        root.selModel = ""
        root.hasSelection = false
        billField.text = ""
        loadField.text = ""
        nameField.text = ""
        provinceField.text = ""
        root.resetParams()
        root.notice = ""
        root.pfText = ""
        root.vRows = []
        root.tRows = []
    }

    Connections {
        target: root.b

        function onCandidatesChanged() {
            if (root.b.recommendedUnits > 0) {
                root.selUnits = root.b.recommendedUnits
                root.selModel = root.b.recommendedModel
                root.hasSelection = true
                Qt.callLater(root.scrollToSelection)
            } else {
                root.hasSelection = false
            }
        }

        function onStateChanged() {
            if (root.b.state === "ready") {
                if (root.b.province.length > 0)
                    provinceField.text = root.b.province
                if (!root.projectName.length && root.b.accountName.length) {
                    root.projectName = root.b.accountName
                    nameField.text = root.projectName
                }
                root.fillParams()
            }
            if (root.b.state === "done")
                root.refreshPortfolio()
        }
    }

    FileDialog {
        id: billDialog
        title: qsTr("选择电费单 PDF 或电费汇总 xlsx")
        nameFilters: [qsTr("电费单 (*.pdf *.xlsx)"), qsTr("PDF 文件 (*.pdf)"), qsTr("Excel 文件 (*.xlsx)"), qsTr("所有文件 (*)")]
        onAccepted: {
            root.billPath = root.pathFromUrl(selectedFile)
            billField.text = root.billPath
        }
    }
    FileDialog {
        id: loadDialog
        title: qsTr("选择负荷数据 xlsx")
        nameFilters: [qsTr("Excel 文件 (*.xlsx *.xls)"), qsTr("所有文件 (*)")]
        onAccepted: {
            root.loadPath = root.pathFromUrl(selectedFile)
            loadField.text = root.loadPath
        }
    }
    FolderDialog {
        id: outDirDialog
        title: qsTr("选择输出目录")
        onAccepted: {
            root.outDir = root.pathFromUrl(selectedFolder)
            outDirField.text = root.outDir
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18
        spacing: 10

        Text {
            text: qsTr("一键方案")
            color: theme.textPrimary
            font.pixelSize: 22
            font.weight: Font.DemiBold
        }
        Text {
            text: qsTr("放入电费单 PDF（或电费汇总 xlsx）与 15 分钟负荷 xlsx → 识别 → 看负荷曲线 → 选配置台数 → 生成完整售前方案（PPTX / 测算 Excel / 曲线 PNG / 项目 JSON）")
            color: theme.textSecondary
            font.pixelSize: 12
            Layout.fillWidth: true
            wrapMode: Text.Wrap
        }

        GridLayout {
            columns: 3
            columnSpacing: 8
            rowSpacing: 6
            Layout.fillWidth: true

            Text { text: qsTr("电费单 PDF / 汇总 xlsx"); color: theme.textSecondary }
            LgTextField {
                Accessible.name: qsTr("电费单 PDF / 汇总 xlsx")
                id: billField
                Layout.fillWidth: true
                text: ""
                onTextEdited: root.billPath = text
                placeholderText: qsTr("选择或粘贴电费单 PDF / 电费汇总 xlsx 路径")
            }
            LgButton { text: qsTr("浏览…"); onClicked: billDialog.open() }

            Text { text: qsTr("负荷数据 xlsx"); color: theme.textSecondary }
            LgTextField {
                Accessible.name: qsTr("负荷数据 xlsx")
                id: loadField
                Layout.fillWidth: true
                text: ""
                onTextEdited: root.loadPath = text
                placeholderText: qsTr("选择或粘贴 15 分钟负荷 xlsx 路径")
            }
            LgButton { text: qsTr("浏览…"); onClicked: loadDialog.open() }

            Text { text: qsTr("省份（自动识别，可改）"); color: theme.textSecondary }
            LgTextField {
                Accessible.name: qsTr("省份（自动识别，可改）")
                id: provinceField
                Layout.fillWidth: true
                text: ""
                placeholderText: (root.b.provinces && root.b.provinces.length)
                                 ? (qsTr("已有省模型：") + root.b.provinces.join(" / ")) : qsTr("如 福建")
            }
            LgButton {
                text: qsTr("开始分析")
                enabled: !root.b.busy && root.billPath.length > 0 && root.loadPath.length > 0
                onClicked: root.b.analyzeFull(root.billPath, root.loadPath, provinceField.text, root.outDir,
                                              Math.max(0, Number(shaveField.text) || 300),
                                              root.paramsObject(), root.siteObject())
            }

            Text { text: qsTr("项目名称"); color: theme.textSecondary }
            LgTextField {
                Accessible.name: qsTr("项目名称")
                id: nameField
                Layout.fillWidth: true
                text: ""
                onTextEdited: root.projectName = text
                placeholderText: qsTr("如 厦门市集美区厦门联星工业园（留空则用「储能项目」）")
            }
            Item {}

            Text { text: qsTr("需量削减目标 (kW)"); color: theme.textSecondary }
            LgTextField {
                Accessible.name: qsTr("需量削减目标 (kW)")
                id: shaveField
                Layout.fillWidth: true
                text: root.shaveKw
                onTextEdited: root.shaveKw = text
                placeholderText: qsTr("每月保守可削减的最大需量，默认 300")
            }
            Item {}

            Text { text: qsTr("输出目录"); color: theme.textSecondary }
            LgTextField {
                Accessible.name: qsTr("输出目录")
                id: outDirField
                Layout.fillWidth: true
                text: ""
                onTextEdited: root.outDir = text
                placeholderText: qsTr("选择输出目录（默认「文档\LoomGrid方案」）")
            }
            RowLayout {
                spacing: 6
                LgButton { text: qsTr("选择…"); onClicked: outDirDialog.open() }
                LgButton { text: qsTr("打开"); onClicked: root.b.openDir(root.outDir) }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            LgButton { text: qsTr("假设与接入条件…"); onClicked: assumePopup.open() }
            LgButton { text: qsTr("帮助 / 术语 / 收资模板…"); onClicked: root.openHelp() }
            LgButton { text: qsTr("版本对比…"); enabled: root.outDir.length > 0; onClicked: root.openVersions() }
            LgButton { text: qsTr("投后跟踪…"); onClicked: root.startTracking() }
            Item { Layout.fillWidth: true }
            Text {
                text: root.notice
                color: theme.textSecondary
                font.pixelSize: 12
                elide: Text.ElideRight
                Layout.maximumWidth: 420
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            BusyIndicator {
                running: root.b.busy
                visible: root.b.busy
                implicitWidth: 20
                implicitHeight: 20
            }
            Text {
                text: root.b.message
                color: root.b.state === "error" ? theme.danger
                     : (root.b.state === "done" ? theme.ok : theme.textSecondary)
                font.pixelSize: 12
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 12

            // 左：识别摘要 + 负荷曲线预览
            Rectangle {
                Layout.preferredWidth: 360
                Layout.fillHeight: true
                color: theme.surface
                radius: theme.radiusCtl

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 6

                    Text { text: qsTr("识别结果"); color: theme.textPrimary; font.pixelSize: 14; font.weight: Font.DemiBold }
                    ScrollView {
                        id: summaryScroll
                        Layout.fillWidth: true
                        Layout.preferredHeight: 150
                        clip: true
                        ScrollBar.vertical.policy: ScrollBar.AsNeeded
                        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                        Text {
                            text: root.b.summary.length ? root.b.summary : qsTr("尚未分析。选好两个文件后点「开始分析」。")
                            color: theme.textSecondary
                            font.pixelSize: 12
                            wrapMode: Text.Wrap
                            width: summaryScroll.availableWidth
                        }
                    }
                    Text { text: qsTr("负荷曲线（24 小时平均）"); color: theme.textPrimary; font.pixelSize: 13 }
                    Image {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        fillMode: Image.PreserveAspectFit
                        source: root.b.curveImage
                        cache: false
                        visible: root.b.curveImage.length > 0
                    }
                    Text {
                        visible: root.b.curveImage.length === 0
                        text: qsTr("分析完成后在这里显示 24 小时平均负荷曲线")
                        color: theme.textTertiary
                        font.pixelSize: 12
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        wrapMode: Text.Wrap
                    }
                }
            }

            // 右：候选配置（几台）+ 生成
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: theme.surface
                radius: theme.radiusCtl

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 6

                    Text {
                        text: qsTr("专业模式分析 · 配置几台（点选一行 → 「生成方案」）")
                        color: theme.textPrimary
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                    }
                    RowLayout {
                        Text { text: qsTr("模型"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 64 }
                        Text { text: qsTr("柜数"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 36 }
                        Text { text: qsTr("功率kW"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 52 }
                        Text { text: qsTr("容量kWh"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 60 }
                        Text { text: qsTr("10年收益(万)"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 92 }
                        Text { text: qsTr("回本期(年)"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 64 }
                        Text { text: qsTr("需量节省(万/年)"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 88 }
                        Item { Layout.fillWidth: true }
                    }
                    ListView {
                        id: candList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: root.b.candidates
                        spacing: 2
                        ScrollBar.vertical: ScrollBar { active: true }
                        delegate: Rectangle {
                            required property var modelData
                            width: candList.width
                            height: 30
                            radius: 4
                            color: (root.selUnits === modelData.units && root.selModel === modelData.model)
                                   ? theme.selection : (candHover.hovered ? theme.surfaceHover : "transparent")

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: 4
                                spacing: 4
                                Text { text: modelData.model; color: theme.textPrimary; font.pixelSize: 12; Layout.preferredWidth: 64 }
                                Text { text: String(modelData.units); color: theme.textPrimary; font.pixelSize: 12; Layout.preferredWidth: 36 }
                                Text { text: String(modelData.kw); color: theme.textPrimary; font.pixelSize: 12; Layout.preferredWidth: 52 }
                                Text { text: String(modelData.kwh); color: theme.textPrimary; font.pixelSize: 12; Layout.preferredWidth: 60 }
                                Text { text: root.fmtWan(modelData.total10y); color: theme.textPrimary; font.pixelSize: 12; Layout.preferredWidth: 92 }
                                Text { text: root.fmtPayback(modelData.payback); color: theme.textPrimary; font.pixelSize: 12; Layout.preferredWidth: 64 }
                                Text { text: (Number(modelData.demand_saving) / 10000).toFixed(1); color: theme.textPrimary; font.pixelSize: 12; Layout.preferredWidth: 88 }
                                Text {
                                    visible: modelData.units === root.b.recommendedUnits && modelData.model === root.b.recommendedModel
                                    text: qsTr("★ 推荐")
                                    color: theme.accent
                                    font.pixelSize: 11
                                }
                            }
                            HoverHandler { id: candHover }
                            MouseArea {
                                anchors.fill: parent
                                onClicked: {
                                    root.selUnits = modelData.units
                                    root.selModel = modelData.model
                                    root.hasSelection = true
                                }
                            }
                        }
                    }
                    RowLayout {
                        LgButton {
                            text: qsTr("生成方案")
                            enabled: !root.b.busy && root.hasSelection && root.outDir.length > 0
                            onClicked: root.b.generate(root.selUnits, root.selModel, root.projectName, root.outDir)
                        }
                        Text {
                            text: root.hasSelection
                                  ? (qsTr("已选：") + root.selUnits + qsTr(" 台 · ") + root.selModel
                                     + (root.selInfo().length ? " · " + root.selInfo() : ""))
                                  : qsTr("尚未选择配置")
                            color: theme.textSecondary
                            font.pixelSize: 12
                        }
                        Item { Layout.fillWidth: true }
                        LgButton {
                            text: qsTr("打开输出目录")
                            enabled: root.outDir.length > 0
                            onClicked: root.b.openDir(root.b.result.out_dir || root.outDir)
                        }
                    }
                }
            }
        }

        // 生成结果：显示路径并可直接打开文件
        Rectangle {
            visible: root.b.state === "done"
            Layout.fillWidth: true
            implicitHeight: 42
            color: theme.surface
            radius: theme.radiusCtl

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 10
                spacing: 8
                Text {
                    text: root.b.state === "done" ? (qsTr("已生成：") + (root.b.result.pptx || "")) : ""
                    color: theme.ok
                    font.pixelSize: 12
                    elide: Text.ElideMiddle
                    Layout.fillWidth: true
                }
                LgButton { text: qsTr("打开方案"); onClicked: root.b.openPath(root.b.result.pptx || "") }
                LgButton { text: qsTr("打开测算表"); onClicked: root.b.openPath(root.b.result.xlsx || "") }
                LgButton { text: qsTr("打开清单"); onClicked: root.b.openPath(root.b.result.boq || "") }
                LgButton { text: qsTr("打开协议"); onClicked: root.b.openPath(root.b.result.docx || "") }
                LgButton { text: qsTr("打开报告"); onClicked: root.b.openPath(root.b.result.html || "") }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            LgButton {
                text: qsTr("重新开始")
                enabled: !root.b.busy && (root.b.state !== "idle" || root.billPath.length > 0 || root.loadPath.length > 0)
                onClicked: root.resetAll()
            }
            Text {
                text: root.pfText
                color: theme.textSecondary
                font.pixelSize: 11
                elide: Text.ElideRight
                Layout.maximumWidth: 520
            }
            Item { Layout.fillWidth: true }
            LgButton { text: qsTr("关闭"); onClicked: root.close() }
        }
    }

    FileDialog {
        id: tplSaveDialog
        objectName: "tplSaveDialog"
        title: qsTr("保存收资清单模板")
        fileMode: FileDialog.SaveFile
        nameFilters: [qsTr("Excel 文件 (*.xlsx)")]
        defaultSuffix: "xlsx"
        onAccepted: {
            var r = root.b.writeCollectTemplate(root.pathFromUrl(selectedFile))
            root.notice = (r && r.ok) ? (qsTr("已生成收资模板：") + r.path) : (qsTr("模板生成失败：") + (r && r.error))
        }
    }
    FileDialog {
        id: trackBaseDialog
        objectName: "trackBaseDialog"
        title: qsTr("选择基线电费单（安装前）")
        nameFilters: [qsTr("电费单 (*.pdf *.xlsx)")]
        onAccepted: {
            root.trackBase = root.pathFromUrl(selectedFile)
            trackActualDialog.open()
        }
    }
    FileDialog {
        id: trackActualDialog
        objectName: "trackActualDialog"
        title: qsTr("选择实际电费单（安装后）")
        nameFilters: [qsTr("电费单 (*.pdf *.xlsx)")]
        onAccepted: {
            var r = root.b.trackActual(root.trackBase, root.pathFromUrl(selectedFile), Number(root.b.result.year1 || 0))
            if (r && r.ok) {
                root.tRows = r.rows || []
                root.tTotals = r.totals || ({})
                root.tNote = r.note || ""
                trackPopup.open()
            } else {
                root.notice = (r && r.error) ? r.error : qsTr("投后跟踪失败")
            }
        }
    }

    Popup {
        id: assumePopup
        objectName: "assumePopup"
        modal: true
        anchors.centerIn: parent
        width: 700
        height: 650
        padding: 14
        closePolicy: Popup.CloseOnEscape
        background: Rectangle { color: theme.surface; radius: 8; border.width: 1; border.color: theme.border }
        contentItem: ColumnLayout {
            spacing: 8
            Text { text: qsTr("假设参数与接入条件"); color: theme.textPrimary; font.pixelSize: 16; font.weight: Font.DemiBold }
            Text { text: qsTr("留空 = 用省模型默认值；修改后重新点「开始分析」生效。折现率/运维费率为百分数。商务假设（EMC 分成 / 租赁首付 / 年租金 / 租期）也在此改；接入条件用于校核（变压器容量/面积/防火间距/反送/开关余量/接地）。"); color: theme.textSecondary; font.pixelSize: 11; wrapMode: Text.Wrap; Layout.fillWidth: true }
            GridLayout {
                columns: 4
                columnSpacing: 8
                rowSpacing: 6
                Layout.fillWidth: true

                Text { text: qsTr("折现率 %"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pDiscount; onTextEdited: root.pDiscount = text
                    Accessible.name: qsTr("折现率 %")
                }
                Text { text: qsTr("运维费率 %/年"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pOm; onTextEdited: root.pOm = text
                    Accessible.name: qsTr("运维费率 %/年")
                }

                Text { text: qsTr("计算年限 (5-20)"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pYears; onTextEdited: root.pYears = text
                    Accessible.name: qsTr("计算年限 (5-20)")
                }
                Text { text: qsTr("EPC 单价 元/Wh"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pEpc; onTextEdited: root.pEpc = text; placeholderText: qsTr("留空=省模型")
                    Accessible.name: qsTr("EPC 单价 元/Wh")
                }

                Text { text: "DOD (0.5-1)"; color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pDod; onTextEdited: root.pDod = text; placeholderText: qsTr("留空=省模型")
                    Accessible.name: qsTr("DOD (0.5-1)")
                }
                Text { text: qsTr("效率 (0.5-1)"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pEff; onTextEdited: root.pEff = text; placeholderText: qsTr("留空=省模型")
                    Accessible.name: qsTr("效率 (0.5-1)")
                }

                Text { text: qsTr("年运行天数"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pDays; onTextEdited: root.pDays = text; placeholderText: qsTr("留空=省模型")
                    Accessible.name: qsTr("年运行天数")
                }
                Text { text: qsTr("需量电价 元/kW·月"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pDemandFee; onTextEdited: root.pDemandFee = text; placeholderText: qsTr("留空=省模型")
                    Accessible.name: qsTr("需量电价 元/kW·月")
                }

                Text { text: qsTr("电价系数 (0.2-2)"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pPriceScale; onTextEdited: root.pPriceScale = text
                    Accessible.name: qsTr("电价系数 (0.2-2)")
                }
                Item {}
                Text { text: qsTr("EMC 业主分成 %"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pEmc; onTextEdited: root.pEmc = text
                    Accessible.name: qsTr("EMC 业主分成 %")
                }
                Text { text: qsTr("租赁首付 %EPC"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pLeaseDown; onTextEdited: root.pLeaseDown = text
                    Accessible.name: qsTr("租赁首付 %EPC")
                }

                Text { text: qsTr("租赁年租金 %EPC/年"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pLeaseRate; onTextEdited: root.pLeaseRate = text
                    Accessible.name: qsTr("租赁年租金 %EPC/年")
                }
                Text { text: qsTr("租赁租期 (年)"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.pLeaseYears; onTextEdited: root.pLeaseYears = text
                    Accessible.name: qsTr("租赁租期 (年)")
                }

                Text { text: qsTr("变压器容量 kVA"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.sTransformer; onTextEdited: root.sTransformer = text
                    Accessible.name: qsTr("变压器容量 kVA")
                }
                Text { text: qsTr("可用面积 ㎡"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.sArea; onTextEdited: root.sArea = text
                    Accessible.name: qsTr("可用面积 ㎡")
                }

                Text { text: qsTr("防火间距 m"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.sFire; onTextEdited: root.sFire = text
                    Accessible.name: qsTr("防火间距 m")
                }
                Text { text: qsTr("接地电阻 Ω"); color: theme.textSecondary; font.pixelSize: 12 }
                LgTextField {
                    Layout.fillWidth: true; text: root.sGround; onTextEdited: root.sGround = text
                    Accessible.name: qsTr("接地电阻 Ω")
                }
            }
            RowLayout {
                spacing: 16
                LgCheck {
                    text: qsTr("允许余电反送")
                    checked: root.sExportSet && root.sExportAllowed
                    onClicked: { root.sExportSet = true; root.sExportAllowed = checked }
                }
                LgCheck {
                    text: qsTr("并网开关有余量")
                    checked: root.sBreakerSet && root.sBreaker
                    onClicked: { root.sBreakerSet = true; root.sBreaker = checked }
                }
                Item { Layout.fillWidth: true }
            }
            RowLayout {
                Layout.fillWidth: true
                LgButton { text: qsTr("恢复默认"); onClicked: root.resetParams() }
                Item { Layout.fillWidth: true }
                LgButton { text: qsTr("完成"); onClicked: assumePopup.close() }
            }
        }
    }

    Popup {
        id: helpPopup
        objectName: "helpPopup"
        modal: true
        anchors.centerIn: parent
        width: 780
        height: 640
        padding: 14
        closePolicy: Popup.CloseOnEscape
        background: Rectangle { color: theme.surface; radius: 8; border.width: 1; border.color: theme.border }
        contentItem: ColumnLayout {
            spacing: 8
            Text { text: qsTr("帮助：上手步骤 · 术语 · 收资模板"); color: theme.textPrimary; font.pixelSize: 16; font.weight: Font.DemiBold }
            RowLayout {
                spacing: 8
                LgButton { text: qsTr("生成收资清单模板…"); onClicked: tplSaveDialog.open() }
                LgButton { text: qsTr("载入示例数据（联星）"); onClicked: root.loadSamples() }
                Item { Layout.fillWidth: true }
                LgButton { text: qsTr("关闭"); onClicked: helpPopup.close() }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout {
                    width: helpPopup.availableWidth - 24
                    spacing: 8
                    Text { text: qsTr("上手步骤"); color: theme.textPrimary; font.pixelSize: 13; font.weight: Font.DemiBold }
                    Text { text: root.tipsText; color: theme.textSecondary; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
                    Text { text: qsTr("术语表"); color: theme.textPrimary; font.pixelSize: 13; font.weight: Font.DemiBold; Layout.topMargin: 6 }
                    Text { text: root.glossaryText; color: theme.textSecondary; font.pixelSize: 12; wrapMode: Text.Wrap; Layout.fillWidth: true }
                }
            }
        }
    }

    Popup {
        id: versionPopup
        objectName: "versionPopup"
        modal: true
        anchors.centerIn: parent
        width: 780
        height: 560
        padding: 14
        closePolicy: Popup.CloseOnEscape
        background: Rectangle { color: theme.surface; radius: 8; border.width: 1; border.color: theme.border }
        contentItem: ColumnLayout {
            spacing: 8
            Text { text: qsTr("版本对比（最近两次生成）"); color: theme.textPrimary; font.pixelSize: 16; font.weight: Font.DemiBold }
            Text { text: root.vFiles; color: theme.textSecondary; font.pixelSize: 11; elide: Text.ElideMiddle; Layout.fillWidth: true }
            RowLayout {
                Text { text: qsTr("字段"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 130 }
                Text { text: qsTr("旧版本"); color: theme.textTertiary; font.pixelSize: 11; Layout.fillWidth: true }
                Text { text: qsTr("新版本"); color: theme.textTertiary; font.pixelSize: 11; Layout.fillWidth: true }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout {
                    width: versionPopup.availableWidth - 24
                    spacing: 3
                    Repeater {
                        model: root.vRows
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 6
                            Text { text: modelData.label; color: modelData.changed ? theme.accent : theme.textSecondary; font.pixelSize: 12; Layout.preferredWidth: 130 }
                            Text { text: modelData.a === null || modelData.a === undefined ? "—" : String(modelData.a); color: theme.textPrimary; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
                            Text { text: modelData.b === null || modelData.b === undefined ? "—" : String(modelData.b); color: modelData.changed ? theme.accent : theme.textPrimary; font.pixelSize: 12; Layout.fillWidth: true; elide: Text.ElideRight }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                LgButton { text: qsTr("关闭"); onClicked: versionPopup.close() }
            }
        }
    }

    Popup {
        id: trackPopup
        objectName: "trackPopup"
        modal: true
        anchors.centerIn: parent
        width: 820
        height: 560
        padding: 14
        closePolicy: Popup.CloseOnEscape
        background: Rectangle { color: theme.surface; radius: 8; border.width: 1; border.color: theme.border }
        contentItem: ColumnLayout {
            spacing: 8
            Text { text: qsTr("投后跟踪：实际电费单 vs 基线 vs 预测"); color: theme.textPrimary; font.pixelSize: 16; font.weight: Font.DemiBold }
            Text {
                text: qsTr("实际节省 ¥") + Number(root.tTotals.actualSaving || 0).toFixed(2)
                      + qsTr(" / 预测 ¥") + Number(root.tTotals.predicted || 0).toFixed(2)
                      + qsTr("（达成率 ") + (root.tTotals.achievement === null || root.tTotals.achievement === undefined ? "—" : (Number(root.tTotals.achievement) * 100).toFixed(1) + "%") + "）"
                      + qsTr(" · 月数 ") + (root.tTotals.months || 0)
                color: theme.textPrimary
                font.pixelSize: 13
                Layout.fillWidth: true
                wrapMode: Text.Wrap
            }
            Text { text: root.tNote; color: theme.textTertiary; font.pixelSize: 11; wrapMode: Text.Wrap; Layout.fillWidth: true }
            RowLayout {
                Text { text: qsTr("月份"); color: theme.textTertiary; font.pixelSize: 11; Layout.preferredWidth: 68 }
                Text { text: qsTr("基线电费"); color: theme.textTertiary; font.pixelSize: 11; Layout.fillWidth: true }
                Text { text: qsTr("实际电费"); color: theme.textTertiary; font.pixelSize: 11; Layout.fillWidth: true }
                Text { text: qsTr("实际节省"); color: theme.textTertiary; font.pixelSize: 11; Layout.fillWidth: true }
                Text { text: qsTr("预测/月"); color: theme.textTertiary; font.pixelSize: 11; Layout.fillWidth: true }
                Text { text: qsTr("偏差"); color: theme.textTertiary; font.pixelSize: 11; Layout.fillWidth: true }
            }
            ScrollView {
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout {
                    width: trackPopup.availableWidth - 24
                    spacing: 3
                    Repeater {
                        model: root.tRows
                        delegate: RowLayout {
                            required property var modelData
                            Layout.fillWidth: true
                            spacing: 6
                            Text { text: modelData.month; color: theme.textSecondary; font.pixelSize: 12; Layout.preferredWidth: 68 }
                            Text { text: modelData.baselineAmount === null ? "—" : Number(modelData.baselineAmount).toFixed(2); color: theme.textPrimary; font.pixelSize: 12; Layout.fillWidth: true }
                            Text { text: modelData.actualAmount === null ? "—" : Number(modelData.actualAmount).toFixed(2); color: theme.textPrimary; font.pixelSize: 12; Layout.fillWidth: true }
                            Text { text: modelData.saving === null ? "—" : Number(modelData.saving).toFixed(2); color: theme.accent; font.pixelSize: 12; Layout.fillWidth: true }
                            Text { text: Number(modelData.predicted).toFixed(2); color: theme.textSecondary; font.pixelSize: 12; Layout.fillWidth: true }
                            Text { text: modelData.diff === null ? "—" : Number(modelData.diff).toFixed(2); color: theme.textSecondary; font.pixelSize: 12; Layout.fillWidth: true }
                        }
                    }
                }
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                LgButton { text: qsTr("关闭"); onClicked: trackPopup.close() }
            }
        }
    }
}
