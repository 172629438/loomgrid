import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ScrollView {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v
    readonly property var f: ui.f
    readonly property var caps: b.capabilities

    readonly property var fitSpec:
        v.fitSpec || ({
            min: 0,
            max: 100,
            step: 1,
            suffix: "",
            label: "",
            integer: false
        })

    readonly property bool fitting:
        Boolean(f.fit_enabled)
        && f.fit_algorithm !== "none"

    clip: true

    contentWidth: availableWidth

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    component Section: GroupBox {
        Layout.fillWidth: true

        font.bold: true
    }

    component OptionCheck: CheckBox {
        implicitHeight: theme.ctlSm
        required property string field

        Layout.fillWidth: true

        checked: Boolean(root.f[field])

        onToggled: {
            if (root.b.active
                    && checked !== Boolean(root.f[field])) {
                root.b.setField(field, checked)
            }
        }
    }

    component DecimalSpin: SpinBox {
        id: number

        property int decimals: 1
        property real realFrom: 0
        property real realTo: 100
        property real realStep: 0.1
        property real realValue: 0

        readonly property int factor:
            Math.pow(10, decimals)

        signal edited(real result)

        editable: true

        from: Math.round(realFrom * factor)
        to: Math.round(realTo * factor)
        stepSize: Math.round(realStep * factor)

        value: Math.round(realValue * factor)

        validator: DoubleValidator {
            bottom: number.realFrom
            top: number.realTo
            decimals: number.decimals

            notation: DoubleValidator.StandardNotation
        }

        textFromValue: function(value, locale) {
            return Number(
                value / factor
            ).toLocaleString(locale, "f", decimals)
        }

        valueFromText: function(text, locale) {
            const result =
                Number.fromLocaleString(locale, text)

            return Math.round(result * factor)
        }

        onValueModified: edited(value / factor)
    }

    ColumnLayout {
        width: root.availableWidth
        spacing: 10

        Section {
            title: "⏱ 数据精度"

            ColumnLayout {
                anchors.fill: parent

                Label {
                    text: "当前精度："
                          + (root.v.precision || "自动检测")

                    color: root.ui.accent
                    font.bold: true
                }

                RowLayout {
                    Layout.fillWidth: true

                    ComboBox {
                        id: resolution

                        Layout.fillWidth: true

                        model: [
                            "保持原精度",
                            "5 分钟",
                            "15 分钟",
                            "30 分钟",
                            "60 分钟"
                        ]
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        text: "应用"
                        highlighted: true

                        enabled: resolution.currentIndex > 0
                                 && root.caps.resample
                                 && !root.b.busy

                        onClicked: {
                            const minutes = [
                                0, 5, 15, 30, 60
                            ][resolution.currentIndex]

                            root.b.applyPrecision(minutes)
                            resolution.currentIndex = 0
                        }
                    }
                }

                Label {
                    Layout.fillWidth: true
                    visible: !root.caps.resample

                    text: "需接入原重采样算法"
                    color: root.ui.muted
                    wrapMode: Text.Wrap
                }
            }
        }

        Section {
            title: "🔗 曲线融合"

            ColumnLayout {
                anchors.fill: parent

                ComboBox {
                    id: fuseMode

                    Layout.fillWidth: true

                    model: [
                        "叠加（A+B）",
                        "相减（A-B）",
                        "加权混合"
                    ]
                }

                RowLayout {
                    visible: fuseMode.currentIndex === 2

                    Slider {
                        id: fuseWeight

                        Layout.fillWidth: true

                        from: 0
                        to: 100
                        value: 50
                        stepSize: 1
                    }

                    Label {
                        text: Math.round(fuseWeight.value) + "%"
                    }
                }

                Button {
                    implicitHeight: theme.ctlMd
                    Layout.fillWidth: true

                    text: "选择文件并融合"

                    enabled: root.caps.fusion && !root.b.busy

                    onClicked: root.b.invoke("fusion")
                }

                Label {
                    Layout.fillWidth: true
                    visible: !root.caps.fusion

                    text: "融合文件映射与 A/B 视图将在后续接入。"

                    color: root.ui.muted
                    wrapMode: Text.Wrap
                }
            }
        }

        Section {
            title: "📈 曲线显示"

            ColumnLayout {
                anchors.fill: parent

                spacing: 3

                OptionCheck {
                    field: "show_daily"
                    text: "每日曲线"
                }

                OptionCheck {
                    field: "show_avg"
                    text: "平均曲线"
                }

                OptionCheck {
                    field: "show_max_demand"
                    text: "显示最大需量"
                }

                OptionCheck {
                    field: "mark_anomalies"
                    text: "标记异常值（零 / 负）"
                }

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 1
                    color: root.ui.borderColor
                }

                OptionCheck {
                    field: "fit_enabled"
                    text: "启用算法拟合曲线"
                    font.bold: true
                }

                ComboBox {
                    id: fitAlgo

                    Layout.fillWidth: true

                    enabled: Boolean(root.f.fit_enabled)

                    model: root.v.fitAlgorithms || []

                    textRole: "label"
                    valueRole: "key"

                    currentIndex: {
                        const list = root.v.fitAlgorithms || []

                        for (let i = 0; i < list.length; ++i) {
                            if (
                                list[i].key
                                === root.f.fit_algorithm
                            )
                                return i
                        }

                        return 0
                    }

                    ToolTip.visible: hovered

                    ToolTip.text:
                        "分位数包络：快速取代表性包络线\n"
                        + "K-medoids：聚类选取代表日\n"
                        + "GMM：高斯混合软聚类\n"
                        + "SVD：提取主要变异模式\n"
                        + "DTW-KM：规整时间轴后聚类\n"
                        + "AHC-DTW：凝聚层次与 DTW"

                    onActivated: {
                        root.b.setField(
                            "fit_algorithm",
                            currentValue
                        )
                    }
                }

                RowLayout {
                    Layout.fillWidth: true

                    visible: root.fitting
                             && root.fitSpec.label !== ""

                    Label {
                        text: root.fitSpec.label + "："
                        color: root.ui.fg
                    }

                    DecimalSpin {
                        Layout.fillWidth: true

                        realFrom: root.fitSpec.min
                        realTo: root.fitSpec.max
                        realStep: root.fitSpec.step

                        realValue: Number(
                            root.f.fit_param || 0
                        )

                        decimals: root.fitSpec.integer ? 0 : 1

                        onEdited: function(result) {
                            root.b.setField(
                                "fit_param",
                                result
                            )
                        }
                    }

                    Label {
                        text: root.fitSpec.suffix || ""
                    }
                }

                Rectangle {
                    Layout.fillWidth: true

                    visible: root.fitting
                             && Boolean(root.v.fitGuide)

                    implicitHeight: guide.implicitHeight + 16

                    color: Qt.alpha(root.ui.accent, 0.10)
                    radius: root.ui.radius

                    border.color: Qt.alpha(root.ui.accent, 0.30)

                    Label {
                        id: guide

                        anchors.fill: parent
                        anchors.margins: 8

                        text: root.v.fitGuide || ""
                        color: root.ui.accent

                        wrapMode: Text.Wrap
                        textFormat: Text.PlainText
                    }
                }

                OptionCheck {
                    field: "replace_with_fit"
                    text: "拟合曲线替代原始日线"

                    enabled: root.fitting
                }

                OptionCheck {
                    field: "show_fit_clusters"
                    text: "显示各簇独立曲线"

                    enabled: root.fitting
                }

                OptionCheck {
                    field: "auto_k"
                    text: "自动选择聚类数"

                    enabled: root.fitting && root.caps.autoK

                    ToolTip.visible: hovered
                    ToolTip.text: root.caps.autoK
                                  ? "根据原分析模块自动选择聚类数"
                                  : "当前分析模块尚未接入自动聚类数"
                }

                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: 1
                    color: root.ui.borderColor
                }

                OptionCheck {
                    field: "clean_enabled"

                    text: "启用数据清洗（剔除异常日）"

                    font.bold: true

                    enabled: root.caps.clean
                }

                RowLayout {
                    Layout.fillWidth: true

                    enabled: Boolean(root.f.clean_enabled)
                             && root.caps.clean
                             && !root.b.busy

                    ComboBox {
                        Layout.fillWidth: true

                        model: [
                            "中位日替换",
                            "直接剔除"
                        ]

                        currentIndex:
                            root.f.clean_mode === "exclude" ? 1 : 0

                        onActivated: root.b.setField(
                            "clean_mode",
                            currentIndex === 0
                                ? "replace" : "exclude"
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        text: "执行清洗"

                        highlighted: true

                        onClicked: root.b.executeCleaning()
                    }
                }

                RowLayout {
                    Layout.fillWidth: true

                    enabled: Boolean(root.f.clean_enabled)
                             && root.caps.clean

                    Label {
                        text: "MAD 阈值："
                    }

                    DecimalSpin {
                        Layout.fillWidth: true

                        realFrom: 1.5
                        realTo: 10.0
                        realStep: 0.5

                        realValue:
                            Number(root.f.clean_threshold || 3)

                        onEdited: function(result) {
                            root.b.setField(
                                "clean_threshold",
                                result
                            )
                        }
                    }
                }

                Label {
                    Layout.fillWidth: true

                    visible: Boolean(root.v.cleanStatus)

                    text: root.v.cleanStatus || ""

                    color: root.ui.accent
                    wrapMode: Text.Wrap
                }

                Label {
                    Layout.fillWidth: true

                    visible: !root.caps.clean

                    text: "需接入原 MAD 清洗算法"

                    color: root.ui.muted
                    wrapMode: Text.Wrap
                }
            }
        }

        Section {
            title: "日期突出与样式"

            ColumnLayout {
                anchors.fill: parent
                spacing: 7

                ComboBox {
                    id: highlight

                    Layout.fillWidth: true

                    model: [
                        "不突出",
                        "突出周末",
                        "突出周末 + 节假日",
                        "统一分组（三色）"
                    ]

                    currentIndex: Math.max(
                        0,
                        [
                            "none",
                            "weekend",
                            "holiday",
                            "grouped"
                        ].indexOf(root.f.highlight_mode)
                    )

                    delegate: ItemDelegate {
                        required property int index
                        required property string modelData

                        width: highlight.width

                        text: modelData

                        enabled: index < 2 || root.caps.holiday

                        highlighted:
                            highlight.highlightedIndex === index
                    }

                    onActivated: root.ui.setHighlight(
                        currentIndex
                    )
                }

                Label {
                    Layout.fillWidth: true

                    visible: !root.caps.holiday

                    text: "节假日识别需要 chinesecalendar。"

                    color: root.ui.danger
                    wrapMode: Text.Wrap
                }

                Button {
                    implicitHeight: theme.ctlMd
                    visible: !root.caps.holiday

                    text: "安装节假日依赖"

                    onClicked: root.b.installHoliday()
                }

                Repeater {
                    model: [
                        {
                            key: "weekday_color",
                            label: "工作日颜色"
                        },
                        {
                            key: "weekend_color",
                            label: "周末颜色"
                        },
                        {
                            key: "holiday_color",
                            label: "节假日颜色"
                        }
                    ]

                    delegate: RowLayout {
                        id: colorRow

                        required property var modelData

                        Layout.fillWidth: true

                        Label {
                            Layout.fillWidth: true

                            text: colorRow.modelData.label
                            color: root.ui.fg
                        }

                        Label {
                            text:
                                root.f[colorRow.modelData.key] || ""

                            color: root.ui.muted
                        }

                        Button {
                            Layout.preferredWidth: 48
                            Layout.preferredHeight: 30

                            background: Rectangle {
                                color:
                                    root.f[colorRow.modelData.key]
                                    || root.ui.surface

                                radius: 6
                                border.color: root.ui.borderColor
                            }

                            onClicked: root.dialogs.pickColor(
                                colorRow.modelData.key,
                                root.f[colorRow.modelData.key]
                            )
                        }
                    }
                }

                Repeater {
                    model: [
                        {
                            key: "weekend_line_width",
                            label: "周末线宽"
                        },
                        {
                            key: "holiday_line_width",
                            label: "节假日线宽"
                        }
                    ]

                    delegate: RowLayout {
                        id: lineRow

                        required property var modelData

                        Layout.fillWidth: true

                        Label {
                            text: lineRow.modelData.label

                            Layout.fillWidth: true
                        }

                        DecimalSpin {
                            Layout.preferredWidth: 150

                            realFrom: 0.5
                            realTo: 5.0
                            realStep: 0.1

                            realValue: Number(
                                root.f[lineRow.modelData.key] || 1
                            )

                            onEdited: function(result) {
                                root.b.setField(
                                    lineRow.modelData.key,
                                    result
                                )
                            }
                        }
                    }
                }

                OptionCheck {
                    field: "show_weekend_bg"
                    text: "周末浅灰背景"
                }

                RowLayout {
                    Layout.fillWidth: true

                    Label {
                        text: "图例位置："
                    }

                    ComboBox {
                        Layout.fillWidth: true

                        model: ["右", "底"]

                        currentIndex:
                            root.f.legend_position === "bottom"
                            ? 1 : 0

                        onActivated: root.b.setField(
                            "legend_position",
                            currentIndex === 0
                                ? "right" : "bottom"
                        )
                    }
                }

                OptionCheck {
                    field: "dark_theme"
                    text: "暗色图表背景"
                }
            }
        }

        Item {
            Layout.preferredHeight: 8
        }
    }
}
