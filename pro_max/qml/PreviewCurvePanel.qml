pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "../../qml_kit"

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

    component Choice: LgCombo {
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

    component OptionCheck: LgCheck {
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

    component DecimalSpin: LgSpin {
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
            title: qsTr("数据精度")

            expanded: true

            summary: root.v.precision || qsTr("自动检测")

            RowLayout {
                Layout.fillWidth: true

                spacing: theme.sp1

                Label {
                    text: qsTr("当前精度：")

                    font: root.face(theme.fBody, false)
                    color: theme.textSecondary
                }

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: root.v.precision || qsTr("自动检测")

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
                        qsTr("保持原精度"),
                        qsTr("5 分钟"),
                        qsTr("15 分钟"),
                        qsTr("30 分钟"),
                        qsTr("60 分钟")
                    ]
                }

                PanelButton {
                    text: qsTr("应用")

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

                text: qsTr("正在重采样，目标精度：")
                      + root.resamplingTo
                      + qsTr(" 分钟")

                color: theme.accent
            }

            HintLabel {
                visible: !root.caps.resample

                text: qsTr("需接入原重采样算法")
            }
        }

        // ---------------------------------------------------------
        // 常用曲线显示
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("曲线显示")

            expanded: true

            ColumnLayout {
                Layout.fillWidth: true

                spacing: 0

                OptionCheck {
                    field: "show_daily"
                    text: qsTr("每日曲线")
                }

                OptionCheck {
                    field: "show_avg"
                    text: qsTr("平均曲线")
                }

                OptionCheck {
                    field: "show_max_demand"
                    text: qsTr("显示最大需量")
                }

                OptionCheck {
                    field: "mark_anomalies"
                    text: qsTr("标记异常值（零 / 负）")
                }
            }
        }

        // ---------------------------------------------------------
        // 算法拟合
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("算法拟合")

            expanded: false

            summary: root.fitting ? qsTr("已启用") : ""

            OptionCheck {
                field: "fit_enabled"
                text: qsTr("启用算法拟合曲线")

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
                    text: qsTr("拟合方法")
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
                        qsTr("分位数包络：快速取代表性包络线\n")
                        + qsTr("K-medoids：聚类选取代表日\n")
                        + qsTr("GMM：高斯混合软聚类\n")
                        + qsTr("SVD：提取主要变异模式\n")
                        + qsTr("DTW-KM：规整时间轴后聚类\n")
                        + qsTr("AHC-DTW：凝聚层次与 DTW")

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
                        text: qsTr("拟合曲线替代原始日线")

                        enabled: root.fitting
                    }

                    OptionCheck {
                        field: "show_fit_clusters"
                        text: qsTr("显示各簇独立曲线")

                        enabled: root.fitting
                    }

                    Item {
                        Layout.fillWidth: true
                        Layout.preferredHeight: theme.controlHeight

                        OptionCheck {
                            anchors.fill: parent

                            field: "auto_k"
                            text: qsTr("自动选择聚类数")

                            enabled: root.fitting
                                     && root.caps.autoK
                        }

                        HoverHandler {
                            id: autoKHover
                        }

                        ToolTip.visible: autoKHover.hovered
                        ToolTip.delay: 450

                        ToolTip.text: root.caps.autoK
                                      ? qsTr("根据原分析模块自动选择聚类数")
                                      : qsTr("当前分析模块尚未接入自动聚类数")
                    }
                }
            }
        }

        // ---------------------------------------------------------
        // 曲线融合
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("曲线融合")

            expanded: false

            summary: root.caps.fusion ? "" : qsTr("不可用")

            ColumnLayout {
                Layout.fillWidth: true
                Layout.minimumWidth: 0

                enabled: Boolean(root.caps.fusion)

                spacing: theme.sp2

                FieldLabel {
                    text: qsTr("融合方式")
                }

                Choice {
                    id: fuseMode

                    model: [
                        qsTr("叠加（A+B）"),
                        qsTr("相减（A-B）"),
                        qsTr("加权混合")
                    ]
                }

                RowLayout {
                    Layout.fillWidth: true

                    visible: fuseMode.currentIndex === 2

                    spacing: theme.sp2

                    LgSlider {
                        Accessible.name: qsTr("加权混合权重")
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

                    text: qsTr("选择文件并融合")

                    enabled: root.caps.fusion
                             && !root.busy

                    onClicked: root.b.invoke("fusion")
                }
            }

            HintLabel {
                visible: !root.caps.fusion

                text: qsTr("当前环境不支持曲线融合。")
            }
        }

        // ---------------------------------------------------------
        // 数据清洗
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("数据清洗")

            expanded: false

            summary: !root.caps.clean
                     ? qsTr("不可用")
                     : root.f.clean_enabled
                       ? qsTr("已启用")
                       : ""

            OptionCheck {
                field: "clean_enabled"

                text: qsTr("启用数据清洗（剔除异常日）")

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
                    text: qsTr("异常日处理方式")
                }

                Choice {
                    enabled: !root.busy

                    model: [
                        qsTr("中位日替换"),
                        qsTr("直接剔除")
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
                        text: qsTr("MAD 阈值：")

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

                    text: qsTr("执行清洗")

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

                text: qsTr("需接入原 MAD 清洗算法")
            }
        }

        // ---------------------------------------------------------
        // 日期突出与样式
        // ---------------------------------------------------------

        FoldSection {
            title: qsTr("日期突出与样式")

            expanded: false

            Choice {
                id: highlight

                model: [
                    qsTr("不突出"),
                    qsTr("突出周末"),
                    qsTr("突出周末 + 节假日"),
                    qsTr("统一分组（三色）")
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

                text: qsTr("节假日识别需要 chinesecalendar。")

                color: theme.warn
            }

            PanelButton {
                Layout.fillWidth: true

                visible: !root.caps.holiday

                text: qsTr("安装节假日依赖")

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
                        label: qsTr("工作日颜色")
                    },
                    {
                        key: "weekend_color",
                        label: qsTr("周末颜色")
                    },
                    {
                        key: "holiday_color",
                        label: qsTr("节假日颜色")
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
                        label: qsTr("周末线宽")
                    },
                    {
                        key: "holiday_line_width",
                        label: qsTr("节假日线宽")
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
                text: qsTr("周末浅灰背景")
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
                    text: qsTr("图例位置：")

                    font: root.face(theme.fBody, false)
                    color: theme.textPrimary
                }

                Choice {
                    model: [qsTr("右"), qsTr("底")]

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
                text: qsTr("暗色图表背景")
            }
        }

        Item {
            Layout.preferredHeight: theme.sp2
        }
    }
}
