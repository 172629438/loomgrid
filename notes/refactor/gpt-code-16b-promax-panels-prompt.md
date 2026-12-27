# LoomGrid UI 重构 · 批 10b：Pro Max 预览的三个页签面板

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
上一批（16a）已重写 `PreviewDialog.qml` 与 `PreviewChart.qml`（新 Fluent）。现在把预览页签的
**三个面板**也换新：`PreviewCurvePanel.qml`、`PreviewDataPanel.qml`、`PreviewOutputPanel.qml`（完整文件）。

## 设计规范（C12 全文）


## C12. 图 15：Pro Max 曲线预览

这张图是本次重构中优先级最高的复杂窗口之一。

### ① 当前问题

1. 当前约 800 px 宽度下，左侧导航和设置占据接近一半界面，图表只剩很小的预览图。
2. 上一组、下一组、编号、重新映射、专注模式、缩放、交互、分析等按钮被拆成多排，工具优先级混乱。
3. 曲线设置过长且不分层，顶部又常驻策略管理，用户无法集中看曲线。

### ② 新布局：以图表为中心的分析工作台

推荐客户区：**1440×900**

```text
┌────────────────────────────────────────────────────────────────────────────┐
│ 1 字段映射        2 曲线预览        3 生成确认        4 生成               │
├────────────────────────────────────────────────────────────────────────────┤
│ A厂电表 · 2026-07        上一组   1 / 24   下一组     专业分析   专注模式 │
├──────────────────┬───────────────────────────────────────┬─────────────────┤
│ 分组  24         │                                       │ 预览设置     ×  │
│ [搜索...]        │ 适应窗口    − 100% ＋   网格   交互  … │                 │
│                  │                                       │ 数据 曲线 策略 输出│
│ A厂电表          │                                       │      ━━━        │
│  2026-06         │                                       │                 │
│  2026-07         │                                       │ 数据精度        │
│                  │            主图表画布                  │ 当前 15 分钟    │
│ B厂电表          │                                       │ [保持原精度 ▾]  │
│  2026-06         │                                       │                 │
│  2026-07         │                                       │ 曲线显示        │
│                  │                                       │ ☑ 每日曲线      │
│                  │                                       │ ☑ 平均曲线      │
│                  │                                       │ □ 最大需量      │
│                  │                                       │ □ 标记异常值    │
│                  ├───────────────────────────────────────┤                 │
│                  │ 数据摘要    日期状态    数据质量       │ ▸ 算法拟合      │
│                  │ 31 天 · 96 点/天 · 0–2095 kW          │ ▸ 曲线融合      │
│                  │                                       │ ▸ 数据清洗      │
├──────────────────┴───────────────────────────────────────┴─────────────────┤
│ 已勾选 24 组    输出目录...      恢复默认          上一步  取消  [下一步] │
└────────────────────────────────────────────────────────────────────────────┘
```

### ③ 关键尺寸

| 区域 | 尺寸 |
|---|---:|
| 左侧数据导航 | 224–264 |
| 右侧设置区 | 296–336 |
| 中间图表 | 优先保证 620 以上 |
| 图表工具条 | 40 |
| 日期与摘要 | 96–144，可折叠 |
| 顶部对象操作栏 | 44 |
| 底部操作栏 | 56 |

### 响应式规则是强制要求

| 窗口宽度 | 布局 |
|---|---|
| ≥1320 | 左数据 + 中图表 + 右设置 |
| 1080–1319 | 左数据 + 图表，设置按需展开，可替换左栏 |
| 900–1079 | 图表为主，一次只展开一个辅助面板 |
| <900 | 数据、设置通过临时侧栏打开，默认全宽图表 |

在当前图 15 的约 798 px 宽度下，正确结构应该是：

```text
┌──────────────────────────────────────────────┐
│ A厂电表 · 2026-07        1/24     分析    …   │
├──────────────────────────────────────────────┤
│ 数据    设置     上一组  下一组    适应窗口   │
├──────────────────────────────────────────────┤
│                                              │
│                                              │
│              全宽负荷曲线图                  │
│                                              │
│                                              │
├──────────────────────────────────────────────┤
│ ▸ 日期状态     已选择 1 组                   │
├──────────────────────────────────────────────┤
│ 上一步                  取消       [下一步]  │
└──────────────────────────────────────────────┘
```

不是把原来 1400 宽的三栏界面强行压进 800 宽。

### 曲线设置重新分组

#### 数据

```text
数据精度
  当前：15 分钟
  重采样方式
  应用

数据范围
  当前分组
  重新映射

数据清洗
  启用数据清洗
  原有异常日规则及参数
```

#### 曲线

```text
曲线显示
  每日曲线
  平均曲线
  最大需量
  标记异常值

算法拟合
  启用拟合
  拟合方法
  替代原始日线
  显示各簇独立曲线
  自动选择聚类数

曲线融合
  融合方式
  选择文件并融合
  已有 A/B 相关功能
```

#### 策略

```text
时段显示
充放策略选择
管理时段策略...
其他原有策略参数
```

策略管理只在此页或依赖策略的对应分析区域出现。

#### 输出

```text
输出目录
文件命名
脱敏生成
其他原有输出配置
```

### ④ 状态设计

- **加载中：** 保留上一张图，轻量提示正在更新，避免整个图表闪白。
- **重采样：** 显示当前精度与目标精度。
- **拟合中：** 仅锁定拟合相关控件，避免用户重复提交。
- **融合失败：** 在融合分组中提示问题，不阻塞其他曲线设置。
- **缓存完成：** 状态栏显示 `已缓存 24/24`。
- **专注模式：** 隐藏两侧面板和底部辅助详情，保留图表工具条和退出入口。

### ⑤ 功能归位

| 当前按钮 | 新位置 |
|---|---|
| 专业分析 | 顶部对象操作栏 |
| 充放电策略管理 | 设置 → 策略 |
| 上一组、下一组、跳转编号 | 顶部对象操作栏 |
| 重新映射 | 数据菜单 |
| 专注模式 | 顶部对象操作栏 |
| 网格视图 | 图表工具条 |
| 适应窗口、缩放 | 图表工具条 |
| 交互模式 | 图表工具条 |
| 分析当前 | 分析菜单 |
| 脱敏生成 | 输出页及生成菜单 |
| 恢复默认 | 设置面板底部或底部辅助操作 |
| 数据、曲线、策略、输出 | 右侧设置页签 |

删除面向开发者的：

```text
融合文件映射与 A/B 视图将在后续接入。
```

尚未实现的能力不能以可用按钮误导用户。已有可用功能保留；未接入部分可明确禁用并通过 Tooltip 说明，或仅在开发版本中显示。

---


---

## 已落地的 theme token（新 PreviewDialog 就是按这套写的）

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- **不要用 ▾ ◂ ▸ ◀ ▶ ▴ 这类字形（当前字体会变方块）**。

## 现有源码（要被你重写的 3 个文件全文）



### pro_max/qml/PreviewCurvePanel.qml（721 行）

```qml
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
            title: "曲线融合"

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
            title: "曲线显示"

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

```


### pro_max/qml/PreviewDataPanel.qml（360 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v

    ColumnLayout {
        anchors.fill: parent
        spacing: 8

        RowLayout {
            Layout.fillWidth: true

            TextField {
                id: search

                Layout.fillWidth: true
                Layout.minimumWidth: 100

                placeholderText: "搜索表号或月份…"

                onTextEdited: root.b.filterTree(text)
            }

            ComboBox {
                id: sort

                model: ["按表号", "按月份"]

                Layout.preferredWidth: 105

                onActivated: root.b.sortTree(currentText)
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Label {
                Layout.fillWidth: true

                text: "分组"
                color: root.ui.muted
                font.bold: true
            }

            Label {
                Layout.preferredWidth: 105

                text: "状态"
                color: root.ui.muted
                font.bold: true
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 100

            color: root.ui.bg

            radius: root.ui.radius
            border.color: root.ui.borderColor

            ListView {
                id: tree

                anchors.fill: parent
                anchors.margins: 4

                clip: true
                reuseItems: true

                model: root.b.treeModel

                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: ScrollBar {}

                delegate: Rectangle {
                    id: row

                    required property var node

                    readonly property bool isAsset:
                        node.kind === "asset"

                    readonly property bool current:
                        !isAsset
                        && node.groupIndex === root.v.current

                    width: ListView.view.width
                    height: 37

                    radius: 5

                    color: current
                           ? Qt.alpha(root.ui.accent, 0.16)
                           : isAsset
                             ? root.ui.raised
                             : "transparent"

                    RowLayout {
                        anchors.fill: parent
                        anchors.rightMargin: 5

                        spacing: 2

                        ToolButton {
                            implicitHeight: theme.ctlMd
                            Layout.preferredWidth: 24

                            text: row.isAsset
                                  ? (row.node.expanded ? "▾" : "▸")
                                  : ""

                            enabled: row.isAsset

                            onClicked: root.b.toggleAsset(
                                row.node.asset
                            )
                        }

                        CheckBox {
                            implicitHeight: theme.ctlSm
                            id: check

                            Layout.preferredWidth: 30

                            enabled: row.node.checkable

                            tristate: row.isAsset

                            checkState: row.node.checkState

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
                                    // 勾选只改变选中状态，不跳转（walkthrough #25，GPT A2-6）
                                }
                            }
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.minimumWidth: 30

                            text: row.node.label

                            font.bold: row.isAsset || row.current

                            color: row.node.checkable
                                   ? root.ui.fg
                                   : root.ui.muted

                            elide: Text.ElideMiddle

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
                            Layout.preferredWidth: 105

                            text: row.node.status

                            color: text.indexOf("错误") === 0
                                   ? root.ui.danger
                                   : text === "已就绪"
                                     ? root.ui.accent
                                     : root.ui.muted

                            elide: Text.ElideRight
                            font.pixelSize: root.ui.bodySize - 1

                            HoverHandler {
                                id: statusHover
                            }

                            ToolTip.visible: statusHover.hovered

                            ToolTip.text: row.node.checkable
                                          ? row.node.status
                                          : "该分组无有效数据，无法勾选"

                            TapHandler {
                                onTapped: {
                                    if (!row.isAsset)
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

        GridLayout {
            Layout.fillWidth: true

            columns: 3
            columnSpacing: 5
            rowSpacing: 5

            Button {
                implicitHeight: theme.ctlMd
                text: "全选"
                Layout.fillWidth: true
                onClicked: root.b.selectAll(true)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "全不选"
                Layout.fillWidth: true
                onClicked: root.b.selectAll(false)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "恢复勾选"
                Layout.fillWidth: true
                onClicked: root.b.undoSelection()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "重做"
                Layout.fillWidth: true
                onClicked: root.b.redoSelection()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "按表号"
                Layout.fillWidth: true

                onClicked: root.dialogs.selectAssets()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "扫描摘要"
                Layout.fillWidth: true

                onClicked: root.b.showScanSummary()
            }
        }

        Label {
            Layout.fillWidth: true
            visible: (root.v.filterText || "").length > 0
            text: "全选 / 全不选 含筛选隐藏的分组"
            color: root.ui.muted
            wrapMode: Text.Wrap
        }

        Label {
            Layout.fillWidth: true

            text: root.b.cacheProgress

            font.bold: true
            color: root.ui.accent

            wrapMode: Text.Wrap
        }

        Label {
            Layout.fillWidth: true

            visible: (root.v.count || 0) > 20

            text: "正在后台加载缩略图，浏览可能会延迟…"

            color: root.ui.muted
            wrapMode: Text.Wrap
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(
                175,
                info.implicitHeight + 12
            )

            clip: true

            Label {
                id: info

                width: parent.width

                text: root.v.info || ""

                color: root.ui.fg
                font.pixelSize: root.ui.bodySize

                wrapMode: Text.Wrap
                textFormat: Text.PlainText
            }
        }
    }

    Connections {
        target: root.b

        function onLocateRow(position) {
            if (position >= 0)
                tree.positionViewAtIndex(
                    position,
                    ListView.Contain
                )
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


### pro_max/qml/PreviewOutputPanel.qml（405 行）

```qml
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

    clip: true

    contentWidth: availableWidth

    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

    component TemplateEditor: ColumnLayout {
        id: editor

        required property string field
        required property string caption

        Layout.fillWidth: true

        Label {
            text: editor.caption
            color: root.ui.fg
            font.bold: true
        }

        TextField {
            id: input

            Layout.fillWidth: true
            Layout.minimumWidth: 80

            selectByMouse: true

            text: root.f[editor.field] || ""

            onTextEdited: root.b.setField(
                editor.field,
                text
            )
        }

        RowLayout {
            Layout.fillWidth: true

            Button {
                implicitHeight: theme.ctlMd
                Layout.fillWidth: true
                text: "表号-年月"

                onClicked: root.b.setField(
                    editor.field,
                    "{table_no}_{year_month}_负荷曲线"
                )
            }

            Button {
                implicitHeight: theme.ctlMd
                Layout.fillWidth: true
                text: "年月"

                onClicked: root.b.setField(
                    editor.field,
                    "{year_month}_负荷曲线"
                )
            }
        }
    }

    ColumnLayout {
        width: root.availableWidth
        spacing: 10

        GroupBox {
            title: "参数模板"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                ComboBox {
                    id: templates

                    Layout.fillWidth: true

                    model: root.b.templates

                    displayText: currentText || "选择参数模板…"

                    onActivated: {
                        if (currentText)
                            root.b.loadTemplate(currentText)
                    }
                }

                GridLayout {
                    columns: 2

                    Layout.fillWidth: true

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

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

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "预览模板"

                        enabled: Boolean(templates.currentText)

                        onClicked: root.b.previewTemplate(
                            templates.currentText
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "导入模板…"

                        onClicked: root.dialogs.importTemplate()
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "导出模板…"

                        enabled: Boolean(templates.currentText)

                        onClicked: root.dialogs.saveTemplateFile(
                            templates.currentText
                        )
                    }
                }
            }
        }

        GroupBox {
            title: "输出目录"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                TextField {
                    id: output

                    Layout.fillWidth: true

                    text: root.f.output_dir || ""

                    readOnly: true
                    selectByMouse: true

                    ToolTip.visible: hovered
                    ToolTip.text: text
                }

                RowLayout {
                    Layout.fillWidth: true

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "浏览"

                        onClicked: root.dialogs.chooseFolder()
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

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

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "打开"

                        onClicked: root.b.openOutputDir()
                    }
                }

                ComboBox {
                    Layout.fillWidth: true

                    visible: root.b.recentDirs.length > 0

                    model: root.b.recentDirs

                    currentIndex: -1

                    displayText:
                        currentIndex < 0
                        ? "最近使用的输出目录…"
                        : currentText

                    onActivated: root.b.setOutputDir(
                        currentText
                    )
                }

                CheckBox {
                    implicitHeight: theme.ctlSm
                    Layout.fillWidth: true

                    text: "按表号创建子文件夹"

                    checked: Boolean(root.f.classify_by_asset)

                    onToggled: {
                        if (
                            checked
                            !== Boolean(root.f.classify_by_asset)
                        ) {
                            root.b.setField(
                                "classify_by_asset",
                                checked
                            )
                        }
                    }
                }
            }
        }

        GroupBox {
            title: "图表标题"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                TemplateEditor {
                    field: "title_template"
                    caption: "图表标题模板"
                }

                Label {
                    Layout.fillWidth: true

                    text: root.v.titlePreview || ""

                    color: root.ui.muted

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText
                }
            }
        }

        GroupBox {
            title: "文件命名"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                TemplateEditor {
                    field: "filename_template"
                    caption: "输出文件名模板"
                }

                Label {
                    Layout.fillWidth: true

                    visible: Boolean(root.v.filenameWarning)

                    text: root.v.filenameWarning || ""

                    color: root.ui.danger
                    font.bold: true
                    wrapMode: Text.Wrap
                }
            }
        }

        GroupBox {
            title: "导出当前分组"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                Button {
                    implicitHeight: theme.ctlMd
                    Layout.fillWidth: true

                    text: "导出中间宽表（检查数据透视）"

                    enabled: !root.b.busy

                    onClicked: root.b.exportMidwide()
                }

                GridLayout {
                    Layout.fillWidth: true
                    columns: 2

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "PNG 图片"

                        enabled: Boolean(root.b.imageUrl)
                                 && !root.b.busy

                        onClicked: root.dialogs.saveChart(
                            "png"
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "CSV 数据"

                        enabled: !root.b.busy

                        onClicked: root.dialogs.saveChart(
                            "csv"
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "SVG 矢量图"

                        enabled: root.b.capabilities.vector
                                 && !root.b.busy

                        onClicked: root.dialogs.saveChart(
                            "svg"
                        )
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "PDF 矢量图"

                        enabled: root.b.capabilities.vector
                                 && !root.b.busy

                        onClicked: root.dialogs.saveChart(
                            "pdf"
                        )
                    }
                }
            }
        }

        Item {
            Layout.preferredHeight: 8
        }
    }
}

```



---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. 三个文件都是 `required property var ui` + `required property var dialogs`；保留 `readonly property var b: ui.b` 等现有定义：
   - PreviewCurvePanel：`ui`（`b v f caps fitSpec availableWidth`）——现有 `b.` 调用：`active applyPrecision busy capabilities executeCleaning installHoliday invoke setField`
   - PreviewDataPanel：`b.` 调用：`active cacheProgress checkAsset checkGroup filterTree navigate redoSelection selectAll showScanSummary sortTree toggleAsset treeModel undoSelection`；`dialogs.selectAssets`
   - PreviewOutputPanel：`b.` 调用：`busy capabilities createFolder exportMidwide imageUrl loadTemplate openOutputDir previewTemplate recentDirs saveTemplate setField setOutputDir templates`；`dialogs.askText chooseFolder importTemplate saveChart saveTemplateFile`
2. **不许编造 b / dialogs 接口**——用到的就是上面这些。
3. **按钮/文案保持**（sweep / 截图脚本按文字找）：现有文字都保留（如「应用精度」「清理」「安装节假日」「全选」「反选」「撤销」「重做」「选择文件」…以原文为准）。
4. 功能全保留；只改视觉与布局。
5. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里。**不得使用 ▾ ◂ ▸ ◀ ▶ ▴**。
6. C12 的方向：参数分组、可收起、更克制（少色块、多留白，用 Fluent 的 border/字重层级）。

## 输出格式

每个文件：一行 `### 文件: <path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤12 行「改了什么 / 接口保持」。
