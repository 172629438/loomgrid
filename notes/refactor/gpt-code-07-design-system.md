### 文件: lgui/theme.py

```python
"""LoomGrid Fluent Workspace 1.0 设计系统。

QML 通过 context property `theme` 读取 theme_map() 返回的 QVariantMap。
默认使用浅色主题；保留旧版颜色、字号、间距和控件尺度 token。
"""

from __future__ import annotations


# ---------------------------------------------------------------------------
# Fluent 色板
# ---------------------------------------------------------------------------

LIGHT = {
    'name': 'light',

    # 工作区与表面
    'bg': '#F3F4F6',
    'surface': '#FFFFFF',
    'surfaceRaised': '#FFFFFF',
    'surfaceSubtle': '#F7F8FA',
    'surfaceInput': '#FFFFFF',
    'surfaceHover': '#E9EDF2',
    'surfacePressed': '#DFE5EB',

    # 边框
    'border': '#D8DCE2',
    'borderSubtle': '#E8EBEF',
    'borderStrong': '#838B95',

    # 文本
    'textPrimary': '#1B1B1B',
    'textSecondary': '#4D5661',
    'textTertiary': '#606975',
    'textDisabled': '#9299A3',

    # 强调色
    'accent': '#0067B8',
    'accentHover': '#005DA6',
    'accentPressed': '#004C87',
    'onAccent': '#FFFFFF',

    # 选中、焦点与禁用
    'selection': '#DCEEFF',
    'selectionHover': '#CDE6FC',
    'selectionInactive': '#E8EBEF',
    'focus': '#005FB8',
    'disabledBg': '#ECEEF1',

    # 语义色
    'danger': '#B42318',
    'dangerBg': '#FDECEB',
    'dangerFill': '#B42318',
    'onDanger': '#FFFFFF',
    'warn': '#875500',
    'warnBg': '#FFF4D6',
    'ok': '#176B35',
    'okBg': '#E6F5EB',
    'info': '#005FA3',
    'infoBg': '#EAF4FF',

    # 图表色
    'chart': {
        'load': '#1976C9',
        'average': '#252525',
        'pv': '#B86700',
        'charge': '#007F72',
        'discharge': '#7553BD',
        'anomaly': '#C3352B',
        'capacity': '#A64B82',
        'grid': '#E1E5EA',
        'axis': '#4D5661',
    },
}

DEEP = {
    'name': 'deep',

    # 工作区与表面
    'bg': '#1B1B1B',
    'surface': '#232323',
    'surfaceRaised': '#2D2D2D',
    'surfaceSubtle': '#282828',
    'surfaceInput': '#1E1E1E',
    'surfaceHover': '#343434',
    'surfacePressed': '#3E3E3E',

    # 边框
    'border': '#404040',
    'borderSubtle': '#333333',
    'borderStrong': '#858585',

    # 文本
    'textPrimary': '#F2F2F2',
    'textSecondary': '#C5C5C5',
    'textTertiary': '#A6A6A6',
    'textDisabled': '#797979',

    # 强调色
    'accent': '#60B6FF',
    'accentHover': '#80C5FF',
    'accentPressed': '#42A5F5',
    'onAccent': '#101820',

    # 选中、焦点与禁用
    'selection': '#153C58',
    'selectionHover': '#1B4C6C',
    'selectionInactive': '#353535',
    'focus': '#8ACBFF',
    'disabledBg': '#303030',

    # 语义色
    'danger': '#FF9991',
    'dangerBg': '#412523',
    'dangerFill': '#FF9991',
    'onDanger': '#27100E',
    'warn': '#FFD078',
    'warnBg': '#3B301D',
    'ok': '#79D99A',
    'okBg': '#193725',
    'info': '#8ACBFF',
    'infoBg': '#193449',

    # 图表色
    'chart': {
        'load': '#67B7FF',
        'average': '#F0F0F0',
        'pv': '#FFB457',
        'charge': '#47D5BC',
        'discharge': '#B49BFF',
        'anomaly': '#FF827A',
        'capacity': '#EE94C6',
        'grid': '#3B3B3B',
        'axis': '#C5C5C5',
    },
}


# ---------------------------------------------------------------------------
# 旧颜色 token 兼容层
# ---------------------------------------------------------------------------

_LEGACY_COLORS = {
    'bgBase': 'bg',
    'bgPanel': 'surface',
    'bgRaised': 'surfaceSubtle',
    'lineSubtle': 'borderSubtle',
    'lineStrong': 'border',
    'accentGlow': 'accentHover',
    'accentInk': 'onAccent',
    'success': 'ok',
    'warning': 'warn',
}

_SERIES_ORDER = (
    'load',
    'pv',
    'charge',
    'discharge',
    'anomaly',
    'capacity',
)


def _complete_palette(palette: dict) -> None:
    """补齐旧接口，使直接读取 LIGHT / DEEP 的代码也能继续工作。"""
    for legacy_name, token_name in _LEGACY_COLORS.items():
        palette[legacy_name] = palette[token_name]

    palette['series'] = [
        palette['chart'][key]
        for key in _SERIES_ORDER
    ]

    # QML 中的透明背景也统一通过 token 引用。
    palette['transparent'] = '#00000000'


_complete_palette(LIGHT)
_complete_palette(DEEP)


THEMES = {
    'light': LIGHT,
    'deep': DEEP,
}


# ---------------------------------------------------------------------------
# 旧版基础度量
# 以下 token 的名称和值保持不变，不受 compact 影响。
# ---------------------------------------------------------------------------

_FS = {
    'fs1': 10.5,
    'fs2': 12.5,
    'fs3': 14.5,
    'fs4': 16,
    'fs5': 18,
    'fs6': 22,
    'fs7': 28,
    'fs8': 34,
}

_SP = {
    'sp1': 4,
    'sp2': 8,
    'sp3': 12,
    'sp4': 16,
    'sp5': 24,
    'sp6': 32,
    'sp7': 48,
}

_RD = {
    'rad1': 4,
    'rad2': 8,
    'rad3': 12,
    'rad4': 16,
}

_DUR = {
    'dur1': 120,
    'dur2': 200,
    'dur3': 320,
    'dur4': 480,
}

_CTL = {
    'ctlXs': 26,
    'ctlSm2': 28,
    'ctlSm': 32,
    'ctlMd': 34,
    'ctlLg': 36,
    'ctlMin': 32,
}


# ---------------------------------------------------------------------------
# Fluent 字体阶梯
# 单位：逻辑像素，供 QML font.pixelSize 使用。
# ---------------------------------------------------------------------------

_FONT = {
    'fDisplay': 26,
    'fPageTitle': 20,
    'fDialogTitle': 18,
    'fSectionTitle': 15,
    'fBody': 14,
    'fBodyStrong': 14,
    'fControl': 13,
    'fTable': 13,
    'fTableHeader': 13,
    'fCaption': 12,
    'fMetric': 22,
    'fMono': 13,
    'fStatus': 12,
}


# ---------------------------------------------------------------------------
# Fluent 圆角
# ---------------------------------------------------------------------------

_RADIUS = {
    'radiusWork': 0,
    'radiusCtl': 2,
    'radiusMenu': 3,
    'radiusPanel': 4,
}


# ---------------------------------------------------------------------------
# Fluent 密度度量
# ---------------------------------------------------------------------------

_METRICS_STANDARD = {
    'controlHeight': 32,
    'primaryHeight': 36,
    'rowHeight': 32,
    'toolbarHeight': 44,
    'menuBarHeight': 30,
    'statusBarHeight': 26,
    'tabHeight': 38,
    'inputHeight': 32,
}

_METRICS_COMPACT = {
    'controlHeight': 28,
    'primaryHeight': 32,
    'rowHeight': 26,
    'toolbarHeight': 36,
    'menuBarHeight': 26,
    'statusBarHeight': 22,
    'tabHeight': 32,
    'inputHeight': 32,
}


# ---------------------------------------------------------------------------
# QML 公共入口
# ---------------------------------------------------------------------------

def theme_map(name='light', compact=False) -> dict:
    """返回可直接传递给 QQmlContext.setContextProperty 的主题字典。

    Args:
        name: 'light' 或 'deep'，未知名称回落到 'light'。
        compact: 是否启用紧凑密度。

    每次调用均返回独立字典，包括独立的 chart 和 series 容器。
    """
    palette = THEMES.get(name, LIGHT)
    compact = bool(compact)

    metrics = (
        _METRICS_COMPACT
        if compact
        else _METRICS_STANDARD
    )

    return {
        **palette,
        **_FS,
        **_SP,
        **_RD,
        **_DUR,
        **_CTL,
        **_FONT,
        **_RADIUS,
        **metrics,

        'compact': compact,
        'chart': dict(palette['chart']),
        'series': list(palette['series']),
    }
```

### 文件: pro/qml/LgBtn.qml

```qml
import QtQuick
import QtQuick.Controls

Button {
    id: b

    // 兼容既有调用方。
    property string variant: "secondary"
    property string size: "lg"

    // 默认跟随真实指针状态；设计展示页可覆盖此绑定以预览悬停态。
    property bool hoverActive: hovered

    readonly property bool isPrimary: variant === "primary"
    readonly property bool isGhost: variant === "ghost"
    readonly property bool isDanger: variant === "danger"

    readonly property bool isSmall: size === "sm" || size === "md"

    readonly property int preferredHeight: isSmall
                                          ? theme.ctlSm2
                                          : isPrimary
                                            ? theme.primaryHeight
                                            : theme.controlHeight

    hoverEnabled: true
    focusPolicy: Qt.StrongFocus

    implicitHeight: preferredHeight
    implicitWidth: Math.max(
        isGhost ? 0 : 64,
        Math.ceil(contentItem.implicitWidth) + leftPadding + rightPadding
    )

    leftPadding: isGhost ? 10 : 14
    rightPadding: isGhost ? 10 : 14
    topPadding: 0
    bottomPadding: 0

    leftInset: 0
    rightInset: 0
    topInset: 0
    bottomInset: 0

    font.pixelSize: theme.fControl
    font.weight: isPrimary ? Font.DemiBold : Font.Normal

    background: Rectangle {
        id: fill

        implicitHeight: b.preferredHeight

        radius: theme.radiusCtl

        color: {
            if (!b.enabled) {
                return b.isGhost
                    ? theme.transparent
                    : theme.disabledBg
            }

            if (b.isPrimary) {
                if (b.down)
                    return theme.accentPressed

                if (b.hoverActive)
                    return theme.accentHover

                return theme.accent
            }

            if (b.isDanger) {
                if (b.down || b.hoverActive)
                    return theme.dangerBg

                return theme.transparent
            }

            if (b.down)
                return theme.surfacePressed

            if (b.hoverActive)
                return theme.surfaceHover

            return b.isGhost
                ? theme.transparent
                : theme.surface
        }

        border.width: b.isPrimary || b.isGhost ? 0 : 1

        border.color: {
            if (b.isPrimary || b.isGhost)
                return theme.transparent

            if (!b.enabled)
                return theme.borderSubtle

            if (b.isDanger && b.down)
                return theme.danger

            return theme.border
        }

        Behavior on color {
            ColorAnimation {
                duration: theme.dur1
            }
        }

        Behavior on border.color {
            ColorAnimation {
                duration: theme.dur1
            }
        }

        // 外扩 2px，避免焦点框侵占按钮内部空间。
        Rectangle {
            anchors.fill: parent
            anchors.margins: -2

            visible: b.enabled && b.visualFocus

            radius: theme.radiusCtl + 2
            color: theme.transparent

            border.width: 2
            border.color: theme.focus
        }
    }

    contentItem: Text {
        text: b.text
        font: b.font

        color: {
            if (!b.enabled)
                return theme.textDisabled

            if (b.isPrimary)
                return theme.onAccent

            if (b.isDanger)
                return theme.danger

            return theme.textPrimary
        }

        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter

        textFormat: Text.PlainText
        wrapMode: Text.NoWrap
        elide: Text.ElideRight

        Behavior on color {
            ColorAnimation {
                duration: theme.dur1
            }
        }
    }

    HoverHandler {
        enabled: b.enabled
        cursorShape: Qt.PointingHandCursor
    }
}
```

### 文件: pro/qml/DesignGallery.qml

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window

ApplicationWindow {
    id: gallery

    visible: true

    title: "LoomGrid 设计系统 · DesignGallery"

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
                text: "色板"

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
                sample: "工作区概览",
                strong: true
            },
            {
                token: "fPageTitle",
                sample: "负荷数据分析",
                strong: true
            },
            {
                token: "fDialogTitle",
                sample: "导入数据",
                strong: true
            },
            {
                token: "fSectionTitle",
                sample: "处理参数",
                strong: true
            },
            {
                token: "fBody",
                sample: "选择需要处理的数据文件。",
                strong: false
            },
            {
                token: "fBodyStrong",
                sample: "已完成数据校验",
                strong: true
            },
            {
                token: "fControl",
                sample: "开始处理",
                strong: false
            },
            {
                token: "fTable",
                sample: "2026-01-01  08:00",
                strong: false
            },
            {
                token: "fTableHeader",
                sample: "平均负荷 (kW)",
                strong: true
            },
            {
                token: "fCaption",
                sample: "支持 CSV 和 XLSX 文件",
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
                sample: "就绪 · 共 96 条记录",
                strong: false
            }
        ]

        contentItem: ColumnLayout {
            spacing: typographyCard.theme.sp2

            RowLayout {
                Layout.fillWidth: true

                Label {
                    text: "字体阶梯"

                    font.pixelSize: typographyCard.theme.fSectionTitle
                    font.weight: Font.DemiBold

                    color: typographyCard.theme.textPrimary
                }

                Item {
                    Layout.fillWidth: true
                }

                Label {
                    text: "13 个文本角色"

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
                caption: "开始处理"
            },
            {
                variant: "secondary",
                caption: "选择文件"
            },
            {
                variant: "ghost",
                caption: "清空"
            },
            {
                variant: "danger",
                caption: "删除"
            }
        ]

        contentItem: ColumnLayout {
            spacing: controlsCard.theme.sp2

            RowLayout {
                Layout.fillWidth: true

                Label {
                    text: "按钮与输入控件"

                    font.pixelSize: controlsCard.theme.fSectionTitle
                    font.weight: Font.DemiBold

                    color: controlsCard.theme.textPrimary
                }

                Item {
                    Layout.fillWidth: true
                }

                Label {
                    text: "按 Tab 键检查焦点环"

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
                        "正常",
                        "悬停预览",
                        "禁用"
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

                    LgBtn {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: buttonRow.modelData.caption
                        variant: buttonRow.modelData.variant
                    }

                    LgBtn {
                        Layout.fillWidth: true
                        Layout.preferredWidth: 1

                        text: buttonRow.modelData.caption
                        variant: buttonRow.modelData.variant

                        hoverActive: true
                    }

                    LgBtn {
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

                    text: "输入框"

                    font.pixelSize: controlsCard.theme.fControl

                    color: controlsCard.theme.textSecondary
                }

                TextField {
                    id: exampleInput

                    Layout.fillWidth: true
                    Layout.minimumWidth: 120
                    Layout.preferredHeight: controlsCard.theme.inputHeight

                    placeholderText: "请输入项目名称"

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
                    id: exampleCheck

                    text: "自动校验"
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
                "时间",
                "负荷 (kW)",
                "光伏 (kW)",
                "校验状态"
            ],
            [
                "2026-01-01 08:00",
                "1,286.42",
                "128.60",
                "正常"
            ],
            [
                "2026-01-01 08:15",
                "1,342.18",
                "156.32",
                "待复核"
            ]
        ]

        contentItem: ColumnLayout {
            spacing: dataCard.theme.sp2

            RowLayout {
                Layout.fillWidth: true

                Label {
                    text: "页签与表格"

                    font.pixelSize: dataCard.theme.fSectionTitle
                    font.weight: Font.DemiBold

                    color: dataCard.theme.textPrimary
                }

                Item {
                    Layout.fillWidth: true
                }

                Label {
                    text: "2 条示例记录"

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
                        "数据预览",
                        "统计摘要",
                        "异常记录"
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
                title: "信息",
                description: "已载入示例数据",
                ink: theme.info,
                fill: theme.infoBg
            },
            {
                title: "成功",
                description: "数据校验已完成",
                ink: theme.ok,
                fill: theme.okBg
            },
            {
                title: "警告",
                description: "存在 2 条待复核记录",
                ink: theme.warn,
                fill: theme.warnBg
            },
            {
                title: "错误",
                description: "无法读取源文件",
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
                        text: "设计系统"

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
                                ? "深色主题"
                                : "浅色主题"

                            font.pixelSize: page.theme.fControl

                            color: page.theme.textSecondary
                        }
                    }

                    Label {
                        text: page.theme.compact
                            ? "紧凑密度"
                            : "标准密度"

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
                    text: "就绪"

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

                    text: "DesignGallery · 设计系统预览"

                    font.pixelSize: page.theme.fStatus

                    color: page.theme.textSecondary

                    elide: Text.ElideRight
                }

                Label {
                    text: "控件 " + page.theme.controlHeight
                          + " px  /  行高 " + page.theme.rowHeight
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
```

### 变更要点 / 兼容说明

- 默认主题改为 `light`，深色保留 `deep` 名称，未知主题回落至浅色。
- 所有指定色值逐项采用新规范，旧颜色别名完整保留，`bgRaised` 映射至 `surfaceSubtle`。
- 旧 `fs`、`sp`、`rad`、`dur`、`ctl` 数值不变；紧凑模式仅切换新增语义度量。
- 图表支持 `theme.chart.load` 等语义键，原 `theme.series` 保留六色有序列表。
- `LgBtn` 保留原有 API，`sm/md` 固定 28，`lg` 根据按钮角色及密度取高度；移除缩放动画。
- 新增 `hoverActive` 展示属性，默认绑定真实悬停状态，供 Gallery 静态截图预览。
- Gallery 支持外部主题注入、系统调色板 fallback、窄窗口重排及垂直滚动；正式色板截图应注入 `theme_map()`。
- 未引入额外依赖，未涉及其他文件；当前未实际运行 PySide6 加载测试或截图验收。