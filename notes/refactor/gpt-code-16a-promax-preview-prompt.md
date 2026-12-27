# LoomGrid UI 重构 · 批 10a：Pro Max 预览窗（PreviewDialog + PreviewChart）

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
设计系统、Pro Max 主窗/映射/确认/欢迎层/专业分析都已按《LoomGrid Fluent Workspace 1.0》重构完。
现在开始做设计规范 **C12（Pro Max 预览）** 的第一半：`PreviewDialog.qml` 与 `PreviewChart.qml`（完整文件）。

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

## 已落地的 theme token

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- 旧名仍在（`bgBase bgPanel bgRaised lineSubtle accent accentInk fs3 ctlMd ctlSm rad2` …）。

## 现有源码（要被你重写的 2 个文件全文）



### pro_max/qml/PreviewDialog.qml（594 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import QtCore
import "strategy" as Strategy

ApplicationWindow {
    id: root

    required property var host

    readonly property var b: host.preview
    readonly property var v: b.view
    readonly property var f: v.form || ({})

    // 2026-12-26 UI 审查：原写的 theme.bg / theme.bgCard / theme.bgSoft / theme.text /
    // theme.line / theme.radM / theme.fsBody 都不在 lgui.theme.theme_map 里（代码的 token 名
    // 是 bgBase / bgPanel / bgRaised / textPrimary / textSecondary / lineSubtle / rad2 / fs3）→
    // 全部落到 palette.* 兜底 → 预览窗口永远是系统默认亮色（深色主题下白底黑字，主题没生效）。
    readonly property color bg:
        theme.bgBase || palette.window

    readonly property color surface:
        theme.bgPanel || palette.base

    readonly property color raised:
        theme.bgRaised || palette.alternateBase

    readonly property color fg:
        theme.textPrimary || palette.text

    readonly property color muted:
        theme.textSecondary || palette.mid

    readonly property color accent:
        theme.accent || palette.highlight

    readonly property color borderColor:
        theme.lineSubtle || palette.mid

    readonly property color danger:
        theme.danger || "#C0392B"

    readonly property int radius:
        theme.rad2 || 8

    readonly property int bodySize:
        theme.fs3 || 13

    // 2026-12-26 GPT 看图：预览窗里还残留浅色 Basic 控件（ComboBox/TextField 默认配色）。
    // 把 palette 接到主题色（Pro 的 PreviewDialog 早就有这十条，Pro Max 漏了）。
    palette.window: bg
    palette.windowText: fg
    palette.base: surface
    palette.text: fg
    palette.button: raised
    palette.buttonText: fg
    palette.highlight: accent
    palette.highlightedText: theme.accentInk || "#1A1408"
    palette.placeholderText: muted
    palette.mid: borderColor

    property bool compact: false
    property bool gridMode: false
    property bool programmaticClose: false

    property int currentTab: 0

    visible: false
    width: 1400
    height: 900
    minimumWidth: 1000
    minimumHeight: 560

    color: bg

    modality: Qt.WindowModal

    flags: Qt.Window
           | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint
           | Qt.WindowMinMaxButtonsHint
           | Qt.WindowCloseButtonHint

    title: "负荷曲线预览与设置"

    Settings {
        id: saved
        category: "ProMaxPreview"

        property real splitRatio: 0.34
    }

    function showPreview() {
        if (!b.active)
            return

        compact = false
        gridMode = false
        currentTab = 0

        programmaticClose = false

        showMaximized()
        raise()
        requestActivate()

        Qt.callLater(function() {
            sidebar.SplitView.preferredWidth =
                Math.max(365, split.width * saved.splitRatio)
        })
    }

    function closeFromBridge() {
        if (split.width > 0 && !compact) {
            saved.splitRatio = Math.max(
                0.24,
                Math.min(0.60, sidebar.width / split.width)
            )
        }

        programmaticClose = true
        popups.dismissAll()
        hide()
        programmaticClose = false
    }

    function setHighlight(index) {
        const modes = [
            "none", "weekend", "holiday", "grouped"
        ]

        if (index >= 2 && !b.capabilities.holiday)
            return

        b.setField("highlight_mode", modes[index])
    }

    function requestCancel() {
        if (b.active)
            b.reject()
    }

    function switchGrid(enabled) {
        gridMode = enabled
        b.setGridMode(enabled)
    }

    onClosing: function(close) {
        // !visible：Qt 的 Quit 广播会 close() 每个还持平台句柄的顶层窗口，
        // 隐藏的窗口不能再把整个 Quit ignore 掉。
        if (programmaticClose || !b.active || !visible) {
            close.accepted = true
            return
        }

        close.accepted = false
        requestCancel()
    }

    Connections {
        target: root.host

        function onDialogRequested(token, kind, payload) {
            if (kind === "preview" && root.b.active)
                root.showPreview()
        }
    }

    Connections {
        target: root.b

        function onFinished() {
            root.closeFromBridge()
        }
    }

    Shortcut {
        sequence: "Escape"
        enabled: root.visible && !popups.modalOpen

        onActivated: root.requestCancel()
    }

    Shortcut {
        sequence: "Ctrl+1"
        enabled: root.visible && !popups.modalOpen
        onActivated: root.setHighlight(0)
    }

    Shortcut {
        sequence: "Ctrl+2"
        enabled: root.visible && !popups.modalOpen
        onActivated: root.setHighlight(1)
    }

    Shortcut {
        sequence: "Ctrl+3"
        enabled: root.visible && !popups.modalOpen
        onActivated: root.setHighlight(2)
    }

    Shortcut {
        sequence: "Ctrl+4"
        enabled: root.visible && !popups.modalOpen
        onActivated: root.setHighlight(3)
    }

    Shortcut {
        sequence: "Left"

        enabled: root.visible
                 && !popups.modalOpen
                 && !root.b.busy
                 && !root.editingText()

        onActivated: root.b.move(-1)
    }

    Shortcut {
        sequence: "Right"

        enabled: root.visible
                 && !popups.modalOpen
                 && !root.b.busy
                 && !root.editingText()

        onActivated: root.b.move(1)
    }

    function editingText() {
        const item = root.activeFocusItem

        return item
               && (
                   item instanceof TextInput
                   || item instanceof TextEdit
               )
    }

    header: ToolBar {
        background: Rectangle {
            color: root.surface
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14

            spacing: 8

            Label {
                text: "负荷曲线预览"
                color: root.fg
                font.bold: true
                font.pixelSize: root.bodySize + 3
            }

            Label {
                text: root.v.asset
                      ? root.v.asset + "  ·  " + root.v.month
                      : ""

                color: root.muted

                Layout.fillWidth: true

                elide: Text.ElideMiddle
            }

            Label {
                text: root.b.cacheProgress
                color: root.accent
                font.pixelSize: root.bodySize
            }

            BusyIndicator {
                running: root.b.busy
                visible: running

                Layout.preferredWidth: 24
                Layout.preferredHeight: 24
            }

            // B8-05：专业分析入口（Ultra ProfessionalWindow）
            Button {
                implicitHeight: theme.ctlMd
                text: "专业分析"
                enabled: root.b.active

                onClicked: profMenu.open()

                Menu {
                    id: profMenu
                    y: parent.height

                    MenuItem {
                        text: "模式 A · 需量管理"
                        onTriggered: root.b.openProfessional("A")
                    }

                    MenuItem {
                        text: "模式 B · 纯光伏消纳"
                        onTriggered: root.b.openProfessional("B")
                    }

                    MenuItem {
                        text: "模式 C · 光伏 + 峰谷"
                        onTriggered: root.b.openProfessional("C")
                    }
                }
            }

            Strategy.StrategyButton {
                text: "充放电策略管理"
                skin: root.host.skin
                onClicked: strategyManager.openManager()
            }
        }
    }

    SplitView {
        id: split

        anchors.fill: parent
        anchors.margins: 8

        orientation: Qt.Horizontal

        handle: Rectangle {
            implicitWidth: 6

            color: SplitHandle.hovered
                   ? root.accent
                   : root.borderColor
        }

        Rectangle {
            id: sidebar

            visible: !root.compact

            SplitView.minimumWidth: 365
            SplitView.preferredWidth: 455
            SplitView.maximumWidth: Math.max(
                365, split.width * 0.60
            )

            color: root.surface

            radius: root.radius

            border.color: root.borderColor

            RowLayout {
                anchors.fill: parent
                spacing: 0

                Rectangle {
                    Layout.preferredWidth: 62
                    Layout.fillHeight: true

                    color: root.raised
                    radius: root.radius

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 5

                        spacing: 5

                        Repeater {
                            model: [
                                {
                                    icon: "",
                                    label: "数据",
                                    tip: "数据分组与导航"
                                },
                                {
                                    icon: "",
                                    label: "曲线",
                                    tip: "曲线显示与数据处理"
                                },
                                {
                                    icon: "",
                                    label: "策略",
                                    tip: "省份策略与倍率"
                                },
                                {
                                    icon: "",
                                    label: "输出",
                                    tip: "模板、输出与导出"
                                }
                            ]

                            delegate: Button {
                                id: tabBtn
                                required property int index
                                required property var modelData

                                Layout.fillWidth: true
                                Layout.preferredHeight: 66

                                text: modelData.icon
                                      + "\n"
                                      + modelData.label

                                highlighted: root.currentTab === index

                                // 2026-12-26 GPT 看图：选中的页签反而比未选中还暗（Basic 的 highlighted 只管一点点）。
                                // 改成显式：选中 = accent 底 + accentInk 字；未选 = raised 底 + muted 字。
                                background: Rectangle {
                                    radius: 8
                                    color: tabBtn.highlighted ? root.accent : root.raised
                                    border.width: 1
                                    border.color: tabBtn.highlighted ? root.accent : root.borderColor
                                }

                                contentItem: Text {
                                    text: tabBtn.text
                                    font.pixelSize: 12
                                    font.bold: tabBtn.highlighted
                                    color: tabBtn.highlighted
                                           ? (theme.accentInk || "#1A1408")
                                           : root.muted
                                    horizontalAlignment: Text.AlignHCenter
                                    verticalAlignment: Text.AlignVCenter
                                }

                                ToolTip.visible: hovered
                                ToolTip.text: modelData.tip

                                onClicked: root.currentTab = index
                            }
                        }

                        Item {
                            Layout.fillHeight: true
                        }
                    }
                }

                StackLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    Layout.margins: 10

                    currentIndex: root.currentTab

                    PreviewDataPanel {
                        ui: root
                        dialogs: popups
                    }

                    PreviewCurvePanel {
                        ui: root
                        dialogs: popups
                    }

                    PreviewStrategyPanel {
                        ui: root
                        dialogs: popups
                    }

                    PreviewOutputPanel {
                        ui: root
                        dialogs: popups
                    }
                }
            }
        }

        PreviewChart {
            id: chart

            ui: root
            dialogs: popups

            SplitView.fillWidth: true
            SplitView.minimumWidth: 420
        }
    }

    footer: ToolBar {
        background: Rectangle {
            color: root.surface
        }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14

            spacing: 10

            Label {
                text: "已勾选 "
                      + (root.v.selectedCount || 0)
                      + " / "
                      + (root.v.validCount || 0)
                      + " 组"

                color: root.accent
                font.bold: true
            }

            Label {
                text: "图表区：滚轮切换分组　Ctrl+滚轮缩放"

                color: root.muted
                font.pixelSize: Math.max(10, root.bodySize - 2)
            }

            Label {
                Layout.fillWidth: true

                text: root.b.busy
                      ? "正在处理，请稍候…"
                      : (root.f.output_dir || "")

                color: root.muted
                elide: Text.ElideMiddle
            }

            Button {
                text: "恢复默认"
                implicitHeight: theme.ctlMd

                enabled: root.b.active && !root.b.busy

                onClicked: popups.confirm(
                    "恢复默认",
                    "恢复倍率、容量设置、标题和初始输出目录？",
                    function() {
                        root.b.resetDefaults()
                    }
                )
            }

            Button {
                text: "取消"
                implicitHeight: theme.ctlMd

                enabled: root.b.active

                onClicked: root.requestCancel()
            }

            Button {
                text: "生成图表"
                implicitHeight: theme.ctlMd

                highlighted: true

                enabled: root.b.active
                         && !root.b.busy
                         && (root.v.selectedCount || 0) > 0

                onClicked: root.b.finish()
            }
        }
    }

    PreviewPopups {
        id: popups
        ui: root
    }

    ProfessionalWindow {
        id: professionalWindow
        bridge: root.b.professional
        skin: root.host.skin
    }

    Strategy.StrategyManager {
        id: strategyManager
        api: strategyApi
        skin: root.host.skin
        transientParent: root
    }

    // C1：capabilities.strategyManager——invoke("strategy") 发信号 → 打开策略管理器
    Connections {
        target: root.b

        function onStrategyManagerRequested() {
            strategyManager.openManager()
        }
    }
}

```


### pro_max/qml/PreviewChart.qml（672 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root

    required property var ui
    required property var dialogs

    readonly property var b: ui.b
    readonly property var v: ui.v

    property real zoomLevel: 1.0

    color: ui.surface
    radius: ui.radius
    border.color: ui.borderColor

    function fit() {
        zoomLevel = 1.0

        viewport.contentX = 0
        viewport.contentY = 0
    }

    function zoom(factor) {
        const next = zoomLevel * factor

        if (next < 0.1 || next > 10)
            return

        const cx = viewport.contentX + viewport.width / 2
        const cy = viewport.contentY + viewport.height / 2

        const rx = cx / Math.max(1, viewport.contentWidth)
        const ry = cy / Math.max(1, viewport.contentHeight)

        zoomLevel = next

        Qt.callLater(function() {
            viewport.contentX = Math.max(
                0,
                Math.min(
                    viewport.contentWidth - viewport.width,
                    rx * viewport.contentWidth - viewport.width / 2
                )
            )

            viewport.contentY = Math.max(
                0,
                Math.min(
                    viewport.contentHeight - viewport.height,
                    ry * viewport.contentHeight - viewport.height / 2
                )
            )
        })
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 8

        spacing: 6

        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight

            spacing: 5

            Button {
                implicitHeight: theme.ctlMd
                text: "◀"

                enabled: (root.v.current || 0) > 0
                         && !root.b.busy

                onClicked: root.b.move(-1)
            }

            Label {
                width: 96
                height: previousSize.height

                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter

                text: ((root.v.current || 0) + 1)
                      + " / " + (root.v.count || 0)

                color: root.ui.fg

                font.bold: true
            }

            Button {
                implicitHeight: theme.ctlMd
                id: previousSize

                text: "▶"

                enabled: (root.v.current || 0)
                         < (root.v.count || 0) - 1
                         && !root.b.busy

                onClicked: root.b.move(1)
            }

            SpinBox {
                id: jump

                width: 110

                editable: true

                from: 1
                to: Math.max(1, root.v.count || 1)

                value: (root.v.current || 0) + 1

                enabled: !root.b.busy

                ToolTip.visible: hovered
                ToolTip.text: "输入组号直接跳转"

                onValueModified: root.b.navigate(value - 1)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "重配映射"

                enabled: !root.b.busy

                onClicked: root.dialogs.confirm(
                    "重新配置映射",
                    "将关闭当前预览并重新开始文件映射，继续？",
                    function() {
                        root.b.remap()
                    }
                )
            }

            Button {
                implicitHeight: theme.ctlMd
                text: root.ui.compact
                      ? "展开面板"
                      : "专注模式"

                highlighted: root.ui.compact

                onClicked: root.ui.compact =
                    !root.ui.compact
            }

            Button {
                implicitHeight: theme.ctlMd
                text: root.ui.gridMode
                      ? "单张视图"
                      : "网格视图"

                highlighted: root.ui.gridMode

                onClicked: root.ui.switchGrid(
                    !root.ui.gridMode
                )
            }
        }

        Flow {
            Layout.fillWidth: true
            Layout.preferredHeight: implicitHeight

            spacing: 5

            Button {
                implicitHeight: theme.ctlMd
                text: "适应窗口"

                enabled: !root.ui.gridMode

                onClicked: root.fit()
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "＋"

                enabled: !root.ui.gridMode
                         && root.zoomLevel < 10

                onClicked: root.zoom(1.2)
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "－"

                enabled: !root.ui.gridMode
                         && root.zoomLevel > 0.1

                onClicked: root.zoom(1 / 1.2)
            }

            Label {
                height: fitHeight.height

                verticalAlignment: Text.AlignVCenter

                text: Math.round(root.zoomLevel * 100) + "%"

                color: root.ui.muted
            }

            Button {
                implicitHeight: theme.ctlMd
                id: fitHeight

                text: "交互模式"

                enabled: root.b.capabilities.plotly

                ToolTip.visible: hovered

                ToolTip.text:
                    "当前使用静态图预览；Plotly / WebEngine 尚未接入"
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "分析当前"

                enabled: root.b.capabilities.professional

                onClicked: root.b.invoke("analyze")
            }

            Button {
                implicitHeight: theme.ctlMd
                text: "脱敏生成"

                enabled: root.b.capabilities.desensitize

                onClicked: root.b.invoke("desensitize")
            }
        }

        Rectangle {
            id: canvas

            Layout.fillWidth: true
            Layout.fillHeight: true

            Layout.minimumHeight: 100

            color: root.ui.bg
            radius: root.ui.radius

            border.color: root.ui.borderColor

            clip: true

            Flickable {
                id: viewport

                anchors.fill: parent
                anchors.margins: 3

                visible: !root.ui.gridMode

                clip: true

                boundsBehavior: Flickable.StopAtBounds

                contentWidth: Math.max(
                    width,
                    chartImage.width
                )

                contentHeight: Math.max(
                    height,
                    chartImage.height
                )

                ScrollBar.vertical: ScrollBar {}
                ScrollBar.horizontal: ScrollBar {}

                Image {
                    id: chartImage

                    readonly property real originalWidth:
                        Math.max(1, sourceSize.width)

                    readonly property real originalHeight:
                        Math.max(1, sourceSize.height)

                    readonly property real fitScale:
                        Math.min(
                            viewport.width / originalWidth,
                            viewport.height / originalHeight
                        )

                    source: root.b.imageUrl

                    cache: false

                    asynchronous: true

                    smooth: true
                    mipmap: true

                    fillMode: Image.PreserveAspectFit

                    width: originalWidth
                           * fitScale
                           * root.zoomLevel

                    height: originalHeight
                            * fitScale
                            * root.zoomLevel

                    x: Math.max(
                        0,
                        (viewport.width - width) / 2
                    )

                    y: Math.max(
                        0,
                        (viewport.height - height) / 2
                    )

                    onSourceChanged: root.fit()
                }

                WheelHandler {
                    acceptedModifiers: Qt.NoModifier

                    onWheel: function(event) {
                        if (event.angleDelta.y === 0)
                            return

                        root.b.move(
                            event.angleDelta.y > 0 ? -1 : 1
                        )

                        event.accepted = true
                    }
                }

                WheelHandler {
                    acceptedModifiers: Qt.ControlModifier

                    onWheel: function(event) {
                        if (event.angleDelta.y === 0)
                            return

                        root.zoom(
                            event.angleDelta.y > 0 ? 1.1 : 0.9
                        )

                        event.accepted = true
                    }
                }

                TapHandler {
                    acceptedButtons: Qt.RightButton

                    onTapped: function(point, button) {
                        if (root.b.imageUrl)
                            chartMenu.popup()
                    }
                }
            }

            ColumnLayout {
                anchors.centerIn: parent

                visible: !root.ui.gridMode
                         && !root.b.imageUrl

                width: Math.min(
                    430,
                    parent.width - 30
                )

                BusyIndicator {
                    Layout.alignment: Qt.AlignHCenter

                    running: parent.visible
                             && root.b.chartMessage.indexOf(
                                 "正在"
                             ) === 0

                    visible: running
                }

                Label {
                    Layout.fillWidth: true

                    text: root.b.chartMessage

                    horizontalAlignment: Text.AlignHCenter
                    verticalAlignment: Text.AlignVCenter

                    color: text.indexOf("渲染错误") === 0
                           ? root.ui.danger
                           : root.ui.muted

                    wrapMode: Text.Wrap
                    textFormat: Text.PlainText

                    font.pixelSize: root.ui.bodySize + 2
                }

                Button {
                    implicitHeight: theme.ctlMd
                    Layout.alignment: Qt.AlignHCenter

                    visible: root.b.chartMessage.indexOf(
                        "渲染错误"
                    ) === 0

                    text: "重新加载"

                    onClicked: root.b.retryCurrent()
                }
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 8

                visible: root.ui.gridMode

                GridView {
                    id: grid

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    clip: true

                    cellWidth: width / 3

                    cellHeight: Math.max(
                        155,
                        Math.min(215, cellWidth * 0.72)
                    )

                    model: root.ui.gridMode
                           ? root.b.gridRows
                           : []

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Item {
                        id: tile

                        required property var modelData

                        width: grid.cellWidth
                        height: grid.cellHeight

                        Rectangle {
                            anchors.fill: parent
                            anchors.margins: 5

                            color: root.ui.surface
                            radius: root.ui.radius

                            border.width:
                                tile.modelData.groupIndex
                                === root.v.current ? 2 : 1

                            border.color:
                                tile.modelData.groupIndex
                                === root.v.current
                                ? root.ui.accent
                                : root.ui.borderColor

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 6

                                Image {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true

                                    source: tile.modelData.url

                                    cache: false
                                    asynchronous: true
                                    smooth: true

                                    fillMode: Image.PreserveAspectFit
                                }

                                Label {
                                    Layout.fillWidth: true

                                    text:
                                        tile.modelData.url
                                        ? (
                                            (tile.modelData.groupIndex + 1)
                                            + " · "
                                            + tile.modelData.asset
                                            + " · "
                                            + tile.modelData.month
                                        )
                                        : tile.modelData.status

                                    horizontalAlignment:
                                        Text.AlignHCenter

                                    color: root.ui.fg

                                    elide: Text.ElideMiddle
                                }
                            }

                            HoverHandler {
                                cursorShape: Qt.PointingHandCursor
                            }

                            TapHandler {
                                onTapped: {
                                    root.ui.switchGrid(false)

                                    root.b.navigate(
                                        tile.modelData.groupIndex
                                    )
                                }
                            }
                        }
                    }
                }

                RowLayout {
                    Layout.alignment: Qt.AlignHCenter

                    Button {
                        implicitHeight: theme.ctlMd
                        text: "上一页"

                        enabled: root.b.gridPage > 0

                        onClicked: root.b.setGridPage(
                            root.b.gridPage - 1
                        )
                    }

                    Label {
                        text: (root.b.gridPage + 1)
                              + " / "
                              + root.b.gridPages
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        text: "下一页"

                        enabled: root.b.gridPage
                                 < root.b.gridPages - 1

                        onClicked: root.b.setGridPage(
                            root.b.gridPage + 1
                        )
                    }
                }
            }

            Menu {
                id: chartMenu

                MenuItem {
                    text: "复制图像"

                    onTriggered: root.b.copyImage()
                }

                MenuItem {
                    text: "另存为 PNG 图片…"

                    onTriggered: root.dialogs.saveChart("png")
                }

                MenuSeparator {}

                MenuItem {
                    text: "另存为 SVG…"

                    enabled: root.b.capabilities.vector

                    onTriggered: root.dialogs.saveChart("svg")
                }

                MenuItem {
                    text: "另存为 PDF…"

                    enabled: root.b.capabilities.vector

                    onTriggered: root.dialogs.saveChart("pdf")
                }

                MenuSeparator {}

                MenuItem {
                    text: "导出数据为 CSV…"

                    onTriggered: root.dialogs.saveChart("csv")
                }
            }
        }

        GroupBox {
            title: "日期状态（当前分组）"

            Layout.fillWidth: true

            Layout.preferredHeight: root.ui.compact
                                    ? 105 : 150

            ListView {
                anchors.fill: parent

                clip: true

                model: root.b.dateRows

                ScrollBar.vertical: ScrollBar {}

                delegate: RowLayout {
                    id: dateRow

                    required property var modelData

                    width: ListView.view.width
                    height: 23

                    Label {
                        text: dateRow.modelData.text

                        color: dateRow.modelData.color
                               || root.ui.fg

                        font.family: "Consolas"

                        font.pixelSize:
                            Math.max(11, root.ui.bodySize - 1)

                        font.bold:
                            Boolean(dateRow.modelData.tag)

                        textFormat: Text.PlainText
                    }

                    Label {
                        Layout.fillWidth: true

                        text: dateRow.modelData.tag
                              ? "（" + dateRow.modelData.tag + "）"
                              : ""

                        color: root.ui.muted
                    }
                }
            }
        }
    }
}

```



---

## 硬约束（测试 / 既有行为锚着，违反就红）

1. `PreviewDialog.qml` 根是 `ApplicationWindow`，`required property var host`（Main.qml 里 `host: app`）；
   `readonly property var b: host.preview`、`v: b.view`、`f: v.form` 等现有属性名保留。
   现有对外函数保留：`closeFromBridge` `editingText` `requestCancel` `setHighlight` `showPreview` `switchGrid`；
   `onClosing` 的现有判断（`programmaticClose || !b.active || !visible` 放行）保留。
2. `PreviewChart.qml` 根是 `Rectangle`，`required property var ui`、`required property var dialogs`；
   现有函数 `fit()` `zoom()` 与 `zoomLevel` 属性保留。
3. **b（host.preview）的接口不能编造**——现有调用：
   `active busy cacheProgress capabilities finish move openProfessional professional reject resetDefaults setField setGridMode view`（PreviewDialog）
   `busy capabilities chartMessage copyImage dateRows gridPage gridPages gridRows imageUrl invoke move navigate remap retryCurrent setGridPage`（PreviewChart）
4. **按钮/文案保持**（e2e / sweep / 截图脚本按文字找）：「生成图表」「取消」「返回」等现有文字保留。
   （e2e_promax 是通过 bridge 驱动 confirm，不点这些；但 sweep 和截图脚本会按文本找。）
5. 功能全保留：四个页签（curve/data/strategy/output，`currentTab`）、`stack`/`gridMode` 切换、
   数据导航 `b.move/navigate`、`b.invoke(...)` 命令、`b.setField`、`b.setGridMode`、图片 `imageUrl`、
    `b.reject` / `b.finish` 流程、`showPreview()` / `closeFromBridge()`、`onDialogRequested`。
6. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里。**不要用 ▾ ◂ ▸ ◀ ▶ ▴ 这类字形（当前字体会变方块）**。
7. C12 的「以图表为中心的分析工作台」布局照做（尽量）。

## 输出格式

每个文件：一行 `### 文件: <path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤15 行「改了什么 / 接口保持」。
