# LoomGrid UI 重构 · 批 12a：Pro Max「充放时段策略管理」（C15）

你是 LoomGrid Pro Max（PySide6 6.11 + QML / Qt Quick Controls **Basic**）的资深工程师。
Pro Max 的主窗/映射/确认/欢迎层/专业分析/预览家族都已按《LoomGrid Fluent Workspace 1.0》重构完。
现在做 **C15（Pro Max 充放时段策略管理）** 的第一半：`pro_max/qml/strategy/StrategyManager.qml` 与 `StrategyWindow.qml`（完整文件）。

## 设计规范（C15 全文）


## C15. 图 18：Pro Max 充放时段策略管理

### ① 当前问题

1. 顶部长期占用一整块黄色警告区域，政策说明与当前实际错误混在一起。
2. 上海、上海市等名称同时出现，来源与适用规则不透明，用户很难判断该选哪个。
3. 管理器尺寸过小，导入导出、编辑、删除、确认挤在两排按钮里。

### ② 新布局

与图 10 同一个策略管理器，开启 Pro Max 扩展命令。

推荐客户区：**1000×660**

```text
┌────────────────────────────────────────────────────────────────────────┐
│ 充放时段策略管理                                             ─  □  ×  │
├────────────────────────────────────────────────────────────────────────┤
│ ＋ 新建省份    编辑省份    更多 ▾    │    导入 ▾    导出策略...        │
├────────────────────────────────────────────────────────────────────────┤
│ ⓘ 内置策略仅作配置参考，请根据项目所在地及适用政策核对。     查看说明 │
├─────────────────────┬──────────────────────────────────────────────────┤
│ [搜索地区或策略...] │ 上海市                                           │
│                     │ 来源：内置策略                适用月份：12 个月    │
│ ▾ 上海              │                                                  │
│    上海夏冬         │ 策略组         适用月份                 时段数    │
│    上海春秋         │                                                  │
│                     │ 夏冬           7、8、12、1 月              4     │
│ ▾ 上海市            │ 春秋           2–6、9–11 月                4     │
│    内置策略 A       │                                                  │
│    内置策略 B       ├──────────────────────────────────────────────────┤
│                     │ 策略详情                                         │
│ ▸ 浙江省            │                                                  │
│ ▸ 河南省            │ 24 小时时段预览                                  │
│                     │ 明细表                                           │
├─────────────────────┴──────────────────────────────────────────────────┤
│ 已选：上海市 · 内置策略 A                              取消    [确定]│
└────────────────────────────────────────────────────────────────────────┘
```

### ③ 关键尺寸

- 左侧地区树：240。
- 右侧规则区：自适应。
- 顶部命令栏：44。
- 政策提示：40，展开详情后自然增高。
- 策略组行：32。
- 时间轴：40。
- 底部操作栏：56。

### 策略来源识别

建议增加来源字段：

```text
上海                自定义
上海市              内置
浙江省              已导入
```

以上标签必须由真实配置来源决定，不能根据名称猜测。

如果旧数据库没有来源元数据，可先显示实际已有的内置标记或文件信息，不确定的显示「来源未记录」。

**禁止在 UI 重构时直接合并「上海」与「上海市」。**

它们可能实际关联不同策略、项目引用或历史数据，必须先做业务迁移审查。

### ④ 状态设计

| 状态 | 设计 |
|---|---|
| 未选择 | 右侧提示选择地区 |
| 导入读取中 | 导入区域局部进度 |
| 导入成功 | 显示新增、更新数量 |
| 名称重复 | 导入前核对冲突，按现有规则处理 |
| 政策适用性不确定 | 显示有针对性的政策提示 |
| 策略规则错误 | 在具体组或时段上显示错误 |
| 删除受限 | 按原有权限规则禁用并解释原因 |

### ⑤ 文案及政策说明

默认简短提示：

```text
内置策略仅作配置参考，请根据项目所在地、适用政策和实际电价核对。
```

「查看说明」展开后，应完整保留当前程序中有关默认策略依据、政策年份、固定分时电价调整地区及结果适用限制的原始业务说明，并由业务负责人核实后维护。

避免将尚未核实的历史政策文字写死在 QML 中。

导入命令：

```text
导入 ▾
  导入内置策略
  其他原有策略导入功能...
```

导出命令：

```text
导出策略...
```

新建、编辑、删除、重命名按两个产品各自原有能力开放，复用组件不意味着擅自改变产品权限。

---


---

## 已落地的 theme token

- 颜色：`bg surface surfaceRaised surfaceSubtle surfaceInput surfaceHover surfacePressed border borderSubtle borderStrong
  textPrimary textSecondary textTertiary textDisabled accent accentHover accentPressed onAccent selection selectionHover
  selectionInactive focus disabledBg danger dangerBg dangerFill onDanger warn warnBg ok okBg info infoBg transparent`
- 字阶：`fDisplay fPageTitle fDialogTitle fSectionTitle fBody fBodyStrong fControl fTable fTableHeader fCaption fMetric fMono fStatus`
- 间距 `sp1..sp7`；圆角 `radiusWork radiusCtl radiusMenu radiusPanel`；度量 `controlHeight 32 primaryHeight 36 rowHeight 32 toolbarHeight 44 menuBarHeight 30 statusBarHeight 26 tabHeight 38 inputHeight 32 compact`
- `skin.*`（app.skin）别名仍在（`bg0 bg1 bg2 text0 text1 accent line0 danger fsBody fsSmall radMd accentWarm` 等）。
- **不要用 ▾ ◂ ▸ ◀ ▶ ▴ 这类字形（当前字体会变方块）**。

## 现有源码（要被你重写的 2 个文件全文）



### pro_max/qml/strategy/StrategyManager.qml（904 行）

```qml

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

StrategyWindow {
    id: root

    geometryKey: "ChargeDischargeManagerDialog"

    title: "充放时段策略管理"

    minimumWidth: 550
    minimumHeight: 420

    initialWidth: 550
    initialHeight: 420

    property var provinces: []
    property var treeRows: []

    property var collapsedProvinces: []

    property string resultProvince: ""

    property string toastMessage: ""

    readonly property var currentRow:
        tree.currentIndex >= 0
        && tree.currentIndex < treeRows.length
        ? treeRows[tree.currentIndex]
        : null

    readonly property string selectedProvince:
        currentRow ? currentRow.province : ""

    signal chosen(string province)
    signal finished(string province, bool accepted)

    property bool acceptedByUser: false

    function openManager() {
        acceptedByUser = false
        resultProvince = ""

        collapsedProvinces = []

        refreshTree()

        present()
    }

    function refreshTree() {
        let response = run("tree", {})

        if (!response) {
            return false
        }

        provinces = response.data

        rebuildTree()

        tree.currentIndex = -1

        return true
    }

    function rebuildTree() {
        let rows = []

        for (let i = 0; i < provinces.length; ++i) {
            let province = provinces[i]

            let expanded =
                collapsedProvinces.indexOf(
                    province.province
                ) < 0

            rows.push({
                kind: "province",
                province: province.province,
                name: province.province,
                months: "",
                periodCount: 0,
                expanded: expanded,
                hasChildren: province.groups.length > 0
            })

            if (!expanded) {
                continue
            }

            for (
                let j = 0;
                j < province.groups.length;
                ++j
            ) {
                let group = province.groups[j]

                rows.push({
                    kind: "group",
                    province: province.province,
                    name: group.name,
                    months: group.months,
                    periodCount: group.periodCount,
                    expanded: false,
                    hasChildren: false
                })
            }
        }

        treeRows = rows
    }

    function toggleProvince(name) {
        let collapsed = collapsedProvinces.slice()

        let index = collapsed.indexOf(name)

        if (index >= 0) {
            collapsed.splice(index, 1)
        } else {
            collapsed.push(name)
        }

        collapsedProvinces = collapsed

        rebuildTree()

        selectProvinceRow(name)
    }

    function selectProvinceRow(name) {
        tree.currentIndex = -1

        for (let i = 0; i < treeRows.length; ++i) {
            let row = treeRows[i]

            if (
                row.kind === "province"
                && row.province === name
            ) {
                tree.currentIndex = i

                tree.positionViewAtIndex(
                    i,
                    ListView.Contain
                )

                return
            }
        }
    }

    function newProvince() {
        prompt(
            "新建省份",
            "输入省份名称:",
            "",
            function(value) {
                let name = String(value).trim()

                if (!name) {
                    return
                }

                let response = root.run(
                    "addProvince",
                    { name: name }
                )

                if (response) {
                    root.refreshTree()
                }
            }
        )
    }

    function renameProvince(name) {
        if (!name) {
            return
        }

        prompt(
            "重命名省份",
            "输入新名称:",
            name,
            function(value) {
                let newName = String(value).trim()

                if (!newName || newName === name) {
                    return
                }

                let response = root.run(
                    "renameProvince",
                    {
                        oldName: name,
                        name: newName
                    }
                )

                if (!response) {
                    return
                }

                root.refreshTree()

                root.toast(
                    "省份已重命名为「"
                    + response.data
                    + "」"
                )
            }
        )
    }

    function editProvince(name) {
        if (!name) {
            return
        }

        provinceEditor.openProvince(name)
    }

    function deleteProvince(name) {
        if (!name) {
            return
        }

        confirm(
            "确认",
            "删除省份\""
            + name
            + "\"及其所有策略组?",
            function() {
                let response = root.run(
                    "deleteProvince",
                    { province: name }
                )

                if (response) {
                    root.refreshTree()
                }
            }
        )
    }

    function importBuiltin() {
        let response = run("importBuiltin", {})

        if (!response) {
            return
        }

        refreshTree()

        let result = response.data

        warn(
            result.failures.length
            ? "部分策略导入失败"
            : result.imported > 0
              ? "导入完成"
              : "提示",
            result.message
        )
    }

    function exportStrategy() {
        let province = selectedProvince

        if (!province) {
            warn("提示", "请选择省份")
            return
        }

        prompt(
            "导出策略",
            "策略名称:",
            province + "_导出",
            function(value) {
                if (!value) {
                    return
                }

                let result = root.run(
                    "exportStrategy",
                    {
                        province: province,
                        name: String(value)
                    }
                )

                if (!result) {
                    return
                }

                root.refreshTree()

                root.warn(
                    "完成",
                    "策略'"
                    + result.data
                    + "'已导出"
                )
            }
        )
    }

    function acceptSelection() {
        let response = run(
            "selectProvince",
            { province: selectedProvince }
        )

        if (!response) {
            return
        }

        resultProvince = response.data || ""

        acceptedByUser = true

        if (resultProvince) {
            chosen(resultProvince)
        }

        close()
    }

    function toast(message) {
        toastMessage = message
        toastTimer.restart()
    }

    onClosing: function(event) {
        if (!acceptedByUser) {
            resultProvince = ""
        }

        finished(
            resultProvince,
            acceptedByUser
        )
    }

    Timer {
        id: toastTimer

        interval: 2000
        repeat: false

        onTriggered: root.toastMessage = ""
    }

    ProvinceStrategyEditDialog {
        id: provinceEditor

        api: root.api
        skin: root.skin

        transientParent: root

        onStrategySaved: function(province) {
            root.refreshTree()
        }

        onVisibleChanged: {
            if (!visible && root.visible) {
                root.refreshTree()
            }
        }
    }

    Menu {
        id: provinceMenu

        property string province: ""

        MenuItem {
            text: "重命名省份"

            onTriggered: {
                root.renameProvince(
                    provinceMenu.province
                )
            }
        }

        MenuItem {
            text: "编辑时段策略"

            onTriggered: {
                root.editProvince(
                    provinceMenu.province
                )
            }
        }

        MenuSeparator {}

        MenuItem {
            text: "删除省份"

            onTriggered: {
                root.deleteProvince(
                    provinceMenu.province
                )
            }
        }
    }

    Menu {
        id: groupMenu

        property string province: ""

        MenuItem {
            text: "编辑策略组"

            onTriggered: {
                // Ultra 右键组行仍打开所属省份编辑器。
                root.editProvince(
                    groupMenu.province
                )
            }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 18

        spacing: 10

        Rectangle {
            Layout.fillWidth: true

            Layout.preferredHeight:
                hintLabel.implicitHeight + 18

            color: root.tint(
                root.warningColor,
                0.09
            )

            radius: root.radiusSmall

            border.width: 1

            border.color: root.tint(
                root.warningColor,
                0.25
            )

            Label {
                id: hintLabel

                anchors.left: parent.left
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter

                anchors.leftMargin: 10
                anchors.rightMargin: 10

                text:
                    "默认策略基于浙江2026年政策."
                    + "已取消固定分时电价省份"
                    + "(湖北/陕西/贵州/云南/重庆/辽宁/吉林)"
                    + "结果仅供参考,请根据实际项目配置."

                color: root.warningColor

                font.pixelSize: root.fontSmall

                wrapMode: Text.WordWrap
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 130

            color: root.panelColor

            radius: root.radiusNormal

            border.width: 1
            border.color: root.lineColor

            clip: true

            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 1

                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 37

                    color: root.raisedColor

                    RowLayout {
                        anchors.fill: parent

                        anchors.leftMargin: 12
                        anchors.rightMargin: 16

                        spacing: 12

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 240

                            text: "省份/策略组"

                            color: root.textColor

                            font.bold: true
                        }

                        Label {
                            Layout.fillWidth: true
                            Layout.preferredWidth: 220

                            text: "月份/时段数"

                            color: root.textColor

                            font.bold: true
                        }
                    }
                }

                ListView {
                    id: tree

                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    model: root.treeRows

                    currentIndex: -1

                    clip: true

                    boundsBehavior:
                        Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {}

                    delegate: Rectangle {
                        id: treeRow

                        required property int index
                        required property var modelData

                        readonly property bool isProvince:
                            modelData.kind === "province"

                        width: tree.width

                        height: isProvince ? 38 : 34

                        color: ListView.isCurrentItem
                               ? root.tint(
                                     root.accentColor,
                                     0.17
                                 )
                               : rowMouse.containsMouse
                                 ? root.tint(
                                       root.accentColor,
                                       0.07
                                   )
                                 : root.panelColor

                        Rectangle {
                            visible: treeRow.isProvince

                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.bottom: parent.bottom

                            height: 1
                            color: root.lineColor
                        }

                        MouseArea {
                            id: rowMouse

                            anchors.fill: parent

                            hoverEnabled: true

                            acceptedButtons:
                                Qt.LeftButton
                                | Qt.RightButton

                            onClicked: function(mouse) {
                                tree.currentIndex =
                                    treeRow.index

                                if (
                                    mouse.button
                                    !== Qt.RightButton
                                ) {
                                    return
                                }

                                let row = treeRow.modelData

                                if (treeRow.isProvince) {
                                    provinceMenu.province =
                                        row.province

                                    provinceMenu.popup()
                                } else {
                                    groupMenu.province =
                                        row.province

                                    groupMenu.popup()
                                }
                            }

                            onDoubleClicked: function(mouse) {
                                if (
                                    mouse.button
                                    !== Qt.LeftButton
                                ) {
                                    return
                                }

                                tree.currentIndex =
                                    treeRow.index

                                root.editProvince(
                                    treeRow.modelData.province
                                )
                            }
                        }

                        RowLayout {
                            anchors.fill: parent

                            anchors.leftMargin: 12
                            anchors.rightMargin: 16

                            spacing: 12

                            RowLayout {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 240

                                spacing: 5

                                Item {
                                    Layout.preferredWidth:
                                        treeRow.isProvince
                                        ? 20
                                        : 38

                                    Layout.fillHeight: true

                                    Label {
                                        anchors.centerIn: parent

                                        text: {
                                            if (!treeRow.isProvince) {
                                                return "└"
                                            }

                                            if (
                                                !treeRow.modelData
                                                    .hasChildren
                                            ) {
                                                return ""
                                            }

                                            return treeRow.modelData
                                                .expanded
                                                ? "▾"
                                                : "▸"
                                        }

                                        color: root.mutedColor
                                    }

                                    MouseArea {
                                        anchors.fill: parent

                                        enabled:
                                            treeRow.isProvince
                                            && treeRow.modelData
                                                .hasChildren

                                        cursorShape:
                                            Qt.PointingHandCursor

                                        onClicked: {
                                            root.toggleProvince(
                                                treeRow.modelData
                                                    .province
                                            )
                                        }
                                    }
                                }

                                Label {
                                    Layout.fillWidth: true

                                    text: treeRow.modelData.name

                                    color: root.textColor

                                    font.bold:
                                        treeRow.isProvince

                                    elide: Text.ElideRight
                                }
                            }

                            Label {
                                Layout.fillWidth: true
                                Layout.preferredWidth: 220

                                // 保持 Ultra 树的子行显示月份。
                                text: treeRow.modelData.months

                                color: root.mutedColor

                                font.pixelSize: root.fontSmall

                                elide: Text.ElideRight
                            }
                        }
                    }

                    Label {
                        anchors.centerIn: parent

                        visible: tree.count === 0

                        text: "暂无省份，请新建或导入内置策略"

                        color: root.mutedColor
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 8

            StrategyButton {
                skin: root.skin

                text: "新建省份"
                kind: "primary"

                onClicked: root.newProvince()
            }

            StrategyButton {
                skin: root.skin

                text: "编辑省份"

                enabled: !!root.selectedProvince

                onClicked: root.editProvince(
                    root.selectedProvince
                )
            }

            StrategyButton {
                skin: root.skin

                text: "删除省份"
                kind: "danger"

                enabled: !!root.selectedProvince

                onClicked: root.deleteProvince(
                    root.selectedProvince
                )
            }

            StrategyButton {
                skin: root.skin

                text: "导入内置策略"

                ToolTip.visible: hovered

                ToolTip.text:
                    "从内置数据库导入尚未配置的省份"
                    + "(32省分时电价+充放电策略)"

                onClicked: root.importBuiltin()
            }

            Item {
                Layout.fillWidth: true
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1

            color: root.lineColor
        }

        RowLayout {
            Layout.fillWidth: true

            spacing: 9

            StrategyButton {
                skin: root.skin

                text: "导出策略"

                onClicked: root.exportStrategy()
            }

            Label {
                Layout.fillWidth: true

                text: root.selectedProvince
                      ? "当前: " + root.selectedProvince
                      : "未选择省份"

                color: root.mutedColor

                font.pixelSize: root.fontSmall

                elide: Text.ElideRight
            }

            StrategyButton {
                skin: root.skin

                text: "取消"

                onClicked: root.close()
            }

            StrategyButton {
                skin: root.skin

                text: "确定"
                kind: "primary"

                onClicked: root.acceptSelection()
            }
        }
    }

    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom

        anchors.bottomMargin: 72

        visible: root.toastMessage.length > 0

        width: Math.min(
            parent.width - 40,
            toastLabel.implicitWidth + 32
        )

        height: 42

        z: 100

        radius: root.radiusNormal

        color: root.panelColor

        border.width: 1
        border.color: root.successColor

        Label {
            id: toastLabel

            anchors.centerIn: parent

            text: root.toastMessage

            color: root.successColor

            font.bold: true
        }
    }
}

```


### pro_max/qml/strategy/StrategyWindow.qml（446 行）

```qml

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: host

    required property var api
    required property var skin

    required property string geometryKey

    property int initialWidth: 550
    property int initialHeight: 420

    property bool geometryReady: false

    readonly property color bgColor:
        skin.bg

    readonly property color panelColor:
        skin.bg2 ?? skin.bg

    readonly property color raisedColor:
        skin.bg3 ?? panelColor

    readonly property color textColor:
        skin.text

    readonly property color mutedColor:
        skin.text2 ?? skin.text

    readonly property color accentColor:
        skin.accent

    readonly property color dangerColor:
        skin.danger

    readonly property color lineColor:
        skin.line

    readonly property color successColor:
        skin.success ?? skin.accent

    readonly property color warningColor:
        skin.warning ?? skin.accent

    readonly property int fontSmall:
        skin.fsSm ?? 12

    readonly property int fontNormal:
        skin.fsMd ?? 14

    readonly property int fontLarge:
        skin.fsLg ?? 17

    readonly property int radiusSmall:
        skin.radSm ?? 5

    readonly property int radiusNormal:
        skin.radMd ?? 8

    readonly property bool messageVisible:
        messageDialog.visible

    visible: false
    modality: Qt.WindowModal

    flags: Qt.Dialog
           | Qt.WindowTitleHint
           | Qt.WindowSystemMenuHint
           | Qt.WindowCloseButtonHint
           | Qt.WindowMinMaxButtonsHint

    width: initialWidth
    height: initialHeight

    color: bgColor

    font.pixelSize: fontNormal

    palette.window: bgColor
    palette.windowText: textColor
    palette.base: panelColor
    palette.alternateBase: raisedColor
    palette.text: textColor
    palette.button: panelColor
    palette.buttonText: textColor
    palette.highlight: accentColor
    palette.highlightedText: skin.textOnAccent ?? bgColor
    palette.placeholderText: mutedColor

    function tint(c, alpha) {
        return Qt.rgba(c.r, c.g, c.b, alpha)
    }

    function centerOnParent() {
        if (transientParent) {
            x = Math.round(
                transientParent.x
                + (transientParent.width - width) / 2
            )

            y = Math.round(
                transientParent.y
                + (transientParent.height - height) / 2
            )
        }
    }

    function onExistingScreen(px, py, w, h) {
        let screens = Qt.application.screens

        for (let i = 0; i < screens.length; ++i) {
            let s = screens[i]

            let left = Math.max(px, s.virtualX)
            let top = Math.max(py, s.virtualY)

            let right = Math.min(
                px + w,
                s.virtualX + s.width
            )

            let bottom = Math.min(
                py + h,
                s.virtualY + s.height
            )

            if (right - left >= 100 && bottom - top >= 60) {
                return true
            }
        }

        return false
    }

    function present() {
        let g = api.loadGeometry(geometryKey)

        if (g && g.width && g.height) {
            width = Math.max(minimumWidth, g.width)
            height = Math.max(minimumHeight, g.height)

            if (onExistingScreen(g.x, g.y, width, height)) {
                x = g.x
                y = g.y
            } else {
                centerOnParent()
            }
        } else {
            width = initialWidth
            height = initialHeight
            centerOnParent()
        }

        geometryReady = true

        show()
        raise()
        requestActivate()
    }

    function persistGeometry() {
        if (!geometryReady) {
            return
        }

        api.saveGeometry(
            geometryKey,
            x,
            y,
            width,
            height
        )
    }

    function run(operation, args) {
        let result = api.call(
            operation,
            args === undefined ? ({}) : args
        )

        if (!result.ok) {
            warn(
                result.title || "操作失败",
                result.message || "未知错误"
            )

            return null
        }

        return result
    }

    function showMessage(
        title,
        message,
        mode,
        value,
        choices,
        callback
    ) {
        messageDialog.mode = mode
        messageDialog.title = title
        messageDialog.message = message
        messageDialog.callback = callback

        inputField.text = value || ""

        choiceField.model = choices || []
        choiceField.currentIndex = 0

        messageDialog.open()

        if (mode === "input") {
            inputField.forceActiveFocus()
            inputField.selectAll()
        } else if (mode === "choice") {
            choiceField.forceActiveFocus()
        } else {
            messageOk.forceActiveFocus()
        }
    }

    function warn(title, message) {
        showMessage(
            title,
            message,
            "info",
            "",
            [],
            null
        )
    }

    function confirm(title, message, callback) {
        showMessage(
            title,
            message,
            "confirm",
            "",
            [],
            callback
        )
    }

    function prompt(title, message, value, callback) {
        showMessage(
            title,
            message,
            "input",
            value,
            [],
            callback
        )
    }

    function choose(title, message, choices, callback) {
        showMessage(
            title,
            message,
            "choice",
            "",
            choices,
            callback
        )
    }

    onVisibleChanged: {
        if (!visible && geometryReady) {
            persistGeometry()

            if (messageDialog.visible) {
                messageDialog.close()
            }
        }
    }

    Shortcut {
        sequence: "Escape"

        enabled: host.visible
                 && host.active
                 && !messageDialog.visible

        onActivated: host.close()
    }

    Dialog {
        id: messageDialog

        property string mode: "info"
        property string message: ""
        property var callback: null

        parent: host.contentItem

        modal: true
        focus: true

        anchors.centerIn: parent

        width: Math.min(
            530,
            Math.max(280, host.width - 48)
        )

        padding: 18

        closePolicy: Popup.CloseOnEscape

        enter: Transition {}
        exit: Transition {}

        function submit() {
            let cb = callback
            let value

            if (mode === "input") {
                value = inputField.text
            } else if (mode === "choice") {
                value = choiceField.currentIndex
            } else {
                value = true
            }

            callback = null
            close()

            if (cb) {
                cb(value)
            }
        }

        background: Rectangle {
            color: host.panelColor
            radius: host.radiusNormal

            border.width: 1
            border.color: host.lineColor
        }

        header: Label {
            text: messageDialog.title

            color: host.textColor

            font.pixelSize: host.fontLarge
            font.bold: true

            leftPadding: 18
            rightPadding: 18
            topPadding: 16
            bottomPadding: 4
        }

        contentItem: ColumnLayout {
            spacing: 14

            ScrollView {
                Layout.fillWidth: true

                Layout.preferredHeight: Math.min(
                    Math.max(42, messageText.implicitHeight + 8),
                    Math.max(80, host.height - 210)
                )

                clip: true

                TextArea {
                    id: messageText

                    text: messageDialog.message
                    textFormat: TextEdit.PlainText

                    color: host.textColor

                    readOnly: true
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap

                    background: null
                }
            }

            TextField {
                id: inputField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                visible: messageDialog.mode === "input"

                selectByMouse: true

                onAccepted: messageDialog.submit()
            }

            ComboBox {
                id: choiceField

                Layout.fillWidth: true
                Layout.preferredHeight: 38

                visible: messageDialog.mode === "choice"
            }

            RowLayout {
                Layout.fillWidth: true

                spacing: 10

                Item {
                    Layout.fillWidth: true
                }

                StrategyButton {
                    skin: host.skin

                    text: "取消"

                    visible: messageDialog.mode !== "info"

                    onClicked: messageDialog.close()
                }

                StrategyButton {
                    id: messageOk

                    skin: host.skin

                    text: "确定"

                    kind: messageDialog.mode === "confirm"
                          ? "danger"
                          : "primary"

                    onClicked: messageDialog.submit()
                }
            }
        }
    }
}

```



---

## 硬约束

1. `StrategyManager.qml` 根仍是 `StrategyWindow`；保留现有属性与函数（`bridge` / `selectedProvince` / `selectedGroup` / `openManager` / …以现有源码为准）。
2. **`app.strategy` 等 bridge 的接口不能编造**——按现有源码里出现的调用照用。
3. **按钮/文案保持**（e2e / sweep / 截图脚本按文字找）：现有文字都保留（「新建省份」「重命名」「编辑省份」「删除省份」「新建策略组」「取消」「确定」「关闭」等，以原文为准）。
4. 功能全保留；只改视觉与布局。
5. **不许 emoji**；`theme.<ident>` 必须在 theme_map 里；**不用 ▾ ◂ ▸ ◀ ▶ ▴**。

## 输出格式

每个文件：一行 `### 文件: <path>` + 一个 ```` ```qml ```` 完整文件代码块（从头到尾，不要省略）。
最后 ≤12 行「改了什么 / 接口保持」。
