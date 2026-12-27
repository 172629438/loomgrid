### 文件: pro_max/qml/PreviewCurvePanel.qml

```qml
pragma ComponentBehavior: Bound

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

    readonly property bool busy: b.busy

    property int resamplingTo: 0

    onBusyChanged: {
        if (!busy)
            resamplingTo = 0
    }

    function face(token, strong) {
        if (typeof token !== "number")
            return token

        return Qt.font({
            pixelSize: token,
            weight: strong ? Font.DemiBold : Font.Normal
        })
    }

    clip: true

    leftPadding: theme.sp3
    rightPadding: Math.max(
        theme.sp3,
        effectiveScrollBarWidth + theme.sp1
    )
    topPadding: theme.sp2
    bottomPadding: theme.sp3

    contentWidth: availableWidth
    contentHeight: sections.implicitHeight

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ScrollBar.vertical.policy: ScrollBar.AsNeeded

    font: root.face(theme.fControl, false)

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.mid: theme.border
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary

    palette.disabled.text: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.button: theme.disabledBg

    background: Rectangle {
        color: theme.surface
    }

    // 分组采用独立展开状态，避免切换参数时关闭其他已展开的分组。
    component FoldSection: ColumnLayout {
        id: section

        required property string title

        property alias expanded: header.checked
        property string summary: ""

        default property alias sectionContent: fields.data

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        spacing: 0

        ToolButton {
            id: header

            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.preferredHeight: theme.tabHeight

            checkable: true
            hoverEnabled: true

            text: section.title

            leftPadding: theme.sp1
            rightPadding: theme.sp1

            Accessible.name: section.title

            background: Rectangle {
                radius: theme.radiusCtl

                color: header.down
                       ? theme.surfacePressed
                       : header.hovered
                         ? theme.surfaceHover
                         : theme.transparent

                border.width: header.visualFocus ? 1 : 0
                border.color: theme.focus
            }

            contentItem: RowLayout {
                spacing: theme.sp2

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: section.title

                    font: root.face(theme.fBodyStrong, true)
                    color: theme.textPrimary

                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }

                Label {
                    visible: !header.checked
                             && section.summary.length > 0

                    Layout.maximumWidth: header.width * 0.42
                    Layout.minimumWidth: 0

                    text: section.summary

                    font: root.face(theme.fCaption, false)
                    color: theme.textTertiary

                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }

                Item {
                    Layout.preferredWidth: 16
                    Layout.preferredHeight: 16

                    // 使用几何图形绘制展开标记，不依赖字体图标。
                    Rectangle {
                        anchors.centerIn: parent

                        width: 10
                        height: 1.5
                        radius: 0.75

                        color: theme.textSecondary
                    }

                    Rectangle {
                        anchors.centerIn: parent

                        visible: !header.checked

                        width: 1.5
                        height: 10
                        radius: 0.75

                        color: theme.textSecondary
                    }
                }
            }
        }

        ColumnLayout {
            id: fields

            visible: header.checked

            Layout.fillWidth: true
            Layout.minimumWidth: 0

            Layout.topMargin: theme.sp1
            Layout.bottomMargin: theme.sp3
            Layout.leftMargin: theme.sp1
            Layout.rightMargin: theme.sp1

            spacing: theme.sp2
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            color: theme.borderSubtle
        }
    }

    component FieldLabel: Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        font: root.face(theme.fBody, false)

        color: enabled
               ? theme.textPrimary
               : theme.textDisabled

        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    component HintLabel: Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        font: root.face(theme.fCaption, false)
        color: theme.textSecondary

        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    component PanelButton: Button {
        id: button

        property bool primary: false

        Layout.minimumWidth: 0

        implicitHeight: primary
                        ? theme.primaryHeight
                        : theme.controlHeight

        leftPadding: theme.sp3
        rightPadding: theme.sp3

        hoverEnabled: true
        highlighted: primary

        font: root.face(theme.fControl, false)

        contentItem: Text {
            text: button.text
            font: button.font

            color: !button.enabled
                   ? theme.textDisabled
                   : button.primary
                     ? theme.onAccent
                     : theme.textPrimary

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 64

            radius: theme.radiusCtl

            color: !button.enabled
                   ? theme.disabledBg
                   : button.primary
                     ? button.down
                       ? theme.accentPressed
                       : button.hovered
                         ? theme.accentHover
                         : theme.accent
                     : button.down
                       ? theme.surfacePressed
                       : button.hovered
                         ? theme.surfaceHover
                         : theme.surfaceRaised

            border.width: button.visualFocus ? 2 : 1

            border.color: button.visualFocus
                          ? theme.focus
                          : button.primary && button.enabled
                            ? theme.transparent
                            : theme.border
        }
    }

    component Choice: ComboBox {
        id: choice

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.controlHeight

        hoverEnabled: true

        font: root.face(theme.fControl, false)

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 100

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
                          : choice.hovered && choice.enabled
                            ? theme.borderStrong
                            : theme.border
        }
    }

    component OptionCheck: CheckBox {
        id: option

        required property string field

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.controlHeight

        topPadding: 0
        bottomPadding: 0
        leftPadding: 0
        rightPadding: 0

        spacing: theme.sp2

        hoverEnabled: true

        font: root.face(theme.fControl, false)

        checked: Boolean(root.f[field])

        contentItem: Text {
            leftPadding: option.indicator
                         ? option.indicator.width + option.spacing
                         : 0

            text: option.text
            font: option.font

            color: option.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            verticalAlignment: Text.AlignVCenter
            elide: Text.ElideRight
        }

        onToggled: {
            if (root.b.active
                    && checked !== Boolean(root.f[field])) {
                root.b.setField(field, checked)
            }
        }
    }

    component DecimalSpin: SpinBox {
        id: numberBox

        property int decimals: 1
        property real realFrom: 0
        property real realTo: 100
        property real realStep: 0.1
        property real realValue: 0

        readonly property int factor:
            Math.pow(10, decimals)

        signal edited(real result)

        Layout.minimumWidth: 0

        implicitHeight: theme.controlHeight

        editable: true
        hoverEnabled: true

        font: root.face(theme.fControl, false)

        from: Math.round(realFrom * factor)
        to: Math.round(realTo * factor)

        stepSize: Math.max(
            1,
            Math.round(realStep * factor)
        )

        value: Math.round(realValue * factor)

        validator: DoubleValidator {
            bottom: numberBox.realFrom
            top: numberBox.realTo

            decimals: numberBox.decimals
            locale: numberBox.locale.name

            notation: DoubleValidator.StandardNotation
        }

        textFromValue: function(value, locale) {
            return Number(
                value / numberBox.factor
            ).toLocaleString(
                locale,
                "f",
                numberBox.decimals
            )
        }

        valueFromText: function(text, locale) {
            const result = Number.fromLocaleString(
                locale,
                text
            )

            return Math.round(result * numberBox.factor)
        }

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 120

            radius: theme.radiusCtl

            color: numberBox.enabled
                   ? theme.surfaceInput
                   : theme.disabledBg

            border.width: numberBox.activeFocus ? 2 : 1

            border.color: numberBox.activeFocus
                          ? theme.focus
                          : numberBox.hovered
                            ? theme.borderStrong
                            : theme.border
        }

        onValueModified: edited(value / factor)
    }

    ColumnLayout {
        id: sections

        width: root.availableWidth

        spacing: theme.sp1

        // ---------------------------------------------------------
        // 数据精度
        // ---------------------------------------------------------

        FoldSection {
            title: "数据精度"

            expanded: true

            summary: root.v.precision || "自动检测"

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp1

                Label {
                    text: "当前精度："

                    font: root.face(theme.fBody, false)
                    color: theme.textSecondary
                }

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: root.v.precision || "自动检测"

                    font: root.face(theme.fBodyStrong, true)
                    color: theme.textPrimary

                    elide: Text.ElideRight
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp2

                Choice {
                    id: resolution

                    enabled: Boolean(root.caps.resample)
                             && !root.busy

                    model: [
                        "保持原精度",
                        "5 分钟",
                        "15 分钟",
                        "30 分钟",
                        "60 分钟"
                    ]
                }

                PanelButton {
                    text: "应用"

                    Layout.preferredWidth: 64
                    Layout.preferredHeight: theme.controlHeight

                    primary: true

                    enabled: resolution.currentIndex > 0
                             && root.caps.resample
                             && !root.busy

                    onClicked: {
                        const minutes = [
                            0, 5, 15, 30, 60
                        ][resolution.currentIndex]

                        root.resamplingTo = minutes

                        root.b.applyPrecision(minutes)

                        resolution.currentIndex = 0

                        if (!root.busy)
                            root.resamplingTo = 0
                    }
                }
            }

            HintLabel {
                visible: root.resamplingTo > 0
                         && root.busy

                text: "正在重采样，目标精度："
                      + root.resamplingTo
                      + " 分钟"

                color: theme.accent
            }

            HintLabel {
                visible: !root.caps.resample

                text: "需接入原重采样算法"
            }
        }

        // ---------------------------------------------------------
        // 常用曲线显示
        // ---------------------------------------------------------

        FoldSection {
            title: "曲线显示"

            expanded: true

            ColumnLayout {
                Layout.fillWidth: true

                spacing: 0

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
            }
        }

        // ---------------------------------------------------------
        // 算法拟合
        // ---------------------------------------------------------

        FoldSection {
            title: "算法拟合"

            expanded: false

            summary: root.fitting ? "已启用" : ""

            OptionCheck {
                field: "fit_enabled"
                text: "启用算法拟合曲线"

                enabled: !root.busy

                font: root.face(theme.fBodyStrong, true)
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                spacing: theme.sp2

                enabled: Boolean(root.f.fit_enabled)
                         && !root.busy

                FieldLabel {
                    text: "拟合方法"
                }

                Choice {
                    id: fitAlgo

                    model: root.v.fitAlgorithms || []

                    textRole: "label"
                    valueRole: "key"

                    currentIndex: {
                        const list = root.v.fitAlgorithms || []

                        for (let i = 0; i < list.length; ++i) {
                            if (list[i].key === root.f.fit_algorithm)
                                return i
                        }

                        return list.length > 0 ? 0 : -1
                    }

                    ToolTip.visible: hovered
                    ToolTip.delay: 450

                    ToolTip.text:
                        "分位数包络：快速取代表性包络线\n"
                        + "K-medoids：聚类选取代表日\n"
                        + "GMM：高斯混合软聚类\n"
                        + "SVD：提取主要变异模式\n"
                        + "DTW-KM：规整时间轴后聚类\n"
                        + "AHC-DTW：凝聚层次与 DTW"

                    onActivated: {
                        if (currentIndex >= 0) {
                            root.b.setField(
                                "fit_algorithm",
                                currentValue
                            )
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: root.fitting
                             && Boolean(root.fitSpec.label)

                    spacing: theme.sp1

                    FieldLabel {
                        text: root.fitSpec.label + "："
                    }

                    RowLayout {
                        Layout.fillWidth: true

                        spacing: theme.sp2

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
                            visible: text.length > 0

                            text: root.fitSpec.suffix || ""

                            font: root.face(theme.fCaption, false)
                            color: theme.textSecondary
                        }
                    }
                }

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    visible: root.fitting
                             && Boolean(root.v.fitGuide)

                    padding: theme.sp2

                    text: root.v.fitGuide || ""

                    font: root.face(theme.fCaption, false)
                    color: theme.textSecondary

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText

                    background: Rectangle {
                        color: theme.surfaceSubtle

                        radius: theme.radiusCtl
                        border.color: theme.borderSubtle
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true

                    spacing: 0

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

                    Item {
                        Layout.fillWidth: true
                        Layout.preferredHeight: theme.controlHeight

                        OptionCheck {
                            anchors.fill: parent

                            field: "auto_k"
                            text: "自动选择聚类数"

                            enabled: root.fitting
                                     && root.caps.autoK
                        }

                        HoverHandler {
                            id: autoKHover
                        }

                        ToolTip.visible: autoKHover.hovered
                        ToolTip.delay: 450

                        ToolTip.text: root.caps.autoK
                                      ? "根据原分析模块自动选择聚类数"
                                      : "当前分析模块尚未接入自动聚类数"
                    }
                }
            }
        }

        // ---------------------------------------------------------
        // 曲线融合
        // ---------------------------------------------------------

        FoldSection {
            title: "曲线融合"

            expanded: false

            summary: root.caps.fusion ? "" : "不可用"

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                enabled: Boolean(root.caps.fusion)

                spacing: theme.sp2

                FieldLabel {
                    text: "融合方式"
                }

                Choice {
                    id: fuseMode

                    model: [
                        "叠加（A+B）",
                        "相减（A-B）",
                        "加权混合"
                    ]
                }

                RowLayout {
                    Layout.fillWidth: true

                    visible: fuseMode.currentIndex === 2

                    spacing: theme.sp2

                    Slider {
                        id: fuseWeight

                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        from: 0
                        to: 100

                        value: 50
                        stepSize: 1

                        snapMode: Slider.SnapAlways
                    }

                    Label {
                        Layout.preferredWidth: 44

                        text: Math.round(fuseWeight.value) + "%"

                        font: root.face(theme.fBodyStrong, true)

                        color: enabled
                               ? theme.textPrimary
                               : theme.textDisabled

                        horizontalAlignment: Text.AlignRight
                    }
                }

                PanelButton {
                    Layout.fillWidth: true

                    text: "选择文件并融合"

                    enabled: root.caps.fusion
                             && !root.busy

                    onClicked: root.b.invoke("fusion")
                }
            }

            HintLabel {
                visible: !root.caps.fusion

                text: "当前环境不支持曲线融合。"
            }
        }

        // ---------------------------------------------------------
        // 数据清洗
        // ---------------------------------------------------------

        FoldSection {
            title: "数据清洗"

            expanded: false

            summary: !root.caps.clean
                     ? "不可用"
                     : root.f.clean_enabled
                       ? "已启用"
                       : ""

            OptionCheck {
                field: "clean_enabled"

                text: "启用数据清洗（剔除异常日）"

                enabled: Boolean(root.caps.clean)

                font: root.face(theme.fBodyStrong, true)
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                enabled: Boolean(root.f.clean_enabled)
                         && root.caps.clean

                spacing: theme.sp2

                FieldLabel {
                    text: "异常日处理方式"
                }

                Choice {
                    enabled: !root.busy

                    model: [
                        "中位日替换",
                        "直接剔除"
                    ]

                    currentIndex:
                        root.f.clean_mode === "exclude" ? 1 : 0

                    onActivated: root.b.setField(
                        "clean_mode",
                        currentIndex === 0
                            ? "replace"
                            : "exclude"
                    )
                }

                RowLayout {
                    Layout.fillWidth: true

                    spacing: theme.sp2

                    Label {
                        text: "MAD 阈值："

                        font: root.face(theme.fBody, false)

                        color: enabled
                               ? theme.textPrimary
                               : theme.textDisabled
                    }

                    DecimalSpin {
                        Layout.fillWidth: true

                        realFrom: 1.5
                        realTo: 10.0
                        realStep: 0.5

                        realValue: Number(
                            root.f.clean_threshold || 3
                        )

                        onEdited: function(result) {
                            root.b.setField(
                                "clean_threshold",
                                result
                            )
                        }
                    }
                }

                PanelButton {
                    Layout.fillWidth: true

                    text: "执行清洗"

                    enabled: !root.busy

                    primary: true

                    onClicked: root.b.executeCleaning()
                }
            }

            HintLabel {
                visible: Boolean(root.v.cleanStatus)

                text: root.v.cleanStatus || ""

                color: theme.accent
            }

            HintLabel {
                visible: !root.caps.clean

                text: "需接入原 MAD 清洗算法"
            }
        }

        // ---------------------------------------------------------
        // 日期突出与样式
        // ---------------------------------------------------------

        FoldSection {
            title: "日期突出与样式"

            expanded: false

            Choice {
                id: highlight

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
                    id: highlightItem

                    required property int index
                    required property string modelData

                    width: highlight.width
                    implicitHeight: theme.rowHeight

                    text: modelData

                    enabled: index < 2 || root.caps.holiday

                    highlighted:
                        highlight.highlightedIndex === index

                    font: root.face(theme.fControl, false)

                    contentItem: Text {
                        text: highlightItem.text
                        font: highlightItem.font

                        color: highlightItem.enabled
                               ? theme.textPrimary
                               : theme.textDisabled

                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }

                    background: Rectangle {
                        radius: theme.radiusCtl

                        color: highlightItem.highlighted
                               ? theme.selection
                               : highlightItem.hovered
                                 ? theme.surfaceHover
                                 : theme.transparent
                    }
                }

                onActivated: {
                    if (currentIndex < 2 || root.caps.holiday)
                        root.ui.setHighlight(currentIndex)
                }
            }

            HintLabel {
                visible: !root.caps.holiday

                text: "节假日识别需要 chinesecalendar。"

                color: theme.warn
            }

            PanelButton {
                Layout.fillWidth: true

                visible: !root.caps.holiday

                text: "安装节假日依赖"

                onClicked: root.b.installHoliday()
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                Layout.topMargin: theme.sp1

                color: theme.borderSubtle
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
                    Layout.minimumWidth: 0

                    spacing: theme.sp2

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: colorRow.modelData.label

                        font: root.face(theme.fBody, false)
                        color: theme.textPrimary

                        elide: Text.ElideRight
                    }

                    Label {
                        Layout.minimumWidth: 0
                        Layout.maximumWidth: 92

                        text: root.f[colorRow.modelData.key] || ""

                        font: root.face(theme.fCaption, false)
                        color: theme.textSecondary

                        elide: Text.ElideRight
                    }

                    Button {
                        id: colorButton

                        Layout.preferredWidth: 46
                        Layout.preferredHeight: theme.controlHeight

                        hoverEnabled: true

                        Accessible.name: colorRow.modelData.label

                        ToolTip.visible: hovered
                        ToolTip.delay: 400

                        ToolTip.text: colorRow.modelData.label
                                      + "："
                                      + (root.f[colorRow.modelData.key] || "")

                        background: Rectangle {
                            color: colorButton.down
                                   ? theme.surfacePressed
                                   : colorButton.hovered
                                     ? theme.surfaceHover
                                     : theme.surfaceRaised

                            radius: theme.radiusCtl

                            border.width: colorButton.visualFocus ? 2 : 1

                            border.color: colorButton.visualFocus
                                          ? theme.focus
                                          : colorButton.hovered
                                            ? theme.borderStrong
                                            : theme.border

                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: theme.sp1

                                color: root.f[colorRow.modelData.key]
                                       || theme.surface

                                radius: Math.max(
                                    2,
                                    theme.radiusCtl - 2
                                )

                                border.color: theme.borderSubtle
                            }
                        }

                        onClicked: root.dialogs.pickColor(
                            colorRow.modelData.key,
                            root.f[colorRow.modelData.key]
                        )
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1

                color: theme.borderSubtle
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
                    Layout.minimumWidth: 0

                    spacing: theme.sp2

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: lineRow.modelData.label

                        font: root.face(theme.fBody, false)
                        color: theme.textPrimary

                        elide: Text.ElideRight
                    }

                    DecimalSpin {
                        Layout.preferredWidth: 140
                        Layout.minimumWidth: 104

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

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1

                color: theme.borderSubtle
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp2

                Label {
                    text: "图例位置："

                    font: root.face(theme.fBody, false)
                    color: theme.textPrimary
                }

                Choice {
                    model: ["右", "底"]

                    currentIndex:
                        root.f.legend_position === "bottom"
                        ? 1 : 0

                    onActivated: root.b.setField(
                        "legend_position",
                        currentIndex === 0
                            ? "right"
                            : "bottom"
                    )
                }
            }

            OptionCheck {
                field: "dark_theme"
                text: "暗色图表背景"
            }
        }

        Item {
            Layout.preferredHeight: theme.sp2
        }
    }
}
```

### 文件: pro_max/qml/PreviewDataPanel.qml

```qml
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Control {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v

    readonly property bool narrow: width < 244

    readonly property int statusWidth:
        narrow ? 52 : 66

    readonly property bool hasFilter:
        (v.filterText || "").length > 0

    readonly property bool hasInfo:
        Boolean(v.info)

    function face(token, strong) {
        if (typeof token !== "number")
            return token

        return Qt.font({
            pixelSize: token,
            weight: strong ? Font.DemiBold : Font.Normal
        })
    }

    clip: true

    leftPadding: theme.sp2
    rightPadding: theme.sp2
    topPadding: theme.sp2
    bottomPadding: theme.sp2

    font: root.face(theme.fControl, false)

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.mid: theme.border
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary

    palette.disabled.text: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.button: theme.disabledBg

    background: Rectangle {
        color: theme.surface
    }

    component PanelButton: Button {
        id: button

        Layout.fillWidth: true
        Layout.minimumWidth: 0
        Layout.preferredWidth: 1

        implicitHeight: theme.controlHeight

        leftPadding: theme.sp1
        rightPadding: theme.sp1
        topPadding: 0
        bottomPadding: 0

        hoverEnabled: true

        font: root.face(
            root.narrow ? theme.fCaption : theme.fControl,
            false
        )

        contentItem: Text {
            text: button.text
            font: button.font

            color: button.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 56

            radius: theme.radiusCtl

            color: !button.enabled
                   ? theme.disabledBg
                   : button.down
                     ? theme.surfacePressed
                     : button.hovered
                       ? theme.surfaceHover
                       : theme.surfaceRaised

            border.width: button.visualFocus ? 2 : 1

            border.color: button.visualFocus
                          ? theme.focus
                          : button.hovered
                            ? theme.borderStrong
                            : theme.border
        }

        ToolTip.visible: hovered && contentItem.truncated
        ToolTip.delay: 450
        ToolTip.text: text
    }

    component Caption: Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        font: root.face(theme.fCaption, false)

        color: theme.textSecondary

        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    contentItem: ColumnLayout {
        id: layout

        spacing: theme.sp2

        // ---------------------------------------------------------
        // 分组搜索
        // ---------------------------------------------------------

        TextField {
            id: search

            Layout.fillWidth: true
            Layout.minimumWidth: 0

            implicitHeight: theme.inputHeight

            leftPadding: theme.sp2

            rightPadding: search.text.length > 0
                          ? clearSearch.width + theme.sp1
                          : theme.sp2

            placeholderText: "搜索表号或月份…"

            selectByMouse: true
            hoverEnabled: true

            font: root.face(theme.fControl, false)

            color: theme.textPrimary
            placeholderTextColor: theme.textTertiary

            selectionColor: theme.selection
            selectedTextColor: theme.textPrimary

            background: Rectangle {
                radius: theme.radiusCtl

                color: theme.surfaceInput

                border.width: search.activeFocus ? 2 : 1

                border.color: search.activeFocus
                              ? theme.focus
                              : search.hovered
                                ? theme.borderStrong
                                : theme.border
            }

            onTextEdited: root.b.filterTree(text)

            ToolButton {
                id: clearSearch

                anchors.right: parent.right
                anchors.rightMargin: theme.sp1
                anchors.verticalCenter: parent.verticalCenter

                width: 24
                height: 24

                visible: search.text.length > 0

                hoverEnabled: true

                Accessible.name: "清空搜索"

                ToolTip.visible: hovered
                ToolTip.delay: 450
                ToolTip.text: "清空搜索"

                background: Rectangle {
                    radius: theme.radiusCtl

                    color: clearSearch.down
                           ? theme.surfacePressed
                           : clearSearch.hovered
                             ? theme.surfaceHover
                             : theme.transparent

                    border.width: clearSearch.visualFocus ? 1 : 0
                    border.color: theme.focus
                }

                contentItem: Item {
                    Rectangle {
                        anchors.centerIn: parent

                        width: 11
                        height: 1.5

                        radius: 0.75
                        rotation: 45

                        color: theme.textSecondary
                    }

                    Rectangle {
                        anchors.centerIn: parent

                        width: 11
                        height: 1.5

                        radius: 0.75
                        rotation: -45

                        color: theme.textSecondary
                    }
                }

                onClicked: {
                    search.clear()
                    root.b.filterTree("")
                    search.forceActiveFocus()
                }
            }
        }

        // ---------------------------------------------------------
        // 分组数量、排序和状态列
        // ---------------------------------------------------------

        RowLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            spacing: theme.sp1

            Label {
                text: "分组"

                font: root.face(theme.fBodyStrong, true)
                color: theme.textPrimary
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                text: String(root.v.count || 0)

                font: root.face(theme.fCaption, false)
                color: theme.textSecondary

                elide: Text.ElideRight
            }

            ComboBox {
                id: sort

                Layout.preferredWidth: root.narrow ? 86 : 96
                Layout.minimumWidth: 76

                implicitHeight: theme.controlHeight

                model: ["按表号", "按月份"]

                hoverEnabled: true

                font: root.face(theme.fControl, false)

                background: Rectangle {
                    radius: theme.radiusCtl

                    color: sort.down
                           ? theme.surfacePressed
                           : sort.hovered
                             ? theme.surfaceHover
                             : theme.surfaceInput

                    border.width: sort.visualFocus ? 2 : 1

                    border.color: sort.visualFocus
                                  ? theme.focus
                                  : sort.hovered
                                    ? theme.borderStrong
                                    : theme.border
                }

                onActivated: root.b.sortTree(currentText)
            }

            Label {
                Layout.preferredWidth: root.statusWidth

                text: "状态"

                font: root.face(theme.fCaption, false)
                color: theme.textSecondary

                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
        }

        // ---------------------------------------------------------
        // 分组树：勾选和浏览保持为两类独立操作
        // ---------------------------------------------------------

        Rectangle {
            id: treeFrame

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumWidth: 0
            Layout.minimumHeight: 80

            color: theme.surface

            radius: theme.radiusPanel
            border.color: theme.borderSubtle

            clip: true

            ListView {
                id: tree

                anchors.fill: parent
                anchors.margins: theme.sp1

                clip: true

                reuseItems: true
                spacing: 1

                model: root.b.treeModel

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {
                    id: treeScroll

                    policy: ScrollBar.AsNeeded
                }

                delegate: Rectangle {
                    id: row

                    required property var node

                    readonly property bool isAsset:
                        node.kind === "asset"

                    readonly property bool current:
                        !isAsset
                        && node.groupIndex === root.v.current

                    readonly property bool available:
                        Boolean(node.checkable)

                    readonly property string statusText:
                        node.status || ""

                    readonly property bool hasError:
                        statusText.indexOf("错误") === 0

                    readonly property bool ready:
                        statusText === "已就绪"

                    width: Math.max(
                        0,
                        tree.width
                        - (treeScroll.visible ? treeScroll.width : 0)
                    )

                    height: row.isAsset
                            ? theme.rowHeight + theme.sp1
                            : theme.rowHeight

                    radius: theme.radiusCtl

                    color: row.current
                           ? rowHover.hovered
                             ? theme.selectionHover
                             : theme.selection
                           : rowHover.hovered
                             ? theme.surfaceHover
                             : row.isAsset
                               ? theme.surfaceSubtle
                               : theme.transparent

                    HoverHandler {
                        id: rowHover
                    }

                    Rectangle {
                        visible: row.current

                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter

                        width: 3
                        height: Math.max(12, parent.height - 12)

                        radius: 1.5
                        color: theme.accent
                    }

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: theme.sp1
                        anchors.rightMargin: theme.sp1

                        spacing: 1

                        // 展开入口仅用于表号节点，月份节点保留层级缩进。
                        Item {
                            Layout.preferredWidth:
                                row.isAsset ? 20 : 14

                            Layout.fillHeight: true

                            ToolButton {
                                id: expandAsset

                                anchors.centerIn: parent

                                visible: row.isAsset

                                width: 20
                                height: 24

                                hoverEnabled: true

                                Accessible.name: row.node.expanded
                                                 ? "收起分组"
                                                 : "展开分组"

                                background: Rectangle {
                                    radius: theme.radiusCtl

                                    color: expandAsset.down
                                           ? theme.surfacePressed
                                           : expandAsset.hovered
                                             ? theme.surfaceHover
                                             : theme.transparent

                                    border.width:
                                        expandAsset.visualFocus ? 1 : 0

                                    border.color: theme.focus
                                }

                                contentItem: Item {
                                    Rectangle {
                                        anchors.centerIn: parent

                                        width: 10
                                        height: 1.5

                                        radius: 0.75
                                        color: theme.textSecondary
                                    }

                                    Rectangle {
                                        anchors.centerIn: parent

                                        visible: !row.node.expanded

                                        width: 1.5
                                        height: 10

                                        radius: 0.75
                                        color: theme.textSecondary
                                    }
                                }

                                onClicked: root.b.toggleAsset(
                                    row.node.asset
                                )
                            }
                        }

                        CheckBox {
                            id: check

                            Layout.preferredWidth: 26
                            Layout.preferredHeight: theme.rowHeight

                            padding: 0
                            spacing: 0

                            enabled: row.available

                            tristate: row.isAsset
                            checkState: row.node.checkState

                            Accessible.name: row.node.label

                            nextCheckState: function() {
                                return check.checkState === Qt.Checked
                                    ? Qt.Unchecked
                                    : Qt.Checked
                            }

                            onClicked: {
                                if (row.isAsset) {
                                    root.b.checkAsset(
                                        row.node.asset,
                                        checkState === Qt.Checked
                                    )
                                } else {
                                    root.b.checkGroup(
                                        row.node.groupIndex,
                                        checkState === Qt.Checked
                                    )

                                    // 勾选只改变选中状态，不触发分组跳转。
                                }
                            }
                        }

                        Label {
                            id: nodeLabel

                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            Layout.minimumWidth: 0

                            text: row.node.label || ""

                            font: root.face(
                                row.isAsset || row.current
                                    ? theme.fBodyStrong
                                    : theme.fBody,
                                row.isAsset || row.current
                            )

                            color: row.available
                                   ? theme.textPrimary
                                   : theme.textDisabled

                            textFormat: Text.PlainText

                            verticalAlignment: Text.AlignVCenter
                            elide: Text.ElideMiddle

                            HoverHandler {
                                id: labelHover

                                cursorShape: Qt.PointingHandCursor
                            }

                            ToolTip.visible: labelHover.hovered
                                             && nodeLabel.truncated

                            ToolTip.delay: 400
                            ToolTip.text: nodeLabel.text

                            TapHandler {
                                onTapped: {
                                    if (row.isAsset) {
                                        root.b.toggleAsset(
                                            row.node.asset
                                        )
                                    } else {
                                        root.b.navigate(
                                            row.node.groupIndex
                                        )
                                    }
                                }
                            }
                        }

                        Label {
                            id: nodeStatus

                            Layout.preferredWidth: root.statusWidth
                            Layout.minimumWidth: 0
                            Layout.fillHeight: true

                            text: row.statusText

                            font: root.face(theme.fCaption, false)

                            color: row.hasError
                                   ? theme.danger
                                   : row.ready
                                     ? theme.ok
                                     : row.available
                                       ? theme.textSecondary
                                       : theme.textDisabled

                            textFormat: Text.PlainText

                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter

                            elide: Text.ElideRight

                            HoverHandler {
                                id: statusHover

                                cursorShape: row.isAsset
                                             ? Qt.ArrowCursor
                                             : Qt.PointingHandCursor
                            }

                            ToolTip.visible: statusHover.hovered
                                             && (!row.available
                                                 || row.statusText.length > 0)

                            ToolTip.delay: 400

                            ToolTip.text: row.available
                                          ? row.statusText
                                          : "该分组无有效数据，无法勾选"

                            TapHandler {
                                onTapped: {
                                    if (!row.isAsset) {
                                        root.b.navigate(
                                            row.node.groupIndex
                                        )
                                    }
                                }
                            }
                        }
                    }
                }
            }

            Label {
                anchors.centerIn: parent

                width: Math.max(
                    0,
                    parent.width - theme.sp3 * 2
                )

                visible: tree.count === 0
                         && root.hasFilter

                text: "未找到匹配的分组"

                font: root.face(theme.fBody, false)
                color: theme.textSecondary

                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter

                wrapMode: Text.Wrap
            }
        }

        // ---------------------------------------------------------
        // 批量选择与历史操作
        // ---------------------------------------------------------

        GridLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            columns: 3

            columnSpacing: theme.sp1
            rowSpacing: theme.sp1

            uniformCellWidths: true

            PanelButton {
                text: "全选"

                onClicked: root.b.selectAll(true)
            }

            PanelButton {
                text: "全不选"

                onClicked: root.b.selectAll(false)
            }

            PanelButton {
                text: "恢复勾选"

                onClicked: root.b.undoSelection()
            }

            PanelButton {
                text: "重做"

                onClicked: root.b.redoSelection()
            }

            PanelButton {
                text: "按表号"

                onClicked: root.dialogs.selectAssets()
            }

            PanelButton {
                text: "扫描摘要"

                onClicked: root.b.showScanSummary()
            }
        }

        Caption {
            visible: root.hasFilter

            text: "全选 / 全不选 含筛选隐藏的分组"

            color: theme.warn
        }

        // ---------------------------------------------------------
        // 缓存与后台加载状态
        // ---------------------------------------------------------

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            visible: cacheStatus.visible || thumbnailHint.visible

            spacing: theme.sp1

            Label {
                id: cacheStatus

                Layout.fillWidth: true
                Layout.minimumWidth: 0

                visible: text.length > 0

                text: root.b.cacheProgress || ""

                font: root.face(theme.fBodyStrong, true)
                color: theme.accent

                textFormat: Text.PlainText
                wrapMode: Text.Wrap
            }

            Caption {
                id: thumbnailHint

                visible: (root.v.count || 0) > 20

                text: "正在后台加载缩略图，浏览可能会延迟…"
            }
        }

        // ---------------------------------------------------------
        // 可收起的数据摘要，优先保证分组树的可用高度。
        // ---------------------------------------------------------

        ColumnLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            visible: root.hasInfo

            spacing: theme.sp1

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1

                color: theme.borderSubtle
            }

            ToolButton {
                id: infoToggle

                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.preferredHeight: theme.controlHeight

                checkable: true
                checked: true

                hoverEnabled: true

                text: "数据摘要"

                leftPadding: theme.sp1
                rightPadding: theme.sp1

                Accessible.name: text

                background: Rectangle {
                    radius: theme.radiusCtl

                    color: infoToggle.down
                           ? theme.surfacePressed
                           : infoToggle.hovered
                             ? theme.surfaceHover
                             : theme.transparent

                    border.width: infoToggle.visualFocus ? 1 : 0
                    border.color: theme.focus
                }

                contentItem: RowLayout {
                    spacing: theme.sp2

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: infoToggle.text

                        font: root.face(theme.fBodyStrong, true)
                        color: theme.textPrimary

                        elide: Text.ElideRight
                    }

                    Item {
                        Layout.preferredWidth: 16
                        Layout.preferredHeight: 16

                        Rectangle {
                            anchors.centerIn: parent

                            width: 10
                            height: 1.5

                            radius: 0.75
                            color: theme.textSecondary
                        }

                        Rectangle {
                            anchors.centerIn: parent

                            visible: !infoToggle.checked

                            width: 1.5
                            height: 10

                            radius: 0.75
                            color: theme.textSecondary
                        }
                    }
                }
            }

            ScrollView {
                id: infoScroll

                Layout.fillWidth: true
                Layout.minimumWidth: 0
                Layout.minimumHeight: 0

                Layout.preferredHeight: Math.min(
                    175,
                    root.availableHeight * 0.22,
                    info.implicitHeight + theme.sp2
                )

                visible: infoToggle.checked

                clip: true

                leftPadding: theme.sp1
                rightPadding: Math.max(
                    theme.sp1,
                    effectiveScrollBarWidth
                )

                topPadding: theme.sp1
                bottomPadding: theme.sp1

                contentWidth: availableWidth
                contentHeight: info.implicitHeight

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                Label {
                    id: info

                    width: infoScroll.availableWidth

                    text: root.v.info || ""

                    font: root.face(theme.fBody, false)
                    color: theme.textSecondary

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
            }
        }
    }

    Connections {
        target: root.b

        function onLocateRow(position) {
            if (position >= 0) {
                tree.positionViewAtIndex(
                    position,
                    ListView.Contain
                )
            }
        }

        function onActiveChanged() {
            if (root.b.active) {
                search.clear()
                sort.currentIndex = 0
                tree.positionViewAtBeginning()
            }
        }
    }
}
```

### 文件: pro_max/qml/PreviewOutputPanel.qml

```qml
pragma ComponentBehavior: Bound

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

    function face(token, strong) {
        if (typeof token !== "number")
            return token

        return Qt.font({
            pixelSize: token,
            weight: strong ? Font.DemiBold : Font.Normal
        })
    }

    clip: true

    leftPadding: theme.sp3

    rightPadding: Math.max(
        theme.sp3,
        effectiveScrollBarWidth + theme.sp1
    )

    topPadding: theme.sp2
    bottomPadding: theme.sp3

    contentWidth: availableWidth
    contentHeight: sections.implicitHeight

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
    ScrollBar.vertical.policy: ScrollBar.AsNeeded

    font: root.face(theme.fControl, false)

    palette.window: theme.surface
    palette.windowText: theme.textPrimary
    palette.base: theme.surfaceInput
    palette.text: theme.textPrimary
    palette.button: theme.surfaceRaised
    palette.buttonText: theme.textPrimary
    palette.mid: theme.border
    palette.highlight: theme.accent
    palette.highlightedText: theme.onAccent
    palette.placeholderText: theme.textTertiary

    palette.disabled.text: theme.textDisabled
    palette.disabled.windowText: theme.textDisabled
    palette.disabled.buttonText: theme.textDisabled
    palette.disabled.button: theme.disabledBg

    background: Rectangle {
        color: theme.surface
    }

    component FoldSection: ColumnLayout {
        id: section

        required property string title

        property alias expanded: header.checked
        property bool warning: false

        default property alias sectionContent: fields.data

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        spacing: 0

        ToolButton {
            id: header

            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Layout.preferredHeight: theme.tabHeight

            checkable: true
            hoverEnabled: true

            text: section.title

            leftPadding: theme.sp1
            rightPadding: theme.sp1

            Accessible.name: section.title

            background: Rectangle {
                radius: theme.radiusCtl

                color: header.down
                       ? theme.surfacePressed
                       : header.hovered
                         ? theme.surfaceHover
                         : theme.transparent

                border.width: header.visualFocus ? 1 : 0
                border.color: theme.focus
            }

            contentItem: RowLayout {
                spacing: theme.sp2

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: section.title

                    font: root.face(theme.fBodyStrong, true)
                    color: theme.textPrimary

                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }

                Label {
                    visible: section.warning
                             && !header.checked

                    text: "请检查"

                    font: root.face(theme.fCaption, false)
                    color: theme.danger
                }

                Item {
                    Layout.preferredWidth: 16
                    Layout.preferredHeight: 16

                    Rectangle {
                        anchors.centerIn: parent

                        width: 10
                        height: 1.5

                        radius: 0.75
                        color: theme.textSecondary
                    }

                    Rectangle {
                        anchors.centerIn: parent

                        visible: !header.checked

                        width: 1.5
                        height: 10

                        radius: 0.75
                        color: theme.textSecondary
                    }
                }
            }
        }

        ColumnLayout {
            id: fields

            visible: header.checked

            Layout.fillWidth: true
            Layout.minimumWidth: 0

            Layout.topMargin: theme.sp1
            Layout.bottomMargin: theme.sp3
            Layout.leftMargin: theme.sp1
            Layout.rightMargin: theme.sp1

            spacing: theme.sp2
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            color: theme.borderSubtle
        }
    }

    component PanelButton: Button {
        id: button

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.controlHeight

        leftPadding: theme.sp2
        rightPadding: theme.sp2

        hoverEnabled: true

        font: root.face(theme.fControl, false)

        contentItem: Text {
            text: button.text
            font: button.font

            color: button.enabled
                   ? theme.textPrimary
                   : theme.textDisabled

            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter

            elide: Text.ElideRight
        }

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 64

            radius: theme.radiusCtl

            color: !button.enabled
                   ? theme.disabledBg
                   : button.down
                     ? theme.surfacePressed
                     : button.hovered
                       ? theme.surfaceHover
                       : theme.surfaceRaised

            border.width: button.visualFocus ? 2 : 1

            border.color: button.visualFocus
                          ? theme.focus
                          : button.hovered && button.enabled
                            ? theme.borderStrong
                            : theme.border
        }

        ToolTip.visible: hovered && contentItem.truncated
        ToolTip.delay: 450
        ToolTip.text: text
    }

    component PanelInput: TextField {
        id: inputControl

        property bool invalid: false

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.inputHeight

        leftPadding: theme.sp2
        rightPadding: theme.sp2

        selectByMouse: true
        hoverEnabled: true

        font: root.face(theme.fControl, false)

        color: enabled
               ? theme.textPrimary
               : theme.textDisabled

        placeholderTextColor: theme.textTertiary

        selectionColor: theme.selection
        selectedTextColor: theme.textPrimary

        background: Rectangle {
            implicitHeight: theme.inputHeight
            implicitWidth: 120

            radius: theme.radiusCtl

            color: !inputControl.enabled
                   ? theme.disabledBg
                   : inputControl.readOnly
                     ? theme.surfaceSubtle
                     : theme.surfaceInput

            border.width: inputControl.activeFocus ? 2 : 1

            border.color: inputControl.invalid
                          ? theme.danger
                          : inputControl.activeFocus
                            ? theme.focus
                            : inputControl.hovered
                              ? theme.borderStrong
                              : theme.border
        }
    }

    component Choice: ComboBox {
        id: choice

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        implicitHeight: theme.controlHeight

        hoverEnabled: true

        font: root.face(theme.fControl, false)

        background: Rectangle {
            implicitHeight: theme.controlHeight
            implicitWidth: 100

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
                          : choice.hovered && choice.enabled
                            ? theme.borderStrong
                            : theme.border
        }
    }

    component HintLabel: Label {
        Layout.fillWidth: true
        Layout.minimumWidth: 0

        font: root.face(theme.fCaption, false)
        color: theme.textSecondary

        wrapMode: Text.Wrap
        textFormat: Text.PlainText
    }

    component TemplateEditor: ColumnLayout {
        id: editor

        required property string field
        required property string caption

        property bool invalid: false

        Layout.fillWidth: true
        Layout.minimumWidth: 0

        spacing: theme.sp2

        Label {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            text: editor.caption

            font: root.face(theme.fBody, false)
            color: theme.textSecondary

            wrapMode: Text.Wrap
        }

        PanelInput {
            id: input

            invalid: editor.invalid

            text: root.f[editor.field] || ""

            Accessible.name: editor.caption

            ToolTip.visible: hovered
                             && contentWidth > availableWidth

            ToolTip.delay: 450
            ToolTip.text: text

            onTextEdited: root.b.setField(
                editor.field,
                text
            )
        }

        GridLayout {
            Layout.fillWidth: true
            Layout.minimumWidth: 0

            columns: 2
            uniformCellWidths: true

            columnSpacing: theme.sp2
            rowSpacing: theme.sp2

            PanelButton {
                text: "表号-年月"

                onClicked: root.b.setField(
                    editor.field,
                    "{table_no}_{year_month}_负荷曲线"
                )
            }

            PanelButton {
                text: "年月"

                onClicked: root.b.setField(
                    editor.field,
                    "{year_month}_负荷曲线"
                )
            }
        }
    }

    ColumnLayout {
        id: sections

        width: root.availableWidth

        spacing: theme.sp1

        // ---------------------------------------------------------
        // 输出目录
        // ---------------------------------------------------------

        FoldSection {
            title: "输出目录"

            expanded: true

            PanelInput {
                id: output

                readOnly: true

                text: root.f.output_dir || ""

                Accessible.name: "输出目录"

                ToolTip.visible: hovered && text.length > 0
                ToolTip.delay: 400
                ToolTip.text: text
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                spacing: theme.sp1

                PanelButton {
                    Layout.preferredWidth: 68

                    text: "浏览"

                    onClicked: root.dialogs.chooseFolder()
                }

                PanelButton {
                    Layout.preferredWidth: 106

                    text: "新建文件夹"

                    onClicked: root.dialogs.askText(
                        "新建文件夹",
                        "输入文件夹名称",
                        "新输出目录",
                        function(name) {
                            root.b.createFolder(name)
                        }
                    )
                }

                PanelButton {
                    Layout.preferredWidth: 68

                    text: "打开"

                    onClicked: root.b.openOutputDir()
                }
            }

            Choice {
                id: recentDirs

                visible: root.b.recentDirs.length > 0

                model: root.b.recentDirs

                currentIndex: -1

                displayText: currentIndex < 0
                             ? "最近使用的输出目录…"
                             : currentText

                ToolTip.visible: hovered && currentIndex >= 0
                ToolTip.delay: 450

                ToolTip.text: currentText

                onActivated: root.b.setOutputDir(currentText)
            }

            CheckBox {
                id: classify

                Layout.fillWidth: true
                Layout.minimumWidth: 0

                implicitHeight: theme.controlHeight

                topPadding: 0
                bottomPadding: 0
                leftPadding: 0
                rightPadding: 0

                spacing: theme.sp2

                hoverEnabled: true

                text: "按表号创建子文件夹"

                font: root.face(theme.fControl, false)

                checked: Boolean(root.f.classify_by_asset)

                contentItem: Text {
                    leftPadding: classify.indicator
                                 ? classify.indicator.width
                                   + classify.spacing
                                 : 0

                    text: classify.text
                    font: classify.font

                    color: classify.enabled
                           ? theme.textPrimary
                           : theme.textDisabled

                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }

                onToggled: {
                    if (checked !== Boolean(root.f.classify_by_asset)) {
                        root.b.setField(
                            "classify_by_asset",
                            checked
                        )
                    }
                }
            }
        }

        // ---------------------------------------------------------
        // 文件命名
        // ---------------------------------------------------------

        FoldSection {
            title: "文件命名"

            expanded: true

            warning: Boolean(root.v.filenameWarning)

            TemplateEditor {
                field: "filename_template"
                caption: "输出文件名模板"

                invalid: Boolean(root.v.filenameWarning)
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                visible: Boolean(root.v.filenameWarning)

                text: root.v.filenameWarning || ""

                padding: theme.sp2

                font: root.face(theme.fCaption, false)
                color: theme.danger

                wrapMode: Text.Wrap
                textFormat: Text.PlainText

                background: Rectangle {
                    color: theme.dangerBg
                    radius: theme.radiusCtl
                }
            }
        }

        // ---------------------------------------------------------
        // 图表标题
        // ---------------------------------------------------------

        FoldSection {
            title: "图表标题"

            expanded: true

            TemplateEditor {
                field: "title_template"
                caption: "图表标题模板"
            }

            Label {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                visible: Boolean(root.v.titlePreview)

                padding: theme.sp2

                text: root.v.titlePreview || ""

                font: root.face(theme.fCaption, false)
                color: theme.textSecondary

                wrapMode: Text.Wrap
                textFormat: Text.PlainText

                background: Rectangle {
                    color: theme.surfaceSubtle

                    radius: theme.radiusCtl
                    border.color: theme.borderSubtle
                }
            }
        }

        // ---------------------------------------------------------
        // 导出当前分组
        // ---------------------------------------------------------

        FoldSection {
            title: "导出当前分组"

            expanded: false

            GridLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                columns: 2
                uniformCellWidths: true

                columnSpacing: theme.sp2
                rowSpacing: theme.sp2

                PanelButton {
                    text: "PNG 图片"

                    enabled: Boolean(root.b.imageUrl)
                             && !root.b.busy

                    onClicked: root.dialogs.saveChart("png")
                }

                PanelButton {
                    text: "CSV 数据"

                    enabled: !root.b.busy

                    onClicked: root.dialogs.saveChart("csv")
                }

                PanelButton {
                    text: "SVG 矢量图"

                    enabled: root.b.capabilities.vector
                             && !root.b.busy

                    onClicked: root.dialogs.saveChart("svg")
                }

                PanelButton {
                    text: "PDF 矢量图"

                    enabled: root.b.capabilities.vector
                             && !root.b.busy

                    onClicked: root.dialogs.saveChart("pdf")
                }
            }

            HintLabel {
                visible: !root.b.capabilities.vector

                text: "当前环境不支持 SVG 和 PDF 矢量图导出。"
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1
                Layout.topMargin: theme.sp1

                color: theme.borderSubtle
            }

            PanelButton {
                text: "导出中间宽表（检查数据透视）"

                enabled: !root.b.busy

                onClicked: root.b.exportMidwide()
            }
        }

        // ---------------------------------------------------------
        // 参数模板
        // ---------------------------------------------------------

        FoldSection {
            title: "参数模板"

            expanded: false

            Choice {
                id: templates

                model: root.b.templates

                displayText: currentText || "选择参数模板…"

                ToolTip.visible: hovered
                                 && currentText.length > 0

                ToolTip.delay: 450
                ToolTip.text: currentText

                onActivated: {
                    if (currentText)
                        root.b.loadTemplate(currentText)
                }
            }

            GridLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                columns: 2
                uniformCellWidths: true

                columnSpacing: theme.sp2
                rowSpacing: theme.sp2

                PanelButton {
                    text: "保存为模板"

                    onClicked: root.dialogs.askText(
                        "保存参数模板",
                        "输入模板名称",
                        "",
                        function(name) {
                            root.b.saveTemplate(name)
                        }
                    )
                }

                PanelButton {
                    text: "预览模板"

                    enabled: Boolean(templates.currentText)

                    onClicked: root.b.previewTemplate(
                        templates.currentText
                    )
                }

                PanelButton {
                    text: "导入模板…"

                    onClicked: root.dialogs.importTemplate()
                }

                PanelButton {
                    text: "导出模板…"

                    enabled: Boolean(templates.currentText)

                    onClicked: root.dialogs.saveTemplateFile(
                        templates.currentText
                    )
                }
            }
        }

        Item {
            Layout.preferredHeight: theme.sp2
        }
    }
}
```

### 改了什么 / 接口保持

- **曲线面板**：改为六个独立折叠分组，精度和曲线显示默认展开，拟合、融合、清洗、日期样式按需展开。
- **数据面板**：针对 224–264 px 左栏优化搜索、排序、树节点、状态列和批量操作，摘要支持收起。
- **输出面板**：优先展示目录、文件命名和图表标题，参数模板及导出操作下沉至折叠分组。
- **视觉统一**：使用新 theme token、细分隔线、轻量悬停与焦点状态，展开标记全部采用几何图形绘制。
- **交互保持**：保留原有勾选不跳转、三态选择、定位、模板编辑、参数精度及导出能力判断。
- **接口保持**：未新增 `b`、`dialogs` 接口；保留原有 `ui.setHighlight()` 和 `dialogs.pickColor()`。
- **能力边界**：删除融合开发提示；未虚构脱敏生成、重新映射、融合错误或独立拟合忙碌状态接口。
- **布局边界**：精度与清洗仍归原曲线面板承载，窗口级响应式布局继续由 `PreviewDialog.qml` 管理。
- **验证说明**：以上为完整替换源码，尚未在实际 PySide6 6.11 工程中运行 `qmllint`、sweep 或截图回归。