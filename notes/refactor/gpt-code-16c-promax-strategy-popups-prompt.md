# LoomGrid UI 重构 · 批 10c：Pro Max 预览的策略面板与弹层

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
16a/16b 已把 `PreviewDialog`、`PreviewChart` 与 3 个面板（Curve/Data/Output）换成 Fluent。
剩下最后两个文件：`PreviewStrategyPanel.qml` 与 `PreviewPopups.qml`（完整文件）。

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
- **不要用 ▾ ◂ ▸ ◀ ▶ ▴ 这类字形（当前字体会变方块）**。

## 现有源码（要被你重写的 2 个文件全文）



### pro_max/qml/PreviewStrategyPanel.qml（646 行）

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

    function scopeName(scope) {
        return ({
            "current": "当前分组",
            "selected": "勾选分组",
            "all": "全部分组",
            "same_asset": "同一表号"
        })[scope]
    }

    function applyValue(kind, scope) {
        const kvaMode = kind === "bill"
                        && root.f.capacity_basis === "transformer_kva"

        const editor = kind === "mult"
                       ? mult
                       : (kvaMode ? transformerKva : capacity)

        const clearing =
            kind === "bill" && !root.f.billing_enabled

        if (!clearing && !editor.acceptableInput) {
            root.dialogs.inform(
                "参数错误",
                kind === "mult"
                    ? "倍率范围：0.01～10000000，最多 4 位小数。"
                    : "容量范围：0～10000000，最多 2 位小数。"
            )
            return
        }

        if (scope === "selected"
                && (root.v.selectedCount || 0) === 0) {
            root.dialogs.inform(
                "提示",
                "没有选中任何分组"
            )
            return
        }

        const value = clearing
                    ? 0
                    : Number.fromLocaleString(
                          editor.locale,
                          editor.text
                      )

        if (!Number.isFinite(value)) {
            root.dialogs.inform("参数错误", "请输入有效数字")
            return
        }

        function commit() {
            root.b.applySetting(kind, scope, value)
        }

        if (scope === "current") {
            commit()
            return
        }

        let text = clearing
                 ? "清除容量设置"
                 : (kind === "mult" ? "倍率 " : "容量值 ")
                   + value

        text += "，应用至" + scopeName(scope) + "？"

        if (scope === "all")
            text += "\n将清除该参数的所有专属覆盖。"

        if (scope === "same_asset")
            text += "\n表号：" + (root.v.asset || "")

        root.dialogs.confirm(
            "批量设置",
            text,
            commit
        )
    }

    function syncEditors() {
        if (!root.b.active)
            return

        if (!mult.activeFocus) {
            mult.text = Number(
                root.v.multiplier || 1
            ).toLocaleString(mult.locale, "f", 4)
        }

        if (!capacity.activeFocus) {
            capacity.text = Number(
                root.f.capacity_value || 0
            ).toLocaleString(capacity.locale, "f", 2)
        }

        if (!transformerKva.activeFocus) {
            transformerKva.text = Number(
                root.f.transformer_kva || 0
            ).toLocaleString(transformerKva.locale, "f", 2)
        }

        if (!powerFactor.activeFocus) {
            powerFactor.text = Number(
                root.f.power_factor || 0.9
            ).toLocaleString(powerFactor.locale, "f", 3)
        }
    }

    component ScopeButtons: GridLayout {
        id: scopeButtons

        required property string kind

        Layout.fillWidth: true

        columns: 2
        columnSpacing: 6
        rowSpacing: 6

        Repeater {
            model: [
                {
                    key: "current",
                    label: "应用至当前"
                },
                {
                    key: "selected",
                    label: "应用至勾选"
                },
                {
                    key: "all",
                    label: "应用至全部"
                },
                {
                    key: "same_asset",
                    label: "应用至同表号"
                }
            ]

            delegate: Button {
                implicitHeight: theme.ctlMd
                required property var modelData

                Layout.fillWidth: true

                text: modelData.label

                enabled: !root.b.busy

                onClicked: root.applyValue(
                    scopeButtons.kind,
                    modelData.key
                )
            }
        }

        Button {
            implicitHeight: theme.ctlMd
            Layout.fillWidth: true

            text: "↶ 撤销"

            enabled: !root.b.busy && (
                scopeButtons.kind === "mult"
                    ? Boolean(root.v.canUndoMult)
                    : Boolean(root.v.canUndoBill)
            )

            onClicked: root.b.history(
                scopeButtons.kind, false
            )
        }

        Button {
            implicitHeight: theme.ctlMd
            Layout.fillWidth: true

            text: "↷ 重做"

            enabled: !root.b.busy && (
                scopeButtons.kind === "mult"
                    ? Boolean(root.v.canRedoMult)
                    : Boolean(root.v.canRedoBill)
            )

            onClicked: root.b.history(
                scopeButtons.kind, true
            )
        }
    }

    ColumnLayout {
        width: root.availableWidth

        spacing: 10

        GroupBox {
            title: "省份与策略"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent

                ComboBox {
                    id: province

                    Layout.fillWidth: true

                    model: root.b.provinces

                    currentIndex: {
                        const name =
                            root.f.province_name || "无"

                        return Math.max(
                            0,
                            root.b.provinces.indexOf(name)
                        )
                    }

                    onActivated: root.b.setProvince(currentText)
                }

                RowLayout {
                    Layout.fillWidth: true

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "管理策略"

                        enabled: root.b.capabilities.strategyManager

                        onClicked: root.b.invoke("strategy")
                    }

                    Button {
                        implicitHeight: theme.ctlMd
                        Layout.fillWidth: true

                        text: "专业模式"

                        enabled: root.b.capabilities.professional

                        onClicked: root.b.invoke("professional")
                    }
                }

                Label {
                    visible: !root.b.capabilities.fullRender

                    Layout.fillWidth: true

                    text: "完整策略与容量线绘制需要接入 Ultra 渲染适配器。"

                    color: root.ui.muted
                    wrapMode: Text.Wrap
                }
            }
        }

        GroupBox {
            title: "倍率设置"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent
                spacing: 8

                Label {
                    text: "全局倍率："
                          + (root.v.globalMultiplier || 1)

                    color: root.ui.muted
                }

                TextField {
                    id: mult

                    Layout.fillWidth: true

                    property var locale: Qt.locale("C")

                    selectByMouse: true

                    inputMethodHints: Qt.ImhFormattedNumbersOnly

                    validator: DoubleValidator {
                        bottom: 0.01
                        top: 10000000.0
                        decimals: 4
                        locale: "C"

                        notation:
                            DoubleValidator.StandardNotation
                    }

                    color: root.v.customMult
                           ? root.ui.accent
                           : root.ui.fg

                    onAccepted: root.applyValue(
                        "mult", "current"
                    )
                }

                RowLayout {
                    Layout.fillWidth: true

                    Repeater {
                        model: [1, 10, 100]

                        delegate: Button {
                            implicitHeight: theme.ctlMd
                            required property int modelData

                            Layout.fillWidth: true

                            text: modelData + "倍"

                            onClicked: {
                                mult.text = Number(
                                    modelData
                                ).toLocaleString(
                                    mult.locale, "f", 4
                                )
                            }
                        }
                    }
                }

                ScopeButtons {
                    kind: "mult"
                }

                Label {
                    Layout.fillWidth: true

                    visible: Boolean(root.v.customMult)

                    text: "当前分组使用专属倍率"

                    color: root.ui.danger
                    wrapMode: Text.Wrap
                }
            }
        }

        GroupBox {
            title: "计费容量线"

            Layout.fillWidth: true

            ColumnLayout {
                anchors.fill: parent
                spacing: 8

                CheckBox {
                    implicitHeight: theme.ctlSm
                    id: billEnabled

                    Layout.fillWidth: true

                    text: "启用容量线（仅控制编辑权限）"

                    checked: Boolean(root.f.billing_enabled)

                    onToggled: {
                        if (
                            checked
                            !== Boolean(root.f.billing_enabled)
                        ) {
                            root.b.setField(
                                "billing_enabled", checked
                            )
                        }
                    }
                }

                ComboBox {
                    id: capacityBasis

                    Layout.fillWidth: true

                    model: [
                        { text: "容量线单位：有功功率 kW", value: "active_kw" },
                        { text: "容量线单位：变压器容量 kVA", value: "transformer_kva" }
                    ]

                    textRole: "text"

                    currentIndex:
                        root.f.capacity_basis === "transformer_kva" ? 1 : 0

                    onActivated: function(index) {
                        root.b.setField(
                            "capacity_basis",
                            model[index].value
                        )
                    }
                }

                TextField {
                    id: capacity

                    Layout.fillWidth: true

                    visible: root.f.capacity_basis !== "transformer_kva"

                    property var locale: Qt.locale("C")

                    readOnly: !billEnabled.checked

                    selectByMouse: true

                    placeholderText: "容量值"

                    inputMethodHints: Qt.ImhFormattedNumbersOnly

                    validator: DoubleValidator {
                        bottom: 0.0
                        top: 10000000.0
                        decimals: 2
                        locale: "C"

                        notation:
                            DoubleValidator.StandardNotation
                    }

                    color: root.v.customBill
                           ? root.ui.accent
                           : readOnly
                             ? root.ui.muted
                             : root.ui.fg

                    onEditingFinished: {
                        if (acceptableInput && !readOnly) {
                            root.b.setField(
                                "capacity_value",
                                Number.fromLocaleString(
                                    locale,
                                    text
                                )
                            )
                        }
                    }

                    onAccepted: root.applyValue(
                        "bill", "current"
                    )
                }

                TextField {
                    id: transformerKva

                    Layout.fillWidth: true

                    visible: root.f.capacity_basis === "transformer_kva"

                    property var locale: Qt.locale("C")

                    readOnly: !billEnabled.checked

                    selectByMouse: true

                    placeholderText: "变压器容量 (kVA)"

                    inputMethodHints: Qt.ImhFormattedNumbersOnly

                    validator: DoubleValidator {
                        bottom: 0.0
                        top: 10000000.0
                        decimals: 2
                        locale: "C"

                        notation:
                            DoubleValidator.StandardNotation
                    }

                    onEditingFinished: {
                        if (acceptableInput && !readOnly) {
                            root.b.setField(
                                "transformer_kva",
                                Number.fromLocaleString(
                                    locale,
                                    text
                                )
                            )
                        }
                    }
                }

                TextField {
                    id: powerFactor

                    Layout.fillWidth: true

                    visible: root.f.capacity_basis === "transformer_kva"

                    property var locale: Qt.locale("C")

                    readOnly: !billEnabled.checked

                    selectByMouse: true

                    placeholderText: "功率因数 (0.01–1)"

                    inputMethodHints: Qt.ImhFormattedNumbersOnly

                    validator: DoubleValidator {
                        bottom: 0.01
                        top: 1.0
                        decimals: 3
                        locale: "C"

                        notation:
                            DoubleValidator.StandardNotation
                    }

                    onEditingFinished: {
                        if (acceptableInput && !readOnly) {
                            root.b.setField(
                                "power_factor",
                                Number.fromLocaleString(
                                    locale,
                                    text
                                )
                            )
                        }
                    }
                }

                ScopeButtons {
                    kind: "bill"
                }

                Button {
                    implicitHeight: theme.ctlMd
                    id: demand

                    Layout.fillWidth: true

                    text: "一键最大需量"

                    ToolTip.visible: hovered
                    ToolTip.delay: 500
                    ToolTip.text: "将分组的当月最大需量（负荷峰值）设为计费容量线"

                    enabled: root.b.capabilities.demand
                             && !root.b.busy

                    onClicked: demandMenu.popup()

                    Menu {
                        id: demandMenu

                        y: demand.height

                        MenuItem {
                            text: "应用至当前分组"

                            onTriggered: root.b.maxDemand(
                                "current"
                            )
                        }

                        MenuItem {
                            text: "应用至勾选分组"

                            onTriggered: root.b.maxDemand(
                                "selected"
                            )
                        }

                        MenuItem {
                            text: "应用至全部分组"

                            onTriggered: root.b.maxDemand(
                                "all"
                            )
                        }
                    }
                }

                Label {
                    visible: !root.b.capabilities.demand

                    Layout.fillWidth: true

                    text: "需接入原滑动窗口需量算法"

                    color: root.ui.muted
                    wrapMode: Text.Wrap
                }

                Label {
                    visible: Boolean(root.v.customBill)

                    Layout.fillWidth: true

                    text: "当前分组使用专属容量"

                    color: root.ui.danger
                    wrapMode: Text.Wrap
                }
            }
        }

        Item {
            Layout.preferredHeight: 8
        }
    }

    Connections {
        target: root.b

        function onViewChanged() {
            root.syncEditors()
        }
    }
}

```


### pro_max/qml/PreviewPopups.qml（503 行）

```qml
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Native

Item {
    id: root

    required property var ui

    readonly property var b: ui.b

    readonly property bool modalOpen:
        info.visible
        || question.visible
        || textInput.visible
        || assets.visible
        || saveFile.visible
        || openTemplate.visible
        || folder.visible
        || colorDialog.visible

    property var questionCallback: null
    property var inputCallback: null

    property string saveKind: ""
    property string templateName: ""
    property string colorField: ""

    property var assetSelection: ({})

    function inform(title, message) {
        info.title = title
        infoText.text = message
        info.open()
    }

    function confirm(title, message, callback) {
        question.title = title
        questionText.text = message

        questionCallback = callback
        question.open()
    }

    function askText(title, prompt, initial, callback) {
        textInput.title = title
        promptLabel.text = prompt

        editor.text = initial || ""
        inputCallback = callback

        textInput.open()

        Qt.callLater(function() {
            editor.forceActiveFocus()
            editor.selectAll()
        })
    }

    function selectAssets() {
        const list = root.ui.v.assets || []

        if (!list.length) {
            inform("提示", "没有识别到任何表号")
            return
        }

        assetSelection = ({})
        assets.open()
    }

    function chooseFolder() {
        const path = ui.f.output_dir || ""

        if (path)
            folder.currentFolder = ui.host.fileUrl(path)

        folder.open()
    }

    function pickColor(field, current) {
        colorField = field
        colorDialog.selectedColor = current
        colorDialog.open()
    }

    function saveChart(kind) {
        saveKind = kind

        const mapping = {
            "png": ["保存图片", "PNG 图片 (*.png)", "图表.png"],
            "svg": ["保存矢量图", "SVG 文件 (*.svg)", "图表.svg"],
            "pdf": ["保存矢量图", "PDF 文件 (*.pdf)", "图表.pdf"],
            "csv": ["导出图表数据", "CSV 文件 (*.csv)", "负荷数据.csv"],
            "xlsx": ["导出中间宽表", "Excel 文件 (*.xlsx)", "中间宽表.xlsx"]
        }

        const entry = mapping[kind]

        if (!entry)
            return

        saveFile.title = entry[0]
        saveFile.nameFilters = [entry[1]]
        saveFile.defaultSuffix = kind

        const dir = root.ui.f.output_dir || ""

        if (dir) {
            saveFile.currentFolder = ui.host.fileUrl(dir)

            saveFile.selectedFile = ui.host.fileUrl(
                dir + "/" + entry[2]
            )
        }

        saveFile.open()
    }

    function saveTemplateFile(name) {
        templateName = name
        saveKind = "template"

        saveFile.title = "导出参数模板"
        saveFile.nameFilters = ["JSON 文件 (*.json)"]
        saveFile.defaultSuffix = "json"

        const dir = root.ui.f.output_dir || ""

        if (dir) {
            saveFile.currentFolder = ui.host.fileUrl(dir)

            const safeName = name.replace(
                /[<>:"/\\|?*]/g, "_"
            )

            saveFile.selectedFile = ui.host.fileUrl(
                dir + "/" + safeName + ".json"
            )
        }

        saveFile.open()
    }

    function importTemplate() {
        openTemplate.open()
    }

    function dismissAll() {
        questionCallback = null
        inputCallback = null

        info.close()
        question.close()
        textInput.close()
        assets.close()

        saveFile.close()
        openTemplate.close()
        folder.close()
        colorDialog.close()

        toast.close()
    }

    Connections {
        target: root.b

        function onMessage(title, message) {
            root.inform(title, message)
        }

        function onNotify(text, level) {
            toastLabel.text = text

            toastLabel.color = (
                level === "warning" || level === "error"
            ) ? root.ui.danger : root.ui.fg

            toast.open()
            toastTimer.restart()
        }

        function onInstallHolidayRequested() {
            root.inform(
                "安装节假日依赖",
                "请在当前 Python 环境安装 chinesecalendar 后重新启动。\n\n"
                + "python -m pip install chinesecalendar"
            )
        }
    }

    Dialog {
        id: info

        parent: Overlay.overlay

        anchors.centerIn: parent

        modal: true

        width: Math.min(720, root.ui.width - 80)
        height: Math.min(520, root.ui.height - 100)

        standardButtons: Dialog.Ok

        contentItem: ScrollView {
            clip: true

            TextArea {
                id: infoText

                readOnly: true
                selectByMouse: true

                textFormat: TextEdit.PlainText
                wrapMode: TextEdit.Wrap

                color: root.ui.fg
            }
        }
    }

    Dialog {
        id: question

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        width: Math.min(460, root.ui.width - 80)

        standardButtons: Dialog.Yes | Dialog.No

        contentItem: Label {
            id: questionText

            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            color: root.ui.fg
        }

        onAccepted: {
            const callback = root.questionCallback
            root.questionCallback = null

            if (callback && root.b.active)
                callback()
        }

        onRejected: root.questionCallback = null
    }

    Dialog {
        id: textInput

        parent: Overlay.overlay
        anchors.centerIn: parent

        modal: true

        width: Math.min(440, root.ui.width - 80)

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            Label {
                id: promptLabel

                Layout.fillWidth: true

                color: root.ui.fg
                wrapMode: Text.Wrap
            }

            TextField {
                id: editor

                Layout.fillWidth: true

                selectByMouse: true

                onAccepted: {
                    if (text.trim())
                        textInput.accept()
                }
            }
        }

        onAccepted: {
            const callback = root.inputCallback
            root.inputCallback = null

            const value = editor.text.trim()

            if (callback && value && root.b.active)
                callback(value)
        }

        onRejected: root.inputCallback = null
    }

    Dialog {
        id: assets

        parent: Overlay.overlay
        anchors.centerIn: parent

        title: "按表号多选"

        modal: true

        width: Math.min(430, root.ui.width - 80)
        height: Math.min(550, root.ui.height - 100)

        standardButtons: Dialog.Ok | Dialog.Cancel

        contentItem: ColumnLayout {
            Label {
                text: "勾选表号，将其追加到当前已勾选分组。"

                Layout.fillWidth: true

                color: root.ui.muted
                wrapMode: Text.Wrap
            }

            ListView {
                Layout.fillWidth: true
                Layout.fillHeight: true

                clip: true

                model: root.ui.v.assets || []

                ScrollBar.vertical: ScrollBar {}

                delegate: CheckBox {
                    implicitHeight: theme.ctlSm
                    required property string modelData

                    width: ListView.view.width

                    text: modelData

                    checked: Boolean(
                        root.assetSelection[
                            "asset:" + modelData
                        ]
                    )

                    onClicked: {
                        const next = Object.assign(
                            {},
                            root.assetSelection
                        )

                        const key = "asset:" + modelData

                        if (checked)
                            next[key] = modelData
                        else
                            delete next[key]

                        root.assetSelection = next
                    }
                }
            }
        }

        onAccepted: {
            root.b.addAssets(
                Object.values(root.assetSelection)
            )
        }
    }

    Native.FileDialog {
        id: saveFile

        fileMode: Native.FileDialog.SaveFile

        onAccepted: {
            const path = root.ui.host.localPath(selectedFile)

            if (!path || !root.b.active)
                return

            if (root.saveKind === "template") {
                root.b.exportTemplate(
                    root.templateName,
                    path
                )
            } else {
                root.b.exportFile(root.saveKind, path)
            }
        }
    }

    Native.FileDialog {
        id: openTemplate

        title: "导入参数模板"

        fileMode: Native.FileDialog.OpenFile

        nameFilters: ["JSON 文件 (*.json)"]

        onAccepted: {
            const path = root.ui.host.localPath(selectedFile)

            if (!path)
                return

            const fileName = path.replace(
                /^.*[\\/]/, ""
            ).replace(/\.json$/i, "")

            root.askText(
                "导入模板",
                "请输入模板名称",
                fileName,
                function(name) {
                    root.b.importTemplate(path, name)
                }
            )
        }
    }

    Native.FolderDialog {
        id: folder

        title: "选择输出目录"

        onAccepted: {
            if (root.b.active) {
                root.b.setOutputDir(
                    root.ui.host.localPath(selectedFolder)
                )
            }
        }
    }

    Native.ColorDialog {
        id: colorDialog

        title: "选择曲线颜色"

        onAccepted: {
            if (!root.b.active)
                return

            root.b.setField(
                root.colorField,
                selectedColor.toString()
            )
        }
    }

    Popup {
        id: toast

        parent: Overlay.overlay

        x: (parent.width - width) / 2
        y: parent.height - height - 72

        padding: 14

        closePolicy: Popup.NoAutoClose

        background: Rectangle {
            radius: root.ui.radius

            color: root.ui.raised
            border.color: root.ui.borderColor
        }

        contentItem: Label {
            id: toastLabel

            width: Math.min(
                implicitWidth,
                root.ui.width - 150
            )

            wrapMode: Text.Wrap
            textFormat: Text.PlainText
        }

        Timer {
            id: toastTimer

            interval: 2400
            repeat: false

            onTriggered: toast.close()
        }
    }
}

```



---

## 硬约束

1. `PreviewStrategyPanel.qml`：`required property var ui` + `required property var dialogs`；`readonly property var b: ui.b`、`v: ui.v`、`f: ui.f` 保留。
   `b.` 现有调用：`active applySetting busy capabilities history invoke maxDemand provinces setField setProvince`；`dialogs.confirm inform`。
2. `PreviewPopups.qml`：`required property var ui`（没有 dialogs）；`b.` 现有调用：`active addAssets exportFile exportTemplate importTemplate setField setOutputDir`；
   现有 `modalOpen` 属性（多个弹层 `visible` 的合并）与 `info.visible` / `question` 等内部 id 保留（别的文件会读 `ui.dialogs.modalOpen` 之类）。
3. **不许编造 b / dialogs 接口**，用现有源码里的调用。
4. **按钮/文案保持**（sweep / 截图脚本按文字找）：现有文字都保留（原文为准）。
5. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里；**不用 ▾ ◂ ▸ ◀ ▶ ▴**。
6. 只改视觉与布局（Fluent：细边框、留白、字号层级）。

## 输出格式

每个文件：一行 `### 文件: <path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤12 行「改了什么 / 接口保持」。
