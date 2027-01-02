import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import "../../qml_kit"

ApplicationWindow {
    id: gallery

    visible: true

    title: qsTr("LoomGrid 设计系统 · DesignGallery")

    width: 1240
    height: 880

    minimumWidth: 760
    minimumHeight: 540

    color: workspace.theme.bg

    // 正常运行时优先使用 Python 注入的 QVariantMap。
    // 独立通过 qml 工具加载时，使用系统 Palette 构造预览主题。
    readonly property var resolvedTheme: (
        typeof theme !== "undefined" && theme !== null
    ) ? theme : fallbackTheme

    readonly property var fallbackTheme: {
        const p = gallery.palette
        const dark = p.window.hslLightness < 0.5

        function semantic(hue) {
            return Qt.hsla(
                hue / 360,
                0.68,
                dark ? 0.74 : 0.34,
                1.0
            )
        }

        function blend(base, ink, opacity) {
            return Qt.tint(
                base,
                Qt.rgba(ink.r, ink.g, ink.b, opacity)
            )
        }

        const dangerInk = semantic(4)
        const warnInk = semantic(38)
        const okInk = semantic(144)
        const infoInk = semantic(206)

        return {
            name: dark ? "deep" : "light",
            compact: false,

            transparent: Qt.rgba(0, 0, 0, 0),

            bg: p.window,
            surface: p.base,
            surfaceRaised: p.base,
            surfaceSubtle: p.alternateBase,
            surfaceInput: p.base,

            surfaceHover: blend(p.base, p.text, 0.08),
            surfacePressed: blend(p.base, p.text, 0.14),

            border: blend(p.base, p.text, 0.20),
            borderSubtle: blend(p.base, p.text, 0.10),
            borderStrong: blend(p.base, p.text, 0.48),

            textPrimary: p.text,
            textSecondary: blend(p.base, p.text, 0.78),
            textTertiary: blend(p.base, p.text, 0.66),
            textDisabled: p.disabled.text,

            accent: p.highlight,

            accentHover: dark
                ? Qt.lighter(p.highlight, 1.12)
                : Qt.darker(p.highlight, 1.10),

            accentPressed: Qt.darker(p.highlight, 1.24),

            onAccent: p.highlightedText,

            selection: blend(p.base, p.highlight, 0.16),
            selectionHover: blend(p.base, p.highlight, 0.24),
            selectionInactive: p.alternateBase,

            focus: p.highlight,
            disabledBg: blend(p.base, p.text, 0.08),

            danger: dangerInk,
            dangerBg: blend(p.base, dangerInk, 0.13),
            dangerFill: dangerInk,
            onDanger: p.base,

            warn: warnInk,
            warnBg: blend(p.base, warnInk, 0.13),

            ok: okInk,
            okBg: blend(p.base, okInk, 0.13),

            info: infoInk,
            infoBg: blend(p.base, infoInk, 0.13),

            fDisplay: 26,
            fPageTitle: 20,
            fDialogTitle: 18,
            fSectionTitle: 15,
            fBody: 14,
            fBodyStrong: 14,
            fControl: 13,
            fTable: 13,
            fTableHeader: 13,
            fCaption: 12,
            fMetric: 22,
            fMono: 13,
            fStatus: 12,

            sp1: 4,
            sp2: 8,
            sp3: 12,
            sp4: 16,
            sp5: 24,
            sp6: 32,
            sp7: 48,

            ctlSm2: 28,

            dur1: 120,

            radiusWork: 0,
            radiusCtl: 2,
            radiusMenu: 3,
            radiusPanel: 4,

            controlHeight: 32,
            primaryHeight: 36,
            rowHeight: 32,
            toolbarHeight: 44,
            menuBarHeight: 30,
            statusBarHeight: 26,
            tabHeight: 38,
            inputHeight: 32
        }
    }

    // ---------------------------------------------------------------------
    // 公共展示面板
    // ---------------------------------------------------------------------

    component GalleryCard: Pane {
        id: card

        required property var theme

        padding: theme.sp4

        background: Rectangle {
            color: card.theme.surface
            radius: card.theme.radiusPanel

            border.width: 1
            border.color: card.theme.border
        }
    }

    // ---------------------------------------------------------------------
    // 色板
    // ---------------------------------------------------------------------

    component PaletteCard: GalleryCard {
        id: paletteCard

        readonly property var swatches: [
            "bg",
            "surface",
            "border",
            "textPrimary",
            "textSecondary",
            "textTertiary",
            "accent",
            "info",
            "ok",
            "warn",
            "danger"
        ]

        contentItem: ColumnLayout {
            spacing: paletteCard.theme.sp3

            Label {
                text: qsTr("色板")

                font.pixelSize: paletteCard.theme.fSectionTitle
                font.weight: Font.DemiBold

                color: paletteCard.theme.textPrimary
            }

            GridLayout {
                id: swatchGrid

                Layout.fillWidth: true

                columns: paletteCard.width >= 1080 ? 11 : 6
                columnSpacing: paletteCard.theme.sp3
                rowSpacing: paletteCard.theme.sp3

                uniformCellWidths: true

                Repeater {
                    model: paletteCard.swatches

                    delegate: ColumnLayout {
                        id: swatch

                        required property string modelData

                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        spacing: paletteCard.theme.sp1

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 34

                            radius: paletteCard.theme.radiusCtl

                            color: paletteCard.theme[swatch.modelData]

                            border.width: 1
                            border.color: paletteCard.theme.borderSubtle
                        }

                        Label {
                            Layout.fillWidth: true

                            text: swatch.modelData

                            font.pixelSize: paletteCard.theme.fCaption

                            color: paletteCard.theme.textSecondary

                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                        }
                    }
                }
            }
        }
    }

    // ---------------------------------------------------------------------
    // 字体阶梯
    // ---------------------------------------------------------------------

    component TypographyCard: GalleryCard {
        id: typographyCard

        readonly property var samples: [
            {
                token: "fDisplay",
                sample: qsTr("工作区概览"),
                strong: true
            },
            {
                token: "fPageTitle",
                sample: qsTr("负荷数据分析"),
                strong: true
            },
            {
                token: "fDialogTitle",
                sample: qsTr("导入数据"),
                strong: true
            },
            {
                token: "fSectionTitle",
                sample: qsTr("处理参数"),
                strong: true
            },
            {
                token: "fBody",
                sample: qsTr("选择需要处理的数据文件。"),
                strong: false
            },
            {
                token: "fBodyStrong",
                sample: qsTr("已完成数据校验"),
                strong: true
            },
            {
                token: "fControl",
                sample: qsTr("开始处理"),
                strong: false
            },
            {
                token: "fTable",
                sample: "2026-01-01  08:00",
                strong: false
            },
            {
                token: "fTableHeader",
                sample: qsTr("平均负荷 (kW)"),
                strong: true
            },
            {
                token: "fCaption",
                sample: qsTr("支持 CSV 和 XLSX 文件"),
                strong: false
            },
            {
                token: "fMetric",
                sample: "1,286.42 kW",
                strong: true
            },
            {
                token: "fMono",
                sample: "load_kw = 1286.42",
                strong: false
            },
            {
                token: "fStatus",
                sample: qsTr("就绪 · 共 96 条记录"),
                strong: false
            }
        ]

        contentItem: ColumnLayout {
            spacing: typographyCard.theme.sp2

            RowLayout {
                Layout.fillWidth: true

                Label {
                    text: qsTr("字体阶梯")

                    font.pixelSize: typographyCard.theme.fSectionTitle
                    font.weight: Font.DemiBold

                    color: typographyCard.theme.textPrimary
                }

                Item {
                    Layout.fillWidth: true
                }

                Label {
                    text: qsTr("13 个文本角色")

                    font.pixelSize: typographyCard.theme.fCaption

                    color: typographyCard.theme.textTertiary
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1

                color: typographyCard.theme.borderSubtle
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true

                spacing: typographyCard.theme.sp1

                Repeater {
                    model: typographyCard.samples

                    delegate: RowLayout {
                        id: typeRow

                        required property var modelData

                        readonly property int sampleSize:
                            typographyCard.theme[modelData.token]

                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Layout.minimumHeight: Math.max(
                            typographyCard.theme.rowHeight,
                            sampleLabel.implicitHeight + 2
                        )

                        spacing: typographyCard.theme.sp2

                        Label {
                            Layout.preferredWidth: 95

                            text: typeRow.modelData.token

                            font.pixelSize: typographyCard.theme.fCaption

                            color: typographyCard.theme.textTertiary
                        }

                        Label {
                            Layout.preferredWidth: 25

                            text: typeRow.sampleSize

                            font.pixelSize: typographyCard.theme.fCaption

                            color: typographyCard.theme.textSecondary

                            horizontalAlignment: Text.AlignRight
                        }

                        Label {
                            id: sampleLabel

                            Layout.fillWidth: true
                            Layout.minimumWidth: 0
                            Layout.leftMargin: typographyCard.theme.sp1

                            text: typeRow.modelData.sample

                            font.pixelSize: typeRow.sampleSize

                            font.weight: typeRow.modelData.strong
                                ? Font.DemiBold
                                : Font.Normal

                            font.family: typeRow.modelData.token === "fMono"
                                ? "Consolas"
                                : typographyCard.font.family

                            color: typeRow.modelData.token === "fCaption"
                                   || typeRow.modelData.token === "fStatus"
                                ? typographyCard.theme.textSecondary
                                : typographyCard.theme.textPrimary

                            elide: Text.ElideRight
                        }
                    }
                }
            }
        }
    }

    // ---------------------------------------------------------------------
    // 按钮、输入框、复选框
    // ---------------------------------------------------------------------

    component ControlsCard: GalleryCard {
        id: controlsCard

        readonly property var buttonRows: [
            {
                variant: "primary",
                caption: qsTr("开始处理")
            },
            {
                variant: "secondary",
                caption: qsTr("选择文件")
            },
            {
                variant: "ghost",
                caption: qsTr("清空")
            },
            {
                variant: "danger",
                caption: qsTr("删除")
            }
        ]

        contentItem: ColumnLayout {
            spacing: controlsCard.theme.sp2

            RowLayout {
                Layout.fillWidth: true

                Label {
                    text: qsTr("按钮与输入控件")

                    font.pixelSize: controlsCard.theme.fSectionTitle
                    font.weight: Font.DemiBold

                    color: controlsCard.theme.textPrimary
                }

                Item {
                    Layout.fillWidth: true
                }

                Label {
                    text: qsTr("按 Tab 键检查焦点环")

                    font.pixelSize: controlsCard.theme.fCaption

                    color: controlsCard.theme.textTertiary
                }
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: controlsCard.theme.sp3

                Label {
                    Layout.preferredWidth: 86

                    text: "Variant"

                    font.pixelSize: controlsCard.theme.fCaption

                    color: controlsCard.theme.textTertiary
                }

                Repeater {
                    model: [
                        qsTr("正常"),
                        qsTr("悬停预览"),
                        qsTr("禁用")
                    ]

                    delegate: Label {
                        required property string modelData

                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: modelData

                        font.pixelSize: controlsCard.theme.fCaption

                        color: controlsCard.theme.textTertiary

                        horizontalAlignment: Text.AlignHCenter
                    }
                }
            }

            Repeater {
                model: controlsCard.buttonRows

                delegate: RowLayout {
                    id: buttonRow

                    required property var modelData

                    Layout.fillWidth: true

                    spacing: controlsCard.theme.sp3

                    Label {
                        Layout.preferredWidth: 86

                        text: buttonRow.modelData.variant

                        font.pixelSize: controlsCard.theme.fControl

                        color: controlsCard.theme.textSecondary
                    }

                    LgButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: buttonRow.modelData.caption
                        variant: buttonRow.modelData.variant
                    }

                    LgButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: buttonRow.modelData.caption
                        variant: buttonRow.modelData.variant

                        hoverActive: true
                    }

                    LgButton {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: buttonRow.modelData.caption
                        variant: buttonRow.modelData.variant

                        enabled: false
                    }
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 1

                Layout.topMargin: controlsCard.theme.sp1
                Layout.bottomMargin: controlsCard.theme.sp1

                color: controlsCard.theme.borderSubtle
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: controlsCard.theme.sp3

                Label {
                    Layout.preferredWidth: 86

                    text: qsTr("输入框")

                    font.pixelSize: controlsCard.theme.fControl

                    color: controlsCard.theme.textSecondary
                }

                TextField {
                    Accessible.name: placeholderText
                    id: exampleInput

                    Layout.fillWidth: true
                    Layout.minimumWidth: 120
                    Layout.preferredHeight: controlsCard.theme.inputHeight

                    placeholderText: qsTr("请输入项目名称")

                    selectByMouse: true

                    leftPadding: 10
                    rightPadding: 10
                    topPadding: 0
                    bottomPadding: 0

                    font.pixelSize: controlsCard.theme.fControl

                    color: controlsCard.theme.textPrimary
                    placeholderTextColor: controlsCard.theme.textTertiary

                    selectionColor: controlsCard.theme.selection
                    selectedTextColor: controlsCard.theme.textPrimary

                    background: Rectangle {
                        radius: controlsCard.theme.radiusCtl

                        color: controlsCard.theme.surfaceInput

                        border.width: 1

                        border.color: exampleInput.activeFocus
                            ? controlsCard.theme.focus
                            : exampleInput.hovered
                              ? controlsCard.theme.borderStrong
                              : controlsCard.theme.border

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 2

                            visible: exampleInput.activeFocus

                            color: controlsCard.theme.focus
                        }
                    }
                }

                CheckBox {
                    Accessible.name: String(text || "").replace(/&/g, "")
                    id: exampleCheck

                    text: qsTr("自动校验")
                    checked: true

                    hoverEnabled: true
                    focusPolicy: Qt.StrongFocus

                    padding: 0
                    spacing: controlsCard.theme.sp2

                    implicitHeight: controlsCard.theme.controlHeight

                    font.pixelSize: controlsCard.theme.fControl

                    indicator: Rectangle {
                        implicitWidth: 16
                        implicitHeight: 16

                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter

                        radius: controlsCard.theme.radiusCtl

                        color: {
                            if (exampleCheck.checked) {
                                return exampleCheck.down
                                    ? controlsCard.theme.accentPressed
                                    : exampleCheck.hovered
                                      ? controlsCard.theme.accentHover
                                      : controlsCard.theme.accent
                            }

                            return exampleCheck.hovered
                                ? controlsCard.theme.surfaceHover
                                : controlsCard.theme.surfaceInput
                        }

                        border.width: exampleCheck.checked ? 0 : 1

                        border.color: controlsCard.theme.borderStrong

                        Text {
                            anchors.centerIn: parent

                            visible: exampleCheck.checked

                            text: "\u2713"

                            font.pixelSize: controlsCard.theme.fControl
                            font.weight: Font.DemiBold

                            color: controlsCard.theme.onAccent
                        }

                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: -2

                            visible: exampleCheck.visualFocus

                            radius: controlsCard.theme.radiusCtl + 2

                            color: controlsCard.theme.transparent

                            border.width: 2
                            border.color: controlsCard.theme.focus
                        }

                        Behavior on color {
                            ColorAnimation {
                                duration: controlsCard.theme.dur1
                            }
                        }
                    }

                    contentItem: Text {
                        leftPadding: exampleCheck.indicator.width
                                     + exampleCheck.spacing

                        text: exampleCheck.text
                        font: exampleCheck.font

                        color: controlsCard.theme.textPrimary

                        verticalAlignment: Text.AlignVCenter
                    }

                    HoverHandler {
                        cursorShape: Qt.PointingHandCursor
                    }
                }
            }
        }
    }

    // ---------------------------------------------------------------------
    // 页签与数据表格
    // ---------------------------------------------------------------------

    component DataCard: GalleryCard {
        id: dataCard

        readonly property var tableRows: [
            [
                qsTr("时间"),
                qsTr("负荷 (kW)"),
                qsTr("光伏 (kW)"),
                qsTr("校验状态")
            ],
            [
                "2026-01-01 08:00",
                "1,286.42",
                "128.60",
                qsTr("正常")
            ],
            [
                "2026-01-01 08:15",
                "1,342.18",
                "156.32",
                qsTr("待复核")
            ]
        ]

        contentItem: ColumnLayout {
            spacing: dataCard.theme.sp2

            RowLayout {
                Layout.fillWidth: true

                Label {
                    text: qsTr("页签与表格")

                    font.pixelSize: dataCard.theme.fSectionTitle
                    font.weight: Font.DemiBold

                    color: dataCard.theme.textPrimary
                }

                Item {
                    Layout.fillWidth: true
                }

                Label {
                    text: qsTr("2 条示例记录")

                    font.pixelSize: dataCard.theme.fCaption

                    color: dataCard.theme.textTertiary
                }
            }

            TabBar {
                id: previewTabs

                Layout.fillWidth: true
                Layout.preferredHeight: dataCard.theme.tabHeight

                currentIndex: 0

                padding: 0
                spacing: dataCard.theme.sp1

                background: Rectangle {
                    color: dataCard.theme.transparent

                    Rectangle {
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.bottom: parent.bottom

                        height: 1

                        color: dataCard.theme.border
                    }
                }

                Repeater {
                    model: [
                        qsTr("数据预览"),
                        qsTr("统计摘要"),
                        qsTr("异常记录")
                    ]

                    delegate: TabButton {
                        id: previewTab

                        required property string modelData

                        width: implicitWidth
                        height: dataCard.theme.tabHeight

                        text: modelData

                        hoverEnabled: true

                        leftPadding: dataCard.theme.sp4
                        rightPadding: dataCard.theme.sp4
                        topPadding: 0
                        bottomPadding: 0

                        font.pixelSize: dataCard.theme.fControl

                        font.weight: checked
                            ? Font.DemiBold
                            : Font.Normal

                        contentItem: Text {
                            text: previewTab.text
                            font: previewTab.font

                            color: previewTab.checked
                                ? dataCard.theme.textPrimary
                                : dataCard.theme.textSecondary

                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }

                        background: Rectangle {
                            color: previewTab.down
                                ? dataCard.theme.surfacePressed
                                : previewTab.hovered
                                  ? dataCard.theme.surfaceHover
                                  : dataCard.theme.transparent

                            Behavior on color {
                                ColorAnimation {
                                    duration: dataCard.theme.dur1
                                }
                            }

                            Rectangle {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.bottom: parent.bottom

                                anchors.leftMargin: dataCard.theme.sp2
                                anchors.rightMargin: dataCard.theme.sp2

                                height: 2
                                radius: 1

                                visible: previewTab.checked

                                color: dataCard.theme.accent
                            }

                            Rectangle {
                                anchors.fill: parent
                                anchors.margins: 2

                                visible: previewTab.visualFocus

                                radius: dataCard.theme.radiusCtl

                                color: dataCard.theme.transparent

                                border.width: 2
                                border.color: dataCard.theme.focus
                            }
                        }

                        HoverHandler {
                            cursorShape: Qt.PointingHandCursor
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true

                spacing: 0

                Repeater {
                    model: dataCard.tableRows

                    delegate: Rectangle {
                        id: tableRow

                        required property int index
                        required property var modelData

                        readonly property bool isHeader: index === 0

                        Layout.fillWidth: true
                        Layout.preferredHeight: dataCard.theme.rowHeight

                        color: {
                            if (isHeader)
                                return dataCard.theme.surfaceSubtle

                            if (rowHover.hovered)
                                return dataCard.theme.surfaceHover

                            return dataCard.theme.surface
                        }

                        HoverHandler {
                            id: rowHover

                            enabled: !tableRow.isHeader
                        }

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: dataCard.theme.sp3
                            anchors.rightMargin: dataCard.theme.sp3

                            spacing: dataCard.theme.sp3

                            Repeater {
                                model: tableRow.modelData

                                delegate: Label {
                                    id: tableCell

                                    required property int index
                                    required property string modelData

                                    Layout.fillWidth: true
                                    Layout.minimumWidth: 0

                                    Layout.preferredWidth: {
                                        if (index === 0)
                                            return 180

                                        if (index === 3)
                                            return 90

                                        return 110
                                    }

                                    text: modelData

                                    font.pixelSize: tableRow.isHeader
                                        ? dataCard.theme.fTableHeader
                                        : dataCard.theme.fTable

                                    font.weight: tableRow.isHeader
                                        ? Font.DemiBold
                                        : Font.Normal

                                    color: {
                                        if (tableRow.isHeader)
                                            return dataCard.theme.textSecondary

                                        if (index === 3) {
                                            return tableRow.index === 1
                                                ? dataCard.theme.ok
                                                : dataCard.theme.warn
                                        }

                                        return dataCard.theme.textPrimary
                                    }

                                    horizontalAlignment: {
                                        if (index === 1 || index === 2)
                                            return Text.AlignRight

                                        if (index === 3)
                                            return Text.AlignHCenter

                                        return Text.AlignLeft
                                    }

                                    verticalAlignment: Text.AlignVCenter

                                    elide: Text.ElideRight
                                }
                            }
                        }

                        Rectangle {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1

                            color: tableRow.isHeader
                                ? dataCard.theme.border
                                : dataCard.theme.borderSubtle
                        }
                    }
                }
            }

            Item {
                Layout.fillHeight: true
                Layout.preferredHeight: 0
            }
        }
    }

    // ---------------------------------------------------------------------
    // 语义提示条
    // ---------------------------------------------------------------------

    component SemanticBars: GridLayout {
        id: semanticBars

        required property var theme

        columns: width >= 960 ? 4 : 2

        columnSpacing: theme.sp3
        rowSpacing: theme.sp2

        uniformCellWidths: true

        readonly property var messages: [
            {
                title: qsTr("信息"),
                description: qsTr("已载入示例数据"),
                ink: theme.info,
                fill: theme.infoBg
            },
            {
                title: qsTr("成功"),
                description: qsTr("数据校验已完成"),
                ink: theme.ok,
                fill: theme.okBg
            },
            {
                title: qsTr("警告"),
                description: qsTr("存在 2 条待复核记录"),
                ink: theme.warn,
                fill: theme.warnBg
            },
            {
                title: qsTr("错误"),
                description: qsTr("无法读取源文件"),
                ink: theme.danger,
                fill: theme.dangerBg
            }
        ]

        Repeater {
            model: semanticBars.messages

            delegate: Rectangle {
                id: messageBar

                required property var modelData

                Layout.fillWidth: true
                Layout.minimumWidth: 0

                Layout.preferredHeight: Math.max(
                    36,
                    semanticBars.theme.controlHeight + 8
                )

                radius: semanticBars.theme.radiusPanel

                color: modelData.fill

                RowLayout {
                    anchors.fill: parent

                    anchors.leftMargin: semanticBars.theme.sp3
                    anchors.rightMargin: semanticBars.theme.sp3

                    spacing: semanticBars.theme.sp2

                    Label {
                        text: messageBar.modelData.title

                        font.pixelSize: semanticBars.theme.fControl
                        font.weight: Font.DemiBold

                        color: messageBar.modelData.ink
                    }

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: messageBar.modelData.description

                        font.pixelSize: semanticBars.theme.fControl

                        color: messageBar.modelData.ink

                        elide: Text.ElideRight
                    }
                }
            }
        }
    }

    // ---------------------------------------------------------------------
    // 工作区
    // 主题作为组件根属性向内部控件提供，与生产环境的 context property
    // 使用相同的 token 名称。
    // ---------------------------------------------------------------------

    component GalleryWorkspace: ColumnLayout {
        id: page

        required property var theme

        spacing: 0

        Flickable {
            id: scrollArea

            Layout.fillWidth: true
            Layout.fillHeight: true

            clip: true

            contentWidth: width

            contentHeight: contentColumn.implicitHeight
                           + page.theme.sp4 * 2

            boundsBehavior: Flickable.StopAtBounds
            flickableDirection: Flickable.VerticalFlick

            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded

                contentItem: Rectangle {
                    implicitWidth: 6
                    implicitHeight: 36

                    radius: page.theme.radiusMenu

                    color: parent.pressed
                        ? page.theme.borderStrong
                        : page.theme.border
                }
            }

            ColumnLayout {
                id: contentColumn

                anchors.top: parent.top
                anchors.left: parent.left

                anchors.topMargin: page.theme.sp4
                anchors.leftMargin: page.theme.sp5

                width: scrollArea.width - page.theme.sp5 * 2

                spacing: page.theme.sp3

                RowLayout {
                    Layout.fillWidth: true
                    Layout.preferredHeight: page.theme.toolbarHeight

                    spacing: page.theme.sp4

                    Label {
                        text: qsTr("设计系统")

                        font.pixelSize: page.theme.fDisplay
                        font.weight: Font.DemiBold

                        color: page.theme.textPrimary
                    }

                    Label {
                        Layout.fillWidth: true
                        Layout.minimumWidth: 0

                        text: "LoomGrid Fluent Workspace 1.0"

                        font.pixelSize: page.theme.fBody

                        color: page.theme.textTertiary

                        elide: Text.ElideRight
                    }

                    Rectangle {
                        implicitWidth: themeLabel.implicitWidth
                                       + page.theme.sp3 * 2

                        implicitHeight: page.theme.controlHeight

                        radius: page.theme.radiusCtl

                        color: page.theme.surface

                        border.width: 1
                        border.color: page.theme.border

                        Label {
                            id: themeLabel

                            anchors.centerIn: parent

                            text: page.theme.name === "deep"
                                ? qsTr("深色主题")
                                : qsTr("浅色主题")

                            font.pixelSize: page.theme.fControl

                            color: page.theme.textSecondary
                        }
                    }

                    Label {
                        text: page.theme.compact
                            ? qsTr("紧凑密度")
                            : qsTr("标准密度")

                        font.pixelSize: page.theme.fControl

                        color: page.theme.textSecondary
                    }
                }

                PaletteCard {
                    Layout.fillWidth: true

                    theme: page.theme
                }

                GridLayout {
                    id: mainGrid

                    Layout.fillWidth: true

                    columns: contentColumn.width >= 1000 ? 2 : 1

                    columnSpacing: page.theme.sp3
                    rowSpacing: page.theme.sp3

                    TypographyCard {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Layout.minimumWidth: 380
                        Layout.preferredWidth: 425

                        theme: page.theme
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        Layout.fillHeight: true

                        Layout.minimumWidth: 540
                        Layout.preferredWidth: 720

                        spacing: page.theme.sp3

                        ControlsCard {
                            Layout.fillWidth: true

                            theme: page.theme
                        }

                        DataCard {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            theme: page.theme
                        }
                    }
                }

                SemanticBars {
                    Layout.fillWidth: true

                    theme: page.theme
                }
            }
        }

        // 固定状态栏，不随内容区域滚动。
        Rectangle {
            Layout.fillWidth: true

            Layout.minimumHeight: page.theme.statusBarHeight
            Layout.preferredHeight: page.theme.statusBarHeight
            Layout.maximumHeight: page.theme.statusBarHeight

            color: page.theme.surface

            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top

                height: 1

                color: page.theme.border
            }

            RowLayout {
                anchors.fill: parent

                anchors.leftMargin: page.theme.sp4
                anchors.rightMargin: page.theme.sp4

                spacing: page.theme.sp3

                Rectangle {
                    Layout.preferredWidth: 6
                    Layout.preferredHeight: 6

                    radius: 3

                    color: page.theme.ok
                }

                Label {
                    text: qsTr("就绪")

                    font.pixelSize: page.theme.fStatus

                    color: page.theme.textPrimary
                }

                Rectangle {
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 12

                    color: page.theme.border
                }

                Label {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 0

                    text: qsTr("DesignGallery · 设计系统预览")

                    font.pixelSize: page.theme.fStatus

                    color: page.theme.textSecondary

                    elide: Text.ElideRight
                }

                Label {
                    text: qsTr("控件 ") + page.theme.controlHeight
                          + qsTr(" px  /  行高 ") + page.theme.rowHeight
                          + " px"

                    font.pixelSize: page.theme.fStatus

                    color: page.theme.textTertiary
                }

                Rectangle {
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 12

                    color: page.theme.border
                }

                Label {
                    text: "Qt Quick Controls · Basic"

                    font.pixelSize: page.theme.fStatus

                    color: page.theme.textSecondary
                }
            }
        }
    }

    GalleryWorkspace {
        id: workspace

        anchors.fill: parent

        theme: gallery.resolvedTheme
    }
}
