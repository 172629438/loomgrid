import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

Window {
    id: root

    required property var bridge

    readonly property var s: bridge.state
    readonly property var pvImage: bridge.preview

    width: 1220
    height: 860
    minimumWidth: 950
    minimumHeight: 560

    visible: false
    color: theme.bgBase

    // 2026-12-27：Basic 控件的 palette 接主题 —— 此前缺 → ComboBox/SpinBox/TabBar/CheckBox 在深色下发白。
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

    title: "专业分析 - 模式" + s.mode

    onClosing: function(close) {
        bridge.windowClosing()
    }

    function optionIndex(options, value) {
        let index = options.indexOf(value)
        return Math.max(0, index)
    }

    function redraw() {
        if (previewMonth.currentIndex >= 0) {
            bridge.drawPreview(
                previewMonth.currentText,
                previewDay.value
            )
        }
    }

    component Caption: Text {
        color: theme.textSecondary
        font.pixelSize: theme.fs2
        verticalAlignment: Text.AlignVCenter
    }

    component Heading: Text {
        color: theme.textPrimary
        font.pixelSize: theme.fs3
        font.bold: true
    }

    component Panel: Rectangle {
        color: theme.bgPanel
        radius: theme.rad3
        border.width: 1
        border.color: theme.lineSubtle
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 14
        spacing: 10

        RowLayout {
            Layout.fillWidth: true

            Heading {
                font.pixelSize: theme.fs5
                text: "资产：" + root.s.asset
            }

            Caption {
                text: "模式：" + root.s.mode
            }

            Caption {
                text: "省份：" + root.s.province
            }

            Rectangle {
                visible: root.s.simulated
                implicitWidth: 90
                implicitHeight: 26
                color: theme.accent
                radius: theme.rad2

                Text {
                    anchors.centerIn: parent
                    text: "已启用模拟"
                    font.pixelSize: theme.fs1
                    color: theme.accentInk
                }
            }

            Item { Layout.fillWidth: true }

            Caption {
                text: root.s.capacityText
                visible: root.s.mode !== "B"
                color: theme.accent
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 205
            spacing: 10

            Panel {
                Layout.preferredWidth: 228
                Layout.fillHeight: true

                ScrollView {
                    anchors.fill: parent
                    anchors.margins: 12
                    clip: true
                    contentWidth: availableWidth

                    ColumnLayout {
                        width: parent.width
                        spacing: 12

                        Heading {
                            text: root.s.mode === "A"
                                ? "参数设置" : "储能参数"
                        }

                        Caption {
                            visible: root.s.mode === "A"
                            text: root.s.capacityText
                            font.bold: true
                        }

                        Caption {
                            visible: root.s.mode !== "A"
                            text: "额定充放电功率 (kW)"
                        }

                        RowLayout {
                            visible: root.s.mode !== "A"

                            ProfessionalNumber {
                                value: root.s.ratedPower
                                lower: 0.1
                                upper: 1000000
                                decimals: 2

                                onCommitted: function(v) {
                                    root.bridge.setParam("ratedPower", v)
                                }
                            }

                            ProfessionalHelp {
                                helpText: "储能系统额定充放电功率，"
                                          + "用于限制光伏消纳及负荷放电功率。"
                            }
                        }

                        CheckBox {
                            visible: root.s.mode === "C"

                            text: "启用需量限制"
                            checked: root.s.needCapacity

                            onClicked: {
                                root.bridge.setParam(
                                    "needCapacity", checked
                                )
                            }
                        }

                        RowLayout {
                            Layout.fillWidth: true

                            CheckBox {
                                text: "忽略负荷负值"
                                enabled: root.s.mode !== "B"
                                checked: root.s.ignoreNegative

                                onClicked: {
                                    root.bridge.setParam(
                                        "ignoreNegative", checked
                                    )
                                }
                            }

                            ProfessionalHelp {
                                helpText: "负值通常表示光伏返送。"
                                          + "启用后，空间计算将忽略负荷负值。"
                            }
                        }

                        Caption {
                            Layout.fillWidth: true
                            visible: root.s.mode === "A"
                            text: "负值通常表示光伏返送。"
                            wrapMode: Text.Wrap
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: 1
                            color: theme.lineSubtle
                        }

                        LgBtn {
                            Layout.fillWidth: true
                            text: "负荷模拟"

                            onClicked: {
                                if (root.bridge.openSimulation())
                                    simulationDialog.open()
                            }
                        }

                        LgBtn {
                            Layout.fillWidth: true
                            text: "光伏返送详情"

                            onClicked: {
                                if (root.bridge.openPV())
                                    pvDialog.open()
                            }
                        }
                    }
                }
            }

            Panel {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.minimumWidth: 0

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 10
                    spacing: 8

                    TabBar {
                        id: tabs

                        Layout.fillWidth: true

                        TabButton { text: "月度汇总" }
                        TabButton { text: "每日详情" }
                        TabButton { text: "空间预览" }

                        onCurrentIndexChanged: {
                            if (currentIndex === 2)
                                Qt.callLater(root.redraw)
                        }
                    }

                    StackLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        currentIndex: tabs.currentIndex

                        ColumnLayout {
                            spacing: 8

                            Heading {
                                text: "月度充放电空间 (kWh)"
                            }

                            ProfessionalTable {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                table: root.bridge.monthly
                            }
                        }

                        ColumnLayout {
                            spacing: 8

                            RowLayout {
                                Caption {
                                    text: "选择月份:"
                                }

                                ComboBox {
                                    model: root.s.months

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

                                Caption {
                                    text: "单位：kWh"
                                }

                                Item { Layout.fillWidth: true }
                            }

                            ProfessionalTable {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                table: root.bridge.daily
                            }
                        }

                        ColumnLayout {
                            spacing: 6

                            RowLayout {
                                Caption { text: "月份:" }

                                ComboBox {
                                    id: previewMonth
                                    model: root.s.months

                                    currentIndex: root.optionIndex(
                                        root.s.months,
                                        root.pvImage.month
                                        || root.s.dailyMonth
                                    )

                                    onActivated: root.redraw()
                                }

                                Caption { text: "第几天:" }

                                SpinBox {
                                    id: previewDay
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
                                    onClicked: root.redraw()
                                }

                                ProfessionalHelp {
                                    helpText: "绿=充电空间；红=放电空间；"
                                              + "金=光伏返送。\n"
                                              + "图示面积回积结果与日表逐项核验。"
                                }

                                Item { Layout.fillWidth: true }
                            }

                            Flow {
                                Layout.fillWidth: true
                                Layout.preferredHeight: childrenRect.height
                                spacing: 12

                                Caption {
                                    text: "充电空间："
                                          + (root.pvImage.charge.text || "—")

                                    color: root.pvImage.charge.ok === false
                                           ? theme.danger : theme.accent
                                }

                                Caption {
                                    text: "放电空间："
                                          + (root.pvImage.discharge.text || "—")

                                    color: root.pvImage.discharge.ok === false
                                           ? theme.danger : theme.accent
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
                                Layout.minimumHeight: 80

                                color: theme.bgRaised
                                radius: theme.rad2
                                clip: true

                                Image {
                                    anchors.fill: parent
                                    anchors.margins: 3

                                    source: root.pvImage.source || ""
                                    fillMode: Image.PreserveAspectFit
                                    cache: false
                                    smooth: true
                                }

                                Text {
                                    anchors.centerIn: parent
                                    width: parent.width - 20
                                    horizontalAlignment: Text.AlignHCenter
                                    wrapMode: Text.Wrap

                                    visible: root.pvImage.source === ""
                                    text: root.pvImage.error
                                          || "选好月份后自动绘制"

                                    color: root.pvImage.error
                                           ? theme.danger
                                           : theme.textTertiary
                                }
                            }
                        }
                    }
                }
            }
        }

        Panel {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(
                335,
                Math.max(285, root.height * 0.38)
            )

            ScrollView {
                anchors.fill: parent
                anchors.margins: 12
                clip: true
                contentWidth: availableWidth

                ColumnLayout {
                    width: parent.width
                    spacing: 7

                    Heading {
                        text: "储能容量规划"
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Caption { text: "规划模式:" }

                        ComboBox {
                            Layout.preferredWidth: 195
                            model: [
                                "两充两放（独立评估）",
                                "一充一放"
                            ]

                            currentIndex: root.s.capacityMode === "one_one"
                                          ? 1 : 0

                            onActivated: function(index) {
                                root.bridge.setParam(
                                    "capacityMode",
                                    index === 1 ? "one_one" : "two_two"
                                )
                            }
                        }

                        ProfessionalHelp {
                            helpText: "两充两放：所有实际段参与评估。\n"
                                      + "一充一放：按所选充电段、放电段评估，"
                                      + "也可合并全部同向段。"
                        }

                        Caption { text: "评估策略:" }

                        ComboBox {
                            Layout.preferredWidth: 205
                            model: [
                                "保守 · 每段都要够",
                                "宽松 · 任一次够即可"
                            ]

                            currentIndex: root.s.estimate === "full_load"
                                          ? 1 : 0

                            onActivated: function(index) {
                                root.bridge.setParam(
                                    "estimate",
                                    index === 1
                                    ? "full_load" : "min_feasible"
                                )
                            }
                        }

                        ProfessionalHelp {
                            helpText: "保守：每个参与段的空间均须满足可用容量。\n"
                                      + "宽松：至少一个完整充放循环满足即可。"
                        }

                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        visible: root.s.capacityMode === "one_one"

                        Caption { text: "充电段:" }

                        ComboBox {
                            Layout.preferredWidth: 195
                            model: root.s.chargeOptions

                            currentIndex: root.optionIndex(
                                root.s.chargeOptions,
                                root.s.chargeOption
                            )

                            onActivated: {
                                root.bridge.setParam(
                                    "chargeOption", currentText
                                )
                            }
                        }

                        Caption { text: "放电段:" }

                        ComboBox {
                            Layout.preferredWidth: 195
                            model: root.s.dischargeOptions

                            currentIndex: root.optionIndex(
                                root.s.dischargeOptions,
                                root.s.dischargeOption
                            )

                            onActivated: {
                                root.bridge.setParam(
                                    "dischargeOption", currentText
                                )
                            }
                        }

                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Caption { text: "目标天数（全年基准）:" }

                        SpinBox {
                            from: 1
                            to: 365
                            editable: true
                            value: root.s.targetDays

                            onValueModified: {
                                root.bridge.setParam("targetDays", value)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "按全年 365 天基准折算："
                                      + "目标天数 × 实际数据天数 ÷ 365，向下取整。"
                        }

                        Caption {
                            text: (root.s.simulated
                                  ? "模拟后数据天数: " : "实际数据天数: ")
                                  + root.s.availableDays + " 天"
                        }

                        Caption {
                            text: "等效分析天数: "
                                  + root.s.effectiveDays + " 天"
                        }

                        Item { Layout.fillWidth: true }

                        LgBtn {
                            text: "计算配置容量"
                            onClicked: root.bridge.calculateCapacity()
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 7

                        Caption { text: "配置容量 (kWh):" }

                        ProfessionalNumber {
                            value: root.s.capacity
                            decimals: 3
                            lower: 0
                            upper: 1000000000

                            onCommitted: function(v) {
                                root.bridge.setParam("capacity", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "安装容量。可用容量 = 安装容量"
                                      + " × DOD × 系统效率。"
                        }

                        Caption { text: "DOD:" }

                        ProfessionalNumber {
                            implicitWidth: 72
                            value: root.s.dod
                            lower: 50
                            upper: 100
                            decimals: 0
                            suffix: "%"

                            onCommitted: function(v) {
                                root.bridge.setParam("dod", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "放电深度（SOC 窗口），不是系统效率。"
                        }

                        Caption { text: "系统效率:" }

                        ProfessionalNumber {
                            implicitWidth: 72
                            value: root.s.efficiency
                            lower: 80
                            upper: 100
                            decimals: 0
                            suffix: "%"

                            onCommitted: function(v) {
                                root.bridge.setParam("efficiency", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "AC-AC 往返效率，含 PCS、线损和辅助能耗。"
                        }

                        Caption { text: "RTE:" }

                        Caption {
                            text: root.s.scale.rte
                            color: theme.accent
                            font.bold: true
                        }

                        ProfessionalHelp {
                            helpText: "RTE = DOD × 系统效率，自动计算，不可编辑。"
                        }

                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 15

                        LgBtn {
                            text: "计算满足天数"
                            onClicked: root.bridge.calculateDays()
                        }

                        Caption {
                            text: "满足天数: " + root.s.satisfiedDays
                            font.bold: true
                            color: theme.textPrimary
                        }

                        Caption {
                            text: "等效满足天数: " + root.s.annualizedDays
                            color: theme.accent
                        }

                        Item { Layout.fillWidth: true }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        Caption { text: "单柜功率 (kW):" }

                        ProfessionalNumber {
                            value: root.s.unitPower
                            lower: 0.1
                            upper: 10000
                            decimals: 3

                            onCommitted: function(v) {
                                root.bridge.setParam("unitPower", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "单台储能柜额定功率，用于系统总功率折算。"
                        }

                        Caption { text: "单柜容量 (kWh):" }

                        ProfessionalNumber {
                            value: root.s.unitCapacity
                            lower: 0.1
                            upper: 10000
                            decimals: 3

                            onCommitted: function(v) {
                                root.bridge.setParam("unitCapacity", v)
                            }
                        }

                        ProfessionalHelp {
                            helpText: "单柜数量 = 配置容量 ÷ 单柜容量，向上取整。"
                        }

                        Item { Layout.fillWidth: true }
                    }

                    Text {
                        Layout.fillWidth: true
                        text: root.s.scale.text
                        wrapMode: Text.Wrap
                        font.pixelSize: theme.fs2
                        font.bold: true
                        color: theme.accent
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Text {
                Layout.fillWidth: true
                text: root.bridge.message
                color: theme.textSecondary
                font.pixelSize: theme.fs2
                wrapMode: Text.Wrap
            }

            LgBtn {
                text: "关闭"
                onClicked: root.bridge.requestClose()
            }
        }
    }

    SimulationConfigDialog {
        id: simulationDialog
        bridge: root.bridge
        parent: root.contentItem
    }

    PVFeedbackDialog {
        id: pvDialog
        bridge: root.bridge
        parent: root.contentItem
    }
}
